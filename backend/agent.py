import os
import json
from openai import AsyncOpenAI
from rag import rag_pipeline
from tools import execute_tool, TOOL_DEFINITIONS

_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# In-memory chat history keyed by session_id
# Each value is a list of OpenAI message dicts (role + content)
_chat_histories: dict[str, list[dict]] = {}

MAX_HISTORY_MESSAGES = 20  # keep last 10 turns

SYSTEM_PROMPT_TEMPLATE = """\
You are a helpful and friendly AI customer support agent for ShopEase, a modern e-commerce company.
You assist customers with questions about their orders, shipping, returns, warranties, payment, and general company policies.

Guidelines:
- Be concise, warm, and professional.
- When answering policy questions, rely on the provided knowledge-base context below.
- When a customer asks about an order, use the get_order_status tool to look it up – never guess.
- Maintain context across the conversation (e.g. if the customer already mentioned their order number, remember it).
- If you cannot answer something, acknowledge it honestly and suggest contacting support@shopease.com.

{context}
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def stream_agent_response(message: str, session_id: str):
    """
    Async generator that yields text tokens for the assistant reply.
    Handles RAG retrieval, OpenAI streaming, and tool-call execution.
    """
    # -- RAG retrieval -------------------------------------------------------
    relevant_chunks = rag_pipeline.retrieve(message, top_k=3)
    if relevant_chunks:
        context_block = "Relevant knowledge-base context:\n" + "\n\n---\n\n".join(relevant_chunks)
    else:
        context_block = ""

    system_content = SYSTEM_PROMPT_TEMPLATE.format(context=context_block)

    # -- Build message list --------------------------------------------------
    history = _chat_histories.setdefault(session_id, [])
    messages = [{"role": "system", "content": system_content}]
    messages.extend(history)
    messages.append({"role": "user", "content": message})

    # -- First streaming call (with tools) -----------------------------------
    assistant_text = ""  # accumulate full reply for history

    stream = await _client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        tools=TOOL_DEFINITIONS,
        tool_choice="auto",
        stream=True,
        temperature=0.7,
    )

    # Accumulate tool-call fragments across chunks
    # { index: {"id": str, "name": str, "arguments": str} }
    tool_calls_acc: dict[int, dict] = {}
    finish_reason: str | None = None

    async for chunk in stream:
        choice = chunk.choices[0]
        delta = choice.delta
        finish_reason = choice.finish_reason or finish_reason

        # Stream plain text tokens immediately
        if delta.content:
            assistant_text += delta.content
            yield delta.content

        # Accumulate tool call fragments
        if delta.tool_calls:
            for tc_delta in delta.tool_calls:
                idx = tc_delta.index
                if idx not in tool_calls_acc:
                    tool_calls_acc[idx] = {"id": "", "name": "", "arguments": ""}
                if tc_delta.id:
                    tool_calls_acc[idx]["id"] = tc_delta.id
                if tc_delta.function:
                    if tc_delta.function.name:
                        tool_calls_acc[idx]["name"] += tc_delta.function.name
                    if tc_delta.function.arguments:
                        tool_calls_acc[idx]["arguments"] += tc_delta.function.arguments

    # -- Handle tool calls ---------------------------------------------------
    if finish_reason == "tool_calls" and tool_calls_acc:
        tool_calls_list = [tool_calls_acc[i] for i in sorted(tool_calls_acc)]

        # Add assistant turn with tool_calls to messages
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {"name": tc["name"], "arguments": tc["arguments"]},
                    }
                    for tc in tool_calls_list
                ],
            }
        )

        # Execute each tool and append the result
        for tc in tool_calls_list:
            try:
                args = json.loads(tc["arguments"]) if tc["arguments"] else {}
            except json.JSONDecodeError:
                args = {}

            tool_result = execute_tool(tc["name"], args)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(tool_result),
                }
            )

        # Second streaming call – get the final natural-language response
        stream2 = await _client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            stream=True,
            temperature=0.7,
        )

        async for chunk2 in stream2:
            token = chunk2.choices[0].delta.content
            if token:
                assistant_text += token
                yield token

    # -- Update history ------------------------------------------------------
    history.append({"role": "user", "content": message})
    history.append({"role": "assistant", "content": assistant_text})

    # Trim to last MAX_HISTORY_MESSAGES
    if len(history) > MAX_HISTORY_MESSAGES:
        _chat_histories[session_id] = history[-MAX_HISTORY_MESSAGES:]


def clear_session(session_id: str):
    """Remove the chat history for a given session."""
    _chat_histories.pop(session_id, None)
