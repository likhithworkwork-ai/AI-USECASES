from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

model = SentenceTransformer("all-MiniLM-L6-v2")

def deduplicate_paragraphs(texts, threshold=0.9):
    paragraphs = []
    for text in texts:
        paragraphs.extend([p.strip() for p in text.split("\n") if len(p.strip()) > 50])

    unique_paragraphs = []
    embeddings = model.encode(paragraphs, normalize_embeddings=True)

    for i, emb in enumerate(embeddings):
        if not any(
            cosine_similarity([emb], [model.encode(p, normalize_embeddings=True)])[0][0] > threshold
            for p in unique_paragraphs
        ):
            unique_paragraphs.append(paragraphs[i])

    return "\n".join(unique_paragraphs)
