# utils/gemini_client.py

import google.generativeai as genai
from config import GEMINI_API_KEY, MODEL_NAME, TEMPERATURE

genai.configure(api_key=GEMINI_API_KEY)

model = genai.GenerativeModel(
    MODEL_NAME,
    generation_config={
        "temperature": TEMPERATURE
    }
)

def call_gemini(prompt: str) -> str:
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print("Gemini API Error:", e)
        raise