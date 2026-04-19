import os
from dotenv import load_dotenv
import streamlit as st
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, HumanMessage

# Load env variables
load_dotenv()
groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    st.error("⚠️ GROQ_API_KEY not found in .env file")
    st.stop()

# Page config and title
st.set_page_config(page_title="AI Chatbot", page_icon="🤖", layout="wide")
st.title("🤖Chatbot")

# Simple: session_state list = our message cache
if "messages" not in st.session_state:
    st.session_state["messages"] = []

# Init LLM
llm = ChatGroq(
    groq_api_key=groq_api_key,
    model_name="llama-3.1-8b-instant",
    temperature=0.7
)

# Show chat history in order
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User sends message
prompt = st.chat_input("Ask me anything!")
if prompt:
    # Add user message
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    # Prepare messages as objects for LangChain
    history = []
    for m in st.session_state["messages"]:
        if m["role"] == "user":
            history.append(HumanMessage(content=m["content"]))
        else:
            history.append(AIMessage(content=m["content"]))
    # Get assistant response
    ai_reply = llm.invoke(history)
    reply_content = getattr(ai_reply, "content", str(ai_reply))
    st.session_state["messages"].append({"role": "assistant", "content": reply_content})
    with st.chat_message("assistant"):
        st.markdown(reply_content)
