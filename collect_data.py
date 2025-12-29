import requests
import pandas as pd
import json
import os
import io
import config
from tqdm import tqdm

# --- Configuration ---
SC_TSV_URL = "https://raw.githubusercontent.com/nuuuwan/lk_supreme_court_judgements/refs/heads/data/data/lk_supreme_court_judgements/docs_all.tsv"
CA_JSON_URL = "https://raw.githubusercontent.com/nuuuwan/lk_appeal_court_judgements/refs/heads/data/docs.json"

def clean_record(record):
    """
    Recursively remove NaN, None, and float('nan') from a dictionary.
    Replaces them with empty strings or default values.
    """
    cleaned = {}
    for k, v in record.items():
        if pd.isna(v) or v is None:
            cleaned[k] = ""
        else:
            cleaned[k] = str(v).strip()
    return cleaned

def is_partition_related(record):
    """Checks if the record metadata contains partition keywords."""
    # Combine relevant fields for searching
    search_text = (
        str(record.get('case_no', '')) + " " +
        str(record.get('doc_id', '')) + " " +
        str(record.get('description', '')) + " " +
        str(record.get('parties', '')) + " " +
        str(record.get('keywords', ''))
    ).lower()

    for kw in config.PARTITION_KEYWORDS:
        if kw in search_text:
            return True
    return False

def fetch_and_filter_data():
    print("--- STARTING DATA COLLECTION ---")

    # 1. SUPREME COURT (TSV)
    print("Fetching Supreme Court data...")
    try:
        r_sc = requests.get(SC_TSV_URL)
        r_sc.raise_for_status()
        
        # Parse TSV
        df = pd.read_csv(io.StringIO(r_sc.text), sep='\t')
        all_sc = df.to_dict(orient='records')
        
        # Filter & Clean
        filtered_sc = []
        for rec in tqdm(all_sc, desc="Filtering SC"):
            clean_rec = clean_record(rec)
            if is_partition_related(clean_rec):
                filtered_sc.append(clean_rec)
        
        # Save SC
        out_sc = config.RAW_JUDGEMENTS_DIR / "sc_docs.json"
        with open(out_sc, 'w', encoding='utf-8') as f:
            json.dump(filtered_sc, f, indent=4)
        print(f"Saved {len(filtered_sc)} Partition-related SC cases to {out_sc}")

    except Exception as e:
        print(f"Error processing SC data: {e}")

    # 2. COURT OF APPEAL (JSON)
    print("\nFetching Court of Appeal data...")
    try:
        r_ca = requests.get(CA_JSON_URL)
        r_ca.raise_for_status()
        
        all_ca = r_ca.json()
        
        # Filter & Clean
        filtered_ca = []
        for rec in tqdm(all_ca, desc="Filtering CA"):
            clean_rec = clean_record(rec)
            if is_partition_related(clean_rec):
                filtered_ca.append(clean_rec)
                
        # Save CA
        out_ca = config.RAW_JUDGEMENTS_DIR / "ca_docs.json"
        with open(out_ca, 'w', encoding='utf-8') as f:
            json.dump(filtered_ca, f, indent=4)
        print(f"Saved {len(filtered_ca)} Partition-related CA cases to {out_ca}")

    except Exception as e:
        print(f"Error processing CA data: {e}")

if __name__ == "__main__":
    fetch_and_filter_data()
    print("\nData collection complete.")