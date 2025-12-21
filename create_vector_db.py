import json
import pickle
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from pathlib import Path

# --- Configuration ---
# Input: Where  JSON chunk files are located
CHUNKS_DIR = Path("data/chunks")

# Output: Where the database will be saved
DB_DIR = Path("data/db")
DB_DIR.mkdir(parents=True, exist_ok=True) # Create folder if it doesn't exist

INDEX_FILE = DB_DIR / "faiss_index.bin"
META_FILE = DB_DIR / "chunk_metadata.pkl"

def create_db():
    # 1. Gather all chunks from all JSON files in data/chunks
    all_chunks = []
    
    # Check if directory exists
    if not CHUNKS_DIR.exists():
        print(f"Error: Directory '{CHUNKS_DIR}' not found. Run chunk_text.py first.")
        return

    # Find all files ending in _chunks.json
    json_files = list(CHUNKS_DIR.glob("*_chunks.json"))
    
    if not json_files:
        print(f"Error: No JSON files found in {CHUNKS_DIR}.")
        return

    print(f"Found {len(json_files)} chunk files. Loading data...")

    # Loop through files and combine them
    for json_file in json_files:
        print(f" -> Reading {json_file.name}...")
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                file_data = json.load(f)
                all_chunks.extend(file_data)
        except Exception as e:
            print(f"Skipping {json_file.name} due to error: {e}")

    print(f"Total chunks collected: {len(all_chunks)}")

    if not all_chunks:
        print("No valid chunks found to process.")
        return

    # 2. Extract text for embedding
    #  combine Law Name + Section + Text to give the AI better context
    texts = [f"{c['law']} {c['section']}: {c['text']}" for c in all_chunks]

    # 3. Load the AI Model
    print("Loading AI model (all-MiniLM-L6-v2)...")
    model = SentenceTransformer('all-MiniLM-L6-v2')

    # 4. Create Embeddings (Vectors)
    print("Generating vectors (this may take a moment)...")
    embeddings = model.encode(texts, show_progress_bar=True)

    # 5. Create FAISS Index (The Database)
    print("Building Vector Index...")
    dimension = embeddings.shape[1]  # 384 dimensions
    index = faiss.IndexFlatL2(dimension)
    
    # Add vectors to the index
    index.add(np.array(embeddings))

    # 6. Save Everything
    print(f"Saving database to {DB_DIR}...")
    
    # Save the mathematical index
    faiss.write_index(index, str(INDEX_FILE))
    
    # Save the readable text (metadata)
    with open(META_FILE, "wb") as f:
        pickle.dump(all_chunks, f)
        
    print("SUCCESS! Database built.")
    print(f" - Index saved: {INDEX_FILE}")
    print(f" - Metadata saved: {META_FILE}")

if __name__ == "__main__":
    create_db()