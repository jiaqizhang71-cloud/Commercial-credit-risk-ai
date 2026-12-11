import json
import os
import pickle
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from openai import OpenAI
from rank_bm25 import BM25Okapi

load_dotenv(override=True)

PARSED_JSONL = Path("data/processed/parsed_pages.jsonl")
CHROMA_DIR = Path("data/processed/chroma_db")
BM25_PATH = Path("data/processed/bm25_index.pkl")
EMBEDDING_MODEL = "text-embedding-3-small"

client = OpenAI(
api_key=os.getenv("LLM_API_KEY"),
)

def chunk_page(record: dict, max_chars: int = 2000, overlap: int = 250) -> list[dict]:
    """split docling markdown along section headings so tables stay attached to their full titles"""
    text = record.get("text", "").strip()
    if not text:
        return []

    # Split into logical sections whenever a markdown heading appears
    sections = []
    current_lines = []
    for line in text.splitlines():
        if line.startswith("#"):
            if current_lines:
                sections.append("\n".join(current_lines).strip())
            current_lines = [line]
        else:
            current_lines.append(line)
    if current_lines:
        sections.append("\n".join(current_lines).strip())

    chunks = []
    part = 1
    for sec in sections:
        if not sec:
            continue
        is_table = '|' in sec and '---' in sec
        content_type = "financial_table" if is_table else "narrative"

        # Keep table sections whole; split only overly long narrative sections into smaller chunks
        if is_table or len(sec) <= max_chars:
            chunks.append({
                "chunk_id": f"{record['chunk_id']}_txt{part}",
                "borrower": record["borrower"],
                "fiscal_year": record["fiscal_year"],
                "doc_type": record["doc_type"],
                "page_number": record["page_number"],
                "content_type": content_type,
                "text": sec,
            })
            part += 1
        else:
            start = 0
            while start < len(sec):
                slice_text = sec[start : start + max_chars]
                chunks.append({
                    "chunk_id": f"{record['chunk_id']}_txt{part}",
                    "borrower": record["borrower"],
                    "fiscal_year": record["fiscal_year"],
                    "doc_type": record["doc_type"],
                    "page_number": record["page_number"],
                    "content_type": content_type,
                    "text": slice_text,
                })
                start += max_chars - overlap
                part += 1

    return chunks

def get_embeddings(texts: list[str], batch_size: int = 50) -> list[list[float]]:
    """Generate dense vector embeddings in batches."""
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        resp = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        all_embeddings.extend([d.embedding for d in resp.data])
    return all_embeddings

if __name__ == "__main__":
    with open(PARSED_JSONL, "r", encoding="utf-8") as f:
        pages = [json.loads(line) for line in f]

    all_chunks = []
    for p in pages:
        all_chunks.extend(chunk_page(p))

    print(f"Created {len(all_chunks)} chunks from {len(pages)} pages.")

    # 1. Build & Persist ChromaDB (Semantic Vector Store)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        chroma_client.delete_collection("credit_filings")
    except Exception:
        pass
    collection = chroma_client.create_collection(name="credit_filings")

    texts = [c["text"] for c in all_chunks]
    print("Generating embeddings...")
    embeddings = get_embeddings(texts)

    collection.add(
    ids=[c["chunk_id"] for c in all_chunks],
    embeddings=embeddings,
    documents=texts,
    metadatas=[
        {
            "borrower": c["borrower"],
            "fiscal_year": c["fiscal_year"],
            "doc_type": c["doc_type"],
            "page_number": c["page_number"],
            "content_type": c["content_type"],
        }
        for c in all_chunks
    ],
)

# 2. Build & Persist BM25 (Exact Keyword Search Index)
tokenized_corpus = [t.lower().split() for t in texts]
bm25 = BM25Okapi(tokenized_corpus)
with open(BM25_PATH, "wb") as f:
    pickle.dump({"bm25": bm25, "chunks": all_chunks}, f)

print(f"Success! Indexed {len(all_chunks)} chunks into ChromaDB and BM25.")