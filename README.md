# ShopEase AI Support Agent

An AI-powered customer support chat widget for an e-commerce company, built with:

- **Backend** – Python · FastAPI · OpenAI (GPT-4o) · FAISS (vector store)
- **Frontend** – React · Vite · streaming via `fetch` + `ReadableStream`

---

## Features

| Feature | Details |
|---|---|
| **RAG / Knowledge Base** | `faq.txt` is chunked, embedded with `text-embedding-3-small`, and stored in a local FAISS index. Policy questions retrieve the top-3 relevant chunks before answering. |
| **Function Calling** | `get_order_status` tool lets GPT-4o look up live order data (mock DB with orders #123, #456, #789, #321, #654, #987). |
| **Chat Memory** | Full conversation history is maintained per session so follow-up questions like "What is its status?" work correctly. |
| **Streaming** | Responses are streamed token-by-token from FastAPI via SSE → React renders them in real time (ChatGPT style). |

---

## Quick Start (Local – No Docker)

### Prerequisites
- Python 3.11+
- Node.js 18+
- An OpenAI API key

### 1. Clone & set up environment

```bash
git clone <your-repo-url>
cd ai-support-agent

cp .env.example .env
# Open .env and paste your OPENAI_API_KEY
```

### 2. Backend

```bash
cd backend
python -m venv venv

# macOS / Linux
source venv/bin/activate
# Windows
venv\Scripts\activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.
Check `http://localhost:8000/health` – it should return `"rag_initialized": true`.

### 3. Frontend (new terminal)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Quick Start (Docker)

```bash
cp .env.example .env
# Add your OPENAI_API_KEY to .env

docker-compose up --build
```

- Frontend → `http://localhost:5173`
- Backend  → `http://localhost:8000`

---

## Project Structure

```
ai-support-agent/
├── backend/
│   ├── main.py          # FastAPI app & routes
│   ├── agent.py         # Streaming agent (RAG + tool calls + history)
│   ├── rag.py           # Chunking · embeddings · FAISS index
│   ├── tools.py         # get_order_status + mock DB + OpenAI schema
│   ├── faq.txt          # Knowledge base (10 policy paragraphs)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   ├── index.css
│   │   └── components/
│   │       └── ChatWidget.jsx   # Streaming chat UI
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check + RAG status |
| `POST` | `/chat` | Streaming chat (`text/event-stream`) |
| `POST` | `/reset` | Clear session history |

### `/chat` request body

```json
{
  "message": "Where is order #123?",
  "session_id": "any-unique-string"
}
```

### SSE event format

```
data: {"content": "Your order"}
data: {"content": " #123 has been"}
data: {"content": " shipped via FedEx."}
data: [DONE]
```

---

## Mock Order Data

| Order # | Status |
|---|---|
| 123 | Shipped (FedEx) |
| 456 | Processing |
| 789 | Delivered (UPS) |
| 321 | Out for Delivery (USPS) |
| 654 | Cancelled |
| 987 | Return Initiated |

---

## Architecture

```
User message
    │
    ▼
React (ChatWidget.jsx)
    │  POST /chat  (SSE)
    ▼
FastAPI (main.py)
    │
    ▼
agent.py
  ├─ rag.py → FAISS → top-3 relevant FAQ chunks
  ├─ chat history (in-memory, per session)
  ├─ OpenAI GPT-4o  ──── tool call? ───► tools.py (get_order_status)
  └─ stream tokens back                       │
                                              ▼
                                        mock order DB
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | Yes | Your OpenAI secret key |

---

## Try These Prompts

- *"What is your return policy?"* → RAG answers from FAQ
- *"Where is order #123?"* → Tool call → returns shipping info
- *"My order number is 456"* → *"What is its status?"* → Memory resolves "its"
- *"How long does shipping take?"* → RAG retrieval
- *"Do you ship internationally?"* → RAG retrieval
