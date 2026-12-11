import json
from datetime import datetime, timezone
from pathlib import Path

RESULTS_PATH = Path("validation/reports/validation_results.json")
REPORT_MD_PATH = Path("validation/reports/Model_Validation_Report_Latest.md")


def generate_mrm_report() -> None:
    if not RESULTS_PATH.exists():
        raise FileNotFoundError(
            f"{RESULTS_PATH} not found. Run 'uv run python validation/run_validation.py' first."
        )

    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ci_low, ci_high = data.get("wilson_95_ci_pct", [0.0, 0.0])

    lines = [
        "# Model Risk Management (MRM) Validation Report",
        "",
        f"**Model Name:** Commercial Credit Risk AI Workbench (Hybrid RAG + Deterministic Tool Agent)  ",
        f"**Validation Date:** {timestamp}  ",
        f"**Governance Alignment:** OSFI Guideline E-23 / Federal Reserve SR 11-7  ",
        "",
        "---",
        "",
        "## 1. Executive Summary & Quantitative Metrics",
        "",
        "| Metric | Result | Governance Threshold | Status |",
        "| :--- | :--- | :--- | :--- |",
        f"| **Overall Pass Rate** | {data['overall_pass_count']}/{data['total_cases']} ({data['overall_pass_rate_pct']}%) | >= 85.0% | {'PASS' if data['overall_pass_rate_pct'] >= 85.0 else 'REVIEW'} |",
        f"| **95% Wilson Confidence Interval** | [{ci_low}%, {ci_high}%] | Informational | RECORDED |",
        f"| **Context Faithfulness Rate** | {data['faithfulness_rate_pct']}% | 100.0% (Zero Hallucination) | {'PASS' if data['faithfulness_rate_pct'] == 100.0 else 'FAIL'} |",
        "",
        "---",
        "",
        "## 2. Control Architecture Summary",
        "",
        "- **Layout-Aware Ingestion:** Docling PDF parser (`do_ocr=False`) preserving full Markdown table headers and multi-column financial structures.",
        "- **Hybrid Retrieval & Isolation:** Dense embeddings (`text-embedding-3-small` in ChromaDB) + Porter-stemmed BM25 fused via Reciprocal Rank Fusion (RRF), enforced with strict borrower metadata filtering.",
        "- **Deterministic Quantitative Execution:** Python financial calculator tools (`leverage`, `coverage`, `liquidity_and_cashflow`, `margins_and_growth`) prevent LLM mental arithmetic errors.",
        "- **Three-State Grounded Abstention:** Pydantic-enforced `status` (`answered`, `partial`, `insufficient_evidence`) with mandatory verbatim `chunk_id` and `page_number` citations.",
        "- **Security & Privacy Guardrails:** Pre-inference prompt-injection detection and local regex PII redaction prior to external LLM API calls.",
        "",
        "---",
        "",
        "## 3. Golden Set Case-by-Case Audit Log",
        "",
        "| Test ID | Category | Abstention | Tool Compliance | Faithfulness | Accuracy | Overall | Failure Mode |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]

    for c in data.get("case_results", []):
        lines.append(
            f"| `{c['test_id']}` | `{c['category']}` | "
            f"{'PASS' if c['abstention_ok'] else 'FAIL'} | "
            f"{'PASS' if c['tool_ok'] else 'FAIL'} | "
            f"{'PASS' if c['faithful'] else 'FAIL'} | "
            f"{'PASS' if c['accurate'] else 'FAIL'} | "
            f"**{'PASS' if c['overall_pass'] else 'FAIL'}** | "
            f"`{c['failure_mode']}` |"
        )

    lines.extend([
        "",
        "### Independent LLM-as-a-Judge Audit Rationales",
        "",
    ])

    for c in data.get("case_results", []):
        tools_str = ", ".join(c["tools_used"]) if c["tools_used"] else "None"
        lines.extend([
            f"#### `{c['test_id']}` ({'PASS' if c['overall_pass'] else 'FAIL'})",
            f"- **Tools Invoked:** `{tools_str}`",
            f"- **Judge Rationale:** {c['rationale']}",
            "",
        ])

    REPORT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Generated MRM Validation Report at: {REPORT_MD_PATH}")


if __name__ == "__main__":
    generate_mrm_report()
