import pdfplumber
import pytesseract
from PIL import Image
from pathlib import Path
import sys

# --- CONFIGURATION ---
# If on Windows, you might need to point to the tesseract.exe file explicitly:
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

PDF_DIR = Path("legal_docs/land")
OUT_DIR = Path("extracted_text")
OUT_DIR.mkdir(exist_ok=True)

def extract_text_with_ocr(pdf_path):
    full_text = ""
    
    print(f"Opening {pdf_path.name}...")
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                # 1. Try to extract digital text
                text = page.extract_text()
                
                # 2. If text is empty or too short (scanned page), use OCR
                if not text or len(text.strip()) < 50:
                    print(f"  [Page {i+1}] No digital text found. Running OCR...")
                    
                    # Convert page to image (300 DPI is best for OCR)
                    # pdfplumber uses 'Pillow' under the hood
                    im = page.to_image(resolution=300)
                    
                    # Convert to string using Tesseract
                    # .original gives us the actual PIL Image object
                    text = pytesseract.image_to_string(im.original)
                
                if text:
                    full_text += f"\n\n--- Page {i+1} ---\n{text}"
                    
    except Exception as e:
        print(f"Error processing {pdf_path.name}: {e}")
        return None

    return full_text

if __name__ == "__main__":
    if not PDF_DIR.exists():
        print(f"Error: Directory '{PDF_DIR}' not found.")
        sys.exit(1)

    pdf_files = list(PDF_DIR.glob("*.pdf"))
    print(f"Found {len(pdf_files)} PDFs to process.")

    for pdf in pdf_files:
        raw_text = extract_text_with_ocr(pdf)
        
        if raw_text:
            out_file = OUT_DIR / f"{pdf.stem}_raw.txt"
            out_file.write_text(raw_text, encoding="utf-8")
            print(f" Saved: {out_file.name}")
        else:
            print(f"  Skipped (No text found): {pdf.name}")