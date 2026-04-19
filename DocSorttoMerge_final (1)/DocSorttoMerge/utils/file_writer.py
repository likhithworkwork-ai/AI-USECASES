import os

def write_merged_file(folder_path, master_id, merged_text):
    """
    Writes merged content to disk and returns file path
    """
    filename = f"{master_id}_MERGED.txt"
    file_path = os.path.join(folder_path, filename)

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(merged_text)

    return file_path
