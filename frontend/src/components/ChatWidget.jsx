import { useState, useRef, useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// Generate or restore a session ID so history survives hot-reloads
function getSessionId() {
  let id = sessionStorage.getItem("shopease_session_id");
  if (!id) {
    id = crypto.randomUUID();
    sessionStorage.setItem("shopease_session_id", id);
  }
  return id;
}

const SUGGESTED_QUESTIONS = [
  "What is your return policy?",
  "Where is my order #123?",
  "How long does shipping take?",
  "What payment methods do you accept?",
];

export default function ChatWidget() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm ShopEase's AI support agent. I can help you with orders, shipping, returns, and any other questions about our store. How can I help you today?",
    },
  ]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId] = useState(getSessionId);

  const bottomRef = useRef(null);
  const inputRef = useRef(null);
  const abortRef = useRef(null);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = useCallback(
    async (text) => {
      const userMessage = text.trim();
      if (!userMessage || isStreaming) return;

      // Append user bubble
      setMessages((prev) => [...prev, { role: "user", content: userMessage }]);
      setInput("");
      setIsStreaming(true);

      // Append empty assistant placeholder
      setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const response = await fetch(`${API_URL}/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: userMessage, session_id: sessionId }),
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(`Server error: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          // Keep the last (potentially incomplete) line in the buffer
          buffer = lines.pop() ?? "";

          for (const line of lines) {
            if (!line.startsWith("data: ")) continue;
            const data = line.slice(6).trim();
            if (data === "[DONE]") break;

            try {
              const parsed = JSON.parse(data);
              if (parsed.error) {
                setMessages((prev) => {
                  const updated = [...prev];
                  updated[updated.length - 1] = {
                    role: "assistant",
                    content: `Sorry, something went wrong: ${parsed.error}`,
                    isError: true,
                  };
                  return updated;
                });
                break;
              }
              if (parsed.content) {
                setMessages((prev) => {
                  const updated = [...prev];
                  const last = updated[updated.length - 1];
                  if (last.role === "assistant") {
                    updated[updated.length - 1] = {
                      ...last,
                      content: last.content + parsed.content,
                    };
                  }
                  return updated;
                });
              }
            } catch {
              // Ignore malformed JSON lines
            }
          }
        }
      } catch (err) {
        if (err.name !== "AbortError") {
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              role: "assistant",
              content: "Sorry, I couldn't connect to the server. Please check that the backend is running.",
              isError: true,
            };
            return updated;
          });
        }
      } finally {
        setIsStreaming(false);
        abortRef.current = null;
        inputRef.current?.focus();
      }
    },
    [isStreaming, sessionId]
  );

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleReset = async () => {
    try {
      await fetch(`${API_URL}/reset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
    } catch {
      // best-effort
    }
    setMessages([
      {
        role: "assistant",
        content: "Conversation cleared! How can I help you?",
      },
    ]);
  };

  return (
    <div className="chat-container">
      {/* ── Header ── */}
      <div className="chat-header">
        <div className="header-left">
          <div className="avatar">
            <span>S</span>
          </div>
          <div>
            <div className="header-title">ShopEase Support</div>
            <div className="header-subtitle">
              <span className="status-dot" />
              AI Agent · Online 24/7
            </div>
          </div>
        </div>
        <button className="reset-btn" onClick={handleReset} title="Clear conversation">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="1 4 1 10 7 10" />
            <path d="M3.51 15a9 9 0 1 0 .49-3.51" />
          </svg>
        </button>
      </div>

      {/* ── Message list ── */}
      <div className="chat-messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`message-row ${msg.role}`}>
            {msg.role === "assistant" && (
              <div className="msg-avatar">S</div>
            )}
            <div className={`bubble ${msg.role} ${msg.isError ? "error" : ""}`}>
              {msg.role === "assistant" ? (
                <>
                  <ReactMarkdown>{msg.content}</ReactMarkdown>
                  {/* Blinking cursor while streaming the last assistant message */}
                  {isStreaming && idx === messages.length - 1 && (
                    <span className="cursor" />
                  )}
                </>
              ) : (
                msg.content
              )}
            </div>
          </div>
        ))}

        {/* Typing indicator while waiting for first token */}
        {isStreaming && messages[messages.length - 1]?.content === "" && (
          <div className="message-row assistant">
            <div className="msg-avatar">S</div>
            <div className="bubble assistant typing-indicator">
              <span /><span /><span />
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* ── Suggested questions (shown before first user message) ── */}
      {messages.length === 1 && (
        <div className="suggestions">
          {SUGGESTED_QUESTIONS.map((q) => (
            <button key={q} className="suggestion-chip" onClick={() => sendMessage(q)}>
              {q}
            </button>
          ))}
        </div>
      )}

      {/* ── Input bar ── */}
      <form className="chat-input-bar" onSubmit={handleSubmit}>
        <input
          ref={inputRef}
          className="chat-input"
          type="text"
          placeholder="Ask about orders, shipping, returns…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={isStreaming}
          autoFocus
        />
        <button
          type="submit"
          className="send-btn"
          disabled={!input.trim() || isStreaming}
          aria-label="Send"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <line x1="22" y1="2" x2="11" y2="13" />
            <polygon points="22 2 15 22 11 13 2 9 22 2" />
          </svg>
        </button>
      </form>
    </div>
  );
}
