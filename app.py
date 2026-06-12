import streamlit as st
import uuid
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from agent import run_legal_agent

# ──────────────────── PAGE CONFIG ────────────────────
st.set_page_config(
    page_title="Pakistan Legal Advisor",
    page_icon="⚖️",
    layout="centered"
)

# ──────────────────── SESSION STATE ────────────────────
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())[:8]
if "history" not in st.session_state:
    st.session_state.history = []
if "example_query" not in st.session_state:
    st.session_state.example_query = ""

# ──────────────────── SIDEBAR ────────────────────
with st.sidebar:
    st.markdown("### ⚖️ About This Agent")
    st.markdown("""
    **AI-powered Pakistani Legal Advisor**

    Built with LangGraph featuring:
    - Conditional routing (simple vs complex)
    - Quality loop (retries up to 2x)
    - Web search for Pakistani laws
    - Memory across queries
    """)

    st.markdown("### Supported Case Types")
    st.markdown("""
    - 👨‍👩‍👧 Family Law (divorce, custody, khula)
    - 🏠 Property Law (land, inheritance)
    - ⚖️ Criminal Law (FIR, PPC sections)
    - 🛒 Consumer Rights (fraud, complaints)
    - 👷 Labour Law (termination, salary)
    - 💻 Cyber Crime (PECA 2016)
    """)

    st.markdown("---")
    st.markdown(f"**Session ID:** `{st.session_state.thread_id}`")

    if st.button("New Session", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())[:8]
        st.session_state.history = []
        st.session_state.example_query = ""
        st.rerun()

    if st.session_state.history:
        st.markdown(f"**Queries this session:** {len(st.session_state.history)}")

# ──────────────────── HEADER ────────────────────
st.title("⚖️ Pakistan Legal Advisor")
st.caption("Describe your legal problem in English or Urdu — we will guide you.")
st.markdown("---")

# ──────────────────── EXAMPLE BUTTONS ────────────────────
st.markdown("### Quick Examples")
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("👨‍👩‍👧 Family Law", use_container_width=True):
        st.session_state.example_query = "My wife has filed for khula and taken my son. How can I get custody back? I live in Islamabad."
with col2:
    if st.button("🏠 Property Law", use_container_width=True):
        st.session_state.example_query = "My uncle transferred my father's land to his own name while my father was in hospital. What legal action can I take?"
with col3:
    if st.button("🛒 Consumer Rights", use_container_width=True):
        st.session_state.example_query = "I ordered a laptop worth 25000 rupees from an online store 3 weeks ago. It never arrived and they are not giving a refund."

# ──────────────────── TEXT INPUT ────────────────────
st.markdown("### Describe Your Legal Problem")

query = st.text_area(
    "Type your legal problem below (English or Urdu — both are accepted):",
    value=st.session_state.example_query,
    height=130,
    placeholder="Example: My landlord cut off electricity without notice and is threatening to evict me. I have a 2-year lease agreement..."
)

# ──────────────────── SUBMIT ────────────────────
if st.button("Get Legal Advice", type="primary", use_container_width=True):
    if not query.strip():
        st.warning("Please describe your legal problem first.")
    else:
        with st.spinner("Classifying case → Searching Pakistani laws → Generating advice → Quality check..."):
            try:
                result = run_legal_agent(query.strip(), st.session_state.thread_id)

                st.session_state.history.append({
                    "query": query.strip(),
                    "result": result
                })
                # Clear example after submit
                st.session_state.example_query = ""

                # ── Metrics ──
                st.markdown("---")
                st.markdown("### Case Analysis")
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    cat = result.get("case_category", "").replace("_", " ").title()
                    st.metric("Category", cat)
                with col_b:
                    complexity = result.get("case_complexity", "")
                    st.metric("Complexity", complexity.title())
                with col_c:
                    score = result.get("quality_score", 0)
                    st.metric("Quality Score", f"{score}/10")

                # ── Complexity alert ──
                if complexity == "complex":
                    st.error("Complex Case — Professional lawyer consultation is strongly recommended.")
                else:
                    st.success("Simple Case — Direct legal advice is provided below.")

                # ── Retry info ──
                retries = result.get("retry_count", 0)
                if retries > 0:
                    st.info(f"The agent retried {retries} time(s) to improve the quality of advice.")

                # ── Final response ──
                st.markdown("---")
                st.markdown("### Legal Advice")
                final_response = result.get("final_response", "")
                if final_response:
                    st.markdown(final_response)
                else:
                    st.error("No response generated. Please try again.")

            except Exception as e:
                st.error(f"Error: {str(e)}")
                st.info("Please check that GROQ_API_KEY and TAVILY_API_KEY are set correctly in your .env file.")

# ──────────────────── HISTORY ────────────────────
if st.session_state.history:
    st.markdown("---")
    st.markdown("### Previous Queries This Session")
    for i, item in enumerate(reversed(st.session_state.history[-5:])):
        q = item.get("query", "")
        r = item.get("result", {})
        cat = r.get("case_category", "").replace("_", " ").title()
        score = r.get("quality_score", "?")
        with st.expander(f"{i+1}. {q[:70]}...", expanded=False):
            st.markdown(f"**Category:** {cat} | **Quality Score:** {score}/10")
            st.markdown(r.get("final_response", "")[:500] + "...")