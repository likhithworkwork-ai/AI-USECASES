import os
from vectorstore.chroma_client import add_document
from ingestion.crawler import crawl_documents
from ingestion.extractor import extract_text
from classification.mistral_classifier import classify_document
from classification.summarizer import summarize_document
from utils.id_generator import generate_source_id
from utils.text_utils import clean_category_name
from config.settings import ROOT_DIRECTORY

# Root classification folder path
CLASSIFICATION_ROOT = "C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/output/classified_docs"  

def load_categories():
    with open("config/categories.txt", "r", encoding="utf-8") as f:
        return [c.strip() for c in f if c.strip()]

def create_classified_folder(category):
    # Create the "classified_docs" folder if it doesn't exist
    if not os.path.exists(CLASSIFICATION_ROOT):
        os.makedirs(CLASSIFICATION_ROOT)

    # Create a subfolder for each category inside "classified_docs"
    folder_path = os.path.join(CLASSIFICATION_ROOT, category)
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
    return folder_path

def run():
    categories = load_categories()
    files = crawl_documents(ROOT_DIRECTORY)

    print(f"Found {len(files)} documents")

    for file in files:
        print(f"\nProcessing: {file}")

        # Extract text from the document
        text = extract_text(file)

        # Classify the document
        if len(text.strip()) < 100:
            category = "Other"
            summary = text[:500]
        else:
            category = classify_document(text, categories)
            category = clean_category_name(category)
            summary = summarize_document(text)

        if category not in categories:
            category = "Other"

        # Create the classified folder if it doesn't exist
        classified_folder = create_classified_folder(category)

        # Move the document to the classified folder (inside its category)
        target_path = os.path.join(classified_folder, os.path.basename(file))
        os.rename(file, target_path)

        # Generate a unique source ID for the document
        source_id = generate_source_id()

        # Store metadata including the classification folder path
        metadata = {
            "category": category,
            "source_id": source_id,
            "doc_name": os.path.basename(file),
            "doc_path": target_path,  # Store the new path of the document
            "classified_folder": classified_folder,  # Store the folder name
            "type": "source"
        }

        # Store the document in ChromaDB
        add_document(source_id, summary, metadata)

        print(f"✔ Stored | Category: {category} | ID: {source_id} | Path: {target_path}")

    print("\n✅ V1 Pipeline Completed")

if __name__ == "__main__":
    run()
