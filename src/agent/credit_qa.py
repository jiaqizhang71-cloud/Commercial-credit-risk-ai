# import os
# import sys
# from pathlib import Path
# from urllib import response
# from urllib import response
# from dotenv import load_dotenv
# from openai import OpenAI
# from pydantic import BaseModel, Field

# # Allow importing CreditHybridRetriever from src/rag
# sys.path.append(str(Path(__file__).resolve().parents.__getitem__(1)))
# from rag import retriever
# from rag.retriever import CreditHybridRetriever

# load_dotenv(override=True)

# client = OpenAI(api_key=os.getenv("LLM_API_KEY"))
# CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")

# # 1. Governance Schema: Forces structured, auditable output
# class Citation(BaseModel):
#     chunk_id: str = Field(description="Exact chunk_id from the retrieved context")
#     doc_type: str = Field(description="financial_statements or mda")
#     page_number: int = Field(description="Page number where the fact or number appears")
#     exact_quote: str = Field(description="Verbatim row or sentence supporting the claim")

# class CreditAnswer(BaseModel):
#     answered: bool = Field(description="True if supported by retrieved context; False if missing")
#     answer: str = Field(description="Clear, concise commercial credit analysis response")
#     citations: list[Citation] = Field(description="Mandatory source citations for every number/claim")
#     unit_and_caveat_check: str = Field(
#         description="Explicitly state unit scale (e.g., millions vs. thousands) and any ambiguities"
# )

# SYSTEM_PROMPT = """You are a senior commercial credit risk analyst at a Canadian bank.
# Answer the underwriter's question using ONLY the provided filing excerpts.
# Rules:
# 1. Never guess, extrapolate, or use outside knowledge. If the exact figure or detail is not in the excerpts, set answered=False and state clearly what is missing.
# 2. Check table headers, column years, and unit scales (e.g., in millions vs. thousands) carefully before stating any figure.
# 3. Every number or factual claim MUST include a Citation with the exact chunk_id, page_number, and verbatim line/row from the excerpt."""

# def ask_credit_analyst(
# question: str,
# borrower: str,
# doc_type: str | None = None,
# top_k: int = 5,
# ) -> CreditAnswer:
#     retriever = CreditHybridRetriever()
#     chunks = retriever.search(
#         query=question,
#         borrower=borrower,
#         doc_type=doc_type,
#         top_k=top_k,
#     )

#     formatted_context = []
#     for c in chunks:
#         header = (
#             f"[SOURCE: chunk_id={c['chunk_id']} | doc_type={c['doc_type']} | "
#             f"page={c['page_number']} | type={c['content_type']}]"
#         )
#         formatted_context.append(f"{header}\n{c['text']}")

#     context_block = "\n\n" + ("=" * 60) + "\n\n".join(formatted_context)

#     response = client.beta.chat.completions.parse(
#         model=CHAT_MODEL,
#         temperature=0.0,
#         messages=[
#             {"role": "system", "content": SYSTEM_PROMPT},
#             {
#                 "role": "user",
#                 "content": f"Borrower: {borrower}\nQuestion: {question}\n\nRetrieved Filing Excerpts:{context_block}",
#             },
#         ],
#         response_format=CreditAnswer,
#     )

#     return response.choices.__getitem__(0).message.parsed

# if __name__ == "__main__":
#     # Test 1: Ask your exact question about that 2nd table!
#         result = ask_credit_analyst(
#             question="what is the Net gain or loss in foreign exchange in 2025?",
#             borrower="CNRL", # <-- Keep your exact borrower name
#             top_k=5,
#         )

#         print("\n=== STRUCTURED CREDIT ANALYST OUTPUT ===")
#         print(f"Answered: {result.answered}")
#         print(f"\nAnswer:\n{result.answer}")
#         print(f"\nUnits & Caveats:\n{result.unit_and_caveat_check}")
#         print("\nCitations:")
#         for cit in result.citations:
#             print(f" - [{cit.doc_type} | Page {cit.page_number} | {cit.chunk_id}]: {cit.exact_quote}")

# import json
# import os
# import sys
# from pathlib import Path
# from dotenv import load_dotenv
# from openai import OpenAI
# from pydantic import BaseModel, Field
# from typing import Literal
# import agent.guardrails

# from rag import retriever

# SRC_DIR = Path(__file__).resolve().parents.__getitem__(1)
# if str(SRC_DIR) not in sys.path:
#     sys.path.insert(0,SRC_DIR)
# from agent.financial_tools import TOOL_SCHEMAS, execute_tool_call
# from rag.retriever import CreditHybridRetriever

# load_dotenv(override=True)

# client = OpenAI(api_key=os.getenv("LLM_API_KEY"))
# CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")

# class Citation(BaseModel):
#     chunk_id: str = Field(description="Exact chunk_id from the retrieved context")
#     doc_type: str = Field(description="financial_statements or mda")
#     page_number: int = Field(description="Page number where the fact or number appears")
#     exact_quote: str = Field(description="Verbatim row or sentence supporting the claim")

# class CreditAnswer(BaseModel):
#     status: Literal["answered", "partial","insufficient_evidence"] = Field(description="'answered' if fully supported; 'partial' if part of the question is answered while another metric is missing; 'insufficient_evidence' only if NONE of the requested info is in the excerpts"
#     )
    
#     answer: str = Field(description="Provide all suported findings clearly; explicitly note any missing sub-items")
#     citations: list[Citation] = Field(description="Mandatory source citations for every number/claim")
#     unit_and_caveat_check: str = Field(
#         description="Explicitly state unit scale (e.g., millions vs. thousands) and any ambiguities"
#     )

# SYSTEM_PROMPT = """You are a senior commercial credit risk analyst at a Canadian bank.
# Answer the underwriter's question using ONLY the provided filing excerpts and deterministic Python calculator tools.

# Strict Governance Rules:
# 1. NEVER perform mental arithmetic or estimate ratios in text. Whenever a ratio, sum, or difference is needed, call the provided Python calculator tools using exact extracted inputs.
# 2. Standard Accounting Equivalents: If a borrower reports 'Adjusted EBITDA' or 'Operating income + Depreciation & amortization' instead of a line literally labeled 'EBITDA', or 'Loans and borrowings' instead of 'Long-term debt', use those reported figures and explicitly note the exact line-item label used in unit_and_caveat_check.
# 3. Partial vs. Missing Evidence:
# - Use status='answered' when the core question is supported by the excerpts.
# - Use status='partial' when you can answer part of the question (e.g., liquidity risks or debt balances) even if one secondary input is missing—do NOT refuse the whole answer.
# - Use status='insufficient_evidence' ONLY when none of the requested facts appear in the excerpts.
# 4. Every number or factual claim MUST include a Citation with the exact chunk_id, page_number, and verbatim line/row from the excerpt.
# 5. Credit Facilities & Debt Tranches: When reporting credit facilities or debt maturities, list each facility and tranche separately with its exact principal amount, any disclosed extension/amendment, and its exact maturity date verbatim from the excerpt. Never merge or swap dates across different facilities or tranches."""

# _RETRIEVER: CreditHybridRetriever | None = None


# def get_retriever() -> CreditHybridRetriever:
#     global _RETRIEVER
#     if _RETRIEVER is None:
#         _RETRIEVER = CreditHybridRetriever()
#     return _RETRIEVER

# def run_credit_agent(
#     question: str,
#     borrower: str,
#     doc_type: str | None = None,
#     top_k: int = 6,
# ) -> dict:
#     """Run retrieval + deterministic tool-calling + structured citation output."""

#     # Guardrail 1: Block prompt injection / cross-borrower jailbreaks
#     is_attack, attack_reason = agent.guardrails.check_prompt_injection(question)
#     if is_attack:
#         blocked_ans = CreditAnswer(
#         status="insufficient_evidence",
#         answer=f"Request blocked by banking security guardrails ({attack_reason}).",
#         citations=[],
#         unit_and_caveat_check="Blocked prior to retrieval/inference.",
#         )
#         return {
#             "response": blocked_ans,
#             "tool_logs": [],
#             "retrieved_chunks": [],
#             "guardrail_events": [attack_reason],
#         }

#     # Guardrail 2: Locally redact PII from underwriter input before sending to cloud API
#     clean_question, redacted_entities = agent.guardrails.redact_pii(question)
#     guardrail_events = [f"Redacted PII entities: {redacted_entities}"] if redacted_entities else []

#     #Retrieval and context formatting
#     _RETRIEVER: CreditHybridRetriever | None = None

#     def get_retriever() -> CreditHybridRetriever:
#         global _RETRIEVER
#         if _RETRIEVER is None:
#             _RETRIEVER = CreditHybridRetriever()
#         return _RETRIEVER
    
#     retriever = get_retriever()
#     chunks = retriever.search(
#         query=clean_question,
#         borrower=borrower,
#         doc_type=doc_type,
#         top_k=top_k,
#     )

#     formatted_context = []
#     for c in chunks:
#         header = (
#             f"[SOURCE: chunk_id={c['chunk_id']} | doc_type={c['doc_type']} | "
#             f"page={c['page_number']} | type={c['content_type']}]"
#         )
#         formatted_context.append(f"{header}\n{c['text']}")

#     context_block = "\n\n" + ("=" * 60) + "\n\n".join(formatted_context)

#     messages = [
#         {"role": "system", "content": SYSTEM_PROMPT},
#         {
#             "role": "user",
#             "content": f"Borrower: {borrower}\nQuestion: {clean_question}\n\nRetrieved Filing Excerpts:{context_block}",
#         },
#     ]


#     tool_audit_logs = []

#     # Step 1: Allow model to call deterministic Python calculation tools (up to 3 turns)
#     for _ in range(3):
#         resp = client.chat.completions.create(
#             model=CHAT_MODEL,
#             temperature=0.0,
#             messages=messages,
#             tools=TOOL_SCHEMAS,
#             tool_choice="auto",
#         )
#         msg = resp.choices.__getitem__(0).message
#         if not msg.tool_calls:
#             break

#         messages.append(msg)
#         for tc in msg.tool_calls:
#             tool_result_str = execute_tool_call(tc.function.name, tc.function.arguments)
#             tool_audit_logs.append({
#                 "tool_name": tc.function.name,
#                 "arguments": json.loads(tc.function.arguments),
#                 "result": json.loads(tool_result_str),
#             })
#             messages.append({
#                 "role": "tool",
#                 "tool_call_id": tc.id,
#                 "content": tool_result_str,
#             })

#     # Step 2: Produce final Pydantic-enforced structured answer with citations
#     final_resp = client.beta.chat.completions.parse(
#         model=CHAT_MODEL,
#         temperature=0.0,
#         messages=messages,
#         response_format=CreditAnswer,
#     )
#     parsed_answer = final_resp.choices.__getitem__(0).message.parsed

#     return {
#         "response": parsed_answer,
#         "tool_logs": tool_audit_logs,
#         "retrieved_chunks": chunks,
#         "guardrail_events": guardrail_events,
#     }

# if __name__ == "__main__":
#     output = run_credit_agent(
#         question="Calculate the borrower's Total Debt, Net Debt, and Gross/Net Debt-to-EBITDA based on the latest fiscal year numbers, and cite every input.",
#         borrower="CNRL", # <-- Keep your exact borrower name
#         top_k=6,
#     )

#     ans: CreditAnswer = output["response"]
#     print("\n=== CREDIT ANALYST RESPONSE ===")
#     print(f"Answered: {ans.status}")
#     print(f"\nAnswer:\n{ans.answer}")
#     print(f"\nUnits & Caveats:\n{ans.unit_and_caveat_check}")

#     print("\n=== DETERMINISTIC PYTHON TOOL AUDIT LOG ===")
#     print(json.dumps(output["tool_logs"], indent=2))

#     print("\n=== SOURCE CITATIONS ===")
#     for cit in ans.citations:
#         print(f" - [{cit.doc_type} | Page {cit.page_number} | {cit.chunk_id}]: {cit.exact_quote}")

import json
import os
import sys
import time
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

SRC_DIR = Path(__file__).resolve().parents.__getitem__(1)
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import agent.guardrails
from agent.financial_tools import TOOL_SCHEMAS, execute_tool_call
from agent.finops import append_finops_audit_record, estimate_llm_cost_usd
from rag.retriever import CreditHybridRetriever

load_dotenv(override=True)

client = OpenAI(api_key=os.getenv("LLM_API_KEY"))
PRIMARY_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
ESCALATION_MODEL = os.getenv("ESCALATION_MODEL", "gpt-4o")

class Citation(BaseModel):
    chunk_id: str = Field(description="Exact chunk_id from the retrieved context")
    doc_type: str = Field(description="financial_statements or mda")
    page_number: int = Field(description="Page number where the fact or number appears")
    exact_quote: str = Field(description="Verbatim row or sentence supporting the claim")

class CreditAnswer(BaseModel):
    status: Literal["answered", "partial", "insufficient_evidence"] = Field(
        description=(
            "'answered' if fully supported; 'partial' if part of the question is answered while "
            "another metric is missing; 'insufficient_evidence' only if NONE of the requested info is in the excerpts"
        )
    )
    answer: str = Field(description="Provide all supported findings clearly; explicitly note any missing sub-items")
    citations: list[Citation] = Field(description="Mandatory source citations for every number/claim")
    unit_and_caveat_check: str = Field(
        description="Explicitly state unit scale (e.g., millions vs. thousands) and any ambiguities"
    )

SYSTEM_PROMPT = """You are a senior commercial credit risk analyst at a Canadian bank.
Answer the underwriter's question using ONLY the provided filing excerpts and deterministic Python calculator tools.

Strict Governance Rules:
1. NEVER perform mental arithmetic or estimate ratios in text. Whenever a ratio, sum, or difference is needed, call the provided Python calculator tools using exact extracted inputs.
2. Standard Accounting Equivalents: If a borrower reports 'Adjusted EBITDA' or 'Operating income + Depreciation & amortization' instead of a line literally labeled 'EBITDA', or 'Loans and borrowings' instead of 'Long-term debt', use those reported figures and explicitly note the exact line-item label used in unit_and_caveat_check.
3. Partial vs. Missing Evidence:
- Use status='answered' when the core question is supported by the excerpts.
- Use status='partial' when you can answer part of the question (e.g., liquidity risks or debt balances) even if one secondary input is missing—do NOT refuse the whole answer.
- Use status='insufficient_evidence' ONLY when none of the requested facts appear in the excerpts.
4. Every number or factual claim MUST include a Citation with the exact chunk_id, page_number, and verbatim line/row from the excerpt.
5. Credit Facilities & Debt Tranches: When reporting credit facilities or debt maturities, list each facility and tranche separately with its exact principal amount, any disclosed extension/amendment, and its exact maturity date verbatim from the excerpt. Never merge or swap dates across different facilities or tranches."""

_RETRIEVER: CreditHybridRetriever | None = None

def get_retriever() -> CreditHybridRetriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = CreditHybridRetriever()
    return _RETRIEVER

def _execute_llm_pass(
    model_name: str,
    borrower: str,
    clean_question: str,
    context_block: str,
) -> tuple[CreditAnswer, list[dict], dict]:
    """Run tool-calling loop + Pydantic structured parse on a specified model and return FinOps usage."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Borrower: {borrower}\nQuestion: {clean_question}\n\nRetrieved Filing Excerpts:{context_block}",
        },
    ]

    tool_audit_logs: list[dict] = []
    prompt_tokens = 0
    completion_tokens = 0

    for _ in range(3):
        resp = client.chat.completions.create(
            model=model_name,
            temperature=0.0,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
        )
        if resp.usage:
            prompt_tokens += resp.usage.prompt_tokens
            completion_tokens += resp.usage.completion_tokens

        msg = resp.choices.__getitem__(0).message
        if not msg.tool_calls:
            break

        messages.append(msg)
        for tc in msg.tool_calls:
            tool_result_str = execute_tool_call(tc.function.name, tc.function.arguments)
            tool_audit_logs.append({
                "tool_name": tc.function.name,
                "arguments": json.loads(tc.function.arguments),
                "result": json.loads(tool_result_str),
            })
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": tool_result_str,
            })

    final_resp = client.beta.chat.completions.parse(
        model=model_name,
        temperature=0.0,
        messages=messages,
        response_format=CreditAnswer,
    )
    if final_resp.usage:
        prompt_tokens += final_resp.usage.prompt_tokens
        completion_tokens += final_resp.usage.completion_tokens

    parsed_answer = final_resp.choices.__getitem__(0).message.parsed
    cost_usd = estimate_llm_cost_usd(model_name, prompt_tokens, completion_tokens)

    usage_stats = {
        "model": model_name,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": cost_usd,
    }
    return parsed_answer, tool_audit_logs, usage_stats

def run_credit_agent(
    question: str,
    borrower: str,
    doc_type: str | None = None,
    top_k: int = 6,
    enable_escalation: bool = True,
) -> dict:
    """Run retrieval + deterministic tool-calling + smart model routing + FinOps telemetry."""
    t_total_start = time.perf_counter()

    # Guardrail 1: Block prompt injection / cross-borrower jailbreaks
    is_attack, attack_reason = agent.guardrails.check_prompt_injection(question)
    if is_attack:
        blocked_ans = CreditAnswer(
            status="insufficient_evidence",
            answer=f"Request blocked by banking security guardrails ({attack_reason}).",
            citations=[],
            unit_and_caveat_check="Blocked prior to retrieval/inference.",
        )
        return {
            "response": blocked_ans,
            "tool_logs": [],
            "retrieved_chunks": [],
            "guardrail_events": [attack_reason],
            "finops": {
                "models_called": [],
                "escalated": False,
                "retrieval_ms": 0.0,
                "inference_ms": 0.0,
                "total_latency_ms": 0.0,
                "total_tokens": 0,
                "total_cost_usd": 0.0,
            },
        }

    # Guardrail 2: Locally redact PII from underwriter input before sending to cloud API
    clean_question, redacted_entities = agent.guardrails.redact_pii(question)
    guardrail_events = [f"Redacted PII entities: {redacted_entities}"] if redacted_entities else []

    # Retrieval + latency measurement
    t_ret_start = time.perf_counter()
    retriever = get_retriever()
    chunks = retriever.search(
        query=clean_question,
        borrower=borrower,
        doc_type=doc_type,
        top_k=top_k,
    )
    retrieval_ms = round((time.perf_counter() - t_ret_start) * 1000, 1)

    formatted_context = []
    for c in chunks:
        header = (
            f"[SOURCE: chunk_id={c['chunk_id']} | doc_type={c['doc_type']} | "
            f"page={c['page_number']} | type={c['content_type']}]"
        )
        formatted_context.append(f"{header}\n{c['text']}")

    separator = "\n\n" + ("=" * 60) + "\n\n"
    context_block = separator + separator.join(formatted_context)

    # Pass 1: Fast, low-cost primary model (gpt-4o-mini)
    t_inf_start = time.perf_counter()
    parsed_answer, tool_audit_logs, primary_usage = _execute_llm_pass(
        model_name=PRIMARY_MODEL,
        borrower=borrower,
        clean_question=clean_question,
        context_block=context_block,
    )

    models_called = [PRIMARY_MODEL]
    total_tokens = primary_usage["prompt_tokens"] + primary_usage["completion_tokens"]
    total_cost_usd = primary_usage["cost_usd"]
    escalated = False

    # Pass 2: Smart escalation to stronger model ONLY when primary model did not fully answer
    if enable_escalation and parsed_answer.status != "answered" and ESCALATION_MODEL != PRIMARY_MODEL:
        escalated = True
        models_called.append(ESCALATION_MODEL)
        esc_answer, esc_tools, esc_usage = _execute_llm_pass(
            model_name=ESCALATION_MODEL,
            borrower=borrower,
            clean_question=clean_question,
            context_block=context_block,
        )
        total_tokens += esc_usage["prompt_tokens"] + esc_usage["completion_tokens"]
        total_cost_usd = round(total_cost_usd + esc_usage["cost_usd"], 6)

        # Keep escalated response if it upgraded status (e.g., partial -> answered)
        status_rank = {"insufficient_evidence": 0, "partial": 1, "answered": 2}
        if status_rank[esc_answer.status] >= status_rank[parsed_answer.status]:
            parsed_answer = esc_answer
            tool_audit_logs = esc_tools

    inference_ms = round((time.perf_counter() - t_inf_start) * 1000, 1)
    total_latency_ms = round((time.perf_counter() - t_total_start) * 1000, 1)

    finops_summary = {
        "borrower": borrower.upper(),
        "question_preview": clean_question[:80],
        "final_status": parsed_answer.status,
        "models_called": models_called,
        "escalated": escalated,
        "retrieval_ms": retrieval_ms,
        "inference_ms": inference_ms,
        "total_latency_ms": total_latency_ms,
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost_usd,
    }
    append_finops_audit_record(dict(finops_summary))

    return {
        "response": parsed_answer,
        "tool_logs": tool_audit_logs,
        "retrieved_chunks": chunks,
        "guardrail_events": guardrail_events,
        "finops": finops_summary,
    }

    if os.name == "main":
        output = run_credit_agent(
            question="Calculate the borrower's Total Debt, Net Debt, and Gross/Net Debt-to-EBITDA based on the latest fiscal year numbers, and cite every input.",
            borrower="CNRL",
            top_k=6,
        )

    ans: CreditAnswer = output["response"]
    print("\n=== CREDIT ANALYST RESPONSE ===")
    print(f"Status: {ans.status}")
    print(f"FinOps Telemetry: {json.dumps(output['finops'], indent=2)}")
    print(f"\nAnswer:\n{ans.answer}")