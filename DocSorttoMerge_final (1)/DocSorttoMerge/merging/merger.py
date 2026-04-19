
import os
import requests
from dotenv import load_dotenv

load_dotenv()

# =========================
# OPENROUTER CONFIG
# =========================
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

MODEL_NAME = "mistralai/mistral-7b-instruct-v0.1"

HEADERS = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    "Content-Type": "application/json"
}

# =========================
# STRICT NO-LOSS RULES
# =========================
NO_LOSS_PROMPT = """
RULES:
1. Do NOT omit any factual information.
2. If information is duplicated, keep it once.
3. If information conflicts, include both versions clearly labeled.
4. Preserve numbers, dates, names, and definitions exactly.
5. Preserve structure using headings and bullet points.
6. Do NOT summarize or shorten content.
7. Do NOT add new information.
"""

# =========================
# LLM CALL
# =========================
def call_llm(prompt: str) -> str:
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.0
    }

    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=HEADERS,
        json=payload,
        timeout=120
    )

    response.raise_for_status()

    return response.json()["choices"][0]["message"]["content"]


# =========================
# DOCUMENT MERGER (LLM)
# =========================
def merge_documents(full_texts: list[str]) -> str:
    """
    Merge multiple documents into one
    without losing any information.
    """

    if not full_texts or len(full_texts) < 2:
        return full_texts[0] if full_texts else ""

    prompt = f"""
You are an expert document merger.

You are given multiple documents that may contain:
- duplicate information
- overlapping sections
- conflicting statements

RULES:
1. Do NOT omit any factual information.
2. If information is duplicated, keep it once.
3. If information conflicts, include both versions clearly labeled.
4. Preserve numbers, dates, names, and definitions exactly.
5. Preserve structure using headings and bullet points.
6. Do NOT summarize or shorten content.
7. Do NOT add new information.

Documents:
{"--- DOCUMENT SEPARATOR ---".join(full_texts)}

Return the merged document.
"""

    return call_llm(prompt).strip()
