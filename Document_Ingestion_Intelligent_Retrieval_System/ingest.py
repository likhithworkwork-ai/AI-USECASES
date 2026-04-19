# import os
# from chromadb import PersistentClient
# from config import CHROMA_DB_PATH, SUMMARY_COLLECTION, embedder
# from loader import load_file
# from summarizer import summarize_document

# client = PersistentClient(path=CHROMA_DB_PATH)
# collection = client.get_or_create_collection(SUMMARY_COLLECTION)

# DATA_DIR = r"C:\Users\Likhith\Downloads"
# SUPPORTED_EXTENSIONS = (".pdf", ".docx")

# def ingest():
#     for filename in os.listdir(DATA_DIR):
#         if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
#             continue   # <-- hard stop here
#         path = os.path.join(DATA_DIR, filename)
#         print(f"\n📄 Processing {filename}")

#         text = load_file(path)
#         summary = summarize_document(text)

#         embedding = embedder.encode(summary).tolist()

#         if not summary or len(summary.strip()) < 10:
#             print(f"❌ Skipping {filename}: summary empty")
#             continue
#         else :
#             collection.add(
#             ids=[filename],
#             embeddings=[embedding],
#             documents=[summary],          # ← embedded text
#             metadatas=[{
#                 "filename": filename,
#                 "path": path,
#                 "summary": summary        # ← stored explicitly
#             }]
#             )
#             print(f"✅ Indexed summary for {filename}")

#     print("\n🎉 Ingestion complete")

# if __name__ == "__main__":
#     ingest()

import os
from chromadb import PersistentClient
from config import CHROMA_DB_PATH, SUMMARY_COLLECTION, embedder
from loader import load_file
from summarizer import summarize_document

client = PersistentClient(path=CHROMA_DB_PATH)
collection = client.get_or_create_collection(SUMMARY_COLLECTION)

# 🔁 ROOT DIRECTORY (scalability test)
DATA_DIR = r"C:\Users\Likhith"

SUPPORTED_EXTENSIONS = (".pdf", ".docx")

def ingest():
    processed = 0
    skipped = 0

    for root, _, files in os.walk(DATA_DIR):
        for filename in files:
            if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
                continue  # hard filter

            path = os.path.join(root, filename)
            print(f"\n📄 Processing: {path}")

            try:
                text = load_file(path)
                if not text or len(text.strip()) < 50:
                    print(f"❌ Skipped (no readable text): {filename}")
                    skipped += 1
                    continue

                summary = summarize_document(text)

                if not summary or len(summary.strip()) < 10:
                    print(f"❌ Skipped (empty summary): {filename}")
                    skipped += 1
                    continue

                embedding = embedder.encode(summary).tolist()

                collection.add(
                    ids=[path],  # 🔑 use path for uniqueness
                    embeddings=[embedding],
                    documents=[summary],
                    metadatas=[{
                        "filename": filename,
                        "path": path,
                        "summary": summary
                    }]
                )

                processed += 1
                print(f"✅ Indexed summary for {filename}")

            except Exception as e:
                print(f"❌ Error processing {path}: {e}")
                skipped += 1

    print("\n==============================")
    print(f"🎉 Ingestion complete")
    print(f"✅ Files indexed: {processed}")
    print(f"⚠️ Files skipped: {skipped}")

if __name__ == "__main__":
    ingest()
