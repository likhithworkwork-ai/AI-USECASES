import pandas as pd
import os

def generate_excel_report(folder_name, doc_names, similarity_matrix, output_dir="C:/Users/Likhith/Documents/AI_Usecases/DocSorttoMerge_final (1)/DocSorttoMerge/output"):
    os.makedirs(output_dir, exist_ok=True)

    df = pd.DataFrame(
        similarity_matrix,
        index=doc_names,
        columns=doc_names
    )

    file_path = os.path.join(output_dir, f"{folder_name}_similarity.xlsx")
    df.to_excel(file_path)

    return file_path
