# server.py
# import os
# import time
# import requests
# import json
# import re
# import string
# from unidecode import unidecode
# import numpy as np
# from sentence_transformers import SentenceTransformer, util as st_util
# from rapidfuzz import fuzz
# from pathlib import Path
# import pandas as pd
# from typing import List, Dict, Any, Optional

# # FastAPI imports
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel

# # -------------------------
# # Configuration & Tuning Knobs
# # -------------------------
# # --- Model Configuration ---
# SAPBERT_MODEL = os.getenv("SAPBERT_MODEL", "cambridgeltl/SapBERT-from-PubMedBERT-fulltext")
# FALLBACK_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# # --- ICD API Credentials (Loaded from Environment Variables) ---
# ICD_CLIENT_ID = os.getenv("ICD_CLIENT_ID", "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802")
# ICD_CLIENT_SECRET = os.getenv("ICD_CLIENT_SECRET", "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY=")
# ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"
# TOKEN_ENDPOINT = "https://icdaccessmanagement.who.int/connect/token"

# # --- NAMASTE File Path ---
# NAMASTE_JSON_PATH = Path(__file__).parent.parent / "NAMASTE FILES" / "namaste_preprocessed.json"
# # --- Search & Scoring Parameters ---
# ICD_SEARCH_LIMIT = 50
# TOP_K = 3
# FUZZY_BOOST_WEIGHT = 0.05
# CSV_SEARCH_TOP_N = 3
# CSV_SEARCH_THRESHOLD = 70
# DEBUG = True

# # -------------------------
# # Pydantic Model for Request Body
# # -------------------------
# class MappingRequest(BaseModel):
#     query: str

# # -------------------------
# # FastAPI App Initialization
# # -------------------------
# app = FastAPI()
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:8080", "http://localhost:5173", "http://localhost:3000", "http://192.168.1.6:8080/", ],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # -------------------------
# # Model & Data Loading (at Startup)
# # -------------------------
# def load_model(model_name: str, fallback_name: str) -> SentenceTransformer:
#     print(f"Loading model '{model_name}'...")
#     try:
#         return SentenceTransformer(model_name)
#     except Exception as e:
#         print(f"Warning: Failed to load '{model_name}': {e}. Falling back to '{fallback_name}'.")
#         return SentenceTransformer(fallback_name)

# def load_namaste_json(path: Path) -> pd.DataFrame:
#     """Loads and preprocesses the NAMASTE data from a JSON file, using original key names."""
#     print(f"Loading NAMASTE JSON from '{path}'...")
#     if not path.exists():
#         print(f"FATAL ERROR: NAMASTE JSON not found at {path}. Search will be disabled.")
#         return pd.DataFrame()
    
#     df = pd.read_json(path)
#     df.columns = df.columns.str.lower().str.replace(" ", "_")
    
#     # Ensure all required columns from the JSON exist
#     # NOTE: We are now using 'ayush_term' directly
#     for col in ['ayush_term', 'ayush_code', 'long_definition', 'keywords']:
#         if col not in df.columns:
#             if col == 'keywords':
#                  df[col] = [[] for _ in range(len(df))]
#             else:
#                 df[col] = ''

#     # Sanitize data types and strip whitespace using the original column name
#     df['ayush_term'] = df['ayush_term'].fillna('').astype(str)
#     df['ayush_code'] = df['ayush_code'].fillna('').astype(str).str.strip()
#     df['long_definition'] = df['long_definition'].fillna('').astype(str)
#     df['keywords'] = df['keywords'].apply(lambda x: x if isinstance(x, list) else [])

#     print(f"Loaded {len(df)} rows from NAMASTE JSON.")
#     return df
# model = load_model(SAPBERT_MODEL, FALLBACK_MODEL)
# namaste_df = load_namaste_json(NAMASTE_JSON_PATH)
# HTML_TAG_RE = re.compile(r"<.*?>")

# # -------------------------
# # Helper Functions
# # -------------------------

# def _convert_row_to_json_serializable(row: pd.Series) -> Dict[str, Any]:
#     data = row.to_dict()
#     cleaned_data = {}
#     for key, value in data.items():
#         # 1. Convert NumPy arrays (any shape) to list
#         if isinstance(value, np.ndarray):
#             cleaned_data[key] = value.tolist()

#         # 2. Handle pandas/NumPy scalars properly
#         elif isinstance(value, np.generic):
#             cleaned_data[key] = value.item()

#         # 3. Handle missing values (only if scalar, not array)
#         elif value is None or (isinstance(value, float) and pd.isna(value)):
#             cleaned_data[key] = None

#         # 4. Normal Python types (list, str, int, etc.)
#         else:
#             cleaned_data[key] = value

#     return cleaned_data

# def autocomplete_fuzzy(query: str, df: pd.DataFrame, limit: int = 10, threshold: int = 60):
#     """
#     Fuzzy autocomplete for AYUSH/NAMASTE terms
#     """
#     if df.empty or not query:
#         return []

#     choices = df['ayush_term'].tolist()
#     results = process.extract(query, choices, scorer=fuzz.WRatio, limit=limit)
#     suggestions = [r[0] for r in results if r[1] >= threshold]
#     return suggestions

# def search_by_ayush_code(code: str, df: pd.DataFrame) -> Optional[pd.DataFrame]:
#     """
#     Performs a precise search for an AYUSH code by breaking down complex
#     code strings into individual components and looking for an exact match.
#     """
#     if df.empty or 'ayush_code' not in df.columns:
#         return None

#     search_code_norm = code.strip().lower()
#     if not search_code_norm:
#         return None

#     def get_code_parts(complex_code: str) -> List[str]:
#         if not isinstance(complex_code, str):
#             return []
#         parts = re.split(r'[\s\(\),]+', complex_code)
#         return [part.strip().lower() for part in parts if part.strip()]

#     code_parts_series = df['ayush_code'].apply(get_code_parts)
#     mask = code_parts_series.apply(lambda parts: search_code_norm in parts)
#     match = df[mask]
    
#     print(f"Code search for '{code}': Found {len(match)} precise match(es).")
#     return match if not match.empty else None

# def search_by_name_fuzzy(query: str, df: pd.DataFrame) -> pd.DataFrame:
#     """Performs a fuzzy search on the 'ayush_term' column."""
#     if df.empty or 'ayush_term' not in df.columns:
#         return pd.DataFrame()
#     scores = df['ayush_term'].apply(
#         lambda name: fuzz.token_set_ratio(query.lower(), name.lower())
#     )
#     high_scoring_indices = scores[scores >= CSV_SEARCH_THRESHOLD].nlargest(CSV_SEARCH_TOP_N).index
#     return df.loc[high_scoring_indices]

# def enhance_query_from_rows(rows: pd.DataFrame) -> str:
#     """Builds an enhanced search query, using 'ayush_term' and 'keywords'."""
#     if rows.empty:
#         return ""
    
#     query_parts = []
#     top_row = rows.iloc[0]
    
#     query_parts.append(top_row.get('ayush_term', ''))
#     query_parts.append(top_row.get('long_definition', ''))
    
#     if 'keywords' in top_row and isinstance(top_row['keywords'], list):
#         query_parts.append(" ".join(top_row['keywords']))
    
#     for _, row in rows.iloc[1:].iterrows():
#         query_parts.append(row.get('ayush_term', ''))
    
#     return " ".join(part for part in query_parts if part and part != '-')


# def get_icd_token() -> str:
#     if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
#         raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")
#     payload = {"client_id": ICD_CLIENT_ID, "client_secret": ICD_CLIENT_SECRET, "scope": "icdapi_access", "grant_type": "client_credentials"}
#     headers = {"Content-Type": "application/x-www-form-urlencoded"}
#     resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
#     resp.raise_for_status()
#     return resp.json()["access_token"]

# def search_icd_api(q: str, token: str) -> List[Dict[str, Any]]:
#     url = f"{ICD_BASE_URL}/search"
#     params = {"q": q, "flatResults": "true", "limit": ICD_SEARCH_LIMIT, "useFlexisearch": "true" , "chapterFilter": "26",}
#     headers = {"Accept": "application/json", "Authorization": f"Bearer {token}", "Accept-Language": "en", "API-Version": "v2"}
#     resp = requests.get(url, headers=headers, params=params, timeout=30)
#     resp.raise_for_status()
#     return resp.json().get("destinationEntities", [])

# def normalize_text(text: Any) -> str:
#     if not isinstance(text, str): text = str(text)
#     text = HTML_TAG_RE.sub(" ", text)
#     text = unidecode(text).lower().strip()
#     text = text.translate(str.maketrans("", "", string.punctuation))
#     return re.sub(r"\s+", " ", text)

# def _extract_and_normalize_icd_entity(entity: Dict[str, Any]) -> Dict[str, Any]:
#     title_raw = entity.get("title", "")
#     title_norm = normalize_text(title_raw)
#     definition = normalize_text(entity.get("definition", ""))
#     synonyms = [normalize_text(syn.get("label", "")) for syn in entity.get("synonym", [])]
#     synonyms.extend(normalize_text(excl.get("label", "")) for excl in entity.get("exclusion", []))
#     return {"icd_id": entity.get("theCode") or entity.get("code") or entity.get("id") or "", "title": title_raw, "title_norm": title_norm, "definition": definition, "synonyms": list(filter(None, set(synonyms))), "raw_entity": entity}

# def score_icd_candidates_with_embeddings(query: str, candidates: List[Dict]) -> List[Dict]:
#     if not query or not candidates: 
#         return []
#     query_norm = normalize_text(query)
#     clean_candidates = [_extract_and_normalize_icd_entity(c) for c in candidates]
#     candidate_texts = [
#         " ".join([c['title_norm'], c['definition'], " ".join(c['synonyms'])]) 
#         for c in clean_candidates
#     ]
    
#     query_emb = model.encode([query_norm], convert_to_numpy=True, show_progress_bar=False)
#     cand_embs = model.encode(candidate_texts, convert_to_numpy=True, show_progress_bar=False)
    
#     sims_tensor = st_util.cos_sim(query_emb, cand_embs)
#     sims = sims_tensor.flatten().cpu().numpy()

#     results = []
#     for i, cand in enumerate(clean_candidates):
#         if i >= len(sims):
#             break
            
#         sim = float(sims[i])  # ✅ force Python float
#         fuzzy_ratio = fuzz.partial_ratio(query_norm, cand["title_norm"]) / 100.0
#         fuzzy_boost = float(fuzzy_ratio * FUZZY_BOOST_WEIGHT)  # ✅ float
#         final_score = float(sim + fuzzy_boost)  # ✅ float
        
#         cand.update({
#             "sim_score": sim,
#             "fuzzy_boost": fuzzy_boost,
#             "final_score": final_score
#         })
#         results.append(cand)
#         if DEBUG:
#             print(f"  [cand] id={cand['icd_id']} title='{cand['title_norm'][:60]}' "
#                   f"sim={sim:.4f} fuzzy={fuzzy_ratio:.2f} final={final_score:.4f}")
            
#     return sorted(results, key=lambda x: x["final_score"], reverse=True)[:TOP_K]

# @app.post("/api/map-term")
# async def map_term_endpoint(request: MappingRequest):
#     user_query = request.query.strip()
#     if not user_query:
#         return {"error": "Query cannot be empty"}

#     print(f"\nReceived user query: '{user_query}'")
    
#     try:
#         matched_rows = pd.DataFrame() # Initialize an empty DataFrame
        
#         # --- Stage 1: Determine the source Ayurvedic concept ---
#         # First, try to find a direct match using the query as an AYUSH code.
#         # This is the most precise way to identify the concept.
#         direct_match = search_by_ayush_code(user_query, namaste_df)
        
#         if direct_match is not None and not direct_match.empty:
#             print(f" -> Found direct AYUSH code match for '{user_query}'.")
#             matched_rows = direct_match
#         else:
#             # If no direct code match, fall back to a fuzzy name search.
#             print(f" -> No direct code match. Performing fuzzy name search for '{user_query}'...")
#             matched_rows = search_by_name_fuzzy(user_query, namaste_df)

#         # --- Stage 2: Build the search query for the ICD API ---
#         # This part of the logic is now UNIFIED. It doesn't matter how we found the rows.
#         icd_search_query = user_query # Default to original query
        
#         if not matched_rows.empty:
#             # If we found matching rows (either by code or by name), 
#             # enhance the query with their details for a better ICD search.
#             icd_search_query = enhance_query_from_rows(matched_rows)
#             print(f" -> Enhanced query from {len(matched_rows)} CSV row(s): '{icd_search_query[:100]}...'")
#         else:
#             print(" -> No match in local data. Using original query for ICD search.")

#         # --- Stage 3: Perform ICD-11 Mapping ---
#         # This pipeline is now executed for ALL queries, as intended.
#         token = get_icd_token()
#         candidates = search_icd_api(icd_search_query, token)
        
#         if not candidates:
#             print(" -> No candidates returned from ICD API.")
#             return {"query": user_query, "matches": []}
        
#         print(f" -> Retrieved {len(candidates)} candidates from ICD API. Scoring top {TOP_K}...")
#         matches = score_icd_candidates_with_embeddings(icd_search_query, candidates)
        
#         # We can optionally include which source row was used for the lookup
#         source_data = None
#         if matched_rows is not None and isinstance(matched_rows, pd.DataFrame) and not matched_rows.empty:
#             # Make sure we select a single row (not an array of values)
#             row = matched_rows.iloc[0]
#             source_data = _convert_row_to_json_serializable(row)
        
#         print("matches:", matches)
#         return {"query": user_query, "source_concept": source_data, "matches": matches}

#     except Exception as e:
#         print(f"[ERROR] An unexpected error occurred: {e}")
#         # In a production environment, you might want to log the full traceback
#         # import traceback
#         # traceback.print_exc()
#         return {"error": "An internal server error occurred.", "details": str(e)}
# AAC-24.




# mapper.py

# import requests
# import json
# import re
# from sentence_transformers import SentenceTransformer, util as st_util
# from rapidfuzz import fuzz
# import os


# TOKEN_URL = "https://icdaccessmanagement.who.int/connect/token"
# API_URL = "https://id.who.int/icd/release/11/2025-01/mms"

# ICD_CLIENT_ID = os.getenv("ICD_CLIENT_ID", "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802")
# ICD_CLIENT_SECRET = os.getenv("ICD_CLIENT_SECRET", "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY=")  # put your ICD API secret here

# # -------------------------------
# # SapBERT Model
# # -------------------------------
# sapbert_model = SentenceTransformer("cambridgeltl/SapBERT-from-PubMedBERT-fulltext")

# # -------------------------------
# # Authentication
# # -------------------------------
# def get_icd_token() -> str:
#     if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
#         raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")

#     payload = {
#         "client_id": ICD_CLIENT_ID,
#         "client_secret": ICD_CLIENT_SECRET,
#         "scope": "icdapi_access",
#         "grant_type": "client_credentials"
#     }
#     headers = {"Content-Type": "application/x-www-form-urlencoded"}

#     resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
#     resp.raise_for_status()
#     return resp.json()["access_token"]


# def get_headers(token):
#     return {
#         "Authorization": f"Bearer {token}",
#         "Accept": "application/json",
#         "API-Version": "v2"
#     }

# # -------------------------------
# # TM2 First Search (Chapter 26 only)
# # -------------------------------
# def search_tm2(term, token):
#     """
#     Search ICD API in Chapter 26 (TM2).
#     Returns exact match (case-insensitive) if found.
#     """
#     url = f"{API_URL}?q={term}&chapterFilter=26"
#     resp = requests.get(url, headers=get_headers(token))
#     resp.raise_for_status()
#     data = resp.json()

#     if "destinationEntities" not in data:
#         return None

#     # Exact match check (case-insensitive, remove punctuation/spaces)
#     norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
#     query_norm = norm(term)

#     for ent in data["destinationEntities"]:
#         title = ent.get("title", {}).get("@value", "")
#         if norm(title) == query_norm:
#             return {
#                 "code": ent.get("id"),
#                 "title": title,
#                 "source": "TM2",
#                 "score": 1.0
#             }

#     # If no exact match, but candidates exist → return them raw
#     if data["destinationEntities"]:
#         return {
#             "candidates": [
#                 {"code": e.get("id"), "title": e.get("title", {}).get("@value", ""), "score": None}
#                 for e in data["destinationEntities"]
#             ],
#             "source": "TM2"
#         }

#     return None

# # -------------------------------
# # SapBERT + Fuzzy Fallback
# # -------------------------------
# def search_with_sapbert(term, token):
#     """
#     Search ICD API (all chapters), then rank candidates using SapBERT embeddings + fuzzy score.
#     """
#     url = f"{API_URL}?q={term}"
#     resp = requests.get(url, headers=get_headers(token))
#     resp.raise_for_status()
#     data = resp.json()

#     if "destinationEntities" not in data or not data["destinationEntities"]:
#         return None

#     query_emb = sapbert_model.encode(term, convert_to_tensor=True)

#     best_score = -1
#     best_ent = None

#     for ent in data["destinationEntities"]:
#         title = ent.get("title", {}).get("@value", "")
#         cand_emb = sapbert_model.encode(title, convert_to_tensor=True)

#         emb_score = float(st_util.pytorch_cos_sim(query_emb, cand_emb).item())
#         fuzzy_score = fuzz.token_sort_ratio(term, title) / 100.0

#         final_score = 0.7 * emb_score + 0.3 * fuzzy_score

#         if final_score > best_score:
#             best_score = final_score
#             best_ent = {
#                 "code": ent.get("id"),
#                 "title": title,
#                 "source": "SapBERT",
#                 "score": round(final_score, 4)
#             }

#     return best_ent

# # -------------------------------
# # Main Mapping Function
# # -------------------------------
# def map_term(term):
#     token = get_token()

#     # Step 1: Try TM2 (Chapter 26)
#     tm2_result = search_tm2(term, token)
#     if tm2_result:
#         return tm2_result

#     # Step 2: Fall back to SapBERT scoring
#     return search_with_sapbert(term, token)

# # -------------------------------
# # Example
# # -------------------------------

    
# if __name__ == "__main__":
#     test_terms = ["Amavata", "Jwara", "Accumulation of Vata pattern"]
#     for t in test_terms:
#         res = map_term(t)
#         print(f"\nTerm: {t}")
#         print(json.dumps(res, indent=2, ensure_ascii=False))
# @app.post("/map")
# def map_endpoint(req: TermRequest):
#     return map_term(req.term)

# # -----------------------------
# # LOCAL TEST
# # -----------------------------

# if __name__ == "__main__":
#     test_terms = ["Amavata", "Jwara", "Arthritis"]
#     for t in test_t



## running version as of 2:13 AM on 12 sept 25
# server.py

# import os
# import time
# import requests
# import json
# import re
# import string
# from unidecode import unidecode
# import numpy as np
# from sentence_transformers import SentenceTransformer, util as st_util
# from rapidfuzz import fuzz, process
# from fastapi import Query
# from pathlib import Path
# import pandas as pd
# from typing import List, Dict, Any, Optional

# # FastAPI imports
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel

# # -------------------------
# # Configuration & Tuning Knobs
# # -------------------------
# # --- Model Configuration ---
# SAPBERT_MODEL = os.getenv("SAPBERT_MODEL", "cambridgeltl/SapBERT-from-PubMedBERT-fulltext")
# FALLBACK_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# # --- ICD API Credentials (Loaded from Environment Variables) ---
# ICD_CLIENT_ID = os.getenv("ICD_CLIENT_ID", "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802")
# ICD_CLIENT_SECRET = os.getenv("ICD_CLIENT_SECRET", "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY=")
# ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"
# TOKEN_ENDPOINT = "https://icdaccessmanagement.who.int/connect/token"

# # --- NAMASTE File Path ---
# NAMASTE_JSON_PATH = Path(r"C:\Users\ragha\Namaste-India\NAMASTE\namaste_preprocessed.json")
# # --- Search & Scoring Parameters ---
# ICD_SEARCH_LIMIT = 50
# TOP_K = 3
# FUZZY_BOOST_WEIGHT = 0.05
# CSV_SEARCH_TOP_N = 3
# CSV_SEARCH_THRESHOLD = 70
# DEBUG = True

# # -------------------------
# # Pydantic Model for Request Body
# # -------------------------
# class MappingRequest(BaseModel):
#     query: str

# # -------------------------
# # FastAPI App Initialization
# # -------------------------
# app = FastAPI()
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:8080", "http://localhost:5173", "http://localhost:3000", "http://192.168.1.6:8080/", ],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # -------------------------
# # Model & Data Loading (at Startup)
# # -------------------------
# def load_model(model_name: str, fallback_name: str) -> SentenceTransformer:
#     print(f"Loading model '{model_name}'...")
#     try:
#         return SentenceTransformer(model_name)
#     except Exception as e:
#         print(f"Warning: Failed to load '{model_name}': {e}. Falling back to '{fallback_name}'.")
#         return SentenceTransformer(fallback_name)

# def load_namaste_json(path: Path) -> pd.DataFrame:
#     """Loads and preprocesses the NAMASTE data from a JSON file, using original key names."""
#     print(f"Loading NAMASTE JSON from '{path}'...")
#     if not path.exists():
#         print(f"FATAL ERROR: NAMASTE JSON not found at {path}. Search will be disabled.")
#         return pd.DataFrame()
    
#     df = pd.read_json(path)
#     df.columns = df.columns.str.lower().str.replace(" ", "_")
    
#     # Ensure all required columns from the JSON exist
#     # NOTE: We are now using 'ayush_term' directly
#     for col in ['ayush_term', 'ayush_code', 'long_definition', 'keywords']:
#         if col not in df.columns:
#             if col == 'keywords':
#                  df[col] = [[] for _ in range(len(df))]
#             else:
#                 df[col] = ''

#     # Sanitize data types and strip whitespace using the original column name
#     df['ayush_term'] = df['ayush_term'].fillna('').astype(str)
#     df['ayush_code'] = df['ayush_code'].fillna('').astype(str).str.strip()
#     df['long_definition'] = df['long_definition'].fillna('').astype(str)
#     df['keywords'] = df['keywords'].apply(lambda x: x if isinstance(x, list) else [])

#     print(f"Loaded {len(df)} rows from NAMASTE JSON.")
#     return df
# model = load_model(SAPBERT_MODEL, FALLBACK_MODEL)
# namaste_df = load_namaste_json(NAMASTE_JSON_PATH)
# HTML_TAG_RE = re.compile(r"<.*?>")

# # -------------------------
# # Helper Functions
# # -------------------------

# def _convert_row_to_json_serializable(row: pd.Series) -> Dict[str, Any]:
#     data = row.to_dict()
#     cleaned_data = {}
#     for key, value in data.items():
#         # 1. Convert NumPy arrays (any shape) to list
#         if isinstance(value, np.ndarray):
#             cleaned_data[key] = value.tolist()

#         # 2. Handle pandas/NumPy scalars properly
#         elif isinstance(value, np.generic):
#             cleaned_data[key] = value.item()

#         # 3. Handle missing values (only if scalar, not array)
#         elif value is None or (isinstance(value, float) and pd.isna(value)):
#             cleaned_data[key] = None

#         # 4. Normal Python types (list, str, int, etc.)
#         else:
#             cleaned_data[key] = value

#     return cleaned_data


# def search_by_ayush_code(code: str, df: pd.DataFrame) -> Optional[pd.DataFrame]:
#     """
#     Performs a precise search for an AYUSH code by breaking down complex
#     code strings into individual components and looking for an exact match.
#     """
#     if df.empty or 'ayush_code' not in df.columns:
#         return None

#     search_code_norm = code.strip().lower()
#     if not search_code_norm:
#         return None

#     def get_code_parts(complex_code: str) -> List[str]:
#         if not isinstance(complex_code, str):
#             return []
#         parts = re.split(r'[\s\(\),]+', complex_code)
#         return [part.strip().lower() for part in parts if part.strip()]

#     code_parts_series = df['ayush_code'].apply(get_code_parts)
#     mask = code_parts_series.apply(lambda parts: search_code_norm in parts)
#     match = df[mask]
    
#     print(f"Code search for '{code}': Found {len(match)} precise match(es).")
#     return match if not match.empty else None

# def search_by_name_fuzzy(query: str, df: pd.DataFrame) -> pd.DataFrame:
#     """Performs a fuzzy search on the 'ayush_term' column."""
#     if df.empty or 'ayush_term' not in df.columns:
#         return pd.DataFrame()
#     scores = df['ayush_term'].apply(
#         lambda name: fuzz.token_set_ratio(query.lower(), name.lower())
#     )
#     high_scoring_indices = scores[scores >= CSV_SEARCH_THRESHOLD].nlargest(CSV_SEARCH_TOP_N).index
#     return df.loc[high_scoring_indices]

# def enhance_query_from_rows(rows: pd.DataFrame) -> str:
#     """Builds an enhanced search query, using 'ayush_term' and 'keywords'."""
#     if rows.empty:
#         return ""
    
#     query_parts = []
#     top_row = rows.iloc[0]
    
#     query_parts.append(top_row.get('ayush_term', ''))
#     query_parts.append(top_row.get('long_definition', ''))
    
#     if 'keywords' in top_row and isinstance(top_row['keywords'], list):
#         query_parts.append(" ".join(top_row['keywords']))
    
#     for _, row in rows.iloc[1:].iterrows():
#         query_parts.append(row.get('ayush_term', ''))
    
#     return " ".join(part for part in query_parts if part and part != '-')


# def get_icd_token() -> str:
#     if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
#         raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")
#     payload = {"client_id": ICD_CLIENT_ID, "client_secret": ICD_CLIENT_SECRET, "scope": "icdapi_access", "grant_type": "client_credentials"}
#     headers = {"Content-Type": "application/x-www-form-urlencoded"}
#     resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
#     resp.raise_for_status()
#     return resp.json()["access_token"]

# def search_icd_api_with_fallback(q: str, token: str) -> List[Dict[str, Any]]:
#     url = f"{ICD_BASE_URL}/search"
#     headers = {
#         "Accept": "application/json",
#         "Authorization": f"Bearer {token}",
#         "Accept-Language": "en",
#         "API-Version": "v2"
#     }

#     # 1. First search TM2 (chapter 26)
#     params_tm2 = {
#         "q": q,
#         "flatResults": "true",
#         "limit": ICD_SEARCH_LIMIT,
#         "useFlexisearch": "true",
#         "chapterFilter": "26",   # TM2 only
#     }
#     resp = requests.get(url, headers=headers, params=params_tm2, timeout=30)
#     resp.raise_for_status()
#     results = resp.json().get("destinationEntities", [])

#     if results:
#         print(f" -> Found {len(results)} results in TM2.")
#         return results

#     # 2. Fallback: search entire MMS (no chapter filter)
#     print(" -> No results in TM2. Falling back to MMS...")
#     params_mms = {
#         "q": q,
#         "flatResults": "true",
#         "limit": ICD_SEARCH_LIMIT,
#         "useFlexisearch": "true",
#     }
#     resp2 = requests.get(url, headers=headers, params=params_mms, timeout=30)
#     resp2.raise_for_status()
#     results_mms = resp2.json().get("destinationEntities", [])

#     if results_mms:
#         print(f" -> Found {len(results_mms)} results in MMS fallback.")
#     else:
#         print(" -> No results in MMS either.")

#     return results_mms


# def normalize_text(text: Any) -> str:
#     if not isinstance(text, str): text = str(text)
#     text = HTML_TAG_RE.sub(" ", text)
#     text = unidecode(text).lower().strip()
#     text = text.translate(str.maketrans("", "", string.punctuation))
#     return re.sub(r"\s+", " ", text)

# def _extract_and_normalize_icd_entity(entity: Dict[str, Any]) -> Dict[str, Any]:
#     title_raw = entity.get("title", "")
#     title_norm = normalize_text(title_raw)
#     definition = normalize_text(entity.get("definition", ""))
#     synonyms = [normalize_text(syn.get("label", "")) for syn in entity.get("synonym", [])]
#     synonyms.extend(normalize_text(excl.get("label", "")) for excl in entity.get("exclusion", []))
#     return {"icd_id": entity.get("theCode") or entity.get("code") or entity.get("id") or "", "title": title_raw, "title_norm": title_norm, "definition": definition, "synonyms": list(filter(None, set(synonyms))), "raw_entity": entity}

# def autocomplete_fuzzy(query: str, df: pd.DataFrame, limit: int = 10, threshold: int = 60):
#     """
#     Fuzzy autocomplete for AYUSH/NAMASTE terms
#     """
#     if df.empty or not query:
#         return []

#     choices = df['ayush_term'].tolist()
#     results = process.extract(query, choices, scorer=fuzz.WRatio, limit=limit)
#     suggestions = [r[0] for r in results if r[1] >= threshold]
#     return suggestions

# def score_icd_candidates_with_embeddings(query: str, candidates: List[Dict]) -> List[Dict]:
#     if not query or not candidates: 
#         return []
#     query_norm = normalize_text(query)
#     clean_candidates = [_extract_and_normalize_icd_entity(c) for c in candidates]
#     candidate_texts = [
#         " ".join([c['title_norm'], c['definition'], " ".join(c['synonyms'])]) 
#         for c in clean_candidates
#     ]
    
#     query_emb = model.encode([query_norm], convert_to_numpy=True, show_progress_bar=False)
#     cand_embs = model.encode(candidate_texts, convert_to_numpy=True, show_progress_bar=False)
    
#     sims_tensor = st_util.cos_sim(query_emb, cand_embs)
#     sims = sims_tensor.flatten().cpu().numpy()

#     results = []
#     for i, cand in enumerate(clean_candidates):
#         if i >= len(sims):
#             break
            
#         sim = float(sims[i])  # ✅ force Python float
#         fuzzy_ratio = fuzz.partial_ratio(query_norm, cand["title_norm"]) / 100.0
#         fuzzy_boost = float(fuzzy_ratio * FUZZY_BOOST_WEIGHT)  # ✅ float
#         final_score = float(sim + fuzzy_boost)  # ✅ float
        
#         cand.update({
#             "sim_score": sim,
#             "fuzzy_boost": fuzzy_boost,
#             "final_score": final_score
#         })
#         results.append(cand)
#         if DEBUG:
#             print(f"  [cand] id={cand['icd_id']} title='{cand['title_norm'][:60]}' "
#                   f"sim={sim:.4f} fuzzy={fuzzy_ratio:.2f} final={final_score:.4f}")
            
#     return sorted(results, key=lambda x: x["final_score"], reverse=True)[:TOP_K]
# @app.get("/api/autocomplete")
# async def autocomplete_endpoint(query: str = Query(..., min_length=1, max_length=50)):

#     suggestions = autocomplete_fuzzy(query, namaste_df, limit=10, threshold=60)
#     return {"query": query, "suggestions": suggestions}
# @app.post("/api/map-term")
# async def map_term_endpoint(request: MappingRequest):
#     user_query = request.query.strip()
#     if not user_query:
#         return {"error": "Query cannot be empty"}

#     print(f"\nReceived user query: '{user_query}'")
    
#     try:
#         matched_rows = pd.DataFrame() # Initialize an empty DataFrame
        
#         # --- Stage 1: Determine the source Ayurvedic concept ---
#         # First, try to find a direct match using the query as an AYUSH code.
#         # This is the most precise way to identify the concept.
#         direct_match = search_by_ayush_code(user_query, namaste_df)
        
#         if direct_match is not None and not direct_match.empty:
#             print(f" -> Found direct AYUSH code match for '{user_query}'.")
#             matched_rows = direct_match
#         else:
#             # If no direct code match, fall back to a fuzzy name search.
#             print(f" -> No direct code match. Performing fuzzy name search for '{user_query}'...")
#             matched_rows = search_by_name_fuzzy(user_query, namaste_df)

#         # --- Stage 2: Build the search query for the ICD API ---
#         # This part of the logic is now UNIFIED. It doesn't matter how we found the rows.
#         icd_search_query = user_query # Default to original query
        
#         if not matched_rows.empty:
#             # If we found matching rows (either by code or by name), 
#             # enhance the query with their details for a better ICD search.
#             icd_search_query = enhance_query_from_rows(matched_rows)
#             print(f" -> Enhanced query from {len(matched_rows)} CSV row(s): '{icd_search_query[:100]}...'")
#         else:
#             print(" -> No match in local data. Using original query for ICD search.")

#         # --- Stage 3: Perform ICD-11 Mapping ---
#         # This pipeline is now executed for ALL queries, as intended.
#         token = get_icd_token()
#         candidates = search_icd_api_with_fallback(icd_search_query, token)

        
#         if not candidates:
#             print(" -> No candidates returned from ICD API.")
#             return {"query": user_query, "matches": []}
        
#         print(f" -> Retrieved {len(candidates)} candidates from ICD API. Scoring top {TOP_K}...")
#         matches = score_icd_candidates_with_embeddings(icd_search_query, candidates)
        
#         # We can optionally include which source row was used for the lookup
#         source_data = None
#         if matched_rows is not None and isinstance(matched_rows, pd.DataFrame) and not matched_rows.empty:
#             # Make sure we select a single row (not an array of values)
#             row = matched_rows.iloc[0]
#             source_data = _convert_row_to_json_serializable(row)
        
#         print("matches:", matches)
#         return {"query": user_query, "source_concept": source_data, "matches": matches}

#     except Exception as e:
#         print(f"[ERROR] An unexpected error occurred: {e}")
#         # In a production environment, you might want to log the full traceback
#         # import traceback
#         # traceback.print_exc()
#         return {"error": "An internal server error occurred.", "details": str(e)}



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

# --- NAMASTE File Paths ---
# NEW: Add the path to your Ayurveda CSV file here
NAMASTE_AYURVEDA_CSV_PATH = Path(r"C:\path\to\your\namaste_ayurveda.csv") 
NAMASTE_JSON_PATH = Path(r"C:\Users\ragha\Namaste-India\NAMASTE\namaste_preprocessed.json")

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
def get_icd_token() -> str:
    # ... implementation is unchanged ...
    if not ICD_CLIENT_ID or not ICD_CLIENT_SECRET:
        raise ValueError("ICD_CLIENT_ID and ICD_CLIENT_SECRET must be set.")
    payload = {"client_id": ICD_CLIENT_ID, "client_secret": ICD_CLIENT_SECRET, "scope": "icdapi_access", "grant_type": "client_credentials"}
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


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


# -------------------------
# API Endpoints
# -------------------------

@app.get("/api/autocomplete")
async def autocomplete_endpoint(query: str = Query(..., min_length=1, max_length=50)):
    suggestions = autocomplete_fuzzy(query, namaste_df, limit=10, threshold=60)
    return {"query": query, "suggestions": suggestions}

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