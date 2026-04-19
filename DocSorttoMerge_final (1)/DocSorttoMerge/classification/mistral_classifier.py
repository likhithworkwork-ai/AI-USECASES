import requests
from config.settings import OPENROUTER_API_KEY, MODEL_NAME

HEADERS = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    "Content-Type": "application/json"
}

def classify_document(text, categories):
    categories_text = "\n".join(f"- {c}" for c in categories)

    prompt = f"""
You are a document classification assistant.

Classify the document into exactly ONE category
from the following list:

{categories_text}

Return ONLY the category name

Document:
{text[:3000]}
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0
    }

    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=HEADERS,
        json=payload,
        timeout=60
    )
    print(response.status_code)
    print(response.text)
    return response.json()["choices"][0]["message"]["content"].strip()
