from transformers import pipeline
from tqdm import tqdm

summarizer = pipeline(
    "summarization",
    model="sshleifer/distilbart-cnn-12-6",
    device=-1
)

def split_text(text, max_words=800):
    words = text.split()
    for i in range(0, len(words), max_words):
        yield " ".join(words[i:i+max_words])

def summarize_document(text):
    chunks = list(split_text(text))
    chunk_summaries = []

    for chunk in tqdm(chunks, desc="🔹 Summarizing sections"):
        try:
            res = summarizer(
                chunk,
                max_length=120,
                min_length=40,
                do_sample=False
            )
            chunk_summaries.append(res[0]["summary_text"])
        except Exception as e:
            print("❌ Chunk summarization failed:", e)

    if not chunk_summaries:
        return ""

    combined = " ".join(chunk_summaries)

    final = summarizer(
        combined,
        max_length=150,
        min_length=60,
        do_sample=False
    )

    return final[0]["summary_text"]
