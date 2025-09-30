import os
import pandas as pd
import requests
import torch
from sentence_transformers import SentenceTransformer, util

# -----------------
# Config
# -----------------
CSV_PATH = "namaste_terms.csv"
API_URL = "https://id.who.int/icd/release/11/mms/search"
MAX_RESULTS = 5  # top results to return

# -----------------
# Load CSV
# -----------------
df = pd.read_csv(CSV_PATH)

# -----------------
# Load SapBERT
# -----------------
device = "cuda" if torch.cuda.is_available() else "cpu"
sapbert = SentenceTransformer("cambridgeltl/SapBERT-from-PubMedBERT-fulltext").to(device)

# Precompute embeddings of all English names for fallback
english_names = df["name_english"].dropna().astype(str).tolist()
english_embeds = sapbert.encode(english_names, convert_to_tensor=True, device=device)

# -----------------
# TM2 API call
# -----------------
def call_tm2(term):
    headers = {"Accept": "application/json", "API-Version": "v2"}
    params = {"q": term, "flatResults": "true", "chapterFilter": "26"}  # restrict to TM2
    try:
        r = requests.get(API_URL, headers=headers, params=params, timeout=10)
        if r.status_code == 200:
            return r.json().get("destinationEntities", [])
    except Exception as e:
        print("TM2 error:", e)
    return []

# -----------------
# Main pipeline
# -----------------
def search_pipeline(query):
    results = []

    # --- Step 1: Linear search in CSV ---
    row = df[df["namc_term"].str.contains(query, case=False, na=False) |
             df["name_english"].str.contains(query, case=False, na=False)]
    
    if not row.empty:
        english_name = row.iloc[0]["name_english"]
        print(f"Found in CSV → English name: {english_name}")

        # Call TM2 API directly
        tm2_matches = call_tm2(english_name)
        for ent in tm2_matches:
            results.append({
                "source": "TM2 direct",
                "query": query,
                "english_name": english_name,
                "tm2_code": ent.get("id"),
                "tm2_title": ent.get("title", {}).get("@value", "")
            })

    # --- Step 2: SapBERT similarity search ---
    print("Running SapBERT fallback...")
    query_emb = sapbert.encode(query, convert_to_tensor=True, device=device)
    scores = util.cos_sim(query_emb, english_embeds)[0]
    top_idx = torch.topk(scores, k=MAX_RESULTS).indices.cpu().numpy()

    for i in top_idx:
        cand = english_names[i]
        cand_results = call_tm2(cand)
        for ent in cand_results:
            results.append({
                "source": "SapBERT fallback",
                "query": query,
                "english_name": cand,
                "tm2_code": ent.get("id"),
                "tm2_title": ent.get("title", {}).get("@value", ""),
                "similarity": float(scores[i])
            })

    # --- Deduplicate & rank ---
    seen = set()
    final_results = []
    for r in results:
        key = (r["tm2_code"], r["tm2_title"])
        if key not in seen:
            seen.add(key)
            final_results.append(r)

    # Sort by similarity if available, else keep insertion order
    final_results.sort(key=lambda x: x.get("similarity", 1.0), reverse=True)

    return final_results[:MAX_RESULTS]

# -----------------
# Run Example
# -----------------
if __name__ == "__main__":
    query = input("Enter Ayurvedic term: ")
    matches = search_pipeline(query)

    if matches:
        print("\nTop matches:")
        for i, m in enumerate(matches, 1):
            print(f"{i}. [{m['source']}] {m['english_name']} → {m['tm2_title']} ({m['tm2_code']})")
    else:
        print("No matches found.")
