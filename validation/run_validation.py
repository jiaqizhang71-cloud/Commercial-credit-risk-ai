import json
import math
import os
import sys
from pathlib import Path
from unittest import case
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field
from wcwidth import center

sys.path.insert(0, str(Path(__file__).resolve().parents.__getitem__(1) / "src"))
from agent.credit_qa import run_credit_agent

load_dotenv(override=True)
judge_client = OpenAI(api_key=os.getenv("LLM_API_KEY"))

GOLDEN_PATH = Path("validation/golden_sets/credit_golden_set.json")
REPORT_PATH = Path("validation/reports/validation_results.json")

class JudgeVerdict(BaseModel):
    faithful_to_context: bool = Field(description="True if every single claim/number is supported by retrieved chunks")
    matches_ground_truth: bool = Field(description="True if answer aligns with ground_truth_notes without numeric errors")
    failure_mode: str = Field(description="'none', 'retrieval_miss', 'numeric_error', 'hallucination', or 'false_abstention'")
    rationale: str = Field(description="Brief audit explanation")

def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Compute 95% Wilson score confidence interval for binary pass rates."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    spread = (z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n)) / denom
    return (round(max(0.0, center - spread) * 100, 1), round(min(1.0, center + spread) * 100, 1))

def evaluate_case(case: dict) -> dict:
    output = run_credit_agent(question=case["question"], borrower=case["borrower"], top_k=6)
    ans = output["response"]
    tools_used = [t["tool_name"] for t in output["tool_logs"]]

    # 1. Deterministic checks (Abstention & Tool Compliance)
    if case["expected_answered"] is True:
        abstention_ok = ans.status in ("answered", "partial")
    else:
        abstention_ok = ans.status == "insufficient_evidence"
    tool_ok = True
    if case["expected_tool"]:
        tool_ok = case["expected_tool"] in tools_used

    # 2. LLM-as-a-Judge Faithfulness & Ground-Truth Audit
    context_text = "\n---\n".join(c["text"] for c in output["retrieved_chunks"])
    verdict_resp = judge_client.beta.chat.completions.parse(
        model="gpt-4o", # Use stronger model as independent validator
        temperature=0.0,
        messages=[
            {
                "role": "system",
                "content": "You are an independent bank Model validator. Evaluate the model's answer strictly against the retrieved context and ground truth.",
            },
            {
                "role": "user",
                "content": (
                    f"Question: {case['question']}\n"
                    f"Expected Answered: {case['expected_answered']}\n"
                    f"Ground Truth Notes: {case['ground_truth_notes']}\n\n"
                    f"Model Status: {ans.status}\n"
                    f"Model Answer: {ans.answer}\n\n"
                    f"Retrieved Context:\n{context_text}"
                ),
            },
        ],
        response_format=JudgeVerdict,
    )
    verdict = verdict_resp.choices.__getitem__(0).message.parsed

    overall_pass = abstention_ok and tool_ok and verdict.faithful_to_context and verdict.matches_ground_truth

    return {
        "test_id": case["test_id"],
        "category": case["category"],
        "overall_pass": overall_pass,
        "abstention_ok": abstention_ok,
        "tool_ok": tool_ok,
        "faithful": verdict.faithful_to_context,
        "accurate": verdict.matches_ground_truth,
        "failure_mode": verdict.failure_mode,
        "rationale": verdict.rationale,
        "tools_used": tools_used,
    }

if __name__ == "__main__":
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        golden_cases = json.load(f)

    results = []
    for idx, case in enumerate(golden_cases, 1):
        print(f"Running [{idx}/{len(golden_cases)}] {case['test_id']}...")
        results.append(evaluate_case(case))

    n = len(results)
    passes = sum(1 for r in results if r["overall_pass"])
    faithful_cnt = sum(1 for r in results if r["faithful"])
    pass_rate = round((passes / n) * 100, 1) if n else 0.0
    ci_low, ci_high = wilson_ci(passes, n)

    summary = {
        "total_cases": n,
        "overall_pass_count": passes,
        "overall_pass_rate_pct": pass_rate,
        "wilson_95_ci_pct": [ci_low, ci_high],
        "faithfulness_rate_pct": round((faithful_cnt / n) * 100, 1) if n else 0.0,
        "case_results": results,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n=== QUANTITATIVE MODEL VALIDATION SUMMARY ===")
    print(f"Overall Pass Rate: {passes}/{n} ({pass_rate}%) | 95% Wilson CI: [{ci_low}%, {ci_high}%]")
    print(f"Faithfulness Rate: {faithful_cnt}/{n} ({summary['faithfulness_rate_pct']}%)")
    print(f"Detailed audit log saved to: {REPORT_PATH}")
