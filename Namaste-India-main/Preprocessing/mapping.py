


import json
import re
import time
import requests
from pathlib import Path
from rapidfuzz import fuzz
import unicodedata

# ------------------------------
# ICD MMS API utils
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def get_icd_token():
    token_endpoint = "https://icdaccessmanagement.who.int/connect/token"
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "icdapi_access",
        "grant_type": "client_credentials"
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["access_token"]

def make_headers(token):
    return {"Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "API-Version": "v2",
            "Accept-Language": "en"}

def normalize_text(text):
    if not text: return ""
    text = str(text).lower().strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join([c for c in text if not unicodedata.combining(c)])
    text = re.sub(r"\s+", " ", text)
    return text

def search_icd(query, token, limit=5):
    search_url = f"{ICD_BASE_URL}/search"
    params = {"q": query, "flatResults": "true", "limit": limit, "useFlexisearch": "true"}
    try:
        resp = requests.get(search_url, headers=make_headers(token), params=params, timeout=10)
        resp.raise_for_status()
        return resp.json().get("destinationEntities", [])
    except requests.exceptions.RequestException as e:
        print(f"⚠️ ICD API request failed for '{query}': {e}")
        return []

# ------------------------------
# Scoring function
# ------------------------------
def better_score_candidate(query, long_def, icd_entity, keywords):
    icd_title = normalize_text(icd_entity.get("title", ""))
    icd_def = normalize_text(icd_entity.get("definition", ""))

    # Extract synonyms
    synonyms = []
    for pv in icd_entity.get("matchingPVs", []):
        if pv.get("propertyId") == "Synonym":
            s = pv.get("label", "")
            s = re.sub(r"<.*?>", "", s)
            synonyms.append(normalize_text(s))

    query_norm = normalize_text(query)
    long_def_norm = normalize_text(long_def or "")

    title_sim = fuzz.token_set_ratio(query_norm, icd_title) / 100
    def_sim = fuzz.token_set_ratio(long_def_norm, icd_def) / 100 if long_def_norm else 0
    kw_overlap = sum(
        1 for kw in keywords
        if normalize_text(kw) in icd_title or any(normalize_text(kw) in s for s in synonyms)
    ) / (len(keywords) or 1)

    score = 0.5 * title_sim + 0.3 * def_sim + 0.2 * kw_overlap
    return score

# ------------------------------
# Load preprocessed NAMASTE JSON
# ------------------------------
PREPROCESSED_JSON = Path("./NAMASTE/namaste_preprocessed.json")
with open(PREPROCESSED_JSON, "r", encoding="utf-8") as f:
    namaste_data = json.load(f)

# ------------------------------
# MMS Mapping Loop
# ------------------------------
token = get_icd_token()
FHIR_BUNDLE = {"resourceType": "Bundle", "type": "transaction", "entry": []}

for idx, entry in enumerate(namaste_data, start=1):
    ayush_code = entry["ayush_code"]
    ayush_term = entry["ayush_term"]
    long_def = entry.get("long_definition", "")
    keywords = entry.get("keywords", [])

    # Combine name + keywords for a single query
    query = " ".join([ayush_term] + keywords)

    icd_results = search_icd(query, token, limit=10)
    icd_targets = []

    for res in icd_results:
        score = better_score_candidate(ayush_term, long_def, res, keywords)
        if score >= 0.55:
            icd_targets.append({
                "code": res.get("theCode", ""),
                "display": res.get("title", ""),
                "equivalence": "relatedto",
                "comment": f"score={round(score,3)}"
            })

    # Print top score for progress
    top_score = max([t["comment"] for t in icd_targets], default="N/A")
    print(f"[{idx}/{len(namaste_data)}] {ayush_code} → {len(icd_targets)} ICD targets, top={top_score}")

    conceptmap_entry = {
        "resource": {
            "resourceType": "ConceptMap",
            "id": ayush_code,
            "status": "active",
            "sourceUri": "http://namaste.org/fhir/CodeSystem/ayush",
            "targetUri": "http://id.who.int/icd/release/11/mms",
            "group": []
        }
    }

    if icd_targets:
        conceptmap_entry["resource"]["group"].append({
            "source": "http://namaste.org/fhir/CodeSystem/ayush",
            "target": "http://id.who.int/icd/release/11/mms",
            "element": [{
                "code": ayush_code,
                "display": ayush_term,
                "target": icd_targets
            }]
        })

    FHIR_BUNDLE["entry"].append(conceptmap_entry)
    time.sleep(0.2)  # avoid throttling

# ------------------------------
# Save FHIR bundle
# ------------------------------
with open("./NAMASTE/namaste_icd_fhir_bundle.json", "w", encoding="utf-8") as f:
    json.dump(FHIR_BUNDLE, f, indent=2, ensure_ascii=False)

print("✅ MMS ICD mapping FHIR bundle saved.")


import json
import requests
import re
import time
from pathlib import Path
from rapidfuzz import fuzz

# ------------------------------
# File paths
# ------------------------------
PREPROCESSED_JSON = Path("./NAMASTE/namaste_preprocessed.json")
OUTPUT_FHIR_BUNDLE = Path("./NAMASTE/namaste_mms_fhir_bundle.json")

# ------------------------------
# ICD API config
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='


def get_icd_token():
    token_endpoint = "https://icdaccessmanagement.who.int/connect/token"
    payload = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": "icdapi_access",
        "grant_type": "client_credentials",
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["access_token"]

def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }

def normalize_field(field):
    if isinstance(field, dict):
        return field.get("value", "").strip()
    elif isinstance(field, str):
        return field.strip()
    return ""

def search_icd(term, token, limit=5):
    search_url = f"{ICD_BASE_URL}/search"
    params = {
        "q": term,
        "flatResults": "true",
        "limit": limit,
        "useFlexisearch": "true"
    }
    resp = requests.get(search_url, headers=make_headers(token), params=params, timeout=10)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []

def score_icd(term, icd_entity):
    icd_title = normalize_field(icd_entity.get("title", ""))
    icd_def = normalize_field(icd_entity.get("definition", ""))
    score = fuzz.token_set_ratio(term.lower(), icd_title.lower()) / 100
    return score

# ------------------------------
# Load preprocessed NAMASTE
# ------------------------------
with open(PREPROCESSED_JSON, "r", encoding="utf-8") as f:
    namaste_data = json.load(f)

# ------------------------------
# Get API token
# ------------------------------
token = get_icd_token()

# ------------------------------
# Build FHIR ConceptMap bundle
# ------------------------------
FHIR_BUNDLE = {"resourceType": "Bundle", "type": "transaction", "entry": []}

for idx, entry in enumerate(namaste_data, start=1):
    ayush_code = entry["ayush_code"]
    ayush_term = entry["ayush_term"]
    keywords = entry.get("keywords", [])

    icd_targets = []

    # Search using AYUSH term + keywords
    search_terms = [ayush_term] + keywords
    for term in search_terms:
        results = search_icd(term, token, limit=5)
        for r in results:
            score = score_icd(ayush_term, r)
            if score >= 0.55:  # threshold
                icd_targets.append({
                    "code": r.get("theCode", ""),
                    "display": normalize_field(r.get("title", "")),
                    "equivalence": "relatedto",
                    "score": round(score, 2)
                })
        time.sleep(0.1)  # rate-limit

    conceptmap_entry = {
        "resource": {
            "resourceType": "ConceptMap",
            "id": ayush_code,
            "status": "active",
            "sourceUri": "http://namaste.org/fhir/CodeSystem/ayush",
            "targetUri": "http://id.who.int/icd/release/11/mms",
            "group": []
        }
    }

    if icd_targets:
        conceptmap_entry["resource"]["group"].append({
            "source": "http://namaste.org/fhir/CodeSystem/ayush",
            "target": "http://id.who.int/icd/release/11/mms",
            "element": [{
                "code": ayush_code,
                "display": ayush_term,
                "target": icd_targets
            }]
        })

    FHIR_BUNDLE["entry"].append(conceptmap_entry)

    print(f"[{idx}/{len(namaste_data)}] {ayush_code} → {len(icd_targets)} ICD targets")

# ------------------------------
# Save FHIR bundle
# ------------------------------
with open(OUTPUT_FHIR_BUNDLE, "w", encoding="utf-8") as f:
    json.dump(FHIR_BUNDLE, f, indent=2, ensure_ascii=False)

print("✅ MMS ICD FHIR bundle saved:", OUTPUT_FHIR_BUNDLE)
