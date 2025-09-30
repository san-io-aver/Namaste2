# server2.py

import os
import time
import requests
import json
import re
import string
from unidecode import unidecode
import numpy as np
from sentence_transformers import SentenceTransformer, util as st_util, CrossEncoder
from rapidfuzz import fuzz
from pathlib import Path
import pandas as pd

# FastAPI imports
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# -------------------------
# Configuration
# -------------------------
SAPBERT_MODEL = os.getenv("SAPBERT_MODEL", "cambridgeltl/SapBERT-from-PubMedBERT-fulltext")
FALLBACK_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CROSS_ENCODER_MODEL = os.getenv("CROSS_ENCODER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

ICD_SEARCH_LIMIT = 50
TOP_K = 3
FUZZY_BOOST_WEIGHT = 0.05
DEBUG = True

ICD_CLIENT_ID = "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802"
ICD_CLIENT_SECRET = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='

NAMASTE_JSON_PATH = Path(__file__).parent.parent / "NAMASTE FILES" / "namaste_preprocessed.json"

ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"
TOKEN_ENDPOINT = "https://icdaccessmanagement.who.int/connect/token"

# NAMASTE search knobs
CSV_SEARCH_TOP_N = 3
CSV_SEARCH_THRESHOLD = 70
CSV_SEARCH_CANDIDATES = 20

# -------------------------
# Pydantic Model
# -------------------------
class MappingRequest(BaseModel):
    query: str

# -------------------------
# FastAPI setup
# -------------------------
app = FastAPI()
origins = ["http://localhost:8080", "http://localhost:5173", "http://localhost:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------
# Model loading
# -------------------------
def sigmoid(x):
    return 1 / (1 + np.exp(-x))
def load_model():
    print(f"Loading model '{SAPBERT_MODEL}'...")
    try:
        return SentenceTransformer(SAPBERT_MODEL)
    except Exception as e:
        print(f"Warning: SapBERT failed ({e}), falling back to {FALLBACK_MODEL}")
        return SentenceTransformer(FALLBACK_MODEL)

model = load_model()

print(f"Loading cross-encoder '{CROSS_ENCODER_MODEL}'...")
cross_encoder = CrossEncoder(CROSS_ENCODER_MODEL)

# -------------------------
# Load NAMASTE
# -------------------------
def load_namaste_json(path):
    print(f"Loading NAMASTE JSON from '{path}'...")
    if not path.exists():
        raise SystemExit(f"FATAL ERROR: NAMASTE JSON not found at {path}.")
    df = pd.read_json(path)
    df.columns = df.columns.str.lower().str.replace(" ", "_")
    df['ayush_term'] = df['ayush_term'].fillna('')
    print(f"Loaded {len(df)} rows from NAMASTE JSON.")
    return df

namaste_df = load_namaste_json(NAMASTE_JSON_PATH)

# -------------------------
# NAMASTE Search
# -------------------------
def search_namaste_json(query: str, df: pd.DataFrame):
    if df.empty:
        return pd.DataFrame()

    scores = df['ayush_term'].apply(
        lambda name: fuzz.token_set_ratio(query.lower(), str(name).lower())
    )
    high_scoring_indices = scores[scores >= CSV_SEARCH_THRESHOLD].nlargest(CSV_SEARCH_CANDIDATES).index
    candidates = df.loc[high_scoring_indices].copy()

    if candidates.empty:
        print(f"[NAMASTE search] No fuzzy matches ≥{CSV_SEARCH_THRESHOLD}")
        return pd.DataFrame()

    try:
        query_emb = model.encode([query], convert_to_numpy=True, show_progress_bar=False)
        cand_texts = candidates['ayush_term'].astype(str).tolist()
        cand_embs = model.encode(cand_texts, convert_to_numpy=True, show_progress_bar=False)
        sims = st_util.cos_sim(query_emb, cand_embs)[0].cpu().numpy()
        candidates['sim_score'] = sims
        candidates = candidates.sort_values(by="sim_score", ascending=False)
    except Exception as e:
        print(f"[NAMASTE search] Embedding rerank failed: {e}")
        candidates['sim_score'] = 0.0

    top_rows = candidates.head(CSV_SEARCH_TOP_N)
    print(f"[NAMASTE search] Returning {len(top_rows)} rows")
    return top_rows

def enhance_query_from_rows(rows: pd.DataFrame, max_keywords=5, use_definition=True):
    if rows.empty:
        return ""
    query_parts = []
    top_row = rows.iloc[0]
    main_term = top_row.get('ayush_term', '')
    if main_term:
        query_parts.append(main_term)
    top_keywords = top_row.get('keywords', [])
    if isinstance(top_keywords, list):
        query_parts.extend(top_keywords[:max_keywords])
    if use_definition and 'long_definition' in top_row:
        definition = str(top_row['long_definition']).split(".")[0]
        if definition:
            query_parts.append(definition)
    for _, row in rows.iloc[1:].iterrows():
        kws = row.get('keywords', [])
        if isinstance(kws, list) and kws:
            query_parts.append(kws[0])
    unique_terms = list(dict.fromkeys(query_parts))
    print(f"[enhance_query] {unique_terms}")
    return " ".join(unique_terms)

# -------------------------
# ICD API
# -------------------------
def get_icd_token():
    payload = {
        "client_id": ICD_CLIENT_ID,
        "client_secret": ICD_CLIENT_SECRET,
        "scope": "icdapi_access",
        "grant_type": "client_credentials"
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json().get("access_token")

def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }

def search_icd_api(q, token, limit=ICD_SEARCH_LIMIT):
    url = f"{ICD_BASE_URL}/search"
    params = {
        "q": q,
        "flatResults": "true",
        "limit": limit,
        "useFlexisearch": "true",
        "medicalCodingMode": "true"
    }
    resp = requests.get(url, headers=make_headers(token), params=params, timeout=30)
    if resp.status_code != 200:
        print(f"[ICD search] HTTP {resp.status_code} for '{q[:60]}'")
        return []
    return resp.json().get("destinationEntities", []) or []

def query_icd_dual(term_only: str, enriched: str, token):
    results_term = search_icd_api(term_only, token)
    results_enriched = search_icd_api(enriched, token)
    seen, merged = set(), []
    for r in results_term + results_enriched:
        code = r.get("theCode") or r.get("code") or r.get("id")
        if code and code not in seen:
            merged.append(r)
            seen.add(code)
    print(f"[ICD dual] {len(merged)} unique candidates merged")
    return merged

# -------------------------
# Candidate Scoring
# -------------------------
HTML_TAG_RE = re.compile(r"<.*?>")
def normalize_field(field):
    if field is None: return ""
    if isinstance(field, str): return field
    if isinstance(field, (list, tuple)):
        return " ".join([normalize_field(x) for x in field])
    if isinstance(field, dict):
        for k in ("@value", "value", "label", "title", "definition", "name"):
            v = field.get(k)
            if isinstance(v, str) and v.strip(): return v
    return str(field)

def normalize_text(text):
    if not text: return ""
    if isinstance(text, (dict, list)): text = normalize_field(text)
    text = str(text)
    text = HTML_TAG_RE.sub(" ", text)
    text = unidecode(text).lower().strip()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text)

def rerank_with_cross_encoder(query, candidates, top_k=TOP_K):
    if not candidates:
        return []
    pairs, metas = [], []
    for c in candidates:
        title = c.get("title") or c.get("prefLabel") or ""
        definition = c.get("definition") or ""
        text = f"{title}. {definition}"
        pairs.append((query, text))
        metas.append({
            "icd_id": c.get("theCode") or c.get("code") or c.get("id") or "",
            "title": title,
            "definition": definition,
            "raw_entity": c
        })
    scores = cross_encoder.predict(pairs)
    results = []
    for meta, score in zip(metas, scores):
        meta["final_score"] = sigmoid(float(score))
        results.append(meta)
    results = sorted(results, key=lambda x: x["final_score"], reverse=True)
    return results[:top_k]

# -------------------------
# API Endpoint
# -------------------------
@app.post("/api/map-term")
async def map_term_endpoint(request: MappingRequest):
    user_query = request.query.strip()
    if not user_query:
        return {"error": "Query cannot be empty"}

    print(f"Received user query: '{user_query}'")

    try:
        matched_rows = search_namaste_json(user_query, namaste_df)
        if matched_rows.empty:
            print(" -> No match in NAMASTE. Using original query.")
            term_only, enriched_query = user_query, user_query
        else:
            term_only = matched_rows.iloc[0].get("ayush_term", user_query)
            enriched_query = enhance_query_from_rows(matched_rows)
            print(f" -> Enriched query: '{enriched_query[:100]}...'")

        token = get_icd_token()
        candidates = query_icd_dual(term_only, enriched_query, token)

        matches = rerank_with_cross_encoder(enriched_query, candidates, top_k=TOP_K)
        return {"query": user_query, "matches": matches}

    except Exception as e:
        print(f"[ERROR] {e}")
        return {"error": "Internal server error", "details": str(e)}
