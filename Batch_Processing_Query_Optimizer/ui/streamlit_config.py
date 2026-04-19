"""
Streamlit Custom CSS Configuration
"""

CUSTOM_CSS = """
<style>
    /* Hide Streamlit default elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Main container */
    .main {
        max-width: 1400px;
        margin: 0 auto;
        padding: 20px;
    }
    
    /* Header styling */
    .header-container {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 30px;
        border-radius: 12px;
        margin-bottom: 30px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.1);
    }
    
    .header-title {
        font-size: 32px;
        font-weight: bold;
        margin: 0;
    }
    
    .header-subtitle {
        font-size: 14px;
        opacity: 0.9;
        margin-top: 8px;
    }
    
    /* Card styling */
    .card {
        background: white;
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        margin-bottom: 20px;
        border-left: 4px solid #667eea;
    }
    
    /* Upload area */
    .upload-section {
        border: 2px dashed #667eea;
        border-radius: 12px;
        padding: 30px;
        text-align: center;
        background: #f8f9ff;
        margin: 20px 0;
    }
    
    /* Progress bar */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea, #764ba2);
    }
    
    /* Buttons */
    .stButton > button {
        background: #667eea;
        color: white;
        border: none;
        border-radius: 8px;
        padding: 12px 24px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stButton > button:hover {
        background: #764ba2;
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
    }
    
    /* Metrics */
    .metric-container {
        background: white;
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        text-align: center;
    }
    
    /* Expander */
    .streamlit-expanderHeader {
        background: #f8f9ff;
        border-radius: 8px;
        border-left: 4px solid #667eea;
    }
    
    /* Success/Error messages */
    .stSuccess {
        background: #c6efce;
        color: #006100;
        border-radius: 8px;
        padding: 12px;
    }
    
    .stError {
        background: #ffc7ce;
        color: #9c0006;
        border-radius: 8px;
        padding: 12px;
    }
    
    .stWarning {
        background: #ffeb9c;
        color: #9c6500;
        border-radius: 8px;
        padding: 12px;
    }
    
    /* Dataframe */
    .dataframe {
        border-radius: 8px;
        overflow: hidden;
    }
</style>
"""


def load_custom_css():
    """Load custom CSS for Streamlit app"""
    import streamlit as st
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
