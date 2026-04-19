"""
Enhanced Chatbot UI Component with Fixed Model Issue
Professional chatbot interface with error handling
"""
import streamlit as st
from llm.chatbot_agent import ChatbotAgent
from config import ENABLE_CHATBOT, DEBUG_MODE
import uuid


def initialize_chatbot_session():
    """Initialize chatbot session state variables"""
    
    if 'chatbot' not in st.session_state:
        try:
            st.session_state.chatbot = ChatbotAgent()
            if DEBUG_MODE:
                print("✅ Chatbot initialized successfully")
        except Exception as e:
            print(f"❌ Chatbot initialization error: {e}")
            st.session_state.chatbot = None
    
    if 'chat_messages' not in st.session_state:
        st.session_state.chat_messages = []
    
    if 'chatbot_visible' not in st.session_state:
        st.session_state.chatbot_visible = False
    
    if 'chat_session_id' not in st.session_state:
        st.session_state.chat_session_id = str(uuid.uuid4())


def render_chat_message(message: dict, index: int):
    """
    Render a single chat message with styling
    
    Args:
        message: Message dictionary with 'role' and 'content'
        index: Message index for unique key
    """
    if message['role'] == 'user':
        st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 20px;
            border-radius: 18px;
            margin: 10px 0;
            margin-left: 15%;
            box-shadow: 0 2px 8px rgba(102, 126, 234, 0.3);
        ">
            <strong>You:</strong><br/>
            {message['content']}
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div style="
            background: #f0f2f6;
            color: #1f1f1f;
            padding: 15px 20px;
            border-radius: 18px;
            margin: 10px 0;
            margin-right: 15%;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            border-left: 4px solid #667eea;
        ">
            <strong>🤖 SQL Assistant:</strong><br/>
            {message['content']}
        </div>
        """, unsafe_allow_html=True)


def render_chatbot():
    """
    Main chatbot UI rendering function
    Enhanced with better error handling and model fix
    """
    
    if not ENABLE_CHATBOT:
        return
    
    # Initialize session
    initialize_chatbot_session()
    
    # Chatbot section divider
    st.markdown("---")
    st.markdown("## 💬 SQL Assistant Chatbot")
    
    # Toggle button
    col1, col2, col3 = st.columns([0.7, 0.2, 0.1])
    
    with col2:
        if st.button("🤖 Toggle Chat", use_container_width=True):
            st.session_state.chatbot_visible = not st.session_state.chatbot_visible
    
    # Show chatbot if visible
    if st.session_state.chatbot_visible:
        # Check if chatbot is available
        if st.session_state.chatbot is None:
            st.error("""
            ❌ **Chatbot Unavailable**
            
            The SQL Assistant chatbot could not be initialized. This might be due to:
            - API configuration issues
            - Model availability problems
            - Network connectivity issues
            
            Please check your configuration and try again.
            """)
            return
        
        # Main chatbot container
        with st.container():
            # Header
            st.markdown("""
            <div style="
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px;
                border-radius: 12px 12px 0 0;
                margin-bottom: 20px;
            ">
                <h3 style="margin: 0;">🤖 SQL Expert Assistant</h3>
                <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">
                    Ask me anything about SQL, databases, and query optimization
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            # Display greeting if first time
            if len(st.session_state.chat_messages) == 0:
                greeting = st.session_state.chatbot.get_greeting()
                st.info(greeting)
                
                # Quick start buttons
                st.markdown("**Quick Start Questions:**")
                col_q1, col_q2 = st.columns(2)
                
                with col_q1:
                    if st.button("💡 How to optimize JOINs?"):
                        st.session_state.quick_question = "How do I optimize JOIN queries in Oracle SQL?"
                        st.rerun()
                    
                    if st.button("📊 Explain indexing"):
                        st.session_state.quick_question = "Explain how database indexes work and when to use them"
                        st.rerun()
                
                with col_q2:
                    if st.button("🔍 Subquery vs JOIN"):
                        st.session_state.quick_question = "What's the difference between subqueries and JOINs? Which is better?"
                        st.rerun()
                    
                    if st.button("⚡ Query performance"):
                        st.session_state.quick_question = "How do I find and fix slow SQL queries?"
                        st.rerun()
            
            # Chat history container
            chat_container = st.container()
            
            with chat_container:
                for idx, msg in enumerate(st.session_state.chat_messages):
                    render_chat_message(msg, idx)
            
            # Input form
            with st.form(key="chatbot_input_form", clear_on_submit=True):
                # Handle quick question if set
                default_value = ""
                if hasattr(st.session_state, 'quick_question'):
                    default_value = st.session_state.quick_question
                    delattr(st.session_state, 'quick_question')
                
                user_input = st.text_area(
                    "Your Question:",
                    height=100,
                    placeholder="e.g., How do I optimize a slow JOIN query in Oracle?\n\nType your SQL question here...",
                    value=default_value,
                    help="Ask about SQL syntax, optimization, best practices, or troubleshooting"
                )
                
                col_send, col_clear, col_help = st.columns([2, 2, 1])
                
                with col_send:
                    submit_button = st.form_submit_button(
                        "📤 Send Message",
                        use_container_width=True,
                        type="primary"
                    )
                
                with col_clear:
                    clear_button = st.form_submit_button(
                        "🗑️ Clear Chat",
                        use_container_width=True
                    )
                
                with col_help:
                    help_button = st.form_submit_button(
                        "❓ Help",
                        use_container_width=True
                    )
            
            # Handle button actions
            if clear_button:
                st.session_state.chat_messages = []
                if st.session_state.chatbot:
                    st.session_state.chatbot.reset_conversation()
                st.rerun()
            
            if help_button:
                st.session_state.chat_messages.append({
                    'role': 'user',
                    'content': 'Show me help topics'
                })
                
                help_text = """I can help you with:

**Oracle SQL:**
- Query optimization and performance tuning
- JOIN strategies and optimization
- Indexing best practices
- Execution plan analysis

**PostgreSQL:**
- Window functions and CTEs
- JSON operations
- Full-text search
- Performance optimization

**MySQL:**
- Query optimization
- Index strategies
- Stored procedures

**MongoDB:**
- Aggregation pipeline
- Query operators
- Index optimization

**General SQL:**
- JOIN types and usage
- Subquery optimization
- Transaction management
- Database design

Ask me specific questions about any of these topics!"""
                
                st.session_state.chat_messages.append({
                    'role': 'assistant',
                    'content': help_text
                })
                st.rerun()
            
            if submit_button and user_input.strip():
                # Add user message
                st.session_state.chat_messages.append({
                    'role': 'user',
                    'content': user_input
                })
                
                # Get bot response
                try:
                    with st.spinner("🤔 Thinking..."):
                        response = st.session_state.chatbot.chat(user_input)
                    
                    # Add bot response
                    st.session_state.chat_messages.append({
                        'role': 'assistant',
                        'content': response
                    })
                
                except Exception as e:
                    error_msg = f"I apologize, but I encountered an error: {str(e)[:100]}"
                    st.session_state.chat_messages.append({
                        'role': 'assistant',
                        'content': error_msg
                    })
                
                st.rerun()
            
            # Chat statistics
            if len(st.session_state.chat_messages) > 0:
                st.markdown("---")
                col_stat1, col_stat2 = st.columns(2)
                
                with col_stat1:
                    st.caption(f"💬 Messages: {len(st.session_state.chat_messages)}")
                
                with col_stat2:
                    user_msgs = len([m for m in st.session_state.chat_messages if m['role'] == 'user'])
                    st.caption(f"❓ Questions asked: {user_msgs}")
