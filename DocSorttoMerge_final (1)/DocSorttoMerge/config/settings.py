import os
from dotenv import load_dotenv

load_dotenv()

# ======================
# 🔴 CHANGE THESE PATHS
# ======================

ROOT_DIRECTORY = "C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/Input_files"
CHROMA_DB_PATH = "C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/chroma_db"

# ======================
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

MODEL_NAME = "mistralai/mistral-7b-instruct-v0.1"

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".pptx", ".txt")
