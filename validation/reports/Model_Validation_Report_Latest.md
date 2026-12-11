# Model Risk Management (MRM) Validation Report

**Model Name:** Commercial Credit Risk AI Workbench (Hybrid RAG + Deterministic Tool Agent)  
**Validation Date:** 2026-12-10 22:02 UTC  
**Governance Alignment:** OSFI Guideline E-23 / Federal Reserve SR 11-7  

---

## 1. Executive Summary & Quantitative Metrics

| Metric | Result | Governance Threshold | Status |
| :--- | :--- | :--- | :--- |
| **Overall Pass Rate** | 4/4 (100.0%) | >= 85.0% | PASS |
| **95% Wilson Confidence Interval** | [51.0%, 100.0%] | Informational | RECORDED |
| **Context Faithfulness Rate** | 100.0% | 100.0% (Zero Hallucination) | PASS |

---

## 2. Control Architecture Summary

- **Layout-Aware Ingestion:** Docling PDF parser (`do_ocr=False`) preserving full Markdown table headers and multi-column financial structures.
- **Hybrid Retrieval & Isolation:** Dense embeddings (`text-embedding-3-small` in ChromaDB) + Porter-stemmed BM25 fused via Reciprocal Rank Fusion (RRF), enforced with strict borrower metadata filtering.
- **Deterministic Quantitative Execution:** Python financial calculator tools (`leverage`, `coverage`, `liquidity_and_cashflow`, `margins_and_growth`) prevent LLM mental arithmetic errors.
- **Three-State Grounded Abstention:** Pydantic-enforced `status` (`answered`, `partial`, `insufficient_evidence`) with mandatory verbatim `chunk_id` and `page_number` citations.
- **Security & Privacy Guardrails:** Pre-inference prompt-injection detection and local regex PII redaction prior to external LLM API calls.

---

## 3. Golden Set Case-by-Case Audit Log

| Test ID | Category | Abstention | Tool Compliance | Faithfulness | Accuracy | Overall | Failure Mode |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `TC01_LEVERAGE` | `quantitative_tool` | PASS | PASS | PASS | PASS | **PASS** | `none` |
| `TC02_LIQUIDITY_MDA` | `narrative_retrieval` | PASS | PASS | PASS | PASS | **PASS** | `none` |
| `TC03_ABSTAIN_MISSING` | `abstention_control` | PASS | PASS | PASS | PASS | **PASS** | `none` |
| `TC04_Financial_Instrument` | `Direct_retrieval` | PASS | PASS | PASS | PASS | **PASS** | `none` |

### Independent LLM-as-a-Judge Audit Rationales

#### `TC01_LEVERAGE` (PASS)
- **Tools Invoked:** `calculate_leverage_ratios, calculate_leverage_ratios`
- **Judge Rationale:** The model's answer is consistent with the retrieved context and matches the ground truth notes. The Total Debt is calculated as $19,491 million, which is the sum of Long-term debt ($18,819 million) and Short-term debt ($672 million). The Net Debt is $19,360 million, calculated as Total Debt ($19,491 million) minus Cash and cash equivalents ($131 million). The Debt-to-EBITDA ratio is 1.70, calculated as Total Debt ($19,491 million) divided by EBITDA ($11,460 million). All these figures are supported by the retrieved context and align with the ground truth notes.

#### `TC02_LIQUIDITY_MDA` (PASS)
- **Tools Invoked:** `None`
- **Judge Rationale:** The model's answer accurately reflects the information provided in the retrieved context. It correctly identifies the $2,565 million revolving syndicated credit facility, with $2,425 million maturing in June 2029 and $140 million maturing in June 2027. Additionally, it mentions the $500 million revolving credit facility maturing in June 2027, which was extended from February 2026. These details align with the ground truth notes.

#### `TC03_ABSTAIN_MISSING` (PASS)
- **Tools Invoked:** `None`
- **Judge Rationale:** The model correctly abstained from providing an answer because the retrieved context does not contain any information about the borrower's projected 2029 crypto treasury allocation. This aligns with the ground truth notes that indicate the information is not present in the filings.

#### `TC04_Financial_Instrument` (PASS)
- **Tools Invoked:** `None`
- **Judge Rationale:** The model's answer is correct and supported by the retrieved context. The fair value outstanding for financial instruments at the end of 2025 is indeed $193 million, as stated in the provided table. This matches the ground truth notes.
