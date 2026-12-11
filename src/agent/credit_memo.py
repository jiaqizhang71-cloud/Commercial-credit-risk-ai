from pydantic import BaseModel, Field
from agent.credit_qa import CreditAnswer, run_credit_agent


class CreditMemoSection(BaseModel):
    title: str
    status: str
    content: str
    citations: list[dict]
    tool_logs: list[dict]


class ExecutiveCreditMemo(BaseModel):
    borrower: str
    overall_readiness: str = Field(
        description="'READY_FOR_REVIEW' if all sections answered; 'ESCALATE_HITL' if any section is partial or insufficient_evidence"
    )
    sections: list[CreditMemoSection]
    hitl_flags: list[str]


MEMO_WORKFLOW_STEPS = [
    {
        "title": "1. Leverage & Capital Structure",
        "doc_type": None,
        "question": (
            "Calculate Total Debt, Net Debt, and Gross/Net Debt-to-EBITDA for the most recent fiscal year. "
            "State all underlying components in millions with exact page and table citations."
        ),
    },
    {
        "title": "2. Liquidity & Revolving Credit Facilities",
        "doc_type": "mda",
        "question": (
            "Summarize cash and cash equivalents, all revolving or syndicated credit facility limits, "
            "and list each tranche's exact maturity date and extension terms verbatim."
        ),
    },
    {
        "title": "3. Debt Covenants & Financial Risk Profile",
        "doc_type": None,
        "question": (
            "Summarize any disclosed debt covenants, compliance status, and key market or derivative "
            "hedging risks (commodity, foreign exchange, or interest rate) for the borrower."
        ),
    },
]


def generate_credit_memo(borrower: str, top_k: int = 6) -> ExecutiveCreditMemo:
    """Orchestrate a multi-step commercial credit committee memo with HITL escalation flags."""
    sections: list[CreditMemoSection] = []
    hitl_flags: list[str] = []

    for step in MEMO_WORKFLOW_STEPS:
        result = run_credit_agent(
            question=step["question"],
            borrower=borrower,
            doc_type=step["doc_type"],
            top_k=top_k,
        )
        ans: CreditAnswer = result["response"]

        if ans.status != "answered":
            hitl_flags.append(
                f"{step['title']}: Status is '{ans.status}' — analyst verification required ({ans.unit_and_caveat_check})."
            )

        sections.append(
            CreditMemoSection(
                title=step["title"],
                status=ans.status,
                content=ans.answer,
                citations=[c.model_dump() for c in ans.citations],
                tool_logs=result["tool_logs"],
            )
        )

    readiness = "ESCALATE_HITL" if hitl_flags else "READY_FOR_REVIEW"
    return ExecutiveCreditMemo(
        borrower=borrower.upper(),
        overall_readiness=readiness,
        sections=sections,
        hitl_flags=hitl_flags,
    )
