project_name: Commercial Credit Risk AI Workbench & MRM Validation Framework
status: Prototype & Validation Suite Complete (Weeks 1–12)
regulatory_alignment:
  - OSFI Guideline E-23 (Model Risk Management)
  - Federal Reserve SR 11-7
environment:
  os: Windows (native PowerShell)
  python_version: "3.11"
  package_manager: uv
  workspace_root: C:\Users\jiaqi\projects\banking-llm-agent
models_and_services:
  document_layout_parser: Docling (IBM layout & TableFormer models, do_ocr=False)
  embedding_model: OpenAI text-embedding-3-small (1536 dims)
  vector_database: ChromaDB (local persistent)
  sparse_retriever: rank_bm25 (BM25Okapi + NLTK PorterStemmer + RRF)
  core_llm: OpenAI gpt-4o-mini (temperature=0.0, Pydantic structured outputs)
  validation_judge_llm: OpenAI gpt-4o (offline evaluation only)
  privacy_guardrail: Microsoft Presidio (local spaCy en_core_web_sm + custom CA_SIN)
  frontend_ui: Streamlit
---

# Project Knowledge Base: Commercial Credit Risk AI Workbench

## 1. System Architecture & File Map
The system decomposes commercial credit underwriting into isolated, auditable modules so probabilistic LLM reasoning is separated from deterministic arithmetic and data retrieval.

* **`data/raw/<borrower>/`**: Raw PDFs organized by borrower folder (e.g., `2025_financial_statements.pdf`, `2025_mda.pdf`).
* **`data/processed/`**:
  * `parsed_pages.jsonl`: Layout-parsed Markdown pages with immutable lineage metadata (`chunk_id`, `borrower`, `fiscal_year`, `doc_type`, `page_number`).
  * `chroma_db/`: Local persistent dense vector store (`ANONYMIZED_TELEMETRY=False`).
  * `bm25_index.pkl`: Pickled chunks and BM25 corpus.
* **`data/logs/`**:
  * `production_audit.jsonl`: Append-only inference trace logs (latency, tokens, cost, guardrail triggers, tools called, `cited_chunk_ids`).
  * `human_feedback.jsonl`: Underwriter HITL quality sign-off and issue tags.
* **`src/ingestion/parse_filing.py`**: Batch/incremental PDF parser using `Docling` (`do_ocr=False`) inferring `borrower`, `fiscal_year`, and `doc_type` (`financial_statements` vs. `mda`) from folder/filename conventions.
* **`src/rag/build_index.py`**: Section-aware Markdown chunker keeping tables intact alongside their full `#`/`##` headings; indexes into ChromaDB and BM25.
* **`src/rag/retriever.py`**: `CreditHybridRetriever` combining dense search + Porter-stemmed BM25 via Reciprocal Rank Fusion (RRF) with strict `borrower` metadata filtering.
* **`src/agent/financial_tools.py`**: Deterministic, unit-tested financial ratio calculators (`calculate_leverage_ratios`, `calculate_coverage_ratios`, `calculate_liquidity_and_cashflow`, `calculate_margins_and_growth`) exposed via OpenAI tool schemas.
* **`src/agent/guardrails.py`**: Local pre-inference PII/Canadian SIN redaction (`Presidio`) and regex-based prompt-injection blocking.
* **`src/agent/credit_qa.py`**: Main orchestrator (`run_credit_agent`) executing Guardrails -> Hybrid Retrieval -> Deterministic Tool-Calling Loop -> Pydantic Structured Output (`CreditAnswer` with 3-state `status`: `answered`, `partial`, `insufficient_evidence`) -> Audit Logging.
* **`src/workbench_ui.py`**: Streamlit UI displaying answers, unit caveats, source citations, deterministic tool execution logs, raw context inspection, and HITL quality review logging.
* **`src/monitoring/`**:
  * `audit_logger.py`: Writes structured JSONL trace logs and estimates USD token cost.
  * `kri_dashboard.py`: Evaluates operational KRIs (abstention rate, guardrail hits, P95 latency, cumulative cost) against Green/Amber/Red thresholds.
  * `performance_monitor.py`: Tracks HITL override rates, canary benchmark drift, and reference-free online faithfulness audits.
* **`validation/`**:
  * `golden_sets/credit_golden_set.json`: Curated test cases (`quantitative_tool`, `narrative_retrieval`, `abstention_control`).
  * `test_2_retrieval_metrics.py`: Standalone `Recall@K`, `MRR`, and cross-borrower isolation audit.
  * `test_3_tools_unit_tests.py`: `pytest` suite covering formulas and boundary conditions (e.g., negative EBITDA).
  * `test_4_red_team.py`: Automated PII scrubbing and adversarial prompt-injection defense suite.
  * `run_validation.py` & `generate_report.py`: End-to-end LLM-as-a-Judge audit computing 95% Wilson confidence intervals and auto-populating `validation/reports/Model_Validation_Report_Latest.md`.

---

## 2. Key Engineering & Model Risk Decisions (Lessons Learned)
1. **PDF Parsing (`pdfplumber` vs. `Docling`):**
   * *Finding:* Rule-based bounding-box heuristics (`pdfplumber`) struggled with stacked/multi-table pages, truncating titles or attaching Table 1's footer to Table 2, and triggered `pdfminer` `seek of closed file` stream errors when combining `.filter()` and `.crop()`.
   * *Resolution:* Switched to `Docling` deep-learning layout extraction, jumping target multi-table retrieval from Rank #7/#9 to **Rank #1**.
   * *MRM Control:* Because `Docling` introduces upstream AI model risk, `do_ocr=False` is enforced on digitally native PDFs to prevent OCR digit hallucinations and speed up CPU execution, and model/package versions are locked via `uv.lock`.
2. **Retrieval Sensitivity (`BM25` Stemming):**
   * *Finding:* Unstemmed BM25 failed when querying singular `"cash equivalent"` instead of `"cash equivalents"` on the Balance Sheet.
   * *Resolution:* Added NLTK `PorterStemmer` to `tokenize()` in `retriever.py` so morphological variants match identically.
3. **Sensitivity vs. Specificity Calibration (False Abstention):**
   * *Finding:* A strict boolean `answered: bool` schema caused `gpt-4o-mini` to falsely abstain even when valid evidence appeared in Chunk #1 (e.g., when a secondary sub-metric was missing or filings used `Adjusted EBITDA` instead of `EBITDA`).
   * *Resolution:* Replaced boolean refusal with a 3-state `Literal["answered", "partial", "insufficient_evidence"]` schema and explicit accounting-equivalent rules in `SYSTEM_PROMPT`.
4. **Deterministic Separation of Math:**
   * *Finding:* Mental LLM arithmetic introduces unacceptable risk in credit underwriting.
   * *Resolution:* All ratios are delegated to pure Python functions in `financial_tools.py` with full JSON input/output audit logging.
5. **Environment & Windows Troubleshooting Notes:**
   * Keep separate top-level folders under `C:\Users\jiaqi\projects\` per prototype for isolated `.venv` environments.
   * Initialize `OpenAI(api_key=os.getenv("LLM_API_KEY"))` with `load_dotenv(override=True)` (omitting `base_url` unless pointing to a custom local endpoint) to avoid `404` URL path mismatches.
   * Avoid naming Streamlit scripts `app.py` or keeping unused `jupyter_server` in `.venv` to prevent module name collisions.

---

## 3. Standard Operating Commands (PowerShell)
```powershell
# Ingest new borrower PDFs incrementally
uv run python src\ingestion\parse_filing.py

# Build/update ChromaDB and BM25 indexes
uv run python src\rag\build_index.py

# Launch Streamlit Underwriter Workbench
uv run streamlit run src\workbench_ui.py

# Run Component & End-to-End MRM Validation Suite
uv run pytest validation\test_3_tools_unit_tests.py -v
uv run python validation\test_2_retrieval_metrics.py
uv run python validation\test_4_red_team.py
uv run python validation\run_validation.py; uv run python validation\generate_report.py

# Run Operational KRI & Performance Drift Monitors
uv run python src\monitoring\kri_dashboard.py
uv run python src\monitoring\performance_monitor.py
```

---

## 4. Recommended Next Steps for Scaling & Future Prototypes
* **Multi-Borrower Scaling:** Implement incremental ChromaDB upserts in `build_index.py` (skipping existing `chunk_id`s) and cache `CreditHybridRetriever` with `@st.cache_resource` in `workbench_ui.py` when scaling beyond 20+ borrowers.
* **Next Prototype Blueprint:** Replicate this modular architecture (`ingestion` -> `hybrid retrieval` -> `deterministic tools` -> `guardrails` -> `component + end-to-end MRM validation`) for future banking use cases such as AML Alert Triage or OSFI Policy Compliance Auditing.