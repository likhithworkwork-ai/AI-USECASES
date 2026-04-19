from chromadb import PersistentClient
from config import CHROMA_DB_PATH
import pandas as pd
client = PersistentClient(path=CHROMA_DB_PATH)

collection = client.get_collection("doc_summaries")

data = collection.get()

print(f"\nTotal records: {collection.count()}")

rows = []
for i, meta in enumerate(data["metadatas"]):
    row = {
        "id": data["ids"][i],
        "filename": meta.get("filename"),
        "path": meta.get("path"),
        "summary": meta.get("summary", ""),
    }
    rows.append(row)

df = pd.DataFrame(rows)
df.to_excel("Doc_summaries.xlsx", index=False)
print("✅ Exported to chroma_doc_summaries.xlsx")
