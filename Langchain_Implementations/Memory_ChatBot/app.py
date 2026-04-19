from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from streamlit.runtime.scriptrunner.script_runner import RerunException, RerunData

from chatbot_core import SimpleChatbot, GroqLlamaModel


def rerun_app():
    raise RerunException(RerunData())


st.set_page_config(page_title="Simple Groq Chatbot", layout="wide")


@st.cache_resource(show_spinner=False)
def load_chatbot():
    llm = GroqLlamaModel()
    bot = SimpleChatbot(llm, token_limit=2000)
    return bot


chatbot = load_chatbot()


if "memory_full" not in st.session_state:
    st.session_state.memory_full = False


if "last_response" not in st.session_state:
    st.session_state.last_response = ""


if "user_input" not in st.session_state:
    st.session_state.user_input = ""

if "prev_input" not in st.session_state:
    st.session_state.prev_input = ""


st.title("Simple Groq Chatbot")


# Sidebar showing tokens used and prompts history
with st.sidebar:
    st.header("Chat Memory info")

    tokens_used = chatbot.get_token_count()
    st.metric(label="Approx Tokens Used", value=str(tokens_used))

    st.markdown("### Previous Prompts")
    prompts = chatbot.get_prompts()
    if prompts:
        for p in prompts[::-1]:  # most recent at top
            st.write(f"- {p}")
    else:
        st.write("No prompts yet.")

    if st.button("Clear Chat Memory"):
        chatbot.clear()
        st.session_state.memory_full = False
        st.session_state.last_response = ""
        st.session_state.user_input = ""
        st.session_state.prev_input = ""
        rerun_app()


# Chat input box with send on ENTER
def on_enter():
    prompt = st.session_state.user_input.strip()
    if prompt == "":
        st.warning("Please enter a question.")
        return
    if prompt == st.session_state.prev_input:
        # Avoid reprocessing the same input multiple times
        return
    try:
        resp, mem_full = chatbot.ask(prompt)
        st.session_state.last_response = resp
        st.session_state.memory_full = mem_full
        st.session_state.prev_input = prompt
        st.session_state.user_input = ""
        # rerun_app() removed here
    except Exception as e:
        st.error(f"Error generating response: {e}")


st.text_input(
    "Ask your question:",
    key="user_input",
    on_change=on_enter,
    placeholder="Type your question here and press Enter...",
)


if st.session_state.memory_full:
    st.warning("Memory full: please clear chat to continue.")


if st.session_state.last_response:
    st.markdown(f"**Bot:** {st.session_state.last_response}")
