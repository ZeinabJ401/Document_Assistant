import os
import json
import hashlib
import re
from tqdm import tqdm
import config

# --- HELPER FUNCTIONS ---

def clean_text(text):
    if not text: return ""
    # Remove weird ASCII controls but keep newlines for structure detection
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Normalize multiple spaces to one, but preserve paragraph breaks
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()

def chunk_text_sliding(text, size, overlap):
    """Standard sliding window for massive blocks of text."""
    start = 0
    text_len = len(text)
    while start < text_len:
        end = min(start + size, text_len)
        yield text[start:end]
        start += (size - overlap)

# --- METADATA EXTRACTORS ---

def extract_metadata_from_cases(text):
    """Fallback scraping for missing metadata in Judgements."""
    meta = {}
    party_match = re.search(r'([A-Z][A-Za-z\s\.]+?)\s+(?:Vs\.?|Versus)\s+([A-Z][A-Za-z\s\.]+)', text[:2000], re.MULTILINE)
    if party_match:
        meta['parties'] = f"{party_match.group(1).strip()} Vs {party_match.group(2).strip()}"
    
    judge_match = re.search(r'(?:Before|Judge)\s*[:\-]?\s*([A-Za-z\.\s,]+)', text[:2000], re.IGNORECASE)
    if judge_match:
        meta['judgement_by'] = judge_match.group(1).strip()
    return meta

def extract_act_metadata(text, filename):
    """Heuristics to fill Act/Bill specific fields based on filename and content."""
    base_name = os.path.splitext(filename)[0]
    
    meta = {
        "act_id": base_name,
        "act_description": "",
        "act_year": None,
        "act_sub_num": "Unknown",
        "act_date": "1970-01-01", # Default fallback
        "act_type": "Act",
        "act_source_url": "", # Local file, no URL
        "law": base_name.replace("_", " "),
        "section": "Unknown"
    }
    
    # 1. Detect Year
    year_match = re.search(r'\b(19|20)\d{2}\b', filename)
    if year_match: 
        meta['act_year'] = int(year_match.group(0))
        meta['act_date'] = f"{year_match.group(0)}-01-01" # Approx date

    # 2. Detect Act Number
    num_match = re.search(r'(?:No|Num|Number)[_\s\.]?(\d+)', filename, re.IGNORECASE)
    if num_match: 
        meta['act_sub_num'] = num_match.group(1)

    # 3. Detect Type
    lower_name = filename.lower()
    if "amendment" in lower_name: meta['act_type'] = "Amendment"
    elif "bill" in lower_name: meta['act_type'] = "Bill"
    
    # 4. Extract Description from content
    desc_match = re.search(r'(?:AN ACT|A LAW|A BILL)\s+(?:TO|FOR)([\s\S]{10,300}?)(?:\n\n|\.|Enacted|Presented)', text, re.IGNORECASE)
    if desc_match:
        meta['act_description'] = re.sub(r'\s+', ' ', desc_match.group(0)).strip()
    else:
        # Fallback: First 200 chars
        meta['act_description'] = text[:200].strip().replace('\n', ' ')
        
    return meta

# --- SEMANTIC SPLITTER FOR ACTS ---

def semantic_legal_split(text, chunk_size, chunk_overlap):
    """
    Splits text based on Legal Sections (1., 2., 3. or Section 1).
    Returns list of tuples: [(SectionName, TextContent), ...]
    """
    # Matches: "12." at start of line OR "Section 12"
    # The lookahead (?=\s) ensures we don't match dates like 2023.05.01
    section_pattern = re.compile(r'\n\s*(?:Section\s+)?(\d+)\.\s+(?=[A-Z])')
    
    splits = []
    last_pos = 0
    current_section = "Preamble/Title"
    
    # Find all section headers
    for match in section_pattern.finditer(text):
        # Grab text from previous match up to this match
        content = text[last_pos:match.start()].strip()
        
        if content:
            splits.append((current_section, content))
            
        # Update trackers
        current_section = f"Section {match.group(1)}"
        last_pos = match.start() # Include the "12." in the next chunk
        
    # Append the final section
    if last_pos < len(text):
        splits.append((current_section, text[last_pos:].strip()))
        
    #  Handle chunks that are still too big
    final_chunks = []
    
    for sec_name, content in splits:
        if not content: continue
        
        # If section fits in chunk_size, keep it whole
        if len(content) <= chunk_size:
            final_chunks.append((sec_name, content))
        else:
            # If section is massive slide window it
            sub_idx = 0
            for sub_text in chunk_text_sliding(content, chunk_size, chunk_overlap):
                final_chunks.append((f"{sec_name} (Part {sub_idx+1})", sub_text))
                sub_idx += 1
                
    return final_chunks

# --- PROCESSING FUNCTIONS ---

def process_raw_sc_chunks():
    """Chunking  for Supreme Court """
    meta_path = config.RAW_JUDGEMENTS_DIR / "sc_docs.json"
    if not meta_path.exists(): return

    with open(meta_path, 'r') as f: docs = json.load(f)
    chunks = []

    for doc in tqdm(docs, desc="Chunking SC Raw"):
        doc_id = doc.get('doc_id')
        txt_path = config.EXT_RAW_SC / f"{doc_id}_raw.txt"
        
        if not txt_path.exists(): continue
        
        with open(txt_path, 'r', encoding='utf-8') as f:
            text = clean_text(f.read())
        
        if not text: continue
        scraped = extract_metadata_from_cases(text)
        
        for i, chunk_txt in enumerate(chunk_text_sliding(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)):
            chunk_id = f"{doc.get('date_str','nodate')}-SC-{doc_id}-{i:04d}"
            
            chunk_obj = {
                "doc_type": "lk_supreme_court_judgements",
                "doc_id": doc_id,
                "num": doc.get('doc_id') or doc.get('case_no', ''),
                "date_str": doc.get('date_str', '1970-01-01'),
                "description": doc.get('description', ''),
                "url_metadata": "https://supremecourt.lk/judgements/",
                "lang": "en",
                "url_pdf": doc.get('url_pdf', ''),
                "parties": doc.get('parties') or scraped.get('parties', ''),
                "judgement_by": doc.get('judgement_by') or scraped.get('judgement_by', ''),
                "chunk_id": chunk_id,
                "chunk_index": i,
                "language": "en",
                "md5": hashlib.md5(chunk_txt.encode()).hexdigest(),
                "chunk_size_bytes": len(chunk_txt.encode('utf-8')),
                "chunk_text": chunk_txt
            }
            chunks.append(chunk_obj)
            
    out_file = config.CHUNKS_RAW_JUDGEMENTS / "sc_cases_raw_chunk.json"
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(chunks, f, indent=4)

def process_raw_ca_chunks():
    """Chunking for Appeal Court"""
    meta_path = config.RAW_JUDGEMENTS_DIR / "ca_docs.json"
    if not meta_path.exists(): return

    with open(meta_path, 'r') as f: docs = json.load(f)
    chunks = []

    for doc in tqdm(docs, desc="Chunking CA Raw"):
        fname_key = doc.get('num') or doc.get('doc_id')
        if not fname_key: continue
        safe_name = str(fname_key).replace("/", "_").replace(" ", "_")
        txt_path = config.EXT_RAW_CA / f"{safe_name}_raw.txt"

        if not txt_path.exists(): continue
        
        with open(txt_path, 'r', encoding='utf-8') as f:
            text = clean_text(f.read())
            
        if not text: continue
        scraped = extract_metadata_from_cases(text)

        for i, chunk_txt in enumerate(chunk_text_sliding(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)):
            chunk_id = f"{doc.get('date_str','nodate')}-CA-{safe_name}-{i:04d}"
            
            chunk_obj = {
                "num": doc.get('num', ''),
                "date_str": doc.get('date_str', '1970-01-01'),
                "description": doc.get('description', ''),
                "url_pdf": doc.get('url_pdf', ''),
                "url_metadata": "https://courtofappeal.lk/",
                "parties": doc.get('parties') or scraped.get('parties', ''),
                "judgement_by": doc.get('judgement_by') or scraped.get('judgement_by', ''),
                "keywords": doc.get('keywords', ''),
                "legistation": doc.get('legislation', ''),
                "chunk_id": chunk_id,
                "chunk_index": i,
                "language": "en",
                "md5": hashlib.md5(chunk_txt.encode()).hexdigest(),
                "chunk_size_bytes": len(chunk_txt.encode('utf-8')),
                "chunk_text": chunk_txt
            }
            chunks.append(chunk_obj)

    out_file = config.CHUNKS_RAW_JUDGEMENTS / "ca_cases_raw_chunk.json"
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(chunks, f, indent=4)

def process_structured_legal_docs(source_dir, output_dir, doc_cat):
    """
    Structured Chunking for Acts, Bills, Amendments.
    """
    if not source_dir.exists(): return
    
    print(f"Chunking {doc_cat}...")
    
    for txt_file in source_dir.glob("*.txt"):
        # Read file but preserve newlines for regex detection
        with open(txt_file, 'r', encoding='utf-8') as f:
            raw_text = f.read()
            
        if not raw_text: continue
        
        # Extract Metadata
        meta = extract_act_metadata(raw_text, txt_file.name)
        
        # Semantic Splitting ( Section Name + Content)
        semantic_chunks = semantic_legal_split(raw_text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
        
        chunks = []
        
        for i, (section_name, content) in enumerate(semantic_chunks):
            
            # Clean the content now that structure is captured
            clean_content = clean_text(content)
            
            chunk_obj = {
                "act_id": meta['act_id'],
                "act_description": meta['act_description'],
                "act_year": meta['act_year'],
                "act_sub_num": meta['act_sub_num'],
                "act_date": meta['act_date'],
                "act_type": meta['act_type'],
                "act_source_url": meta['act_source_url'],
                "law": meta['law'],
                "section": section_name, # Key improvement: Actual Section Number
                "chunk_id": f"{meta['act_id']}-{i:04d}",
                "chunk_index": i,
                "language": "en",
                "md5": hashlib.md5(clean_content.encode()).hexdigest(),
                "chunk_size_bytes": len(clean_content.encode('utf-8')),
                "chunk_text": clean_content
            }
            chunks.append(chunk_obj)
            
        # Save one JSON per Document
        out_json = output_dir / f"{txt_file.stem}_chunks.json"
        with open(out_json, 'w', encoding='utf-8') as f:
            json.dump(chunks, f, indent=4)

if __name__ == "__main__":
    #  Process Raw Judgements (SC & CA) 
    process_raw_sc_chunks()
    process_raw_ca_chunks()
    
    # Process Acts, Bills, Amendments 
    process_structured_legal_docs(config.EXT_ACTS, config.CHUNKS_ACTS, "Acts")
    process_structured_legal_docs(config.EXT_BILLS, config.CHUNKS_BILLS, "Bills")
    process_structured_legal_docs(config.EXT_AMENDMENTS, config.CHUNKS_AMENDMENTS, "Amendments")
    
    # Process Cases & Judgements (Structured)
    process_structured_legal_docs(config.EXT_FS_SC, config.CHUNKS_FS_SC, "SC local")
    process_structured_legal_docs(config.EXT_FS_CA, config.CHUNKS_FS_CA, "CA local")

    print("\nAll Chunking Complete.")