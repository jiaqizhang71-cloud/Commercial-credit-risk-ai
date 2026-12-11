import os
import pickle
import re
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from openai import OpenAI
from nltk.stem import PorterStemmer

_STEMMER = PorterStemmer()

load_dotenv(override=True)

CHROMA_DIR = Path("data/processed/chroma_db")
BM25_PATH = Path("data/processed/bm25_index.pkl")
EMBEDDING_MODEL = "text-embedding-3-small"

client = OpenAI(api_key=os.getenv("LLM_API_KEY"))

def tokenize(text: str) -> list[str]:
    """Alphanumeric tokenization + Porter stemming so morphological variants match."""
    tokens = re.findall(r"\w+", text.lower())
    return [_STEMMER.stem(t) for t in tokens if len(t) > 1 or t.isdigit()]

class CreditHybridRetriever:
    def __init__(self):
        self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.chroma_client.get_collection("credit_filings")
        with open(BM25_PATH, "rb") as f:
            data = pickle.load(f)
        self.chunks = data["chunks"]
        # Rebuild BM25 in memory with clean regex tokenization
        from rank_bm25 import BM25Okapi
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])

    def search(
        self,
        query: str,
        borrower: str,
        doc_type: str | None = None,
        top_k: int = 5,
    ) -> list[dict]:
        where_filter = {"borrower": borrower}
        if doc_type:
            where_filter = {"$and": [{"borrower": borrower}, {"doc_type": doc_type}]}

        # 1. Dense Semantic Search (ChromaDB)
        q_emb = client.embeddings.create(model=EMBEDDING_MODEL, input=[query]).data.__getitem__(0).embedding
        vec_res = self.collection.query(
            query_embeddings=[q_emb],
            n_results=top_k * 3,
            where=where_filter,
        )
        vec_ids = vec_res["ids"].__getitem__(0)

        # 2. Sparse Keyword Search (Regex-Tokenized BM25)
        scores = self.bm25.get_scores(tokenize(query))
        scored_chunks = []
        for idx, chunk in enumerate(self.chunks):
            if chunk["borrower"] != borrower:
                continue
            if doc_type and chunk["doc_type"] != doc_type:
                continue
            scored_chunks.append((scores[idx], chunk["chunk_id"]))

        scored_chunks.sort(key=lambda x: x.__getitem__(0), reverse=True)
        bm25_ids = [cid for _, cid in scored_chunks[: top_k * 3]]

        # 3. Reciprocal Rank Fusion (RRF)
        rrf_scores: dict[str, float] = {}
        k = 60
        for rank, cid in enumerate(vec_ids):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank + 1)
        for rank, cid in enumerate(bm25_ids):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.5 / (k + rank + 1)

        ranked_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)[:top_k]
        chunk_map = {c["chunk_id"]: c for c in self.chunks}
        return [chunk_map[cid] for cid in ranked_ids]

if __name__ == "__main__":
    retriever = CreditHybridRetriever()
    # Replace CNRL with the exact borrower name set in parse_filing.py
    results = retriever.search(
        query=" Derivative financial instruments desingated as cash flow hedges in accumulated other comprenhensive income",
        borrower="CNRL",
        doc_type="financial_statements",
        top_k=12
    )
    for i, r in enumerate(results, 1):
        print(f"\n--- Result {i}: {r['chunk_id']} ({r['doc_type']}, Page {r['page_number']}) ---")
        print(r["text"][:500])