import csv
import json
import re
import time
from pathlib import Path
import requests
import spacy
from rapidfuzz import fuzz  # make sure installed: pip install rapidfuzz

# ------------------------------
# Load spaCy model
# ------------------------------
nlp = spacy.load("en_core_web_sm")

# ------------------------------
# Utility: normalize ICD fields safely
# ------------------------------
def normalize_field(field):
    """
    Normalize ICD API fields into a plain string.
    Handles dicts, strings, None, etc.
    """
    if isinstance(field, dict):
        return field.get("value", "").strip()
    elif isinstance(field, str):
        return field.strip()
    else:
        return ""

# ------------------------------
# Keyword extraction
# ------------------------------
def create_token_lists(sentence):
    return [s.lower().strip() for s in sentence.split(",") if s.strip()]

def get_keywords(text):
    doc = nlp(text)
    keywords = []

    for token in doc:
        # Pattern 1: NOUN + prep + NOUN
        if token.pos_ == "NOUN":
            for child in token.children:
                if child.dep_ == "prep":
                    for obj in child.children:
                        if obj.pos_ == "NOUN":
                            keywords.append(f"{token.text} {child.text} {obj.text}")

        # Pattern 2: VERB + dobj
        if token.pos_ == "VERB":
            for child in token.children:
                if child.dep_ == "dobj" and child.pos_ == "NOUN":
                    keywords.append(f"{token.text} {child.text}")

        # Pattern 3: Adjective + Noun
        if token.pos_ == "NOUN":
            for child in token.children:
                if child.dep_ == "amod":
                    keywords.append(f"{child.text} {token.text}")

    return keywords

# ------------------------------
# ICD-11 API integration (TM2)
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/tm2"

def get_icd_token():
    token_endpoint = "https://icdaccessmanagement.who.int/connect/token"
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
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

def search_icd(term, token, limit=5):
    search_url = f"{ICD_BASE_URL}/search"
    search_params = {
        "q": term,
        "flatResults": "true",
        "limit": limit,
        "useFlexisearch": "true"
    }
    resp = requests.get(search_url, headers=make_headers(token), params=search_params)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []


# ------------------------------
# Scoring function
# ------------------------------
def better_score_candidate(query, long_def, icd_entity, keywords):
    icd_title = normalize_field(icd_entity.get("title", ""))
    icd_def   = normalize_field(icd_entity.get("definition", ""))

    # Extract synonyms
    synonyms = []
    raw_labels = [
        pv.get("label", "")
        for pv in icd_entity.get("matchingPVs", [])
        if pv.get("propertyId") == "Synonym"
    ]
    for s in raw_labels:
        synonyms.append(re.sub(r"<.*?>", "", s).lower())

    # Similarities
    title_sim = fuzz.token_set_ratio(query.lower(), icd_title.lower()) / 100
    def_sim   = fuzz.token_set_ratio(long_def.lower(), icd_def.lower()) / 100 if long_def else 0

    # Keyword overlap with title or synonyms
    kw_overlap = sum(
        1 for kw in keywords
        if kw.lower() in icd_title.lower() or any(kw.lower() in syn for syn in synonyms)
    ) / (len(keywords) or 1)

    # Weighted score
    score = 0.5 * title_sim + 0.3 * def_sim + 0.2 * kw_overlap
    return score

# ------------------------------
# Process NAMASTE CSV and map ICD
# ------------------------------
def extract_and_map(csv_path, token, max_rows=50, threshold=0.40):
    all_results = []
    try:
        with open(csv_path, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for i, row in enumerate(reader):
                if i >= max_rows:
                    break

                ayush_code = row.get("namc_code", "").strip()
                if not ayush_code:
                    continue

                name_eng = row.get("name_english", "").strip()
                long_def = row.get("long_definition", "").strip()

                sent_list = create_token_lists(name_eng) + create_token_lists(long_def)
                row_keywords = []
                keyword_map = {}

                for sent in sent_list:
                    kws = get_keywords(sent)
                    row_keywords.extend(kws)

                    for kw in kws:
                        if kw in keyword_map:
                            continue
                        keyword_map[kw] = []
                        icd_results = search_icd(kw, token, limit=5)
                        for res in icd_results:
                            score = better_score_candidate(name_eng, long_def, res, row_keywords)
                            print("score: ", score)
                            if score >= threshold:
                                print("score above threshold: ", score)
                                icd_code = res.get("theCode", "")
                                icd_title = normalize_field(res.get("title", ""))
                                icd_def = normalize_field(res.get("definition", ""))

                                raw_labels = [
                                    pv.get("label", "")
                                    for pv in res.get("matchingPVs", [])
                                    if pv.get("propertyId") == "Synonym"
                                ]
                                synonyms = [re.sub(r"<.*?>", "", label).lower() for label in raw_labels]

                                keyword_map[kw].append({
                                    "code": icd_code,
                                    "title": icd_title,
                                    "definition": icd_def,
                                    "synonyms": synonyms,
                                    "score": round(score, 3)
                                })

                                print(f"[{ayush_code}] '{kw}' → {icd_code}: {icd_title} (score={score:.2f})")

                        time.sleep(0.1)  # rate limit protection

                all_results.append({
                    "ayush_code": ayush_code,
                    "ayush_term": name_eng,
                    "keywords": row_keywords,
                    "icd_mapping": keyword_map
                })
    except KeyboardInterrupt:
        print("Keyboard interrupt, stopping early...")
    finally:
        with open("namaste_icd_keyword_results.json", "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved ICD keyword mappings for {len(all_results)} AYUSH codes → namaste_icd_keyword_results.json")

# ------------------------------
# Main
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    tkn = get_icd_token()
    extract_and_map(NAMASTE_CSV_PATH, tkn, max_rows=50, threshold=0.55)