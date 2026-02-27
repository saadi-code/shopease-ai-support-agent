import os
import numpy as np
import faiss
import tiktoken
from openai import OpenAI

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536
CHUNK_SIZE = 300   # tokens
CHUNK_OVERLAP = 50  # tokens
SIMILARITY_THRESHOLD = 0.30

_encoder = tiktoken.get_encoding("cl100k_base")


# ---------------------------------------------------------------------------
# Text chunking
# ---------------------------------------------------------------------------

def chunk_text(text: str) -> list[str]:
    """Split text into overlapping token-based chunks."""
    tokens = _encoder.encode(text)
    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + CHUNK_SIZE, len(tokens))
        chunk = _encoder.decode(tokens[start:end]).strip()
        if chunk:
            chunks.append(chunk)
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


# ---------------------------------------------------------------------------
# Embedding helper
# ---------------------------------------------------------------------------

def get_embeddings(texts: list[str], client: OpenAI) -> np.ndarray:
    """Return a float32 numpy array of shape (len(texts), EMBEDDING_DIM)."""
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    vectors = [item.embedding for item in response.data]
    return np.array(vectors, dtype=np.float32)


# ---------------------------------------------------------------------------
# RAG Pipeline
# ---------------------------------------------------------------------------

class RAGPipeline:
    def __init__(self):
        self.index: faiss.IndexFlatIP | None = None
        self.chunks: list[str] = []
        self.is_initialized = False
        self._client: OpenAI | None = None

    # ------------------------------------------------------------------
    def initialize(self, file_path: str):
        """Load faq.txt, chunk it, embed, and build a FAISS index."""
        self._client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

        print(f"[RAG] Loading knowledge base: {file_path}")
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()

        self.chunks = chunk_text(text)
        print(f"[RAG] Created {len(self.chunks)} chunks")

        print("[RAG] Generating embeddings …")
        embeddings = get_embeddings(self.chunks, self._client)

        # Normalise for cosine similarity via inner product
        faiss.normalize_L2(embeddings)

        self.index = faiss.IndexFlatIP(EMBEDDING_DIM)
        self.index.add(embeddings)

        self.is_initialized = True
        print(f"[RAG] Ready – {self.index.ntotal} vectors indexed")

    # ------------------------------------------------------------------
    def retrieve(self, query: str, top_k: int = 3) -> list[str]:
        """Return the top-k most relevant chunks for *query*."""
        if not self.is_initialized or not self.chunks:
            return []

        query_vec = get_embeddings([query], self._client)
        faiss.normalize_L2(query_vec)

        scores, indices = self.index.search(query_vec, top_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if score >= SIMILARITY_THRESHOLD and 0 <= idx < len(self.chunks):
                results.append(self.chunks[idx])

        return results


# ---------------------------------------------------------------------------
# Singleton – imported by main.py and agent.py
# ---------------------------------------------------------------------------
rag_pipeline = RAGPipeline()
