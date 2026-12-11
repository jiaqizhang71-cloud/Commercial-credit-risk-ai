Commercial Credit Risk AI Workbench

An auditable, Model Risk Management (MRM)-aligned Commercial Credit Risk AI Workbench built for corporate underwriting and credit analysis. The system combines layout-aware financial statement parsing, hybrid dense + sparse retrieval with strict borrower isolation, deterministic Python financial calculators, and Pydantic-enforced citation governance.

Key Governance & Engineering Controls

Aligned with OSFI Guideline E-23 and Federal Reserve SR 11-7 model risk principles:
• Layout-Aware Table Ingestion (src/ingestion/parse_filing.py): Uses Docling (do_ocr=False) to extract native digital PDFs into clean Markdown while preserving full table headers, multi-column fiscal years, and reading order without OCR digit hallucinations.
• Hybrid Retrieval & Tenant Isolation (src/rag/retriever.py): Combines OpenAI semantic embeddings (text-embedding-3-small in ChromaDB) with Porter-stemmed BM25Okapi via Reciprocal Rank Fusion (RRF), enforced with strict borrower metadata filtering (CNRL, SUNCOR, etc.).
• Deterministic Quantitative Tools (src/agent/financial_tools.py): Offloads all arithmetic—Leverage, Coverage, Liquidity/Cash Flow, and Margins/Growth—to None-safe Python calculator tools so the LLM never performs mental math.
• Three-State Grounded Abstention (src/agent/credit_qa.py): Enforces a structured Pydantic schema (answered, partial, insufficient_evidence) requiring verbatim chunk_id and page_number citations for every figure and claim.
• Pre-Inference Security & Privacy Guardrails (src/agent/guardrails.py): Blocks prompt-injection / cross-borrower jailbreaks and locally redacts PII prior to external API calls.

Architecture Overview

Show Code
Download diagram SVG

Project Structure

Show Code
Download diagram SVG

Quickstart (Windows / PowerShell + uv)


1. Clone & Install Dependencies

powershell
git clone https://github.com/<your-username>/banking-llm-agent.git
cd banking-llm-agent
uv sync
Use code with caution.

2. Configure Environment Variables

powershell
Copy-Item .env.example .env
# Edit .env and set your LLM_API_KEY
Use code with caution.

3. Add Borrower Filings & Build Indexes

Place native PDF filings under data/raw/<BORROWER>/<YEAR>_<DOC_TYPE>.pdf (e.g., data/raw/CNRL/2025_financial_statements.pdf and data/raw/CNRL/2025_mda.pdf), then run:
powershell
uv run python src\ingestion\parse_filing.py
uv run python src\rag\build_index.py
Use code with caution.

4. Launch the Underwriting Workbench

powershell
uv run streamlit run src\workbench_ui.py
Use code with caution.

MRM Validation & Testing Suite

Latest validation results are documented in validation/reports/Model_Validation_Report_Latest.md (100.0% Overall Pass Rate and 100.0% Context Faithfulness across multi-borrower quantitative, narrative tranche, and abstention controls).
powershell
# 1. Deterministic calculator unit tests
uv run pytest validation\test_3_tools_unit_tests.py -v

# 2. Standalone retrieval Recall@6, MRR & cross-borrower isolation
uv run python validation\test_retrieval_metric.py

# 3. Security guardrails & red-team tests
uv run python validation\test_4_red_team.py

# 4. Full LLM-as-a-Judge validation & MRM report generation
uv run python validation\run_validation.py
uv run python validation\generate_report.py
Use code with caution.