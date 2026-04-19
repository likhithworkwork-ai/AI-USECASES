import streamlit as st 
import os
import traceback
from langchain_groq import ChatGroq
from langchain_community.document_loaders import WebBaseLoader
from langchain_ollama import OllamaEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from langchain.chains import create_retrieval_chain #connects thye search system with AI answering
from langchain_community.vectorstores import FAISS #Fast database for storing and searching text chunks
import time

# Page configuration
st.set_page_config(
    page_title="LangChain Q&A",
    page_icon="🤖",
    layout="wide"
)

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

def check_ollama():
    """Check if Ollama is running and llama3.1 model is available"""
    try:
        embeddings = OllamaEmbeddings(model="llama3.1")
        embeddings.embed_query("test")
        return True
    except Exception:
        return False

def initialize_system():
    """Initialize the system with caching support"""
    cache_dir = "cache"
    cache_file = os.path.join(cache_dir, "vectorstore.faiss")
    
    # Create cache directory if it doesn't exist
    os.makedirs(cache_dir, exist_ok=True)
    
    try:
        # Check for cached vectorstore
        if os.path.exists(cache_file):
            with st.spinner(" Loading cached vector store..."):
                embeddings = OllamaEmbeddings(model="llama3.1")
                vectors = FAISS.load_local(
                    cache_file, 
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                st.success("✅ Loaded from cache!")
                return vectors
        
        # Initialize new system
        progress_bar = st.progress(0)
        status_col1, status_col2 = st.columns(2)
        
        with st.spinner(" Initializing system..."):
            # Initialize embeddings
            with status_col1:
                st.info(" Initializing embeddings...")
                embeddings = OllamaEmbeddings(model="llama3.1")
                progress_bar.progress(20)
            
            # Load multiple documentation pages
            with status_col2:
                st.info(" Loading documentation...")
                base_urls = [
                    "https://python.langchain.com/docs/get_started/introduction",
                    "https://python.langchain.com/docs/get_started/quickstart",
                    "https://python.langchain.com/docs/modules/model_io/",
                    "https://python.langchain.com/docs/modules/memory/",
                    "https://python.langchain.com/docs/expression_language/"
                ]
                
                all_docs = []
                for url in base_urls:
                    loader = WebBaseLoader(url)
                    docs = loader.load()
                    all_docs.extend(docs)
                progress_bar.progress(40)
                
            # Split documents
            with status_col1:
                st.info(" Processing documents...")
                text_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=500,  # Reduced chunk size for better context
                    chunk_overlap=100
                )
                final_documents = text_splitter.split_documents(all_docs)
                progress_bar.progress(60)
            
            # Create vector store
            with status_col2:
                st.info("🔍 Creating vector store...")
                vectors = FAISS.from_documents(final_documents, embeddings)
                progress_bar.progress(80)
                
                # Cache the vector store
                vectors.save_local(cache_file)
                progress_bar.progress(100)
                st.success(f"✅ Setup complete! Loaded {len(final_documents)} document chunks")
            
            return vectors
    except Exception as e:
        st.error(f" Error during initialization: {str(e)}")
        st.code(traceback.format_exc())
        st.stop()

def main():
    st.title("🤖 LangChain Q&A Assistant")
    st.markdown("---")

    # Check if Ollama is running
    if not check_ollama():
        st.error(" Error: Ollama is not running or  model is not available")
        st.info("Please make sure Ollama is running and the mistral model is installed")
        st.stop()
        
    # Check for API key
    groq_api_key = os.getenv('GROQ_API_KEY')
    if not groq_api_key:
        st.error("⚠️ Please set the GROQ_API_KEY in your .env file")
        st.stop()
    
    # Initialize system if needed
    if 'vectors' not in st.session_state:
        st.session_state.vectors = initialize_system()
    
    # Setup LLM and chains
    llm = ChatGroq(
        groq_api_key=groq_api_key,
        model_name="llama-3.1-8b-instant",  # Changed from llama3.1 to a supported Groq model
        temperature=0.7
    )
    
    prompt = ChatPromptTemplate.from_template("""
    You are a helpful AI assistant specializing in LangChain. Answer questions based on the provided documentation context.
    If the information isn't in the context but you know it's related to LangChain, suggest where in the documentation they might find it.
    If you cannot find the specific answer in the context, say "While I don't see the exact answer in the current context, you can find this information in the LangChain documentation at python.langchain.com"

    Context:
    {context}

    Question: {input}

    Answer: Let me help you understand LangChain better.
    """)
    
    # Create chains
    document_chain = create_stuff_documents_chain(llm, prompt)
    retriever = st.session_state.vectors.as_retriever(
        search_type="similarity",
        search_kwargs={"k": 5}
    )
    retrieval_chain = create_retrieval_chain(retriever, document_chain)
    
    # User interface
    st.markdown("### Ask anything about LangChain! 🚀")
    user_question = st.text_input(
        "Your question:",
        placeholder="e.g., What is LangChain?",
        key="user_input"
    )
    
    if user_question:
        with st.spinner('🔍 Processing your question...'):
            try:
                start = time.process_time()
                response = retrieval_chain.invoke({"input": user_question})
                elapsed_time = time.process_time() - start
                
                st.success(f"⚡ Response time: {elapsed_time:.2f} seconds")
                
                # Display answer
                st.markdown("### 📝 Answer:")
                st.markdown(response['answer'])
                
                # Display source documents
                with st.expander("🔍 View Source Documents"):
                    for i, doc in enumerate(response["context"]):
                        st.markdown(f"**Document {i+1}:**")
                        st.markdown(doc.page_content)
                        st.divider()
                        
            except Exception as e:
                st.error(f"❌ Error processing question: {str(e)}")
                with st.expander("📜 Error Details"):
                    st.code(traceback.format_exc())

if __name__ == "__main__":
    main()