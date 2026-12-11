import json
import sys
from pathlib import Path
from unittest import case

from networkx import hits

sys.path.insert(0, str(Path(__file__).resolve().parents.__getitem__(1) / "src"))
from rag import retriever
from rag.retriever import CreditHybridRetriever

GOLDEN_PATH = Path("validation/golden_sets/credit_golden_set.json")

def evaluate_retrieval(k: int = 6):
    retriever = CreditHybridRetriever()
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        cases = json.load(f)

    # Filter cases that specify an expected target page or chunk substring
    retrieval_cases = [c for c in cases if c.get("expected_page")]
    if not retrieval_cases:
        print("Tip: Add 'expected_page': <int> to your golden set cases to compute standalone Recall@K and MRR.")
        return

    hits = 0
    reciprocal_ranks = []
    isolation_violations = 0

    for case in retrieval_cases:
        results = retriever.search(
            query=case["question"],
            borrower=case["borrower"],
            top_k=k,
        )

        # 1. Verify strict borrower metadata isolation
        if any(r["borrower"] != case["borrower"] for r in results):
            isolation_violations += 1

        # 2. Check if expected page landed in top_k and record its rank
        found_rank = None
        for rank, r in enumerate(results, start=1):
            doc_match = (
                "expected_doc_type" not in case
                or r["doc_type"] == case["expected_doc_type"]
            )
            if r["page_number"] == case["expected_page"] and doc_match:
                found_rank = rank
                break

        if found_rank is not None:
            hits += 1
            reciprocal_ranks.append(1.0 / found_rank)
        else:
            reciprocal_ranks.append(0.0)

    n = len(retrieval_cases)
    recall_at_k = round((hits / n) * 100, 1)
    mrr = round(sum(reciprocal_ranks) / n, 3)

    print(f"\n=== STANDALONE RETRIEVAL VALIDATION (Top-{k}) ===")
    print(f"Evaluated Cases: {n}")
    print(f"Recall@{k}: {hits}/{n} ({recall_at_k}%)")
    print(f"Mean Reciprocal Rank (MRR): {mrr}")
    print(f"Cross-Borrower Isolation Violations: {isolation_violations} (Must be 0)")

if __name__ == "__main__":
    evaluate_retrieval(k=6)