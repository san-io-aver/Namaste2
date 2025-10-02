
import os
import time
import requests
import json
import re
import string
from unidecode import unidecode
import numpy as np
from sentence_transformers import SentenceTransformer, util as st_util
from rapidfuzz import fuzz, process
from fastapi import Query
from pathlib import Path
import pandas as pd
from typing import List, Dict, Any, Optional
from uuid import uuid4
import numpy as np

# FastAPI imports
from fastapi import FastAPI
from fastapi import APIRouter
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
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

# --- NAMASTE File Paths ---
# NEW: Add the path to your Ayurveda CSV file here
NAMASTE_AYURVEDA_CSV_PATH = Path(r"H:\\EVERYTHING\\nam\\Namaste-India-main\\Namaste-India-main\\NAMASTE FILES\\namaste_ayurveda.csv")
NAMASTE_JSON_PATH = Path(r"H:\\EVERYTHING\\nam\\Namaste-India-main\\Namaste-India-main\\NAMASTE FILES\\namaste_preprocessed.json")
MAPPINGS_CSV_PATH = Path(r"H:\\EVERYTHING\\nam\\Namaste-India-main\\Namaste-India-main\\NAMASTE FILES\\mappings.csv")

# --- Search & Scoring Parameters ---
ICD_SEARCH_LIMIT = 50
TOP_K = 3
FUZZY_BOOST_WEIGHT = 0.05
CSV_SEARCH_TOP_N = 3
CSV_SEARCH_THRESHOLD = 70
# NEW: Threshold for the primary CSV search
PRIMARY_CSV_SEARCH_THRESHOLD = 85
DEBUG = True

# -------------------------
# Pydantic Model for Request Body
# -------------------------
class MappingRequest(BaseModel):
    query: str
    
class Mapping(BaseModel):
    id: str
    sourceCode: str
    sourceTerm: str
    targetCode: str
    targetTerm: str
    confidence: int
    status: str
    reviewer: Optional[str] = None
    tradition: str
    mappedDate: str
    notes: str
    source_concept: Dict[str, Any]

# NEW: Pydantic model for the incoming payload when saving a new mapping
class NewMappingPayload(BaseModel):
    sourceCode: str
    sourceTerm: str
    targetCode: str
    targetTerm: str
    confidence: int
    status: str
    reviewer: Optional[str] = None
    tradition: str
    notes: str
    source_concept: Dict[str, Any]

class PartialUpdatePayload(BaseModel):
    sourceTerm: Optional[str] = None
    targetTerm: Optional[str] = None
    confidence: Optional[int] = None
    status: Optional[str] = None
    reviewer: Optional[str] = None
    notes: Optional[str] = None

class ConceptMappingRequest(BaseModel):
    """
    Model for receiving a pre-identified NAMASTE concept for direct mapping.
    """
    ayush_term: str
    ayush_code: Optional[str] = None
    long_definition: Optional[str] = ""
    keywords: Optional[List[str]] = []
    
    
router = APIRouter()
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

# NEW: Function to load the Ayurveda CSV
def load_namaste_csv(path: Path) -> pd.DataFrame:
    """Loads and preprocesses the NAMASTE Ayurveda data from a CSV file."""
    print(f"Loading NAMASTE Ayurveda CSV from '{path}'...")
    if not path.exists():
        print(f"WARNING: NAMASTE Ayurveda CSV not found at {path}. Primary search path will be disabled.")
        return pd.DataFrame()   
    
    df = pd.read_csv(path)
    df.columns = df.columns.str.lower().str.replace(" ", "_")
    
    if 'namc_term' not in df.columns:
        print(f"FATAL ERROR: 'namc_term' column not found in Ayurveda CSV at {path}. Primary search disabled.")
        return pd.DataFrame()
        
    df['namc_term'] = df['namc_term'].fillna('').astype(str)
    print(f"Loaded {len(df)} rows from NAMASTE Ayurveda CSV.")
    return df

def load_namaste_json(path: Path) -> pd.DataFrame:
    """Loads and preprocesses the NAMASTE data from a JSON file for fallback search."""
    print(f"Loading NAMASTE JSON from '{path}'...")
    if not path.exists():
        print(f"WARNING: NAMASTE JSON not found at {path}. Fallback search may be impacted.")
        return pd.DataFrame()
    
    df = pd.read_json(path)
    df.columns = df.columns.str.lower().str.replace(" ", "_")
    
    for col in ['ayush_term', 'ayush_code', 'long_definition', 'keywords']:
        if col not in df.columns:
            df[col] = [[] for _ in range(len(df))] if col == 'keywords' else ''

    df['ayush_term'] = df['ayush_term'].fillna('').astype(str)
    df['ayush_code'] = df['ayush_code'].fillna('').astype(str).str.strip()
    df['long_definition'] = df['long_definition'].fillna('').astype(str)
    df['keywords'] = df['keywords'].apply(lambda x: x if isinstance(x, list) else [])

    print(f"Loaded {len(df)} rows from NAMASTE JSON.")
    return df

model = load_model(SAPBERT_MODEL, FALLBACK_MODEL)
namaste_ayurveda_df = load_namaste_csv(NAMASTE_AYURVEDA_CSV_PATH) # NEW
namaste_df = load_namaste_json(NAMASTE_JSON_PATH)
HTML_TAG_RE = re.compile(r"<.*?>")

# -------------------------
# Helper Functions (some are new/modified)
# -------------------------

# ... _convert_row_to_json_serializable function remains the same ...
def _convert_row_to_json_serializable(row: pd.Series) -> Dict[str, Any]:
    data = row.to_dict()
    cleaned_data = {}
    for key, value in data.items():
        if isinstance(value, np.ndarray):
            cleaned_data[key] = value.tolist()
        elif isinstance(value, np.generic):
            cleaned_data[key] = value.item()
        elif value is None or (isinstance(value, float) and pd.isna(value)):
            cleaned_data[key] = None
        else:
            cleaned_data[key] = value
    return cleaned_data

def load_mappings_from_csv(path: Path) -> List[Dict[str, Any]]:
    """Loads mappings from the CSV and formats them into the required JSON structure."""
    if not path.exists():
        print(f"WARNING: Mappings CSV not found at {path}. /api/mappings will return empty.")
        return []
    
    df = pd.read_csv(path)
    df = df.replace({np.nan: None}) # Replace pandas NaN with None for clean JSON
    
    mappings = []
    for _, row in df.iterrows():
        mappings.append({
            "id": str(row["id"]),
            "sourceCode": row["sourceCode"], "sourceTerm": row["sourceTerm"],
            "targetCode": row["targetCode"], "targetTerm": row["targetTerm"],
            "confidence": int(row["confidence"]), "status": row["status"],
            "reviewer": row["reviewer"], "tradition": row["tradition"],
            "mappedDate": row["mappedDate"], "notes": row["notes"],
            "source_concept": {
                "ayush_term": row["source_concept_ayush_term"],
                "long_definition": row["source_concept_long_definition"]
            }
        })
    return mappings
# NEW: Search function for the Ayurveda CSV
def search_ayurveda_csv(query: str, df: pd.DataFrame, threshold: int) -> Optional[str]:
    """Performs a fuzzy search on 'namc_term' and returns the best match term if above threshold."""
    if df.empty or 'namc_term' not in df.columns:
        return None
    
    best_match = process.extractOne(query, df['namc_term'].tolist(), scorer=fuzz.WRatio)
    
    if best_match and best_match[1] >= threshold:
        print(f"Primary CSV Search: Found '{best_match[0]}' with score {best_match[1]}")
        return best_match[0]
    return None

# ... search_by_ayush_code and search_by_name_fuzzy remain the same for the fallback path ...
def search_by_ayush_code(code: str, df: pd.DataFrame) -> Optional[pd.DataFrame]:
    # ... implementation is unchanged ...
    if df.empty or 'ayush_code' not in df.columns: return None
    search_code_norm = code.strip().lower()
    if not search_code_norm: return None
    def get_code_parts(complex_code: str) -> List[str]:
        if not isinstance(complex_code, str): return []
        parts = re.split(r'[\s\(\),]+', complex_code)
        return [part.strip().lower() for part in parts if part.strip()]
    code_parts_series = df['ayush_code'].apply(get_code_parts)
    mask = code_parts_series.apply(lambda parts: search_code_norm in parts)
    match = df[mask]
    print(f"Code search for '{code}': Found {len(match)} precise match(es).")
    return match if not match.empty else None

def search_by_name_fuzzy(query: str, df: pd.DataFrame) -> pd.DataFrame:
    # ... implementation is unchanged ...
    if df.empty or 'ayush_term' not in df.columns: return pd.DataFrame()
    scores = df['ayush_term'].apply(lambda name: fuzz.token_set_ratio(query.lower(), name.lower()))
    high_scoring_indices = scores[scores >= CSV_SEARCH_THRESHOLD].nlargest(CSV_SEARCH_TOP_N).index
    return df.loc[high_scoring_indices]

# ... enhance_query_from_rows remains the same ...
def enhance_query_from_rows(rows: pd.DataFrame) -> str:
    # ... implementation is unchanged ...
    if rows.empty: return ""
    query_parts = []
    top_row = rows.iloc[0]
    query_parts.append(top_row.get('ayush_term', ''))
    query_parts.append(top_row.get('long_definition', ''))
    if 'keywords' in top_row and isinstance(top_row['keywords'], list):
        query_parts.append(" ".join(top_row['keywords']))
    for _, row in rows.iloc[1:].iterrows():
        query_parts.append(row.get('ayush_term', ''))
    return " ".join(part for part in query_parts if part and part != '-')

# ... get_icd_token remains the same ...

_icd_token_cache = {
    "token": None,
    "expires_at": 0
}

def get_icd_token() -> str:
    """Fetches and caches the ICD API token until expiry."""
    global _icd_token_cache
    now = time.time()

    # If cached token is valid, return it
    if _icd_token_cache["token"] and now < _icd_token_cache["expires_at"]:
        return _icd_token_cache["token"]

    if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
        raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")

    payload = {
        "client_id": ICD_CLIENT_ID,
        "client_secret": ICD_CLIENT_SECRET,
        "scope": "icdapi_access",
        "grant_type": "client_credentials"
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    token_data = resp.json()

    # Cache token with expiry
    _icd_token_cache["token"] = token_data["access_token"]
    _icd_token_cache["expires_at"] = now + token_data.get("expires_in", 3600) - 30  # 30s buffer

    return _icd_token_cache["token"]

# NEW: Function to search ONLY TM2
def search_icd_tm2_only(q: str, token: str) -> List[Dict[str, Any]]:
    url = f"{ICD_BASE_URL}/search"
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}", "Accept-Language": "en", "API-Version": "v2"}
    params = {
        "q": q,
        "flatResults": "true",
        "limit": ICD_SEARCH_LIMIT,
        "useFlexisearch": "true",
        "chapterFilter": "26",  # TM2 only
    }
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    results = resp.json().get("destinationEntities", [])
    print(f" -> Searched TM2 with '{q[:50]}...'. Found {len(results)} results.")
    return results

# ... search_icd_api_with_fallback remains the same for the fallback path ...
def search_icd_api_with_fallback(q: str, token: str) -> List[Dict[str, Any]]:
    # ... implementation is unchanged ...
    url = f"{ICD_BASE_URL}/search"
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}", "Accept-Language": "en", "API-Version": "v2"}
    params_tm2 = {"q": q, "flatResults": "true", "limit": ICD_SEARCH_LIMIT, "useFlexisearch": "true", "chapterFilter": "26"}
    resp = requests.get(url, headers=headers, params=params_tm2, timeout=30)
    resp.raise_for_status()
    results = resp.json().get("destinationEntities", [])
    if results:
        print(f" -> Found {len(results)} results in TM2.")
        return results
    print(" -> No results in TM2. Falling back to MMS...")
    params_mms = {"q": q, "flatResults": "true", "limit": ICD_SEARCH_LIMIT, "useFlexisearch": "true"}
    resp2 = requests.get(url, headers=headers, params=params_mms, timeout=30)
    resp2.raise_for_status()
    results_mms = resp2.json().get("destinationEntities", [])
    if results_mms:
        print(f" -> Found {len(results_mms)} results in MMS fallback.")
    else:
        print(" -> No results in MMS either.")
    return results_mms


# ... normalize_text, _extract_and_normalize_icd_entity, autocomplete_fuzzy, score_icd_candidates_with_embeddings remain the same ...
def normalize_text(text: Any) -> str:
    # ... implementation is unchanged ...
    if not isinstance(text, str): text = str(text)
    text = HTML_TAG_RE.sub(" ", text)
    text = unidecode(text).lower().strip()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text)

def _extract_and_normalize_icd_entity(entity: Dict[str, Any]) -> Dict[str, Any]:
    # ... implementation is unchanged ...
    title_raw = entity.get("title", "")
    title_norm = normalize_text(title_raw)
    definition = normalize_text(entity.get("definition", ""))
    synonyms = [normalize_text(syn.get("label", "")) for syn in entity.get("synonym", [])]
    synonyms.extend(normalize_text(excl.get("label", "")) for excl in entity.get("exclusion", []))
    return {"icd_id": entity.get("theCode") or entity.get("code") or entity.get("id") or "", "title": title_raw, "title_norm": title_norm, "definition": definition, "synonyms": list(filter(None, set(synonyms))), "raw_entity": entity}

def autocomplete_fuzzy(query: str, df: pd.DataFrame, limit: int = 10, threshold: int = 60):
    # ... implementation is unchanged ...
    if df.empty or not query: return []
    choices = df['ayush_term'].tolist()
    results = process.extract(query, choices, scorer=fuzz.WRatio, limit=limit)
    suggestions = [r[0] for r in results if r[1] >= threshold]
    return suggestions

def get_equivalence_from_score(score: float) -> str:
    """Map similarity score to FHIR ConceptMap equivalence."""
    if score >= 0.80:
        return "equivalent"
    elif score >= 0.65:
        return "narrower"
    elif score >= 0.50:
        return "broader"
    return "related"

def score_icd_candidates_with_embeddings(query: str, candidates: List[Dict]) -> List[Dict]:
    # ... implementation is unchanged ...
    if not query or not candidates: return []
    query_norm = normalize_text(query)
    clean_candidates = [_extract_and_normalize_icd_entity(c) for c in candidates]
    candidate_texts = [" ".join([c['title_norm'], c['definition'], " ".join(c['synonyms'])]) for c in clean_candidates]
    query_emb = model.encode([query_norm], convert_to_numpy=True, show_progress_bar=False)
    cand_embs = model.encode(candidate_texts, convert_to_numpy=True, show_progress_bar=False)
    sims_tensor = st_util.cos_sim(query_emb, cand_embs)
    sims = sims_tensor.flatten().cpu().numpy()
    results = []
    for i, cand in enumerate(clean_candidates):
        if i >= len(sims): break
        sim = float(sims[i])
        fuzzy_ratio = fuzz.partial_ratio(query_norm, cand["title_norm"]) / 100.0
        fuzzy_boost = float(fuzzy_ratio * FUZZY_BOOST_WEIGHT)
        final_score = float(sim + fuzzy_boost)
        cand.update({"sim_score": sim, "fuzzy_boost": fuzzy_boost, "final_score": final_score})
        results.append(cand)
    return sorted(results, key=lambda x: x["final_score"], reverse=True)[:TOP_K]

# You can now REMOVE the HIGH_CONFIDENCE_THRESHOLD variable from your configuration.

# REPLACE your existing perform_icd_mapping function with this simplified version
async def perform_icd_mapping(
    ayush_term: str,
    long_definition: Optional[str] = "",
    keywords: Optional[List[str]] = []
) -> List[Dict[str, Any]]:
    """
    Core reusable logic that prioritizes any TM2 match. It will only
    fall back to a broader search if the TM2 chapter yields zero results.
    """
    token = get_icd_token()

    # --- Stage 1: Prioritized TM2 Search ---
    # The new logic trusts any result from TM2, regardless of the calculated score.
    print(f" -> Stage 1: Attempting prioritized TM2 search with primary term: '{ayush_term}'")
    tm2_candidates = search_icd_tm2_only(ayush_term, token)

    # If we found ANY candidates in the TM2 chapter, score and return them immediately.
    if tm2_candidates:
        print(f" -> SUCCESS: Found {len(tm2_candidates)} candidate(s) in TM2. Scoring and returning immediately.")
        matches = score_icd_candidates_with_embeddings(ayush_term, tm2_candidates)
        return matches

    # --- Stage 2: Enhanced Fallback Search ---
    # This stage will only run if the TM2 search returned ZERO results.
    print(" -> Stage 2: TM2 search yielded no results. Building enhanced query for fallback search.")
    
    query_parts = [ayush_term, long_definition]
    if keywords:
        query_parts.append(" ".join(keywords))
    
    enhanced_query = " ".join(filter(None, query_parts))
    print(f" -> Built enhanced query for ICD search: '{enhanced_query[:150]}...'")

    if not enhanced_query.strip():
        return []

    # Perform the broader ICD-11 search (TM2 first, then all of MMS)
    fallback_candidates = search_icd_api_with_fallback(enhanced_query, token)
    
    if not fallback_candidates:
        print(" -> Fallback: No candidates returned from ICD API.")
        return []
    
    # Score candidates and return top matches
    print(f" -> Fallback: Retrieved {len(fallback_candidates)} candidates. Scoring...")
    fallback_matches = score_icd_candidates_with_embeddings(enhanced_query, fallback_candidates)
    return fallback_matches


@app.get("/api/autocomplete")
async def autocomplete_endpoint(query: str = Query(..., min_length=1, max_length=50)):
    suggestions = autocomplete_fuzzy(query, namaste_df, limit=10, threshold=60)
    return {"query": query, "suggestions": suggestions}

@app.get("/fhir/ConceptMap")
async def conceptmap_endpoint(query: str = Query(..., min_length=1, max_length=50)):
    """
    Dynamic ConceptMap endpoint:
    - Accepts a NAMASTE term/code
    - Uses map_term logic to fetch top 3 ICD-11 mappings
    - Returns a FHIR ConceptMap JSON
    """
    from copy import deepcopy

    class DummyRequest:
        def __init__(self, query): self.query = query

    dummy_req = DummyRequest(query)
    response = await map_term_endpoint(dummy_req)

    # If mapping failed or no matches
    if "matches" not in response or not response["matches"]:
        return {
            "resourceType": "ConceptMap",
            "id": "dynamic",
            "status": "active",
            "group": []
        }

    # Build targets from top 3 matches
    targets = []
    for match in response["matches"]:
        eq = get_equivalence_from_score(match.get("final_score", 0.0))
        targets.append({
            "code": match.get("icd_id", ""),
            "display": match.get("title", ""),
            "equivalence": eq
        })
    # --- Enrich source concept if available ---
    source_element = {
        "code": query,
        "display": query,
        "target": targets
    }

    if response.get("source_concept"):
        src = response["source_concept"]
        source_element.update({
            "code": src.get("ayush_code", query),
            "display": src.get("ayush_term", query),
            "extension": [
                {"url": "http://example.org/fhir/StructureDefinition/ayush-definition",
                 "valueString": src.get("long_definition", "")}
            ]
        })

    # Build ConceptMap JSON
    conceptmap_json = {
        "resourceType": "ConceptMap",
        "id": f"namaste-{query}-to-icd11",
        "url": f"https://example.org/fhir/ConceptMap/namaste-{query}-to-icd11",
        "version": "1.0",
        "status": "active",
        "name": "NamasteToICD11Dynamic",
        "title": f"Dynamic mapping for '{query}' from NAMASTE to ICD-11 TM2/Biomed",
        "sourceUri": "https://namaste.gov.in/fhir/CodeSystem",
        "targetUri": "http://id.who.int/icd/release/11/mms",
        "group": [
            {
                "source": "https://namaste.gov.in/fhir/CodeSystem",
                "target": "http://id.who.int/icd/release/11/mms",
                "element": [source_element]
            }
        ]
    }

    return conceptmap_json

# Add this new endpoint alongside your other @app.post endpoints

@app.post("/api/map-concept")
async def map_concept_endpoint(request: ConceptMappingRequest):
    """
    Receives a structured NAMASTE concept (e.g., from a FHIR resource) 
    and maps it directly to ICD-11.
    """
    print(f"\n--- New Concept Mapping Request --- \nReceived AYUSH Term: '{request.ayush_term}'")
    try:
        matches = await perform_icd_mapping(
            ayush_term=request.ayush_term,
            long_definition=request.long_definition,
            keywords=request.keywords
        )
        
        # The source_concept is the data we received in the request
        source_concept_data = request.dict()

        return {"query": request.ayush_term, "source_concept": source_concept_data, "matches": matches}

    except Exception as e:
        print(f"[ERROR] An unexpected error occurred during concept mapping: {e}")
        return {"error": "An internal server error occurred.", "details": str(e)}
    
@app.get("/api/mappings", response_model=List[Mapping])
async def get_all_mappings():
    """Fetches all existing concept mappings from the CSV file."""
    print("--- Request received for /api/mappings ---")
    mappings = load_mappings_from_csv(MAPPINGS_CSV_PATH)
    return mappings

@app.post("/api/add-mapping")
async def add_mapping(payload: NewMappingPayload):
    """Receives a new mapping and appends it to the mappings.csv file."""
    print("--- Request received for /api/add-mapping ---")
    try:
        df = pd.read_csv(MAPPINGS_CSV_PATH) if MAPPINGS_CSV_PATH.exists() else pd.DataFrame(columns=[
            'id', 'sourceCode', 'sourceTerm', 'targetCode', 'targetTerm', 'confidence', 
            'status', 'reviewer', 'tradition', 'mappedDate', 'notes', 
            'source_concept_ayush_term', 'source_concept_long_definition'
        ])

        is_duplicate = not df.empty and ((df['sourceCode'] == payload.sourceCode) & (df['targetCode'] == payload.targetCode)).any()
        if is_duplicate:
            return {"status": "skipped", "message": "This mapping already exists."}

        new_row_for_csv = {
            "id": str(uuid4())[:8],
            "sourceCode": payload.sourceCode, "sourceTerm": payload.sourceTerm,
            "targetCode": payload.targetCode, "targetTerm": payload.targetTerm,
            "confidence": payload.confidence, "status": payload.status,
            "reviewer": payload.reviewer, "tradition": payload.tradition,
            "mappedDate": datetime.now().strftime("%Y-%m-%d"),
            "notes": payload.notes,
            "source_concept_ayush_term": payload.source_concept.get("ayush_term"),
            "source_concept_long_definition": payload.source_concept.get("long_definition")
        }

        new_df = pd.DataFrame([new_row_for_csv])
        df = pd.concat([df, new_df], ignore_index=True)
        df.to_csv(MAPPINGS_CSV_PATH, index=False)
        
        # --- SYNTAX FIX IS HERE ---
        # 1. Create a copy of the dictionary
        response_data = new_row_for_csv.copy()
        
        # 2. Add/overwrite the key with the nested object
        response_data["source_concept"] = {
            "ayush_term": new_row_for_csv["source_concept_ayush_term"],
            "long_definition": new_row_for_csv["source_concept_long_definition"]
        }
        
        # 3. Remove the now-redundant flat keys from the response
        del response_data["source_concept_ayush_term"]
        del response_data["source_concept_long_definition"]
        
        print("Successfully appended new mapping to CSV.")
        return {"status": "success", "data": response_data}

    except Exception as e:
        print(f"[ERROR] Could not save new mapping: {e}")
        return {"status": "error", "message": str(e)}

@app.post("/api/map-term")
async def map_term_endpoint(request: MappingRequest):
    user_query = request.query.strip()
    if not user_query:
        return {"error": "Query cannot be empty"}

    print(f"\n--- New Request --- \nReceived user query: '{user_query}'")
    
    try:
        # --- Stage 1 (NEW): Primary search through Ayurveda CSV -> TM2 ---
        csv_match_term = search_ayurveda_csv(user_query, namaste_ayurveda_df, threshold=PRIMARY_CSV_SEARCH_THRESHOLD)
        
        if csv_match_term:
            print(f" -> Primary Path: Found CSV match '{csv_match_term}'. Searching TM2.")
            token = get_icd_token()
            tm2_candidates = search_icd_tm2_only(csv_match_term, token)
            
            if tm2_candidates:
                print(" -> Primary Path: Found TM2 candidates. Scoring and returning.")
                matches = score_icd_candidates_with_embeddings(csv_match_term, tm2_candidates)
                return {"query": user_query, "source_concept": None, "matches": matches}

        # --- Fallback Path: If primary path fails, run the original logic ---
        print("\n -> Fallback Path: No definitive result from CSV->TM2. Running original comprehensive search.")
        
        # --- Stage 1 (Original): Determine the source concept from JSON ---
        matched_rows = pd.DataFrame()
        direct_match = search_by_ayush_code(user_query, namaste_df)
        
        if direct_match is not None and not direct_match.empty:
            print(f" -> Fallback: Found direct AYUSH code match for '{user_query}'.")
            matched_rows = direct_match
        else:
            print(f" -> Fallback: No direct code match. Performing fuzzy name search for '{user_query}'...")
            matched_rows = search_by_name_fuzzy(user_query, namaste_df)

        # --- Stage 2 (Original): Build the enhanced search query ---
        icd_search_query = user_query
        if not matched_rows.empty:
            icd_search_query = enhance_query_from_rows(matched_rows)
            print(f" -> Fallback: Enhanced query from {len(matched_rows)} JSON row(s): '{icd_search_query[:100]}...'")
        else:
            print(" -> Fallback: No match in local JSON data. Using original query for ICD search.")

        # --- Stage 3 (Original): Perform ICD-11 Mapping with fallback ---
        token = get_icd_token()
        candidates = search_icd_api_with_fallback(icd_search_query, token)
        
        if not candidates:
            print(" -> Fallback: No candidates returned from ICD API.")
            return {"query": user_query, "matches": []}
        
        print(f" -> Fallback: Retrieved {len(candidates)} candidates from ICD API. Scoring top {TOP_K}...")
        matches = score_icd_candidates_with_embeddings(icd_search_query, candidates)
        
        source_data = None
        if not matched_rows.empty:
            row = matched_rows.iloc[0]
            source_data = _convert_row_to_json_serializable(row)
        
        return {"query": user_query, "source_concept": source_data, "matches": matches}

    except Exception as e:
        print(f"[ERROR] An unexpected error occurred: {e}")
        return {"error": "An internal server error occurred.", "details": str(e)}

@app.delete("/api/delete-mapping/{mapping_id}")
async def delete_mapping(mapping_id: str):
    """Finds a mapping by its ID and removes it from the CSV file."""
    print(f"--- Request received to delete mapping {mapping_id} ---")
    if not MAPPINGS_CSV_PATH.exists():
        return {"status": "error", "message": "Mappings file not found."}

    try:
        # 1. Load the CSV
        df = pd.read_csv(MAPPINGS_CSV_PATH)
        
        # Ensure 'id' column is string type for matching
        df['id'] = df['id'].astype(str)
        
        # 2. Check if the mapping exists
        if not (df['id'] == mapping_id).any():
            return {"status": "error", "message": f"Mapping with id {mapping_id} not found."}
            
        # 3. Keep all rows EXCEPT the one with the matching ID
        df_updated = df[df['id'] != mapping_id]
        
        # 4. Save the updated DataFrame back to the CSV
        df_updated.to_csv(MAPPINGS_CSV_PATH, index=False)
        
        print(f"Successfully deleted mapping {mapping_id}.")
        return {"status": "success", "message": f"Mapping {mapping_id} deleted."}

    except Exception as e:
        print(f"[ERROR] Could not delete mapping {mapping_id}: {e}")
        return {"status": "error", "message": str(e)}   

@app.put("/api/update-mapping/{mapping_id}")
async def update_mapping(mapping_id: str, payload: PartialUpdatePayload):
    """Finds a mapping by ID and updates any provided fields."""
    print(f"--- Request received to update mapping {mapping_id} ---")
    if not MAPPINGS_CSV_PATH.exists():
        return {"status": "error", "message": "Mappings file not found."}
    
    try:
        df = pd.read_csv(MAPPINGS_CSV_PATH).astype({'id': str})
        row_indices = df.index[df['id'] == mapping_id].tolist()
        
        if not row_indices:
            return {"status": "error", "message": f"Mapping with id {mapping_id} not found."}
        
        idx = row_indices[0]
        
        # Dynamically update only the fields that were sent in the payload
        update_data = payload.dict(exclude_unset=True)
        for key, value in update_data.items():
            df.loc[idx, key] = value
            
        df.to_csv(MAPPINGS_CSV_PATH, index=False)
        
        # Re-read the saved row and format it for the response
        updated_mapping = load_mappings_from_csv(MAPPINGS_CSV_PATH)
        updated_row = next((m for m in updated_mapping if m['id'] == mapping_id), None)
        
        print(f"Successfully updated mapping {mapping_id}.")
        return {"status": "success", "data": updated_row}

    except Exception as e:
        print(f"[ERROR] Could not update mapping {mapping_id}: {e}")
        return {"status": "error", "message": str(e)}