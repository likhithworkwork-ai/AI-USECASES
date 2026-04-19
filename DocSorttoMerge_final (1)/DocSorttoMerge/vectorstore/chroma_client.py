# # import chromadb
# # from config.settings import CHROMA_DB_PATH
# # from sentence_transformers import SentenceTransformer

# # model = SentenceTransformer("all-MiniLM-L6-v2")

# # client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

# # collection = client.get_or_create_collection(
# #     name="documents_v1",
# #     embedding_function=lambda texts: model.encode(texts).tolist()
# # )

# # def add_document(doc_id, summary, metadata):
# #     collection.add(
# #         documents=[summary],
# #         metadatas=[metadata],
# #         ids=[doc_id]
# #     )

# import chromadb
# from config.settings import CHROMA_DB_PATH
# from sentence_transformers import SentenceTransformer

# # Load embedding model once
# embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

# # Create persistent client
# client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

# # Create / get collection WITHOUT embedding_function
# collection = client.get_or_create_collection(
#     name="documents_v1"
# )

# def add_document(doc_id, summary, metadata):
#     """
#     Manually generate embeddings and store in ChromaDB
#     """
#     embedding = embedding_model.encode(summary).tolist()

#     collection.add(
#         documents=[summary],
#         embeddings=[embedding],   # ✅ FIX
#         metadatas=[metadata],
#         ids=[doc_id]
#     )

import chromadb
from config.settings import CHROMA_DB_PATH
from sentence_transformers import SentenceTransformer

embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

collection = client.get_or_create_collection(
    name="documents_v1"
)

# def add_document(doc_id, summary, metadata):
#     embedding = embedding_model.encode(summary).tolist()

#     collection.add(
#         documents=[summary],
#         embeddings=[embedding],
#         metadatas=[metadata],  # Store metadata including folder path
#         ids=[doc_id]
#     )

# def add_document(doc_id, summary, metadata):
#     # Convert the child_source_ids to a comma-separated string or JSON string
#     if 'child_source_ids' in metadata:
#         metadata['child_source_ids'] = ",".join(metadata['child_source_ids'])  # Convert list to string
    
#     # Now add the document to the ChromaDB collection
#     embedding = embedding_model.encode(summary).tolist()

#     collection.add(
#         documents=[summary],
#         embeddings=[embedding],
#         metadatas=[metadata],  # Add the metadata with the updated child_source_ids
#         ids=[doc_id]
#     )

def add_document(doc_id, summary, metadata):
    # If child_source_ids is a list, convert it to a comma-separated string
    if 'child_source_ids' in metadata:
        metadata['child_source_ids'] = ",".join(metadata['child_source_ids'])

    # Generate embeddings for the document summary
    embedding = embedding_model.encode(summary).tolist()

    # Add the document to ChromaDB collection
    collection.add(
        documents=[summary],
        embeddings=[embedding],
        metadatas=[metadata],
        ids=[doc_id]
    )

    # Log the addition to confirm it worked
    print(f"Added document to ChromaDB | ID: {doc_id}, Type: {metadata['type']}")

def get_source_id_by_path(doc_path):
    """
    Fetch existing source_id from ChromaDB using doc_path
    """
    results = collection.get(
        where={"doc_path": doc_path},
        include=["metadatas"]
    )

    if results["metadatas"]:
        return results["metadatas"][0].get("source_id")

    return None

def delete_document(doc_path):
    """Delete document from ChromaDB by its path."""
    try:
        collection.delete(
            where={"doc_path": doc_path}  # Use the path to identify the document
        )
        print(f"✔ Document deleted from ChromaDB: {doc_path}")
    except Exception as e:
        print(f"❌ Failed to delete document {doc_path} from ChromaDB: {str(e)}")

# chroma_client.py

def is_processed(identifier: str) -> bool:
    """
    identifier can be:
    - doc_path (for source documents)
    - master_id (for master documents)
    """

    try:
        results = collection.get(
            ids=[identifier],
            include=["metadatas"]
        )

        if not results or not results["metadatas"]:
            return False

        metadata = results["metadatas"][0]
        return metadata.get("processed", False) is True

    except Exception:
        return False

def mark_processed(doc_id: str):
    """
    Marks a document as processed=True in ChromaDB
    """

    try:
        results = collection.get(
            ids=[doc_id],
            include=["documents", "metadatas", "embeddings"]
        )

        if not results["documents"]:
            return

        document = results["documents"][0]
        embedding = results["embeddings"][0]
        metadata = results["metadatas"][0]

        metadata["processed"] = True

        # Chroma requires re-upsert
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=[embedding],
            metadatas=[metadata]
        )

        print(f"🟢 Marked processed: {doc_id}")

    except Exception as e:
        print(f"❌ Failed to mark processed {doc_id}: {str(e)}")
