# main.py
import os
import streamlit as st
from tools import InputAgent, AnalysisAgent, OptimizationAgent, ValidationAgent, SQLAssistantAgent
from db import init_db, insert_candidates, fetch_all_queries
import time
from dotenv import load_dotenv

# Load env
load_dotenv()

# Page config with custom theme
st.set_page_config(
    page_title="AI SQL Optimizer",
    layout="wide",
    initial_sidebar_state="collapsed",
    page_icon="🚀"
)

# Custom CSS for modern, attractive design
st.markdown("""
<style>
    /* Main theme colors */
    :root {
        --primary-color: #00D9FF;
        --secondary-color: #8B5CF6;
        --success-color: #10B981;
        --warning-color: #F59E0B;
        --error-color: #EF4444;
    }
   
    /* Hide default streamlit elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
   
    /* Custom header styling */
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 10px;
        margin-bottom: 2rem;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
   
    .main-header h1 {
        color: white;
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0;
        text-align: center;
    }
   
    .main-header p {
        color: rgba(255, 255, 255, 0.9);
        text-align: center;
        font-size: 1.1rem;
        margin-top: 0.5rem;
    }
   
    /* Card styling */
    .custom-card {
        background: white;
        border-radius: 10px;
        padding: 1.5rem;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
        margin-bottom: 1rem;
        border-left: 4px solid #667eea;
    }
   
    /* Candidate cards */
    .candidate-card {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 1rem;
        border: 2px solid #e0e0e0;
        transition: transform 0.2s;
    }
   
    .candidate-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    }
   
    .best-candidate {
        background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%);
        border: 3px solid #F59E0B;
        box-shadow: 0 4px 12px rgba(245, 158, 11, 0.3);
    }
   
    /* Score badges */
    .score-badge {
        display: inline-block;
        background: #667eea;
        color: white;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        margin-top: 0.5rem;
    }
   
    /* Analysis item styling */
    .analysis-item {
        background: #f8fafc;
        padding: 0.8rem;
        border-radius: 6px;
        margin-bottom: 0.5rem;
        border-left: 3px solid #667eea;
    }
   
    /* History section */
    .history-item {
        background: white;
        padding: 1rem;
        border-radius: 8px;
        margin-bottom: 0.8rem;
        border: 1px solid #e5e7eb;
        cursor: pointer;
        transition: all 0.2s;
    }
   
    .history-item:hover {
        border-color: #667eea;
        box-shadow: 0 2px 8px rgba(102, 126, 234, 0.2);
    }
   
    /* Button styling */
    .stButton>button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.6rem 2rem;
        font-weight: 600;
        transition: all 0.3s;
    }
   
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
    }
   
    /* Status messages */
    .status-success {
        background: #d1fae5;
        color: #065f46;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #10B981;
    }
   
    .status-warning {
        background: #fef3c7;
        color: #92400e;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #F59E0B;
    }
   
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
   
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 10px 20px;
        background-color: #f3f4f6;
    }
   
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
    }
</style>
""", unsafe_allow_html=True)

# Initialize DB
init_db()

# Keys
HF_API_KEY = os.getenv("HF_API_KEY")

# Header
st.markdown("""
<div class="main-header">
    <h1>🚀 AI-Powered SQL Query Optimizer</h1>
    <p>Transform your legacy SQL into modern, optimized queries with AI intelligence</p>
</div>
""", unsafe_allow_html=True)

# Create tabs for better organization
tab1, tab2, tab3 = st.tabs(["🔧 Optimize Query", "📊 History", "💬 SQL Assistant"])

with tab1:
    # Input Section
    st.markdown("### 📝 Enter Your Legacy SQL Query")
    legacy_sql = st.text_area(
        "Legacy SQL Query",
        height=180,
        placeholder="Paste your legacy SQL query here...\n\nExample:\nSELECT * FROM users WHERE status = 'active'",
        label_visibility="collapsed"
    )

    # Control buttons
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        run = st.button("🎯 Optimize Query", use_container_width=True, type="primary")
    with col3:
        clear = st.button("🗑️ Clear", use_container_width=True)

    if clear:
        st.rerun()

    if run and legacy_sql:
        # Step 1: Basic validation
        input_agent = InputAgent()
        is_sql, msg = input_agent.validate_query(legacy_sql)

        if not is_sql:
            st.error(f"❌ {msg}")
            st.stop()

        # Step 2: Syntax validation and correction
        with st.spinner("🔍 Validating SQL syntax..."):
            val_agent = ValidationAgent(HF_API_KEY)
            was_valid, fixed_sql, message, _ = val_agent.validate_and_fix(legacy_sql)

            # If validation fixed issues, show both
            if not was_valid and fixed_sql and fixed_sql.strip() != legacy_sql.strip():
                st.warning("⚠️ SQL had syntax errors. Here's the corrected version:")
                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("**Original (with errors):**")
                    st.code(legacy_sql, language="sql")
                with col_b:
                    st.markdown("**Corrected:**")
                    st.code(fixed_sql, language="sql")
                legacy_sql = fixed_sql
                time.sleep(0.5)
            else:
                st.success("✅ SQL syntax validated successfully!")
                time.sleep(0.3)

        # Step 3: Pattern Analysis
        st.markdown("---")
        st.markdown("### 🧩 Query Analysis")
        analysis_agent = AnalysisAgent()
        analysis_warnings = analysis_agent.analyze_query(legacy_sql)
        for a in analysis_warnings:
            st.markdown(f"- {a}")

        # Step 4: Generate optimizations
        st.markdown("---")
        st.markdown("### ⚙️ Generating optimized candidates")
        with st.spinner("Generating candidates..."):
            opt_agent = OptimizationAgent(HF_API_KEY)
            try:
                candidates = opt_agent.generate_candidates(legacy_sql, n=3)
                best_idx, scores_dict, explanation = opt_agent.rank_candidates(legacy_sql, candidates)
            except Exception as e:
                st.error(f"Optimization failed: {e}")
                candidates = []
                best_idx = 1
                scores_dict = {"scores": {"correctness": [], "performance": []}, "totals": [0, 0, 0]}
                explanation = "Optimization step failed."

        # Show candidates
        for i, cand in enumerate(candidates, 1):
            is_best = (i == best_idx)
            box_class = "best-candidate" if is_best else "candidate-card"
            st.markdown(f"<div class='{box_class}'>", unsafe_allow_html=True)
            st.markdown(f"**Candidate {i}** {'(Best)' if is_best else ''}")
            st.code(cand or "-- empty --", language="sql")
            if scores_dict and scores_dict.get("totals"):
                try:
                    score_val = scores_dict["totals"][i - 1]
                    st.markdown(f"<span class='score-badge'>Score: {score_val}</span>", unsafe_allow_html=True)
                except Exception:
                    pass
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("**Why this candidate was chosen:**")
        st.info(explanation)

        # Save to DB button
        if st.button("💾 Save this optimization to history"):
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            c1 = candidates[0] if len(candidates) > 0 else ""
            c2 = candidates[1] if len(candidates) > 1 else ""
            c3 = candidates[2] if len(candidates) > 2 else ""
            best_sql = candidates[best_idx - 1] if candidates else ""
            try:
                insert_candidates(ts, legacy_sql, " | ".join(analysis_warnings), c1, c2, c3, best_idx, best_sql, explanation)
                st.success("Saved to history.")
            except Exception as e:
                st.error(f"Failed to save: {e}")

with tab2:
    st.markdown("### 🕘 Optimization History")
    rows = fetch_all_queries(limit=20)
    if not rows:
        st.info("No history found.")
    else:
        for r in rows:
            _id, ts, legacy, analysis, c1, c2, c3, best_idx, best_sql, explanation = r
            st.markdown(f"<div class='history-item'><strong>#{_id} — {ts}</strong>", unsafe_allow_html=True)
            st.markdown(f"- Legacy: `{legacy[:200]}`")
            st.markdown(f"- Best candidate (#{best_idx}):")
            st.code(best_sql or "-- none --", language="sql")
            st.markdown("</div>", unsafe_allow_html=True)

with tab3:
    st.markdown("### 💬 SQL Assistant")
    question = st.text_area("Ask a SQL question (concepts, explain a query, optimization tips):", height=140)
    if st.button("Ask Assistant") and question.strip():
        assistant = SQLAssistantAgent(HF_API_KEY)
        with st.spinner("Thinking..."):
            reply = assistant.answer(question, db_module=__import__("db"))
        st.markdown("**Assistant Response**")
        st.write(reply)