


import os
import shutil

from vectorstore.chroma_client import get_source_id_by_path, delete_document, is_processed, mark_processed
from utils.file_writer import write_merged_file
from ingestion.crawler import crawl_documents
from ingestion.extractor import extract_text
from similarity.embedder import embed_texts
#from similarity.embedder import embed_texts
from similarity.similarity_checker import compute_similarity
from similarity.clusterer import create_clusters
from merging.merger import merge_documents
from reports.excel_report import generate_excel_report
from vectorstore.chroma_client import add_document
from utils.id_generator import generate_source_id
from classification.summarizer import summarize_document

# =========================
# 🔴 CHANGE THIS PATH
# =========================
CLASSIFIED_ROOT = "C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/output/classified_docs"
ARCHIVE_ROOT    = "C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/output/archive"  

SIMILARITY_THRESHOLD = 0.85

# def process_folder(folder_path, folder_name):
#     files = crawl_documents(folder_path)

#     if len(files) < 2:
#         return

#     texts = [extract_text(f) for f in files]
#     embeddings = embed_texts(texts)

#     similarity_matrix = compute_similarity(embeddings)

#     # 📊 Excel report
#     generate_excel_report(
#         folder_name,
#         [os.path.basename(f) for f in files],
#         similarity_matrix
#     )

#     clusters = create_clusters(similarity_matrix, SIMILARITY_THRESHOLD)
#     # Process cluster of documents
#     for cluster in clusters:
#         if len(cluster) == 1:
#             # If the cluster has only one document, just summarize and add it as source
#             idx = cluster[0]
#             summary = summarize_document(texts[idx])

#             #source_id = generate_source_id()  # Generate source ID for the document
#             existing_source_id = get_source_id_by_path(files[idx])

#             if existing_source_id:
#                 print(
#                     f"✔ Unique document retained | "
#                     f"Source ID: {existing_source_id} | "
#                     f"File: {os.path.basename(files[idx])}"
#                 )
#             else:
#                 print(
#                     f"⚠️ Source document not found in ChromaDB: {files[idx]}"
#                 )

#             metadata = {
#                 "category": folder_name,
#                 "source_id": existing_source_id,
#                 "doc_name": os.path.basename(files[idx]),
#                 "doc_path": files[idx],
#                 "type": "source"
#             }

#             add_document(existing_source_id, summary, metadata)
#             print(f"✔ Source Document Added | Source ID: {existing_source_id}") 

#             # Move the file to the archive folder
#            # move_to_archive(files[idx])

#         else:
#             cluster_texts = [texts[i] for i in cluster]
#             merged_text = merge_documents(cluster_texts)
#             summary = summarize_document(merged_text)

#             master_id = f"MSTR-{generate_source_id()}"

#             # ✅ WRITE MERGED FILE TO DISK
#             child_source_ids = []

#             for i in cluster:
#                 sid = get_source_id_by_path(files[i])
#                 if sid:
#                     child_source_ids.append(sid)

#             master_id = f"MSTR-{generate_source_id()}"
#             merged_file_path = write_merged_file(
#                 folder_path,
#                 master_id,
#                 merged_text
#             )
#             metadata = {
#                 "category": folder_name,
#                 "master_id": master_id,
#                 "doc_name": os.path.basename(merged_file_path),
#                 "doc_path": merged_file_path,
#                 "child_source_ids": ",".join(child_source_ids),
#                 "type": "master"
#             }

#             add_document(master_id, summary, metadata)

#             print(
#                 f"🧩 MASTER CREATED | {master_id} | "
#                 f"Children: {child_source_ids}"
#             )

#             # Move child files (documents that were merged) to the archive folder
#             for i in cluster:
#                 move_to_archive(files[i])
#                 # Delete child file from ChromaDB
#                 delete_document(files[i])

def process_folder(folder_path, folder_name):
    all_files = crawl_documents(folder_path)

    # 🔒 STEP 1: filter unprocessed source documents only
    files = []
    for f in all_files:
        if not is_processed(f):
            files.append(f)

    if len(files) < 2:
        return

    texts = [extract_text(f) for f in files]
    embeddings = embed_texts(texts)

    similarity_matrix = compute_similarity(embeddings)
    # 📊 Excel report
    generate_excel_report(
        folder_name,
        [os.path.basename(f) for f in files],
        similarity_matrix
    )
    clusters = create_clusters(similarity_matrix, SIMILARITY_THRESHOLD)

    used_indices = set()
    files_to_archive = []

    for cluster in clusters:
        # 🚫 prevent overlapping clusters
        if any(i in used_indices for i in cluster):
            continue

        for i in cluster:
            used_indices.add(i)

        # SINGLE DOC → just mark processed
        if len(cluster) == 1:
            idx = cluster[0]
            src_id = get_source_id_by_path(files[idx])
            mark_processed(src_id)
            continue

        # MULTI DOC → merge
        cluster_files = [files[i] for i in cluster]
        cluster_texts = [texts[i] for i in cluster]

        merged_text = merge_documents(cluster_texts)
        summary = summarize_document(merged_text)

        child_ids = sorted(
            get_source_id_by_path(f) for f in cluster_files
        )

        # 🔐 deterministic master ID
        master_id = "MSTR-" + "-".join(child_ids)

        # ⛔ prevent duplicate masters
        if is_processed(master_id):
            continue

        merged_file_path = write_merged_file(
            folder_path,
            master_id,
            merged_text
        )

        metadata = {
            "type": "master",
            "category": folder_name,
            "master_id": master_id,
            "child_source_ids": ",".join(child_ids),
            "doc_path": merged_file_path,
            "processed": True
        }

        add_document(master_id, summary, metadata)

        print(f"🧩 MASTER CREATED | {master_id}")

        # defer archive + delete
        files_to_archive.extend(cluster_files)

        # mark child docs processed
        for cid in child_ids:
            mark_processed(cid)

    # 📦 STEP 4: archive AFTER clustering finishes
    for f in files_to_archive:
        move_to_archive(f, folder_name)
        delete_document(f)

# def move_to_archive(file_path):
#     """Move the file to the archive folder."""
#     try:
#         # Ensure the archive folder exists
#         if not os.path.exists(ARCHIVE_ROOT):
#             os.makedirs(ARCHIVE_ROOT)

#         # Move the file
#         file_name = os.path.basename(file_path)
#         archive_path = os.path.join(ARCHIVE_ROOT, file_name)
#         shutil.move(file_path, archive_path)
#         print(f"✔ File moved to archive: {file_name}")
#     except Exception as e:
#         print(f"❌ Failed to move file {file_path} to archive: {str(e)}")
def move_to_archive(file_path: str, category: str):
    """
    Move file to archive/<category>/ while preserving filename
    """

    try:
        category_archive_path = os.path.join(ARCHIVE_ROOT, category)

        # Ensure category archive folder exists
        os.makedirs(category_archive_path, exist_ok=True)

        file_name = os.path.basename(file_path)
        archive_path = os.path.join(category_archive_path, file_name)

        # Avoid overwrite if already archived
        if os.path.exists(archive_path):
            print(f"⚠️ Already archived: {archive_path}")
            return

        shutil.move(file_path, archive_path)
        print(f"✔ File archived → {category}/{file_name}")

    except Exception as e:
        print(f"❌ Archive failed for {file_path}: {str(e)}")

def run():
    for folder in os.listdir(CLASSIFIED_ROOT):
        folder_path = os.path.join(CLASSIFIED_ROOT, folder)
        print(folder_path)
        if os.path.isdir(folder_path):
            print(f"\nProcessing folder: {folder}")
            process_folder(folder_path, folder)

    print("\n✅ V2 Similarity + Merging Completed")

if __name__ == "__main__":
    run()
