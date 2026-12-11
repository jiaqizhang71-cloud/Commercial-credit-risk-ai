import json
from datetime import datetime, timezone
from pathlib import Path

AUDIT_LOG_PATH = Path("data/logs/production_audit.jsonl")

# Standard USD per 1M tokens (input, output)
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}

def estimate_llm_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Compute estimated USD inference cost from OpenAI token usage."""
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(model, (0.15, 0.60))
    cost = (prompt_tokens / 1_000_000) * in_rate + (completion_tokens / 1_000_000) * out_rate
    return round(cost, 6)

def append_finops_audit_record(record: dict) -> None:
    """Persist structured telemetry and governance audit log to JSONL."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    record["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def load_finops_metrics() -> list[dict]:
    """Read historical FinOps & latency telemetry records for UI monitoring."""
    if not AUDIT_LOG_PATH.exists():
        return []
    records = []
    with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rec = json.loads(line)
                    if "total_cost_usd" in rec:
                        records.append(rec)
                except json.JSONDecodeError:
                    continue
    return records
