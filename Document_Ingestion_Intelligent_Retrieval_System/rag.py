from chromadb import PersistentClient
from config import CHROMA_DB_PATH, SUMMARY_COLLECTION, embedder
from loader import load_file

client = PersistentClient(path=CHROMA_DB_PATH)
collection = client.get_collection(SUMMARY_COLLECTION)

def list_documents():
    results = collection.get()
    return [m["filename"] for m in results["metadatas"]]

def retrieve(question, top_k=1):
    q_emb = embedder.encode(question).tolist()

    res = collection.query(
        query_embeddings=[q_emb],
        n_results=top_k
    )

    contexts = []
    file_nmaes = []
    for meta in res["metadatas"][0]:
        path = meta["path"]
        text = load_file(path)
        contexts.append(text)
        file_nmaes.append(path)
    return contexts,file_nmaes
