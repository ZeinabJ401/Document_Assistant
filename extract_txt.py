import json
import os
import requests
import pdfplumber
import pytesseract
import logging
from tqdm import tqdm
from PIL import Image
import config

logging.getLogger("pdfminer").setLevel(logging.ERROR)

def download_pdf(url, path):
    if os.path.exists(path): return True 
    if not url or url == "nan" or url == "": return False
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, stream=True, timeout=30)
        if r.status_code == 200:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                for chunk in r.iter_content(1024):
                    f.write(chunk)
            return True
    except Exception as e:
        pass # Silently fail for dead links
    return False

def extract_text_smart(pdf_path, txt_path):
    if os.path.exists(txt_path): return

    full_text_list = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                # OCR Fallback
                if not text or len(text.strip()) < 50:
                    try:
                        im = page.to_image(resolution=300).original
                        text = pytesseract.image_to_string(im)
                    except: text = ""
                if text: full_text_list.append(text)

        final_text = "\n\n".join(full_text_list)
        os.makedirs(os.path.dirname(txt_path), exist_ok=True)
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(final_text)
    except Exception as e:
        print(f"Error extraction {pdf_path}: {e}")

def process_raw_judgements():
    """Downloads and extracts PDFs from the Filtered JSONs."""
    print("--- Processing Raw Judgements (Downloads) ---")
    
    #  Supreme Court
    sc_meta_path = config.RAW_JUDGEMENTS_DIR / "sc_docs.json"
    if sc_meta_path.exists():
        with open(sc_meta_path, 'r') as f: sc_data = json.load(f)
        
        # Temparary download folder for raw PDFs
        pdf_temp = config.DATA_DIR / "temp_pdfs" / "sc"
        
        for doc in tqdm(sc_data, desc="SC Raw"):
            url = doc.get('url_pdf')
            doc_id = doc.get('doc_id')
            if not url or not doc_id: continue
            
            pdf_path = pdf_temp / f"{doc_id}.pdf"
            txt_path = config.EXT_RAW_SC / f"{doc_id}_raw.txt"
            
            if download_pdf(url, pdf_path):
                extract_text_smart(pdf_path, txt_path)

    # court of Appeal
    ca_meta_path = config.RAW_JUDGEMENTS_DIR / "ca_docs.json"
    if ca_meta_path.exists():
        with open(ca_meta_path, 'r') as f: ca_data = json.load(f)
        
        pdf_temp = config.DATA_DIR / "temp_pdfs" / "ca"
        
        for doc in tqdm(ca_data, desc="CA Raw"):
            url = doc.get('url_pdf')
            # Use 'num' or 'doc_id' as filename key
            fname_key = doc.get('num') or doc.get('doc_id')
            if not url or not fname_key: continue
            
            # Sanitize filename
            safe_name = str(fname_key).replace("/", "_").replace(" ", "_")
            pdf_path = pdf_temp / f"{safe_name}.pdf"
            txt_path = config.EXT_RAW_CA / f"{safe_name}_raw.txt"
            
            if download_pdf(url, pdf_path):
                extract_text_smart(pdf_path, txt_path)

def process_local_legal_docs():
    """Walks through legal_docs/land and extracts Acts, Bills, Amendments."""
    print("--- Processing Local Legal Docs ---")
    
    # Map Source Folders to Extraction Folders
    folder_map = {
        config.PDF_ACTS: config.EXT_ACTS,
        config.PDF_BILLS: config.EXT_BILLS,
        config.PDF_AMENDMENTS: config.EXT_AMENDMENTS,
        config.PDF_FS_CASES / "sc_cases": config.EXT_FS_SC,
        config.PDF_FS_CASES / "ca_cases": config.EXT_FS_CA
    }

    for src_dir, dest_dir in folder_map.items():
        if not src_dir.exists(): continue
        
        print(f"Scanning {src_dir.name}...")
        for root, _, files in os.walk(src_dir):
            for file in files:
                if file.lower().endswith(".pdf"):
                    pdf_path = os.path.join(root, file)
                    base_name = os.path.splitext(file)[0]
                    txt_path = dest_dir / f"{base_name}.txt"
                    
                    extract_text_smart(pdf_path, txt_path)

if __name__ == "__main__":
    process_raw_judgements()
    process_local_legal_docs()
    print("\nExtraction Complete.")