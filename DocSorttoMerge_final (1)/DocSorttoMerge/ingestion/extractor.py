from PyPDF2 import PdfReader
from docx import Document
from pptx import Presentation

def extract_text(file_path):
    try:
        if file_path.endswith(".pdf"):
            reader = PdfReader(file_path)
            return " ".join(page.extract_text() or "" for page in reader.pages)

        elif file_path.endswith(".docx"):
            doc = Document(file_path)
            return " ".join(p.text for p in doc.paragraphs)

        elif file_path.endswith(".pptx"):
            prs = Presentation(file_path)
            text = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text.append(shape.text)
            return " ".join(text)

        elif file_path.endswith(".txt"):
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
    except Exception:
        return ""
