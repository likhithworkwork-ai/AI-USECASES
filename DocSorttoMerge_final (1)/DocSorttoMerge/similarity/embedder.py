# from sentence_transformers import SentenceTransformer

# model = SentenceTransformer("all-MiniLM-L6-v2")

# def embed_texts(texts):
#     return model.encode(texts, normalize_embeddings=True)

from sentence_transformers import SentenceTransformer

# Load once (important for performance)
_model = SentenceTransformer("all-MiniLM-L6-v2")

def embed_texts(text: str):
    return _model.encode(text).tolist()