import os
from config.settings import SUPPORTED_EXTENSIONS

def crawl_documents(root_dir):
    files = []
    for root, _, filenames in os.walk(root_dir):
        for file in filenames:
            if file.lower().endswith(SUPPORTED_EXTENSIONS):
                files.append(os.path.join(root, file))
    return files
