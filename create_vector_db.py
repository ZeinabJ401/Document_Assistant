import json
import faiss
import numpy as np
import pickle
import config
from sentence_transformers import SentenceTransformer
from pathlib import Path

def generate_context_string(chunk):
    # Check for Act/Bill fields
    if "act_id" in chunk:
        law = chunk.get('law', 'Unknown Law')
        sec = chunk.get('section', '')
        text = chunk.get('chunk_text', '')
        return f"LAW: {law} | SECTION: {sec} | TEXT: {text}"
    
    # Check for Case fields
    elif "doc_type" in chunk or "num" in chunk:
        court = "Supreme Court" if "supreme" in str(chunk.get('doc_type', '')).lower() else "Court of Appeal"
        case_no = chunk.get('num', 'Unknown Case')
        judge = chunk.get('judgement_by', '')
        text = chunk.get('chunk_text', '')
        return f"COURT: {court} | CASE: {case_no} | JUDGE: {judge} | TEXT: {text}"
    
    # Fallback
    return f"TEXT: {chunk.get('chunk_text', '')}"

def create_db():
    print("--- BUILDING VECTOR DB ---")
    
    all_chunks = []
    
    # Recursively find ALL .json files in data/chunks/ and its subfolders
    print(f"Scanning {config.CHUNKS_DIR}...")
    json_files = list(config.CHUNKS_DIR.rglob("*.json"))
    
    if not json_files:
        print("No chunk files found.")
        return

    for jf in json_files:
        try:
            with open(jf, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    all_chunks.extend(data)
        except Exception as e:
            print(f"Skipping {jf.name}: {e}")

    print(f"Loaded {len(all_chunks)} chunks.")
    if not all_chunks: return

    # Generate Embeddings
    print("Preparing context strings...")
    texts = [generate_context_string(c) for c in all_chunks]
    
    print(f"Loading Model {config.EMBEDDING_MODEL}...")
    model = SentenceTransformer(config.EMBEDDING_MODEL)
    
    print("Encoding...")
    embeddings = model.encode(texts, show_progress_bar=True)

    # Build FAISS
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(np.array(embeddings))

    # Save
    index_path = config.DB_DIR / "faiss_index.bin"
    meta_path = config.DB_DIR / "metadata.pkl"
    
    faiss.write_index(index, str(index_path))
    with open(meta_path, 'wb') as f:
        pickle.dump(all_chunks, f)
        
    print(f"DB Saved to {config.DB_DIR}")

if __name__ == "__main__":
    create_db()