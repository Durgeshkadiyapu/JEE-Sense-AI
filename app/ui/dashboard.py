"""
JEE SENSE AI — Full-Stack Interactive Intelligence Dashboard.
Integrates with the FastAPI backend to provide:
1. Hybrid Semantic & Lexical Question Search (RRF)
2. 54-Unit Historical Importance & Backtested Analytics
3. 15,825 Question Bank Explorer (Filtered by Subject, Unit, Year, Tier)
4. Authentic JEE Main Mock Test Generator
5. LangGraph Autonomous Study Companion
"""

import json
import os
import sys
from pathlib import Path
import httpx
import pandas as pd
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1")

st.set_page_config(
    page_title="JEE Sense AI — Question Intelligence",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Dark-Mode Native & Theme-Adaptive Styling
st.markdown("""
<style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(90deg, #38BDF8, #818CF8, #C084FC);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 2px;
    }
    .sub-title {
        font-size: 1.0rem;
        color: #94A3B8;
        margin-bottom: 16px;
    }
    .meta-chip {
        display: inline-block;
        background: rgba(56, 189, 248, 0.15);
        color: #38BDF8;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 0.82rem;
        font-family: monospace;
        font-weight: 600;
    }
    .tier-chip {
        display: inline-block;
        background: rgba(34, 197, 94, 0.15);
        color: #22C55E;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 0.82rem;
        font-family: monospace;
        font-weight: 600;
    }
    .score-chip {
        display: inline-block;
        background: rgba(168, 85, 247, 0.15);
        color: #C084FC;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 0.82rem;
        font-family: monospace;
        font-weight: 600;
    }
    .ans-chip {
        display: inline-block;
        background: rgba(16, 185, 129, 0.2);
        color: #10B981;
        padding: 2px 10px;
        border-radius: 6px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def fetch_analytics():
    try:
        r = httpx.get(f"{API_BASE_URL}/analytics/importance", timeout=10)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


@st.cache_data(ttl=300)
def fetch_eras():
    try:
        r = httpx.get(f"{API_BASE_URL}/analytics/eras", timeout=10)
        return r.json() if r.status_code == 200 else []
    except Exception:
        return []


def hybrid_search_api(query: str, top_k: int = 5, subject_id: int = None):
    payload = {"query": query, "top_k": top_k}
    if subject_id:
        payload["subject_id"] = subject_id
    try:
        r = httpx.post(f"{API_BASE_URL}/search/hybrid", json=payload, timeout=15)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        return {"error": str(e)}


def list_questions_api(subject_id=None, year=None, shift=None, tier=None, limit=10, skip=0):
    params = {"limit": limit, "skip": skip}
    if subject_id:
        params["subject_id"] = subject_id
    if year:
        params["year"] = year
    if shift:
        params["shift"] = shift
    if tier:
        params["tier"] = tier
    try:
        r = httpx.get(f"{API_BASE_URL}/questions/", params=params, timeout=10)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def agent_chat_api(message: str):
    try:
        r = httpx.post(f"{API_BASE_URL}/agent/chat", json={"message": message}, timeout=20)
        return r.json().get("response") if r.status_code == 200 else "Agent query failed."
    except Exception as e:
        return f"Agent error: {e}"


# Sidebar
with st.sidebar:
    st.caption("Research dashboard · full extraction corpus")
    st.title("JEE Sense AI")
    st.link_button("Student question library", API_BASE_URL.removesuffix("/api/v1") + "/")
    st.markdown("**Corpus:** 173 Papers (2002–2025)")
    st.markdown("**Questions Indexed:** 15,825")
    st.markdown("**Official Units:** 54 NTA Units")
    st.markdown("---")
    st.caption("Candidate: Kadiyapu Durgesh Kumar | VIT-AP")

# Header
st.markdown('<div class="main-title">🎓 JEE Sense AI — Question Intelligence Platform</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Production Full-Stack Multi-Modal Retrieval, 54-Unit Classification & Historical Importance Engine</div>', unsafe_allow_html=True)

# Metrics bar
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("Total Questions", "15,825")
with c2:
    st.metric("Exam Years Spanned", "2002 – 2025", "24 Distinct Years")
with c3:
    st.metric("Backtested Spearman r", "0.917", "High Correlation")
with c4:
    st.metric("Top-10 Precision", "90.0%", "9 / 10 Accuracy")

st.markdown("---")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🔍 Hybrid Semantic Search",
    "📊 Historical Importance Analytics",
    "📚 Question Bank Explorer",
    "🎯 Authentic Mock Exam Generator",
    "🤖 LangGraph Study Agent"
])

# =============================================================================
# TAB 1: HYBRID SEMANTIC SEARCH
# =============================================================================
with tab1:
    st.subheader("Hybrid Question Retrieval (Dense Vector + Full-Text RRF)")
    st.markdown("Combines **384-dimensional dense vectors** (`BAAI/bge-small-en-v1.5`) with **PostgreSQL full-text search** (`tsvector`) via **Reciprocal Rank Fusion (RRF)**.")

    col_q, col_s, col_k = st.columns([3, 1, 1])
    with col_q:
        q_input = st.text_input("Enter natural language query or concept:", value="Carnot engine efficiency between two temperatures")
    with col_s:
        s_filter = st.selectbox("Filter Subject:", ["All Subjects", "Mathematics", "Physics", "Chemistry"])
        sub_id_map = {"All Subjects": None, "Mathematics": 1, "Physics": 2, "Chemistry": 3}
    with col_k:
        top_k = st.slider("Top Results:", min_value=1, max_value=15, value=5)

    if st.button("🚀 Search Question Corpus", type="primary"):
        with st.spinner("Executing dense vector similarity & PostgreSQL full-text retrieval..."):
            res = hybrid_search_api(q_input, top_k=top_k, subject_id=sub_id_map[s_filter])

        if res and "results" in res:
            st.success(f"Retrieved {res['results_count']} questions in **{res['latency_ms']} ms**!")
            for idx, item in enumerate(res["results"], 1):
                with st.container(border=True):
                    col_meta, col_score = st.columns([3, 1])
                    with col_meta:
                        shift_txt = f"({item['shift']})" if item.get('shift') else ""
                        st.markdown(
                            f"**#{idx} | {item['year']} {shift_txt}** &nbsp;•&nbsp; `<span class='meta-chip'>{item['record_id']}</span>`",
                            unsafe_allow_html=True
                        )
                    with col_score:
                        st.markdown(
                            f"<div style='text-align: right;'><span class='score-chip'>RRF: {item['rrf_score']}</span></div>",
                            unsafe_allow_html=True
                        )

                    with st.expander("Printed question and figures"):
                        st.image(f"{API_BASE_URL}/questions/source-image/{item['record_id']}", caption="Source PDF crop · check page boundaries when reading diagrams")
                    st.markdown(f"**Question:**\n\n{item['question_text']}")

                    if item.get("options"):
                        st.markdown("**Options:**")
                        for opt in item["options"]:
                            st.markdown(f"- **({opt.get('label', '')})** {opt.get('text', '')}")

                    st.markdown(
                        f"🎯 **Source answer:** `<span class='ans-chip'>{item['correct_answer'] or 'N/A'}</span>`",
                        unsafe_allow_html=True
                    )
        else:
            st.error("Search query failed or no results found.")

# =============================================================================
# TAB 2: HISTORICAL IMPORTANCE & ANALYTICS
# =============================================================================
with tab2:
    st.subheader("23-Year Unit Weightage & Historical Importance Engine (2002–2025)")
    st.markdown("Calculates historical frequency, era-decayed weightage, and backtest stability across all 54 official NTA units.")

    analytics_data = fetch_analytics()
    if analytics_data and "rankings" in analytics_data:
        df_rankings = pd.DataFrame(analytics_data["rankings"])
        
        col_chart, col_era = st.columns([2, 1])
        with col_chart:
            st.markdown("#### Top 15 Highest-Yield Units")
            top15 = df_rankings.head(15)
            st.bar_chart(top15.set_index("chapter_name")["era_weighted_score"])

        with col_era:
            st.markdown("#### Exam Eras Breakdown")
            eras = fetch_eras()
            if eras:
                df_eras = pd.DataFrame(eras)
                st.dataframe(df_eras, use_container_width=True, hide_index=True)

        st.markdown("#### Complete 54-Unit Historical Weightage Table")
        st.dataframe(
            df_rankings[["rank", "subject", "chapter_name", "historical_questions", "raw_weightage_pct", "era_weighted_score"]],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.warning("Could not load analytics. Ensure the FastAPI backend is running.")

# =============================================================================
# TAB 3: QUESTION BANK EXPLORER
# =============================================================================
with tab3:
    st.subheader("Corpus Explorer (15,825 Questions)")
    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    with col_f1:
        exp_sub = st.selectbox("Subject:", ["All", "Mathematics", "Physics", "Chemistry"], key="exp_sub")
    with col_f2:
        exp_year = st.selectbox("Year:", ["All"] + list(range(2025, 2001, -1)), key="exp_yr")
    with col_f3:
        exp_tier = st.selectbox("Quality Tier:", ["All", "T1 (Unverified text)", "T2 (Automated checks passed)", "T0"], key="exp_tier")
    with col_f4:
        exp_limit = st.slider("Page Size:", 5, 50, 10, key="exp_lim")

    sub_param = {"All": None, "Mathematics": 1, "Physics": 2, "Chemistry": 3}[exp_sub]
    year_param = None if exp_year == "All" else int(exp_year)
    tier_param = None if exp_tier == "All" else exp_tier.split()[0]

    q_data = list_questions_api(subject_id=sub_param, year=year_param, tier=tier_param, limit=exp_limit)
    if q_data and "items" in q_data:
        st.caption(f"Showing {len(q_data['items'])} of **{q_data['total']:,}** matching questions.")
        for q in q_data["items"]:
            with st.container(border=True):
                col_meta, col_tier = st.columns([3, 1])
                with col_meta:
                    shift_txt = f"({q['shift']})" if q.get('shift') else ""
                    st.markdown(
                        f"**[{q['year']} {shift_txt}] Question #{q['question_number']}** &nbsp;•&nbsp; `<span class='meta-chip'>{q['record_id']}</span>`",
                        unsafe_allow_html=True
                    )
                with col_tier:
                    st.markdown(
                        f"<div style='text-align: right;'><span class='tier-chip'>Tier {q['tier']}</span></div>",
                        unsafe_allow_html=True
                    )

                with st.expander("Printed question and figures"):
                    st.image(f"{API_BASE_URL}/questions/source-image/{q['record_id']}", caption="Source PDF crop · check page boundaries when reading diagrams")
                st.markdown(f"**Question:**\n\n{q['stem']}")

                if q.get("options"):
                    st.markdown("**Options:**")
                    for opt in q["options"]:
                        st.markdown(f"- **({opt.get('label', '')})** {opt.get('text', '')}")

                st.markdown(
                    f"🎯 **Source answer:** `<span class='ans-chip'>{q['correct_answer'] or 'N/A'}</span>`",
                    unsafe_allow_html=True
                )

# =============================================================================
# TAB 4: MOCK EXAM SIMULATOR
# =============================================================================
with tab4:
    st.subheader("Practice and mock exams")
    st.write("Answer individually reviewed questions and submit your responses for scoring.")
    st.link_button("Open practice and mock exams", f"{API_BASE_URL}/mock/student")

# =============================================================================
# TAB 5: LANGGRAPH AGENT STUDY COMPANION
# =============================================================================
with tab5:
    st.subheader("🤖 LangGraph Autonomous Study Companion")
    st.markdown("Ask natural language analytical questions or request PYQ concept retrieval. The agent autonomously routes queries, queries the database, and synthesizes answers.")

    agent_prompt = st.text_input(
        "Ask the study companion:",
        value="What are the top high-yield chapters in Physics based on historical weightage?"
    )
    if st.button("💬 Ask Agent", type="primary"):
        with st.spinner("LangGraph agent routing & executing tools..."):
            agent_ans = agent_chat_api(agent_prompt)
        with st.container(border=True):
            st.markdown(agent_ans)


