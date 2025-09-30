import csv
from difflib import SequenceMatcher
import json
import re
import time
from pathlib import Path
import requests
import spacy

# ------------------------------
# Load spaCy model
# ------------------------------
nlp = spacy.load("en_core_web_sm")

# ------------------------------
# Keyword extraction
# ------------------------------
def create_token_lists(sentence):
    sent_list = sentence.split(",")
    return [s.strip().lower() for s in sent_list if s.strip()]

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
# ICD-11 API integration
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
    url = f"{ICD_BASE_URL}/search"
    params = {
        "q": term,
        "flatResults": "true",
        "limit": limit,
        "useFlexisearch": "true"
    }
    resp = requests.get(url, headers=make_headers(token), params=params)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []

# ------------------------------
# Process Siddha CSV
# ------------------------------
def extract_and_map_siddha(csv_path, token, max_rows=50):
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

                # Use only definition fields for keywords
                short_def = row.get("short_definition_translation", "").strip()
                long_def = row.get("definition", "").strip()

                sent_list = create_token_lists(short_def) + create_token_lists(long_def)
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
                            icd_code = res.get("theCode", "")
                            title_obj = res.get("title", "")
                            icd_title = title_obj.get("value", "") if isinstance(title_obj, dict) else str(title_obj)
                            definition_obj = res.get("definition", {})
                            icd_def = definition_obj.get("value", "") if isinstance(definition_obj, dict) else ""

                            raw_labels = [
                                pv["label"]
                                for pv in res.get("matchingPVs", [])
                                if pv.get("propertyId") == "Synonym"
                            ]
                            synonyms = [re.sub(r"<.*?>", "", label) for label in raw_labels]

                            keyword_map[kw].append({
                                "code": icd_code,
                                "title": icd_title,
                                "definition": icd_def,
                                "synonyms": synonyms
                            })

                            print(f"[{ayush_code}] '{kw}' → {icd_code}: {icd_title}")

                        time.sleep(0.1)  # avoid rate limit

                all_results.append({
                    "ayush_code": ayush_code,
                    "short_definition_translation": short_def,
                    "definition": long_def,
                    "keywords": row_keywords,
                    "icd_mapping": keyword_map
                })
    finally:
        with open("siddha_icd_keyword_results.json", "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved ICD keyword mappings for {len(all_results)} Siddha codes → siddha_icd_keyword_results.json")

# ------------------------------
# Main
# ------------------------------
if __name__ == "__main__":
    SIDDHA_CSV_PATH = Path("./NAMASTE/namaste_siddha.csv")
    token = get_icd_token()
    extract_and_map_siddha(SIDDHA_CSV_PATH, token, max_rows=50)
