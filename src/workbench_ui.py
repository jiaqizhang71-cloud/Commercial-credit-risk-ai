import pickle
from pathlib import Path
import streamlit as st
from agent.credit_qa import run_credit_agent
from agent.credit_memo import generate_credit_memo
from agent.finops import load_finops_metrics

st.set_page_config(page_title="Commercial Credit AI Workbench", layout="wide")

tab_qa, tab_memo, tab_finops = st.tabs([
    "Ad-Hoc Underwriting Q&A",
    "Automated Credit Committee Memo",
    "FinOps & Governance Telemetry",
])


enable_escalation = st.sidebar.toggle(
    "Smart Model Routing (gpt-4o-mini -> gpt-4o)",
    value=True,
    help="Automatically escalates partial/ambiguous queries to gpt-4o while keeping routine queries on gpt-4o-mini.",
)

with tab_qa:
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
                enable_escalation=enable_escalation,
            )

        ans = result["response"]

        if ans.status == "answered":
            st.success("Grounded Response Generated")
        elif ans.status == "partial":
            st.info("Partial Evidence in Retrieved Filings (Some Metrics Missing)")
        else:
            st.warning("Insufficient Evidence in Retrieved Filings (Abstained)")

        finops = result.get("finops", {})
        if finops:
            st.caption(
                f"Model Route: `{' -> '.join(finops['models_called'])}` | "
                f"Latency: `{finops['total_latency_ms']} ms` | "
                f"Est. Cost: `${finops['total_cost_usd']:.5f}`"
            )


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


with tab_memo:
    st.subheader(f"Automated Credit Committee Package — {selected_borrower}")
    st.caption("Multi-step agentic orchestration with deterministic spreading and Human-in-the-Loop (HITL) governance flags.")

    if st.button("Generate Full Credit Memo", type="primary"):
        with st.spinner("Running 3-stage credit underwriting workflow..."):
            memo = generate_credit_memo(borrower=selected_borrower, top_k=top_k)

        if memo.overall_readiness == "READY_FOR_REVIEW":
            st.success("Governance Check Passed: All memo sections grounded in primary filings.")
        else:
            st.warning("Human-in-the-Loop (HITL) Escalation Triggered — Review Flagged Sections Below")
            for flag in memo.hitl_flags:
                st.error(flag)

        for sec in memo.sections:
            st.markdown(f"### {sec.title} (`{sec.status}`)")
            st.write(sec.content)
            with st.expander(f"Audit Trail & Citations — {sec.title}"):
                st.json({"citations": sec.citations, "tool_logs": sec.tool_logs})
            st.divider()

with tab_finops:
    st.subheader("Production FinOps, Latency & Routing Telemetry")
    st.caption("Unit economics and escalation monitoring for enterprise AI governance (OSFI E-23 / FinOps).")

    records = load_finops_metrics()
    if not records:
        st.info("No FinOps telemetry logged yet. Run a query in the Q&A or Credit Memo tab to populate live metrics.")
    else:
        total_q = len(records)
        escalated_q = sum(1 for r in records if r.get("escalated"))
        avg_latency = round(sum(r["total_latency_ms"] for r in records) / total_q, 1)
        avg_cost = sum(r["total_cost_usd"] for r in records) / total_q
        cost_per_1k = avg_cost * 1000

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Logged Queries", total_q)
        c2.metric("4o Escalation Rate", f"{(escalated_q / total_q) * 100:.1f}%")
        c3.metric("Avg End-to-End Latency", f"{avg_latency} ms")
        c4.metric("Est. Cost / 1,000 Queries", f"${cost_per_1k:.2f}")

        st.dataframe(list(reversed(records[-25:])), use_container_width=True)
