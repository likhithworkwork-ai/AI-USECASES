import os
import requests
import streamlit as st
from dotenv import load_dotenv
#pip install streamlit
import chromadb
from chromadb.config import Settings

from sentence_transformers import SentenceTransformer

from ingestion.extractor import extract_text  # reuse your extractor

# ================================
# 🔴 CONFIG — CHANGE THESE
# ================================

CHROMA_DB_PATH = "C:/Users/SUPRIYA/Gen AI/DocSorttoMerge/chroma_db"
CHROMA_COLLECTION = "documents_v1"

OPENROUTER_MODEL = "mistralai/mistral-7b-instruct"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# ================================
# LOAD ENV
# ================================

load_dotenv()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not OPENROUTER_API_KEY:
    st.error("OPENROUTER_API_KEY not set")
    st.stop()

HEADERS = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    "Content-Type": "application/json"
}

# ================================
# INIT MODELS
# ================================

@st.cache_resource
def load_embedder():
    return SentenceTransformer("all-MiniLM-L6-v2")

# @st.cache_resource
# def load_chroma():
#     client = chromadb.Client(
#         Settings(
#             persist_directory=CHROMA_DB_PATH,
#             anonymized_telemetry=False
#         )
#     )
#     return client.get_collection(CHROMA_COLLECTION)

@st.cache_resource
def load_chroma():
    client = chromadb.PersistentClient(
        path=CHROMA_DB_PATH
    )

    return client.get_or_create_collection(
        name=CHROMA_COLLECTION
    )

embedder = load_embedder()
collection = load_chroma()
print("Chroma path:", CHROMA_DB_PATH)

# ================================
# SEARCH FUNCTION
# ================================

def search_best_document(query):
    query_embedding = embedder.encode(query).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=1,
        include=["documents", "metadatas"]
    )

    if not results["documents"][0]:
        return None

    return {
        "summary": results["documents"][0][0],
        "metadata": results["metadatas"][0][0]
    }

# ================================
# ASK MISTRAL (STRICT MODE)
# ================================

def ask_mistral(question, document_text):
    prompt = f"""
You are a question-answering assistant.

Answer ONLY using the document content below.
If the answer is not present, say:
"I don't know based on the provided document."

Document:
---------
{document_text}
---------

Question:
{question}

Answer:
"""

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0
    }

    response = requests.post(
        OPENROUTER_URL,
        headers=HEADERS,
        json=payload,
        timeout=60
    )

    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()

# ================================
# STREAMLIT UI
# ================================

st.set_page_config(
    page_title="DocSort RAG Chatbot",
    layout="wide"
)

st.title("📄 Document-Aware RAG Chatbot")
st.caption("Answers strictly from your indexed documents")

question = st.text_input("Ask a question from your documents")

if question:
    with st.spinner("Searching relevant document..."):
        match = search_best_document(question)

    if not match:
        st.warning("No relevant document found.")
    else:
        metadata = match["metadata"]
        doc_path = metadata.get("doc_path")

        if not doc_path or not os.path.exists(doc_path):
            st.error("Document file not found on disk.")
        else:
            st.info(
                f"📂 Category: {metadata.get('category')} | "
                f"🆔 Type: {metadata.get('type')} | "
                f"📄 File: {os.path.basename(doc_path)}"
            )

            with st.spinner("Reading document..."):
                document_text = extract_text(doc_path)

            with st.spinner("Generating answer..."):
                answer = ask_mistral(question, document_text)

            st.subheader("🤖 Answer")
            st.write(answer)

            with st.expander("📄 View Source Document Content"):
                st.text(document_text[:8000])

count = collection.count()
st.write("Total documents in ChromaDB:", count)
