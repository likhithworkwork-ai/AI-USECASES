from sentence_transformers import SentenceTransformer

CHROMA_DB_PATH = "./chroma_db"
SUMMARY_COLLECTION = "doc_summaries"

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
SUMMARY_MODEL_NAME = "sshleifer/distilbart-cnn-12-6"
#SentenceTransformer("all-MiniLM-L6-v2")
embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)
