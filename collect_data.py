from pathlib import Path
import re

PDF_DIR = Path("legal_docs/land")

def get_law_base_name(filename):
    return re.sub(r'_\d{4}.*$', '', filename.stem)

def validate_pdfs():
    pdfs = list(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        raise RuntimeError("No PDF files found")

    laws = {}
    for pdf in pdfs:
        law = get_law_base_name(pdf)
        laws.setdefault(law, []).append(pdf.name)

    print(" Laws detected:")
    for law, files in laws.items():
        print(f" - {law}: {files}")

if __name__ == "__main__":
    validate_pdfs()
