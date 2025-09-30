'''import csv
from difflib import SequenceMatcher
import json
import re
import time
from pathlib import Path
import requests
from keywords import create_token_lists, get_keywords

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
    search_url = f"{ICD_BASE_URL}/search"
    autocode_url= f"{ICD_BASE_URL}/autocode"
    search_params = {
    "q": term,
    "flatResults": "true",
    "limit": limit,
    "useFlexisearch": "true"   # <-- enables flexible search
    }
    auto_params = {
        "searchText": "Internal burning sensation disorder",
        "flatResults": "true",
        "useFlexisearch": "true"
    }
    resp = requests.get(search_url, headers=make_headers(token), params=search_params)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []


def extract_and_map(csv_path, token, max_rows=50):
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
                            
                            icd_code = res.get("theCode", "")
                            title_obj = res.get("title", "")
                            icd_title = title_obj.get("value", "") if isinstance(title_obj, dict) else str(title_obj)
                            definition_obj = res.get("definition", {})
                            icd_def = definition_obj.get("value", "") if isinstance(definition_obj, dict) else ""
                            #synonyms = [syn.get("label", "") for syn in res.get("synonyms", [])]
                            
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
                                "synonyms": list(synonyms)
                            })

                            print(f"[{ayush_code}] '{kw}' → {icd_code}: {icd_title}")
                            #print(str(res))
                        time.sleep(0.1)  # rate limit protection

                all_results.append({
                    "ayush_code": ayush_code,
                    "ayush_term": name_eng,
                    "keywords": row_keywords,
                    "icd_mapping": keyword_map
                })
    except KeyboardInterrupt:
        print("keyboardd interrupt hogyaa reee")
    # Save JSON
    finally:
        with open("namaste_icd_keyword_results.json", "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved ICD keyword mappings for {len(all_results)} AYUSH codes → namaste_icd_keyword_results.json")

def score_candidate(query, icd_entity, keywords):
    icd_title = icd_entity.get("title", {}).get("value", "").lower()
    synonyms = [s.get("label") for s in icd_entity.get("synonym", [])]

    # string similarity
    sim = SequenceMatcher(None, query.lower(), icd_title).ratio()

    # keyword overlap
    coverage = sum(1 for k in keywords if k in icd_title) / (len(keywords) or 1)

    # synonym match bonus
    syn_bonus = any(k in (syn.lower() for syn in synonyms) for k in keywords)

    score = 0.5*sim + 0.3*coverage + (0.2 if syn_bonus else 0)
    return score
# ------------------------------
# Main
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    token = get_icd_token()
    extract_and_map(NAMASTE_CSV_PATH, token, max_rows=50)
'''


#new code
import csv
import json
import re
import time
from pathlib import Path
from difflib import SequenceMatcher
import requests
import spacy
from rapidfuzz import fuzz  # better & faster than fuzzywuzzy

# ------------------------------
# Load spaCy model
# ------------------------------
nlp = spacy.load("en_core_web_sm")

# ------------------------------
# Keyword extraction
# ------------------------------
def get_keywords(text):
    if not text:
        return []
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

    return list(set(keywords))  # unique only


# ------------------------------
# ICD-11 API integration
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def get_icd_token():
    token_endpoint = "https://icdaccessmanagement.who.int/connect/token"
    client_id = "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802"
    client_secret = "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY="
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
        "API-Version": "v2",
    }

def search_icd(term, token, limit=5):
    search_url = f"{ICD_BASE_URL}/search"
    params = {
        "q": term,
        "flatResults": "true",
        "limit": limit,
        "useFlexisearch": "true",  # flexible search
    }
    resp = requests.get(search_url, headers=make_headers(token), params=params)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []


# ------------------------------
# Scoring function (Improved)
# ------------------------------
def better_score_candidate(query, ayush_def, icd_entity, keywords):
    icd_title = icd_entity.get("title", {}).get("value", "").lower()
    icd_def = icd_entity.get("definition", {}).get("value", "").lower()
    synonyms = [s.get("label", "").lower() for s in icd_entity.get("synonym", [])]

    # 1. Fuzzy token sort ratio (word order robust)
    string_sim = fuzz.token_sort_ratio(query.lower(), icd_title) / 100.0

    # 2. Proper keyword overlap using set intersection
    keyword_tokens = set([w.lower() for kw in keywords for w in kw.split()])
    title_tokens = set(icd_title.split())
    keyword_overlap = len(keyword_tokens & title_tokens) / (len(keyword_tokens) or 1)

    # 3. Synonym overlap proportional
    synonym_overlap = len(keyword_tokens & set(" ".join(synonyms).split())) / (len(keyword_tokens) or 1)

    # 4. Semantic definition similarity (spaCy embeddings)
    def_sim = 0.0
    if icd_def and ayush_def:
        try:
            def_sim = nlp(ayush_def).similarity(nlp(icd_def))
        except:
            def_sim = 0.0

    # Weighted final score
    score = (0.4 * string_sim +
             0.25 * keyword_overlap +
             0.15 * synonym_overlap +
             0.2 * def_sim)

    return round(score, 3)


# ------------------------------
# Main mapping logic
# ------------------------------
def extract_and_map(csv_path, token, max_rows=50, threshold=0.5):
    all_results = []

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

            # Extract keywords from definition + name
            row_keywords = get_keywords(name_eng) + get_keywords(long_def)
            row_keywords = list(set(row_keywords))

            best_match = None
            best_score = 0.0

            for query in [name_eng, long_def] + row_keywords:
                if not query:
                    continue

                icd_results = search_icd(query, token, limit=5)
                for res in icd_results:
                    score = better_score_candidate(query, long_def, res, row_keywords)

                    if score > best_score:
                        icd_code = res.get("theCode", "")
                        icd_title = res.get("title", {}).get("value", "")
                        best_match = {
                            "ayush_code": ayush_code,
                            "ayush_term": name_eng or row.get("namc_term", ""),
                            "query_used": query,
                            "icd_code": icd_code,
                            "icd_title": icd_title,
                            "score": score,
                        }
                        best_score = score

                time.sleep(0.1)  # rate limit

            if best_match and best_score >= threshold:
                all_results.append(best_match)
            else:
                print(f"❌ No strong ICD match for {ayush_code} ({name_eng})")

    # Save JSON
    with open("namaste_icd_bestmatch.json", "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved best ICD matches for {len(all_results)} AYUSH codes → namaste_icd_bestmatch.json")


# ------------------------------
# Main
# ------------------------------
if __name__ == "__main__":
    NAMASTE_CSV_PATH = Path("./NAMASTE/namaste_ayurveda.csv")
    token = get_icd_token()
    extract_and_map(NAMASTE_CSV_PATH, token, max_rows=50, threshold=0.55)
