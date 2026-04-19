import requests
from config.settings import OPENROUTER_API_KEY, MODEL_NAME

HEADERS = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    "Content-Type": "application/json"
}

def summarize_document(text):
    prompt = f"""
Summarize the document clearly.
Remove redundancy.
Return only factual information.

Document:
{text[:4000]}
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2
    }

    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=HEADERS,
        json=payload,
        timeout=60
    )

    return response.json()["choices"][0]["message"]["content"].strip()
