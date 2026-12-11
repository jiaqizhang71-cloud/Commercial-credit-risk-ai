# Model Risk Management — Independent Model Validation Report
**Model Name:** Commercial Credit Risk AI Assistant (Workbench v1.0)
**Regulatory Alignment:** OSFI Guideline E-23 (Model Risk Management) / Federal Reserve SR 11-7
**Model Risk Tier:** [Tier 2 — Material Decision-Support / Underwriting Research Tool (Human-in-the-Loop)]
**Validation Date:** [YYYY-MM-DD]

---

## 1. Executive Summary & Validation Opinion
* **Purpose & Intended Use:** Assist commercial credit underwriters in extracting financial statement line items, retrieving MD&A risk commentary, and computing standardized credit ratios from borrower filings. All outputs require human underwriter sign-off prior to credit adjudication.
* **Validation Opinion:** **[Approved with Conditions / Satisfactory]** — Subject to ongoing monitoring triggers and mandatory human review of unit scales.
* **Key Quantitative Findings:**
* Deterministic Financial Tools Unit Pass Rate: **[100%]** (`pytest` suite)
* Standalone Retrieval Recall@6 / MRR: **[XX.X%]** / **[0.XXX]**
* Cross-Borrower Metadata Isolation Violations: **[0 / N (0.0%)]**
* End-to-End Groundedness (Faithfulness) Rate: **[XX.X%]** (95% Wilson CI: `[XX.X%, XX.X%]`)
* Unanswerable Query Abstention Specificity: **[XX.X%]**

---

## 2. Conceptual Soundness & Architecture Design
* **Architectural Rationale:** The system uses a modular **Retrieval-Augmented Generation (RAG) + Deterministic Tool-Calling** pattern rather than model fine-tuning or monolithic full-context prompting:
1. *Dynamic Financial Data:* Borrower financials update quarterly; RAG keeps knowledge externalized and auditable without retraining weights.
2. *Separation of Extraction vs. Computation:* Probabilistic LLMs are restricted to text retrieval and structured extraction, while arithmetic ratios are delegated to deterministic Python functions (`financial_tools.py`), eliminating arithmetic hallucination.
3. *Hybrid Retrieval:* Combines dense embeddings (`text-embedding-3-small`) with sparse keyword matching (`BM25` + Reciprocal Rank Fusion) to capture both conceptual commentary and exact accounting terms.

---

## 3. Upstream & Third-Party Model Inventory
In accordance with OSFI Guideline E-23 lifecycle governance, all embedded AI/ML sub-components are inventoried below:

| Component | Model / Library | Vendor / Source | Role in Pipeline | Governance Control |
| :--- | :--- | :--- | :--- | :--- |
| **Layout & Table Parser** | `Docling` (Layout & TableFormer) | IBM / Open-Source | Converts PDF pages into reading-order Markdown tables | `do_ocr=False` on native digital PDFs; weights pinned via `uv.lock` |
| **Embedding Model** | `text-embedding-3-small` | OpenAI API | Generates 1536-dim vectors for semantic search | Zero-Data-Retention / non-training API policy verified |
| **Core Reasoning LLM** | `gpt-4o-mini` | OpenAI API | Orchestrates tool calls and generates structured Pydantic answers | `temperature=0.0`; strict JSON schema enforcement |
| **Validation Judge** | `gpt-4o` | OpenAI API | Independent offline auditor for faithfulness scoring | Used offline in validation only; separated from production path |

---

## 4. Model Assumptions & Limitations
1. **Unit Scale Homogeneity (Material Limitation):** Calculator tools assume all extracted inputs share identical scale (`millions` vs. `thousands`). *Mitigation:* Explicit `unit_scale` schema parameter and mandatory human check in UI.
2. **Single-Page Table Containment:** Page-level Markdown export (`page_no`) assumes financial tables do not span multiple pages without repeated column headers. *Mitigation:* Underwriters inspect `page_number` citations directly in the UI.
3. **API Non-Determinism:** Cloud inference endpoints may exhibit minor non-determinism across hardware batches even at `temperature=0.0`. *Mitigation:* Output variance monitored via repeated-run stability tests.
4. **Scope Limitation:** Designed exclusively for publicly disclosed digital financial filings; scanned/handwritten documents are out of scope (`do_ocr=False`).

---

## 5. Data Lineage & Component Testing Results
* **Data Lineage Controls:** Every indexed chunk preserves immutable metadata (`borrower`, `fiscal_year`, `doc_type`, `page_number`, `chunk_id`).
* **Component 1 — Ingestion (`Docling`):** [Summarize manual spot-check of N financial statement tables; note any multi-column or footnote quirks observed.]
* **Component 2 — Retrieval (`ChromaDB + BM25`):** [Insert `Recall@6`, `MRR`, and `0` cross-borrower leakage results from `test_2_retrieval_metrics.py`.]
* **Component 3 — Deterministic Tools (`financial_tools.py`):** [Insert `pytest` pass results covering leverage, FCCR/DSCR, liquidity, margins, and negative-EBITDA edge cases.]
* **Component 4 & 5 — End-to-End Outcome Analysis:** [Insert summary metrics and failure-mode breakdown from `validation/reports/validation_results.json`.]

---

## 6. Implementation & Ongoing Monitoring Plan (KRIs)
* **Environment & Change Control:** Reproducible Python environment locked via `pyproject.toml` and `uv.lock`. Any change to chunking size, prompt templates, or model versions requires re-running `validation/run_validation.py` prior to promotion.
* **Key Risk Indicators (KRIs) & Escalation Triggers:**

| KRI Metric | Target / Green | Warning / Amber | Escalation Trigger / Red |
| :--- | :--- | :--- | :--- |
| **Citation Verification Rate** | 100% | < 100% | Any fabricated `chunk_id` -> Immediate halt & prompt/schema review |
| **Cross-Borrower Leakage** | 0 incidents | N/A | >= 1 incident -> Critical security incident; isolate index immediately |
| **Abstention Rate Spike** | Baseline ± 5% | +10% shift | +15% shift -> Investigate PDF layout drift or retrieval degradation |
| **Tool-Call Failure / Error Rate** | < 1% | 1% – 3% | > 3% -> Audit input extraction / unit scale parsing errors |