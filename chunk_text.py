import re
import json
from pathlib import Path
from collections import defaultdict

TEXT_DIR = Path("extracted_text")
OUT_DIR = Path("data/chunks")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def get_law_name(file):
    return re.sub(r'_\d{4}.*$', '', file.stem)

def get_year(file):
    match = re.search(r'_(\d{4})', file.stem)
    return int(match.group(1)) if match else 0

def split_by_section(text):
    sections = re.split(r'\n(?=Section\s+\d+)', text)
    return {
        extract_section_no(s): s.strip()
        for s in sections
        if extract_section_no(s)
    }

def extract_section_no(text):
    m = re.search(r'Section\s+(\d+)', text)
    return m.group(1) if m else None

def chunk_text(text, max_words=700):
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_words - 100):
        chunks.append(" ".join(words[i:i + max_words]))
    return chunks

if __name__ == "__main__":
    print("TEXT_DIR:", TEXT_DIR.resolve())
    print("Files found:", list(TEXT_DIR.glob("*")))

    law_files = defaultdict(list)

    for file in TEXT_DIR.glob("*_raw.txt"):
        law_files[get_law_name(file)].append(file)

    for law, files in law_files.items():
        files.sort(key=get_year) 
        final_sections = {}

        for f in files:
            text = f.read_text(encoding="utf-8")
            sections = split_by_section(text)
            final_sections.update(sections)  

        chunks = []
        for sec_no, sec_text in final_sections.items():
            for chunk in chunk_text(sec_text):
                chunks.append({
                    "law": law.replace("_", " ").title(),
                    "section": f"Section {sec_no}",
                    "source": f.name.replace("_raw.txt", ".pdf"),
                    "text": chunk
                })

        out = OUT_DIR / f"{law}_chunks.json"
        out.write_text(json.dumps(chunks, indent=2), encoding="utf-8")
        print(f" Created chunks for {law}")
