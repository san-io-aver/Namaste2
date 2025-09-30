
import os
import time
import requests
import json
import re
import string
from unidecode import unidecode
import numpy as np
from sentence_transformers import SentenceTransformer, util as st_util
from rapidfuzz import fuzz
from pathlib import Path
import pandas as pd
from typing import List, Dict, Any, Optional
 
# FastAPI imports
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
 
# -------------------------
# Configuration & Tuning Knobs
# -------------------------
# --- Model Configuration ---
SAPBERT_MODEL = os.getenv("SAPBERT_MODEL", "cambridgeltl/SapBERT-from-PubMedBERT-fulltext")
FALLBACK_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
 
# --- ICD API Credentials (Loaded from Environment Variables) ---
ICD_CLIENT_ID = os.getenv("ICD_CLIENT_ID", "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802")
ICD_CLIENT_SECRET = os.getenv("ICD_CLIENT_SECRET", "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY=")
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"
TOKEN_ENDPOINT = "https://icdaccessmanagement.who.int/connect/token"
 
# --- NAMASTE File Path ---
NAMASTE_JSON_PATH = Path(__file__).parent.parent / "NAMASTE FILES" / "namaste_preprocessed.json"
# --- Search & Scoring Parameters ---
ICD_SEARCH_LIMIT = 50
TOP_K = 3
FUZZY_BOOST_WEIGHT = 0.05
CSV_SEARCH_TOP_N = 3
CSV_SEARCH_THRESHOLD = 70
DEBUG = True
 
# -------------------------
# Pydantic Model for Request Body
# -------------------------
class MappingRequest(BaseModel):
    query: str
 
# -------------------------
# FastAPI App Initialization
# -------------------------
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://localhost:5173", "http://localhost:3000", "http://192.168.1.6:8080/", ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
 
# -------------------------
# Model & Data Loading (at Startup)
# -------------------------
def load_model(model_name: str, fallback_name: str) -> SentenceTransformer:
    print(f"Loading model '{model_name}'...")
    try:
        return SentenceTransformer(model_name)
    except Exception as e:
        print(f"Warning: Failed to load '{model_name}': {e}. Falling back to '{fallback_name}'.")
        return SentenceTransformer(fallback_name)
 
def load_namaste_json(path: Path) -> pd.DataFrame:
    """Loads and preprocesses the NAMASTE data from a JSON file, using original key names."""
    print(f"Loading NAMASTE JSON from '{path}'...")
    if not path.exists():
        print(f"FATAL ERROR: NAMASTE JSON not found at {path}. Search will be disabled.")
        return pd.DataFrame()
    
    df = pd.read_json(path)
    df.columns = df.columns.str.lower().str.replace(" ", "_")
    
    # Ensure all required columns from the JSON exist
    # NOTE: We are now using 'ayush_term' directly
    for col in ['ayush_term', 'ayush_code', 'long_definition', 'keywords']:
        if col not in df.columns:
            if col == 'keywords':
                 df[col] = [[] for _ in range(len(df))]
            else:
                df[col] = ''
 
    # Sanitize data types and strip whitespace using the original column name
    df['ayush_term'] = df['ayush_term'].fillna('').astype(str)
    df['ayush_code'] = df['ayush_code'].fillna('').astype(str).str.strip()
    df['long_definition'] = df['long_definition'].fillna('').astype(str)
    df['keywords'] = df['keywords'].apply(lambda x: x if isinstance(x, list) else [])
 
    print(f"Loaded {len(df)} rows from NAMASTE JSON.")
    return df
model = load_model(SAPBERT_MODEL, FALLBACK_MODEL)
namaste_df = load_namaste_json(NAMASTE_JSON_PATH)
HTML_TAG_RE = re.compile(r"<.*?>")
 
# -------------------------
# Helper Functions
# -------------------------
 
def _convert_row_to_json_serializable(row: pd.Series) -> Dict[str, Any]:
    data = row.to_dict()
    cleaned_data = {}
    for key, value in data.items():
        # 1. Convert NumPy arrays (any shape) to list
        if isinstance(value, np.ndarray):
            cleaned_data[key] = value.tolist()
 
        # 2. Handle pandas/NumPy scalars properly
        elif isinstance(value, np.generic):
            cleaned_data[key] = value.item()
 
        # 3. Handle missing values (only if scalar, not array)
        elif value is None or (isinstance(value, float) and pd.isna(value)):
            cleaned_data[key] = None
 
        # 4. Normal Python types (list, str, int, etc.)
        else:
            cleaned_data[key] = value
 
    return cleaned_data
 
def autocomplete_fuzzy(query: str, df: pd.DataFrame, limit: int = 10, threshold: int = 60):
    """
    Fuzzy autocomplete for AYUSH/NAMASTE terms
    """
    if df.empty or not query:
        return []
 
    choices = df['ayush_term'].tolist()
    results = process.extract(query, choices, scorer=fuzz.WRatio, limit=limit)
    suggestions = [r[0] for r in results if r[1] >= threshold]
    return suggestions
 
def search_by_ayush_code(code: str, df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Performs a precise search for an AYUSH code by breaking down complex
    code strings into individual components and looking for an exact match.
    """
    if df.empty or 'ayush_code' not in df.columns:
        return None
 
    search_code_norm = code.strip().lower()
    if not search_code_norm:
        return None
 
    def get_code_parts(complex_code: str) -> List[str]:
        if not isinstance(complex_code, str):
            return []
        parts = re.split(r'[\s\(\),]+', complex_code)
        return [part.strip().lower() for part in parts if part.strip()]
 
    code_parts_series = df['ayush_code'].apply(get_code_parts)
    mask = code_parts_series.apply(lambda parts: search_code_norm in parts)
    match = df[mask]
    
    print(f"Code search for '{code}': Found {len(match)} precise match(es).")
    return match if not match.empty else None
 
def search_by_name_fuzzy(query: str, df: pd.DataFrame) -> pd.DataFrame:
    """Performs a fuzzy search on the 'ayush_term' column."""
    if df.empty or 'ayush_term' not in df.columns:
        return pd.DataFrame()
    scores = df['ayush_term'].apply(
        lambda name: fuzz.token_set_ratio(query.lower(), name.lower())
    )
    high_scoring_indices = scores[scores >= CSV_SEARCH_THRESHOLD].nlargest(CSV_SEARCH_TOP_N).index
    return df.loc[high_scoring_indices]
 
def enhance_query_from_rows(rows: pd.DataFrame) -> str:
    """Builds an enhanced search query, using 'ayush_term' and 'keywords'."""
    if rows.empty:
        return ""
    
    query_parts = []
    top_row = rows.iloc[0]
    
    query_parts.append(top_row.get('ayush_term', ''))
    query_parts.append(top_row.get('long_definition', ''))
    
    if 'keywords' in top_row and isinstance(top_row['keywords'], list):
        query_parts.append(" ".join(top_row['keywords']))
    
    for _, row in rows.iloc[1:].iterrows():
        query_parts.append(row.get('ayush_term', ''))
    
    return " ".join(part for part in query_parts if part and part != '-')
 
 
def get_icd_token() -> str:
    if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
        raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")
    payload = {"client_id": ICD_CLIENT_ID, "client_secret": ICD_CLIENT_SECRET, "scope": "icdapi_access", "grant_type": "client_credentials"}
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]
 
def search_icd_api(q: str, token: str) -> List[Dict[str, Any]]:
    url = f"{ICD_BASE_URL}/search"
    params = {"q": q, "flatResults": "true", "limit": ICD_SEARCH_LIMIT, "useFlexisearch": "true" , "chapterFilter": "26",}
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}", "Accept-Language": "en", "API-Version": "v2"}
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("destinationEntities", [])
 
def normalize_text(text: Any) -> str:
    if not isinstance(text, str): text = str(text)
    text = HTML_TAG_RE.sub(" ", text)
    text = unidecode(text).lower().strip()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text)
 
def _extract_and_normalize_icd_entity(entity: Dict[str, Any]) -> Dict[str, Any]:
    title_raw = entity.get("title", "")
    title_norm = normalize_text(title_raw)
    definition = normalize_text(entity.get("definition", ""))
    synonyms = [normalize_text(syn.get("label", "")) for syn in entity.get("synonym", [])]
    synonyms.extend(normalize_text(excl.get("label", "")) for excl in entity.get("exclusion", []))
    return {"icd_id": entity.get("theCode") or entity.get("code") or entity.get("id") or "", "title": title_raw, "title_norm": title_norm, "definition": definition, "synonyms": list(filter(None, set(synonyms))), "raw_entity": entity}
 
def score_icd_candidates_with_embeddings(query: str, candidates: List[Dict]) -> List[Dict]:
    if not query or not candidates: 
        return []
    query_norm = normalize_text(query)
    clean_candidates = [_extract_and_normalize_icd_entity(c) for c in candidates]
    candidate_texts = [
        " ".join([c['title_norm'], c['definition'], " ".join(c['synonyms'])]) 
        for c in clean_candidates
    ]
    
    query_emb = model.encode([query_norm], convert_to_numpy=True, show_progress_bar=False)
    cand_embs = model.encode(candidate_texts, convert_to_numpy=True, show_progress_bar=False)
    
    sims_tensor = st_util.cos_sim(query_emb, cand_embs)
    sims = sims_tensor.flatten().cpu().numpy()
 
    results = []
    for i, cand in enumerate(clean_candidates):
        if i >= len(sims):
            break
            
        sim = float(sims[i])  # ✅ force Python float
        fuzzy_ratio = fuzz.partial_ratio(query_norm, cand["title_norm"]) / 100.0
        fuzzy_boost = float(fuzzy_ratio * FUZZY_BOOST_WEIGHT)  # ✅ float
        final_score = float(sim + fuzzy_boost)  # ✅ float
        
        cand.update({
            "sim_score": sim,
            "fuzzy_boost": fuzzy_boost,
            "final_score": final_score
        })
        results.append(cand)
        if DEBUG:
            print(f"  [cand] id={cand['icd_id']} title='{cand['title_norm'][:60]}' "
                  f"sim={sim:.4f} fuzzy={fuzzy_ratio:.2f} final={final_score:.4f}")
            
    return sorted(results, key=lambda x: x["final_score"], reverse=True)[:TOP_K]
 
@app.post("/api/map-term")
async def map_term_endpoint(request: MappingRequest):
    user_query = request.query.strip()
    if not user_query:
        return {"error": "Query cannot be empty"}
 
    print(f"\nReceived user query: '{user_query}'")
   
 