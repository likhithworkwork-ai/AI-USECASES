"""
Legacy SQL Optimizer - Main Streamlit Application
Complete production-ready application with interactive visualizations
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time
from datetime import datetime
from pathlib import Path

# Import all modules
from config import MAX_FILE_SIZE_MB, DEBUG_MODE
from database import DatabaseManager
from llm import QueryOptimizer, LegacyValidator
from utils import ExcelInputParser, ExcelOutputGenerator, validate_excel_file
from ui.streamlit_config import load_custom_css
from ui.chatbot_ui import render_chatbot

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================
st.set_page_config(
    page_title="Legacy SQL Optimizer",
    page_icon="🔧",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Load custom CSS
load_custom_css()

# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================
def initialize_session_state():
    """Initialize all session state variables with comprehensive defaults"""
    
    if 'db' not in st.session_state:
        st.session_state.db = DatabaseManager()
        if DEBUG_MODE:
            print("✅ DatabaseManager initialized")
    
    if 'optimizer' not in st.session_state:
        st.session_state.optimizer = QueryOptimizer()
        if DEBUG_MODE:
            print("✅ QueryOptimizer initialized")
    
    if 'validator' not in st.session_state:
        st.session_state.validator = LegacyValidator()
        if DEBUG_MODE:
            print("✅ LegacyValidator initialized")
    
    if 'current_batch_id' not in st.session_state:
        st.session_state.current_batch_id = None
    
    if 'uploaded_file' not in st.session_state:
        st.session_state.uploaded_file = None
    
    if 'queries_df' not in st.session_state:
        st.session_state.queries_df = None
    
    if 'selected_serials' not in st.session_state:
        st.session_state.selected_serials = []
    
    if 'processing_complete' not in st.session_state:
        st.session_state.processing_complete = False
    
    if 'processing_results' not in st.session_state:
        st.session_state.processing_results = None
    
    if 'output_excel_path' not in st.session_state:
        st.session_state.output_excel_path = None
    
    if 'processing_stats' not in st.session_state:
        st.session_state.processing_stats = {}

# Initialize
initialize_session_state()

# ============================================================================
# UTILITY FUNCTIONS FOR VISUALIZATIONS
# ============================================================================
def create_score_distribution_chart(results_df):
    """Create interactive score distribution pie chart"""
    
    score_categories = {
        'Excellent (≥85)': len(results_df[results_df['best_score'] >= 85]),
        'Good (70-84)': len(results_df[(results_df['best_score'] >= 70) & (results_df['best_score'] < 85)]),
        'Needs Improvement (<70)': len(results_df[results_df['best_score'] < 70])
    }
    
    colors = ['#C6EFCE', '#FFEB9C', '#FFC7CE']
    
    fig = go.Figure(data=[go.Pie(
        labels=list(score_categories.keys()),
        values=list(score_categories.values()),
        hole=0.4,
        marker=dict(colors=colors),
        textinfo='label+percent+value',
        textfont=dict(size=14),
        hovertemplate='<b>%{label}</b><br>Count: %{value}<br>Percentage: %{percent}<extra></extra>'
    )])
    
    fig.update_layout(
        title=dict(
            text='Score Distribution',
            font=dict(size=20, color='#667eea', family='Arial Black')
        ),
        height=400,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.2,
            xanchor="center",
            x=0.5
        )
    )
    
    return fig


def create_score_comparison_chart(results_df):
    """Create legacy vs optimized score comparison chart"""
    
    fig = go.Figure()
    
    # Legacy scores
    fig.add_trace(go.Scatter(
        x=results_df['serial'],
        y=results_df['legacy_score'],
        mode='lines+markers',
        name='Legacy Query',
        line=dict(color='#FF6B6B', width=3),
        marker=dict(size=8, symbol='circle'),
        hovertemplate='<b>Query %{x}</b><br>Legacy Score: %{y}/100<extra></extra>'
    ))
    
    # Optimized scores
    fig.add_trace(go.Scatter(
        x=results_df['serial'],
        y=results_df['best_score'],
        mode='lines+markers',
        name='Optimized Query',
        line=dict(color='#51CF66', width=3),
        marker=dict(size=8, symbol='diamond'),
        hovertemplate='<b>Query %{x}</b><br>Optimized Score: %{y}/100<extra></extra>'
    ))
    
    fig.update_layout(
        title=dict(
            text='Legacy vs Optimized Scores',
            font=dict(size=20, color='#667eea', family='Arial Black')
        ),
        xaxis_title='Query Serial Number',
        yaxis_title='Score (0-100)',
        height=400,
        hovermode='x unified',
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="center",
            x=0.5
        )
    )
    
    return fig


def create_optimization_approach_chart(results_df):
    """Create bar chart comparing optimization approaches"""
    
    approaches = {
        'Legacy': results_df['legacy_score'].mean(),
        'Approach 1\n(ANSI JOIN)': results_df['score1'].mean(),
        'Approach 2\n(CTE)': results_df['score2'].mean(),
        'Approach 3\n(Hints)': results_df['score3'].mean(),
        'Best Selected': results_df['best_score'].mean()
    }
    
    colors = ['#FFC7CE', '#FFEB9C', '#FFEB9C', '#FFEB9C', '#C6EFCE']
    
    fig = go.Figure(data=[go.Bar(
        x=list(approaches.keys()),
        y=list(approaches.values()),
        marker=dict(
            color=colors,
            line=dict(color='#667eea', width=2)
        ),
        text=[f"{score:.1f}" for score in approaches.values()],
        textposition='outside',
        textfont=dict(size=14, color='#1f1f1f', family='Arial Black'),
        hovertemplate='<b>%{x}</b><br>Average Score: %{y:.1f}/100<extra></extra>'
    )])
    
    fig.update_layout(
        title=dict(
            text='Average Scores by Optimization Approach',
            font=dict(size=20, color='#667eea', family='Arial Black')
        ),
        xaxis_title='Approach',
        yaxis_title='Average Score',
        height=400,
        yaxis=dict(range=[0, 100])
    )
    
    return fig


def create_success_rate_gauge(results_df):
    """Create gauge chart for success rate"""
    
    success_count = len(results_df[results_df['processing_status'] == 'SUCCESS'])
    total_count = len(results_df)
    success_rate = (success_count / max(total_count, 1)) * 100
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=success_rate,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': "Success Rate", 'font': {'size': 24, 'color': '#667eea'}},
        delta={'reference': 90, 'increasing': {'color': "#51CF66"}},
        gauge={
            'axis': {'range': [None, 100], 'tickwidth': 1, 'tickcolor': "#667eea"},
            'bar': {'color': "#667eea"},
            'bgcolor': "white",
            'borderwidth': 2,
            'bordercolor': "#667eea",
            'steps': [
                {'range': [0, 50], 'color': '#FFC7CE'},
                {'range': [50, 75], 'color': '#FFEB9C'},
                {'range': [75, 100], 'color': '#C6EFCE'}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': 90
            }
        }
    ))
    
    fig.update_layout(
        height=300,
        font={'color': "#1f1f1f", 'family': "Arial"}
    )
    
    return fig


def create_improvement_chart(results_df):
    """Create improvement waterfall chart"""
    
    improvements = results_df['best_score'] - results_df['legacy_score']
    
    fig = go.Figure(data=[go.Bar(
        x=results_df['serial'],
        y=improvements,
        marker=dict(
            color=improvements,
            colorscale='RdYlGn',
            showscale=True,
            colorbar=dict(title="Improvement")
        ),
        text=[f"+{imp:.0f}" if imp > 0 else f"{imp:.0f}" for imp in improvements],
        textposition='outside',
        hovertemplate='<b>Query %{x}</b><br>Improvement: %{y:+.0f} points<extra></extra>'
    )])
    
    fig.update_layout(
        title=dict(
            text='Score Improvement per Query',
            font=dict(size=20, color='#667eea', family='Arial Black')
        ),
        xaxis_title='Query Serial Number',
        yaxis_title='Score Improvement',
        height=400,
        showlegend=False
    )
    
    return fig


# ============================================================================
# HEADER
# ============================================================================
st.markdown("""
<div class="header-container">
    <h1 class="header-title">🔧 Legacy SQL Optimizer</h1>
    <p class="header-subtitle">Transform your legacy Oracle queries into optimized, modern SQL using AI-powered agents</p>
</div>
""", unsafe_allow_html=True)

# ============================================================================
# STATISTICS DASHBOARD (if data exists)
# ============================================================================
if st.session_state.processing_results:
    st.markdown("### 📊 Quick Statistics")
    
    results_df = pd.DataFrame(st.session_state.processing_results)
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        total = len(results_df)
        st.metric(
            label="Total Queries",
            value=total,
            delta=None
        )
    
    with col2:
        success = len(results_df[results_df['processing_status'] == 'SUCCESS'])
        success_rate = (success / max(total, 1)) * 100
        st.metric(
            label="Success Rate",
            value=f"{success_rate:.0f}%",
            delta=f"{success}/{total}"
        )
    
    with col3:
        avg_legacy = results_df['legacy_score'].mean()
        st.metric(
            label="Avg Legacy Score",
            value=f"{avg_legacy:.0f}",
            delta=None
        )
    
    with col4:
        avg_optimized = results_df['best_score'].mean()
        st.metric(
            label="Avg Optimized Score",
            value=f"{avg_optimized:.0f}",
            delta=f"+{avg_optimized - avg_legacy:.0f}"
        )
    
    with col5:
        improvement = avg_optimized - avg_legacy
        st.metric(
            label="Avg Improvement",
            value=f"+{improvement:.0f}",
            delta=f"{(improvement/max(avg_legacy, 1)*100):.0f}%"
        )

# ============================================================================
# MAIN APPLICATION TABS
# ============================================================================
tab1, tab2, tab3, tab4 = st.tabs([
    "📤 Upload & Process",
    "📊 Results & Analysis",
    "📈 Interactive Visualizations",
    "📋 Batch History"
])

# ============================================================================
# TAB 1: UPLOAD & PROCESS
# ============================================================================
with tab1:
    st.markdown("### 📂 Step 1: Upload Excel File")
    
    st.markdown("""
    <div class="card">
        <p><strong>📋 Instructions:</strong></p>
        <ul>
            <li>Upload an Excel file (.xlsx or .xls)</li>
            <li>Required columns: de>serial</code> and de>legacy_query</code></li>
            <li>Maximum file size: 200 MB</li>
            <li>Queries will be validated and optimized using AI agents</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Drag & drop or click to select Excel file",
        type=["xlsx", "xls"],
        label_visibility="collapsed"
    )
    
    if uploaded_file:
        st.session_state.uploaded_file = uploaded_file
        
        try:
            # Save file temporarily
            with st.spinner("📊 Parsing Excel file..."):
                temp_path = f"temp_{uploaded_file.name}"
                with open(temp_path, 'wb') as f:
                    f.write(uploaded_file.getbuffer())
                
                # Validate file
                is_valid, error_msg = validate_excel_file(temp_path, MAX_FILE_SIZE_MB)
                if not is_valid:
                    st.error(f"❌ {error_msg}")
                else:
                    # Parse Excel
                    parser = ExcelInputParser(temp_path)
                    queries_df = parser.parse()
                    st.session_state.queries_df = queries_df
                    
                    st.success(f"✅ Uploaded: {uploaded_file.name} | {len(queries_df)} queries detected")
                    
                    # Clean up temp file
                    Path(temp_path).unlink()
            
            # Display query selection
            if st.session_state.queries_df is not None:
                st.markdown("### 📋 Step 2: Select Queries to Process")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    process_all = st.checkbox("Process ALL queries", value=True)
                
                if not process_all:
                    with col2:
                        st.write("Select specific queries:")
                    
                    selected_serials = st.multiselect(
                        "Choose queries by serial number:",
                        options=queries_df['serial'].tolist(),
                        default=queries_df['serial'].tolist()[:3]
                    )
                    st.session_state.selected_serials = selected_serials
                else:
                    st.session_state.selected_serials = queries_df['serial'].tolist()
                
                # Preview selected queries
                st.markdown(f"**Selected: {len(st.session_state.selected_serials)} / {len(queries_df)} queries**")
                
                preview_df = queries_df[queries_df['serial'].isin(st.session_state.selected_serials)]
                preview_df_display = preview_df.copy()
                preview_df_display['legacy_query'] = preview_df_display['legacy_query'].str[:100] + "..."
                
                st.dataframe(preview_df_display, use_container_width=True, hide_index=True)
                
                # Processing section
                st.markdown("### 🚀 Step 3: Process Queries")
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if st.button("🚀 Start Processing", type="primary", use_container_width=True):
                        # Create batch
                        batch_id = f"batch_{int(time.time())}"
                        st.session_state.current_batch_id = batch_id
                        
                        # Record in database
                        st.session_state.db.create_batch(
                            batch_id,
                            uploaded_file.name,
                            len(queries_df),
                            st.session_state.selected_serials
                        )
                        
                        # Get selected queries
                        selected_queries = queries_df[queries_df['serial'].isin(st.session_state.selected_serials)]
                        
                        # Progress tracking
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        results_container = st.container()
                        
                        results = []
                        start_time = time.time()
                        
                        # Process each query
                        for idx, (_, row) in enumerate(selected_queries.iterrows()):
                            serial = int(row['serial'])
                            legacy_query = row['legacy_query']
                            
                            # Update progress
                            progress = (idx + 1) / len(selected_queries)
                            progress_bar.progress(progress)
                            status_text.info(f"⏳ Processing Query {idx+1}/{len(selected_queries)} (Serial: {serial})...")
                            
                            try:
                                # Validate legacy query
                                validation_result = st.session_state.validator.validate(legacy_query)
                                
                                # Optimize query
                                optimization_result = st.session_state.optimizer.optimize_query(serial, legacy_query)
                                
                                # Combine results
                                result = {
                                    'serial': serial,
                                    'batch_id': batch_id,
                                    'legacy_query': legacy_query,
                                    'legacy_valid': validation_result['valid'],
                                    'legacy_score': validation_result['score'],
                                    'optiquery1': optimization_result['optiquery1'],
                                    'score1': optimization_result['score1'],
                                    'optiquery2': optimization_result['optiquery2'],
                                    'score2': optimization_result['score2'],
                                    'optiquery3': optimization_result['optiquery3'],
                                    'score3': optimization_result['score3'],
                                    'best_query': optimization_result['best_query'],
                                    'best_score': optimization_result['best_score'],
                                    'explanation': optimization_result['explanation'],
                                    'processing_status': optimization_result['processing_status']
                                }
                                
                                results.append(result)
                                
                                # Store in database
                                st.session_state.db.insert_query_result(
                                    serial_number=serial,
                                    batch_id=batch_id,
                                    legacy_query=legacy_query,
                                    best_optimized_query=optimization_result['best_query'],
                                    optimization_explanation=optimization_result['explanation'],
                                    processing_status=optimization_result['processing_status']
                                )
                                
                                # Show live result
                                with results_container:
                                    if optimization_result['processing_status'] == 'SUCCESS':
                                        improvement = optimization_result['best_score'] - validation_result['score']
                                        st.success(f"✅ Query {serial}: {validation_result['score']} → {optimization_result['best_score']} (+{improvement} points)")
                                    else:
                                        st.error(f"❌ Query {serial}: Optimization failed")
                                
                            except Exception as e:
                                st.error(f"❌ Error processing Query {serial}: {e}")
                                result = {
                                    'serial': serial,
                                    'batch_id': batch_id,
                                    'legacy_query': legacy_query,
                                    'legacy_valid': 'ERROR',
                                    'legacy_score': 0,
                                    'optiquery1': 'ERROR',
                                    'score1': 0,
                                    'optiquery2': 'ERROR',
                                    'score2': 0,
                                    'optiquery3': 'ERROR',
                                    'score3': 0,
                                    'best_query': 'ERROR',
                                    'best_score': 0,
                                    'explanation': f'Error: {str(e)}',
                                    'processing_status': 'FAILED'
                                }
                                results.append(result)
                        
                        # Complete processing
                        processing_time = time.time() - start_time
                        progress_bar.progress(1.0)
                        status_text.success(f"✅ Processing complete! ({processing_time:.1f}s)")
                        
                        # Update batch status
                        st.session_state.db.update_batch_status(
                            batch_id,
                            'COMPLETED',
                            len(results)
                        )
                        
                        # Generate Excel output
                        output_path = f"output_{batch_id}.xlsx"
                        batch_info = {
                            'batch_id': batch_id,
                            'filename': uploaded_file.name
                        }
                        
                        with st.spinner("📊 Generating Excel report with charts..."):
                            generator = ExcelOutputGenerator(results, batch_info)
                            generator.generate(output_path)
                        
                        # Save to session
                        st.session_state.processing_results = results
                        st.session_state.output_excel_path = output_path
                        st.session_state.processing_complete = True
                        st.session_state.processing_stats = {
                            'total_queries': len(results),
                            'success_count': len([r for r in results if r['processing_status'] == 'SUCCESS']),
                            'processing_time': processing_time,
                            'batch_id': batch_id
                        }
                        
                        st.rerun()
                
                with col2:
                    if st.button("🗑️ Clear Upload", use_container_width=True):
                        st.session_state.uploaded_file = None
                        st.session_state.queries_df = None
                        st.session_state.selected_serials = []
                        st.rerun()
        
        except Exception as e:
            st.error(f"❌ Error: {e}")

# ============================================================================
# TAB 2: RESULTS & ANALYSIS
# ============================================================================
with tab2:
    st.markdown("### 📊 Optimization Results")
    
    if st.session_state.processing_complete and st.session_state.processing_results:
        results = st.session_state.processing_results
        
        # Download section at top
        st.markdown("### 📥 Download Results")
        
        if st.session_state.output_excel_path and Path(st.session_state.output_excel_path).exists():
            with open(st.session_state.output_excel_path, 'rb') as f:
                st.download_button(
                    label="📊 Download Complete Excel Report",
                    data=f,
                    file_name=st.session_state.output_excel_path,
                    mime="application/vnd.ms-excel",
                    type="primary",
                    use_container_width=True
                )
        
        st.markdown("---")
        
        # Display each result
        for result in results:
            with st.expander(f"Query {result['serial']}: {result['legacy_query'][:60]}...", expanded=False):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**📜 Legacy Query:**")
                    st.code(result['legacy_query'], language='sql')
                    st.markdown(f"**Status:** {result['legacy_valid']}")
                    st.markdown(f"**Score:** {result['legacy_score']}/100")
                
                with col2:
                    st.markdown("**✨ Best Optimized Query:**")
                    st.code(result['best_query'], language='sql')
                    st.markdown(f"**Score:** {result['best_score']}/100")
                    improvement = result['best_score'] - result['legacy_score']
                    st.markdown(f"**Improvement:** +{improvement} points")
                
                st.markdown("**💡 Explanation:**")
                st.info(result['explanation'])
                
                # Show all 3 queries
                with st.expander("View All 3 Optimization Approaches"):
                    col_q1, col_q2, col_q3 = st.columns(3)
                    
                    with col_q1:
                        st.markdown(f"**Approach 1: ANSI JOIN**")
                        st.markdown(f"Score: {result['score1']}/100")
                        st.code(result['optiquery1'], language='sql')
                    
                    with col_q2:
                        st.markdown(f"**Approach 2: CTE**")
                        st.markdown(f"Score: {result['score2']}/100")
                        st.code(result['optiquery2'], language='sql')
                    
                    with col_q3:
                        st.markdown(f"**Approach 3: Hints**")
                        st.markdown(f"Score: {result['score3']}/100")
                        st.code(result['optiquery3'], language='sql')
    else:
        st.info("No results yet. Process queries in the Upload & Process tab.")

# ============================================================================
# TAB 3: INTERACTIVE VISUALIZATIONS
# ============================================================================
with tab3:
    st.markdown("### 📈 Interactive Data Visualizations")
    
    if st.session_state.processing_complete and st.session_state.processing_results:
        results_df = pd.DataFrame(st.session_state.processing_results)
        
        # Row 1: Score Distribution and Success Rate
        col1, col2 = st.columns(2)
        
        with col1:
            fig_dist = create_score_distribution_chart(results_df)
            st.plotly_chart(fig_dist, use_container_width=True)
        
        with col2:
            fig_gauge = create_success_rate_gauge(results_df)
            st.plotly_chart(fig_gauge, use_container_width=True)
        
        # Row 2: Score Comparison
        fig_comparison = create_score_comparison_chart(results_df)
        st.plotly_chart(fig_comparison, use_container_width=True)
        
        # Row 3: Optimization Approaches
        fig_approaches = create_optimization_approach_chart(results_df)
        st.plotly_chart(fig_approaches, use_container_width=True)
        
        # Row 4: Improvement Chart
        fig_improvement = create_improvement_chart(results_df)
        st.plotly_chart(fig_improvement, use_container_width=True)
        
    else:
        st.info("No data available for visualization. Process queries first.")

# ============================================================================
# TAB 4: BATCH HISTORY
# ============================================================================
with tab4:
    st.markdown("### 📋 Batch Processing History")
    
    batches = st.session_state.db.get_all_batches()
    
    if batches:
        batches_df = pd.DataFrame(batches)
        st.dataframe(batches_df, use_container_width=True, hide_index=True)
    else:
        st.info("No batches processed yet.")

# ============================================================================
# CHATBOT
# ============================================================================
render_chatbot()

# ============================================================================
# FOOTER
# ============================================================================
st.divider()
st.markdown("""
<div style="text-align: center; color: #999; font-size: 12px; padding: 20px;">
    <p>🔧 Legacy SQL Optimizer | Built with Streamlit & HuggingFace AI Agents</p>
    <p>Powered by Qwen/Llama models for intelligent SQL optimization</p>
            <p>Developed by Dinesh and Likhith</p>
</div>
""", unsafe_allow_html=True)
