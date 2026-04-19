import os
import requests
from dotenv import load_dotenv
import streamlit as st

from rag import retrieve, list_documents

load_dotenv()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL_NAME = "mistralai/devstral-2512:free"


def call_llm(prompt: str) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
    }
    resp = requests.post(OPENROUTER_URL, headers=headers, json=payload)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def build_prompt(question: str, contexts, file_names) -> str:
    prompt = (
        "You are given one or more documents.\n"
        "Use them to answer the question.\n"
    )

    for i, (ctx, fpath) in enumerate(zip(contexts, file_names), start=1):
        prompt += f"DOCUMENT {i}\n"
        prompt += f"File Path: {fpath}\n"
        prompt += "Content:\n"
        prompt += ctx[:4000]
        prompt += "\n\n" + "-" * 60 + "\n\n"

    prompt += f"QUESTION:\n{question}\n"
    return prompt


def main():
    st.set_page_config(page_title="Chatbot", page_icon="🤖")
    st.title("🤖Chatbot")

    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Sidebar: list docs + clear chat
    with st.sidebar:
        st.header("📚 Documents")
        try:
            docs = list_documents()
            if docs:
                for d in docs:
                    st.markdown(f"- `{d}`")
            else:
                st.info("No documents found.")
        except Exception as e:
            st.error(f"Error listing documents: {e}")

        if st.button("Clear chat"):
            st.session_state.messages = []

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input (always visible for next question)
    user_input = st.chat_input("Ask a question about your documents...")
    if user_input:
        # Add user message to history
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # RAG retrieval
        with st.chat_message("assistant"):
            with st.spinner("Retrieving and thinking..."):
                contexts, file_names = retrieve(user_input)

                if not contexts:
                    answer = "No relevant document found for this question."
                else:
                    st.markdown("**Used documents:**")
                    for fp in file_names:
                        st.markdown(f"- `{fp}`")

                    prompt = build_prompt(user_input, contexts, file_names)
                    try:
                        answer = call_llm(prompt)
                    except Exception as e:
                        answer = f"Error from OpenRouter: {e}"

                st.markdown(answer)

        # Store assistant message
        st.session_state.messages.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()
