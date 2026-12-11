import pickle
from pathlib import Path
import streamlit as st
from agent.credit_qa import run_credit_agent

st.set_page_config(page_title="Commercial Credit AI Workbench", layout="wide")
st.title("Commercial Credit Risk AI Workbench")
st.caption("Grounded RAG + Deterministic Financial Calculators + Full Lineage Audit Trail")

# Load available borrowers dynamically from index
BM25_PATH = Path("data/processed/bm25_index.pkl")
with open(BM25_PATH, "rb") as f:
    chunks = pickle.load(f)["chunks"]
    borrowers = sorted({c["borrower"] for c in chunks})

with st.sidebar:
    st.header("Underwriting Scope")
    selected_borrower = st.selectbox("Select Borrower", borrowers)
    doc_filter = st.selectbox(
        "Document Filter",
        ["All Filings", "financial_statements", "mda"],
    )
    top_k = st.slider("Retrieved Chunks (Top-K)", min_value=3, max_value=10, value=6)

question = st.text_area(
    "Enter Underwriting Question:",
    value="Calculate Total Debt, Net Debt, and Debt-to-EBITDA for the latest fiscal year and summarize liquidity risks.",
    height=90,
)

if st.button("Run Credit Analysis", type="primary"):
    with st.spinner("Retrieving filings, running Python calculators, and verifying citations..."):
        dtype = None if doc_filter == "All Filings" else doc_filter
        result = run_credit_agent(
            question=question,
            borrower=selected_borrower,
            doc_type=dtype,
            top_k=top_k,
        )

    ans = result["response"]

    if ans.status == "answered":
        st.success("Grounded Response Generated")
    elif ans.status == "partial":
        st.info("Partial Evidence in Retrieved Filings (Some Metrics Missing)")
    else:
        st.warning("Insufficient Evidence in Retrieved Filings (Abstained)")

    st.subheader("Credit Analysis")
    st.write(ans.answer)
    st.info(f"**Units & Governance Caveats:** {ans.unit_and_caveat_check}")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Source Citations")
        for cit in ans.citations:
            with st.expander(f"{cit.doc_type} | Page {cit.page_number} ({cit.chunk_id})"):
                st.code(cit.exact_quote, language="text")

    with col2:
        st.subheader("Deterministic Tool Audit Log")
        if result["tool_logs"]:
            st.json(result["tool_logs"])
        else:
            st.write("No quantitative calculator tools triggered for this query.")

    with st.expander("Inspect Raw Retrieved Context Chunks (Full Lineage)"):
        for c in result["retrieved_chunks"]:
            st.markdown(f"**{c['chunk_id']}** — `{c['doc_type']}` | Page `{c['page_number']}` | `{c['content_type']}`")
            st.text(c["text"][:1000])
            st.divider()