'''''''''''''''''''''''''''''''''''''''''''''''''''''

'import requests
import csv
import json
import time
from pathlib import Path

# ------------------------------
# 1. OAuth2 Tokenz
# ------------------------------
def get_icd_token():
    token_endpoint = 'https://icdaccessmanagement.who.int/connect/token'
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    scope = 'icdapi_access'
    grant_type = 'client_credentials'

    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': scope,
        'grant_type': grant_type
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}

    try:
        resp = requests.post(token_endpoint, data=payload, headers=headers)
        resp.raise_for_status()
        token_response = resp.json()
        print("✅ Token obtained successfully!")
        return token_response['access_token']
    except requests.exceptions.HTTPError as e:
        print("❌ HTTPError while fetching token")
        print("Status code:", resp.status_code)
        print("Response text:", resp.text)   # <-- WHO usually explains the reason
        raise e
    except Exception as e:
        print("❌ Unexpected error while fetching token:", e)
        raise e


def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }



# ------------------------------
# 2. ICD-11 Search & Details
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def search_icd(term, token, limit=3):
    url = f"{ICD_BASE_URL}/search"
    params = {"q": term, "flatResults": "true", "limit": limit}
    response = requests.get(url, headers=make_headers(token), params=params)
    if response.status_code == 200:
        return response.json().get("destinationEntities", [])
    else:
        print(f"Error searching '{term}': {response.status_code}")
        return []

def get_icd_details(code, token):
    url = f"{ICD_BASE_URL}/entity/{code}"
    response = requests.get(url, headers=make_headers(token))
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching code {code}: {response.status_code}")
        return {}

# ------------------------------
# 3. FHIR ConceptMap Builder
# ------------------------------
def build_concept_map_entry(ayush_code, icd_code, icd_title):
    return {
        "code": ayush_code,
        "target": [
            {
                "code": icd_code,
                "display": icd_title
            }
        ]
    }

def build_concept_map_resource(entries):
    return {
        "resourceType": "ConceptMap",
        "status": "active",
        "group": [
            {
                "source": "NAMASTE",
                "target": "ICD-11",
                "element": entries
            }
        ]
    }

# ------------------------------
# 4. CSV Processing
# ------------------------------

def process_namaste_csv(csv_path, token):
    entries = []
    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)

        required_cols = {"namc_code"}
        if not required_cols.issubset(reader.fieldnames):
            raise ValueError(f"CSV must have at least columns: {required_cols}, but found: {reader.fieldnames}")

        for row in reader:
            ayush_code = row.get("namc_code", "").strip()

            # Candidate terms to try in order
            candidates = [
                row.get("name_english", "").strip(),
                row.get("short_definition", "").strip(),
                row.get("long_definition", "").strip(),
                row.get("namc_term", "").strip(),
            ]
            candidates = [c for c in candidates if c]  # drop empties

            if not ayush_code or not candidates:
                print(f"⚠️ Skipping row with missing data: {row}")
                continue

            icd_results = []
            ayush_term_used = None

            # Try candidates one by one until something matches
            for candidate in candidates:
                results = search_icd(candidate, token)
                if results:
                    icd_results = results
                    ayush_term_used = candidate
                    break  # stop once a match is found

            if not icd_results:
                print(f"❌ No ICD match found for any candidate in row {ayush_code}")
                continue

            # Take top ICD result
            top_icd = icd_results[0]
            icd_code = top_icd.get("id", "").split("/")[-1]
            raw_title = top_icd.get("title", {})
            icd_title = raw_title.get("value") if isinstance(raw_title, dict) else raw_title

            entries.append(build_concept_map_entry(ayush_code, icd_code, icd_title))

            print(f"✅ Matched {ayush_code} using '{ayush_term_used}' → {icd_code}: {icd_title}")

            time.sleep(0.1)  # rate limit pause

    return entries


# ------------------------------
# 5. Main Pipeline
# ------------------------------
if __name__ == "__main__":
    # 1. OAuth2 Credentials
    CLIENT_ID = "YOUR_CLIENT_ID"
    CLIENT_SECRET = "YOUR_CLIENT_SECRET"
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_unani.csv")
    OUTPUT_JSON_PATH = Path("namaste_to_icd_conceptmap.json")
    
    # 2. Get token
    token = get_icd_token()
    print("✅ ICD-11 Access token obtained")
    
    # 3. Process NAMASTE CSV
    conceptmap_entries = process_namaste_csv(NAMASTE_CSV_PATH, token)
    print(f"✅ Processed {len(conceptmap_entries)} AYUSH terms")
    
    # 4. Build FHIR ConceptMap
    conceptmap_json = build_concept_map_resource(conceptmap_entries)
    
    # 5. Save JSON to file
    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(conceptmap_json, f, indent=2, ensure_ascii=False)
    print(f"✅ ConceptMap JSON saved to {OUTPUT_JSON_PATH}")
''''''''''''



'''

'''''''''

import requests
import csv
import json
import time
import re
from pathlib import Path
from difflib import SequenceMatcher

# ------------------------------
# 1. OAuth2 Token
# ------------------------------
def get_icd_token():
    token_endpoint = 'https://icdaccessmanagement.who.int/connect/token'
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    scope = 'icdapi_access'
    grant_type = 'client_credentials'

    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': scope,
        'grant_type': grant_type
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}

    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()['access_token']


def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }

# ------------------------------
# 2. ICD-11 Search
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def search_icd(term, token, limit=5):
    url = f"{ICD_BASE_URL}/search"
    params = {"q": term, "flatResults": "true", "limit": limit}
    response = requests.get(url, headers=make_headers(token), params=params)
    if response.status_code == 200:
        return response.json().get("destinationEntities", [])
    else:
        return []


# ------------------------------
# 3. Helpers for mapping
# ------------------------------
STOPWORDS = {"the","and","or","of","in","a","an","to","is","are","with","by"}

def normalize_text(s):
    s = s.lower()
    s = re.sub(r"[\[\]\(\)\,;\"\/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def extract_keywords(long_def, top_k=10):
    txt = normalize_text(long_def)
    tokens = [t for t in re.findall(r"[a-zA-Z]+", txt) if t not in STOPWORDS and len(t) > 3]
    return tokens[:top_k]

def score_candidate(query, icd_title, keywords):
    title = (icd_title or "").lower()
    sim = SequenceMatcher(None, query.lower(), title).ratio()
    present = sum(1 for k in keywords if k in title)
    coverage = present / len(keywords) if keywords else 0
    score = 0.6 * sim + 0.4 * coverage
    return score

def determine_equivalence(score):
    if score >= 0.85:
        return "equivalent"
    elif score >= 0.6:
        return "narrower"
    elif score >= 0.4:
        return "relatedto"
    else:
        return "unmapped"


# ------------------------------
# 4. ConceptMap Builders
# ------------------------------
def build_concept_map_entry(ayush_code, ayush_term, targets):
    return {
        "code": ayush_code,
        "display": ayush_term,
        "target": targets
    }

def build_concept_map_resource(entries):
    return {
        "resourceType": "ConceptMap",
        "status": "active",
        "group": [
            {
                "source": "NAMASTE",
                "target": "ICD-11",
                "element": entries
            }
        ]
    }

# ------------------------------
# 5. CSV Processing
# ------------------------------
def process_namaste_csv(csv_path, token):
    entries = []
    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            ayush_code = row.get("namc_code", "").strip()
            if not ayush_code:
                continue

            # Build candidate queries
            candidates = [
                row.get("name_english", "").strip(),
                row.get("short_definition", "").strip(),
                row.get("namc_term", "").strip()
            ]
            long_def = row.get("long_definition", "").strip()
            keywords = extract_keywords(long_def)
            candidates.extend(keywords)
            candidates = [c for c in candidates if c]
            for c in candidates:
                print(c)
            targets = []
            seen_icd = set()

            for cand in candidates:
                icd_results = search_icd(cand, token)
                for res in icd_results:
                    icd_code = res.get("id", "").split("/")[-1]
                    title_obj = res.get("title", {})
                    icd_title = title_obj.get("value") if isinstance(title_obj, dict) else title_obj

                    if icd_code in seen_icd:
                        continue
                    seen_icd.add(icd_code)

                    score = score_candidate(cand, icd_title, keywords)
                    eq = determine_equivalence(score)

                    targets.append({
                        "code": icd_code,
                        "display": icd_title,
                        "equivalence": eq,
                        "score": round(score, 3),
                        "query_used": cand
                    })

                time.sleep(0.05)  # avoid rate limits

            if targets:
                entries.append(build_concept_map_entry(ayush_code, row.get("name_english") or row.get("namc_term"), targets))
            else:
                print(f"❌ No ICD match for {ayush_code}")

    return entries


# ------------------------------
# 6. Main Pipeline
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    OUTPUT_JSON_PATH = Path("namaste_to_icd_conceptmap.json")
    
    token = get_icd_token()
    conceptmap_entries = process_namaste_csv(NAMASTE_CSV_PATH, token)
    conceptmap_json = build_concept_map_resource(conceptmap_entries)
    
    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(conceptmap_json, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Saved ConceptMap with {len(conceptmap_entries)} mapped AYUSH codes")
'''''''''
'''''''''

import requests
import csv
import json
import time
import re
from pathlib import Path
from difflib import SequenceMatcher

# ------------------------------
# 1. OAuth2 Token
# ------------------------------
def get_icd_token():
    token_endpoint = 'https://icdaccessmanagement.who.int/connect/token'
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    scope = 'icdapi_access'
    grant_type = 'client_credentials'

    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': scope,
        'grant_type': grant_type
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}

    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()['access_token']


def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }

# ------------------------------
# 2. ICD-11 Search
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def search_icd(term, token, limit=5):
    url = f"{ICD_BASE_URL}/search"
    params = {"q": term, "flatResults": "true", "limit": limit}
    response = requests.get(url, headers=make_headers(token), params=params)
    if response.status_code == 200:
        return response.json().get("destinationEntities", [])
    else:
        print(f"❌ ICD search error for '{term}': {response.status_code}")
        return []

# ------------------------------
# 3. Helpers for mapping
# ------------------------------
STOPWORDS = {"the","and","or","of","in","a","an","to","is","are","with","by"}

def normalize_text(s):
    s = s.lower()
    s = re.sub(r"[\[\]\(\)\,;\"\/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def extract_keywords(long_def, top_k=10):
    txt = normalize_text(long_def)
    tokens = [t for t in re.findall(r"[a-zA-Z]+", txt) if t not in STOPWORDS and len(t) > 3]
    return tokens[:top_k]

def score_candidate(query, icd_title, keywords):
    title = (icd_title or "").lower()
    sim = SequenceMatcher(None, query.lower(), title).ratio()
    present = sum(1 for k in keywords if k in title)
    coverage = present / len(keywords) if keywords else 0
    score = 0.6 * sim + 0.4 * coverage
    return score

def determine_equivalence(score):
    if score >= 0.85:
        return "equivalent"
    elif score >= 0.6:
        return "narrower"
    elif score >= 0.4:
        return "relatedto"
    else:
        return "unmapped"

# ------------------------------
# 4. ConceptMap Builders
# ------------------------------
def build_concept_map_entry(ayush_code, ayush_term, targets):
    return {
        "code": ayush_code,
        "display": ayush_term,
        "target": targets
    }

def build_concept_map_resource(entries):
    return {
        "resourceType": "ConceptMap",
        "status": "active",
        "group": [
            {
                "source": "NAMASTE",
                "target": "ICD-11",
                "element": entries
            }
        ]
    }

# ------------------------------
# 5. CSV Processing
# ------------------------------
def process_namaste_csv(csv_path, token):
    entries = []
    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            ayush_code = row.get("numc_code", "").strip()
            if not ayush_code:
                continue

            # Candidate queries
            candidates = [
                row.get("namc_term_word", "").strip(),
                row.get("name_english", "").strip()
            ]
            sd_words = re.findall(r"\b\w+\b", row.get("short_definition", "").strip().lower()) #short definition words
            candidates.extend(sd_words)

            
            long_def = row.get("long_definition", "").strip()
            keywords = extract_keywords(long_def)
            ld_words = re.findall(r"\b\w+\b",keywords.strip().lower()) #long definition keywords
            candidates.extend(ld_words)
            candidates = [c for c in candidates if c]

            targets = []
            seen_icd = set()





            for cand in candidates:
                icd_results = search_icd(cand, token)

                for res in icd_results:
                    
                    icd_code = res.get("id", "").split("/")[-1]
                    title_obj = res.get("title", {})
                    icd_title = title_obj.get("value") if isinstance(title_obj, dict) else title_obj

                    if icd_code in seen_icd:
                        continue
                    seen_icd.add(icd_code)

                    score = score_candidate(cand, icd_title, keywords)
                    eq = determine_equivalence(score)

                    targets.append({
                        "code": icd_code,
                        "display": icd_title,
                        "equivalence": eq,
                        "score": round(score, 3),
                        "query_used": cand
                    })

                time.sleep(0.05)

            if targets:
                ayush_display = row.get("short_definition_translation") or row.get("numc_term_word") or row.get("arabic_term_word")
                entries.append(build_concept_map_entry(ayush_code, ayush_display, targets))
            else:
                print(f"❌ No ICD match for {ayush_code}")

    return entries

# ------------------------------
# 6. Main Pipeline
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    OUTPUT_JSON_PATH = Path("namaste_to_icd_conceptmap.json")
    
    token = get_icd_token()
    conceptmap_entries = process_namaste_csv(NAMASTE_CSV_PATH, token)
    conceptmap_json = build_concept_map_resource(conceptmap_entries)
    
    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(conceptmap_json, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Saved ConceptMap with {len(conceptmap_entries)} mapped AYUSH codes")
'''''''''

import requests
import csv
import json
import time
import re
from pathlib import Path
from difflib import SequenceMatcher

# ------------------------------
# 1. ICD OAuth2 Token
# ------------------------------
def get_icd_token():
    token_endpoint = 'https://icdaccessmanagement.who.int/connect/token'
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    scope = 'icdapi_access'
    grant_type = 'client_credentials'

    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': scope,
        'grant_type': grant_type
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}

    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()['access_token']


def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }


# ------------------------------
# 2. ICD Search
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def search_icd(term, token, limit=5):
    """Search ICD for a single keyword"""
    url = f"{ICD_BASE_URL}/search"
    params = {"q": term, "flatResults": "true", "limit": limit}
    response = requests.get(url, headers=make_headers(token), params=params)
    if response.status_code == 200:
        return response.json().get("destinationEntities", [])
    else:
        return []


# ------------------------------
# 3. Text / Keyword Helpers
# ------------------------------
STOPWORDS = {"the", "and", "or", "of", "in", "a", "an", "to", "is", "are", "with", "by"}

def normalize_text(text):
    text = (text or "").lower()
    text = re.sub(r"[\[\]\(\)\,;\"\/\-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def extract_keywords(text, top_k=10):
    text = normalize_text(text)
    tokens = [t for t in re.findall(r"[a-zA-Z]+", text) if t not in STOPWORDS and len(t) > 3]
    return tokens[:top_k]

def score_candidate(keywords, icd_title):
    title = normalize_text(icd_title)
    if not title:
        return 0.0
    coverage = sum(1 for kw in keywords if kw in title) / len(keywords) if keywords else 0
    sim = SequenceMatcher(None, " ".join(keywords), title).ratio()
    return 0.6 * sim + 0.4 * coverage

def determine_equivalence(score):
    if score >= 0.85:
        return "equivalent"
    elif score >= 0.6:
        return "narrower"
    elif score >= 0.4:
        return "relatedto"
    else:
        return "unmapped"


# ------------------------------
# 4. FHIR ConceptMap Builders
# ------------------------------
def build_concept_map_entry(ayush_code, ayush_term, targets):
    return {
        "code": ayush_code,
        "display": ayush_term,
        "target": targets
    }

def build_concept_map_resource(entries):
    return {
        "resourceType": "ConceptMap",
        "status": "active",
        "group": [
            {
                "source": "NAMASTE",
                "target": "ICD-11",
                "element": entries
            }
        ]
    }


# ------------------------------
# 5. Process NAMASTE CSV
# ------------------------------
def process_namaste_csv(csv_path, token):
    entries = []
    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            ayush_code = row.get("namc_code", "").strip()
            if not ayush_code:
                continue

            ayush_term = row.get("name_english", "").strip() or row.get("namc_term", "").strip()
            short_def = row.get("short_definition", "").strip()
            long_def = row.get("long_definition", "").strip()

            # Extract keywords from definitions
            keywords = extract_keywords(long_def or short_def)
            if not keywords:
                keywords = extract_keywords(ayush_term)

            targets = []
            seen_icd = set()

            for kw in keywords:
                icd_results = search_icd(kw, token)
                for res in icd_results:
                    icd_code = res.get("id", "").split("/")[-1]
                    title_obj = res.get("title", {})
                    icd_title = title_obj.get("value") if isinstance(title_obj, dict) else title_obj

                    if icd_code in seen_icd:
                        continue
                    seen_icd.add(icd_code)

                    score = score_candidate(keywords, icd_title)
                    eq = determine_equivalence(score)

                    targets.append({
                        "code": icd_code,
                        "display": icd_title,
                        "equivalence": eq,
                        "score": round(score, 3),
                        "keyword": kw
                    })

                time.sleep(0.05)  # rate limit pause

            if targets:
                entries.append(build_concept_map_entry(ayush_code, ayush_term, targets))
            else:
                print(f"❌ No ICD match for {ayush_code} ({ayush_term})")

    return entries


# ------------------------------
# 6. Main
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    OUTPUT_JSON_PATH = Path("namaste_to_icd_conceptmap.json")

    token = get_icd_token()
    conceptmap_entries = process_namaste_csv(NAMASTE_CSV_PATH, token)
    conceptmap_json = build_concept_map_resource(conceptmap_entries)

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(conceptmap_json, f, indent=2, ensure_ascii=False)

    print(f"✅ Saved ConceptMap with {len(conceptmap_entries)} mapped AYUSH codes")

