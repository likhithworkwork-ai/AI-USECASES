"""
Configuration Settings
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

HF_API_KEY = os.getenv("HF_API_KEY")

if not HF_API_KEY:
    raise ValueError("❌ HF_API_KEY not set! Add to .env file")

OPTIMIZER_MODEL = os.getenv("OPTIMIZER_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")
VALIDATION_MODEL = os.getenv("VALIDATION_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")
SCORING_MODEL = os.getenv("SCORING_MODEL", "meta-llama/Llama-3.2-3B-Instruct")
CHATBOT_MODEL = os.getenv("CHATBOT_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")

DB_PATH = os.getenv("DB_PATH", "./data/optimizer.db")
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "200"))
BATCH_TIMEOUT_SECONDS = int(os.getenv("BATCH_TIMEOUT_SECONDS", "300"))
ENABLE_CHATBOT = os.getenv("ENABLE_CHATBOT", "true").lower() == "true"
DEBUG_MODE = os.getenv("DEBUG_MODE", "true").lower() == "true"

LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 2048
LLM_TIMEOUT = 60

EXCEL_OUTPUT_COLUMNS = [
    "serial", "batch_id", "legacy_query", "legacy_valid", "legacy_score",
    "optiquery1", "score1", "optiquery2", "score2", "optiquery3", "score3",
    "best_query", "best_score", "explanation", "processing_status"
]

COLOR_SCHEME = {
    "excellent": "C6EFCE",
    "good": "FFEB9C",
    "poor": "FFC7CE",
    "success": "C6EFCE",
    "error": "FFC7CE"
}

def validate_config():
    if DEBUG_MODE:
        print("="*60)
        print("🤖 CONFIGURATION")
        print("="*60)
        print(f"✅ HF API Key: {'*' * 20}{HF_API_KEY[-8:]}")
        print(f"✅ Optimizer: {OPTIMIZER_MODEL}")
        print(f"✅ Validator: {VALIDATION_MODEL}")
        print(f"✅ Scorer: {SCORING_MODEL}")
        print(f"✅ Chatbot: {CHATBOT_MODEL}")
        print("="*60 + "\n")
    return True

validate_config()
