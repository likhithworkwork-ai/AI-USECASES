from docx import Document
from pypdf import PdfReader

def load_docx(path):
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

def load_pdf(path):
    reader = PdfReader(path)
    text = []
    for page in reader.pages:
        try:
            text.append(page.extract_text() or "")
        except:
            pass
    return "\n".join(text)

def load_file(path):
    if path.lower().endswith(".docx"):
        return load_docx(path)
    if path.lower().endswith(".pdf"):
        return load_pdf(path)
    raise ValueError(f"Unsupported file: {path}")
