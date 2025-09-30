import csv
from difflib import SequenceMatcher
import json
import re
import time
from pathlib import Path
import requests
from icd_data import get_icd_token, make_headers, search_icd
from keywords import create_token_lists, get_keywords

ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"

def extract_and_map(csv_path, token, max_rows=50):
    csv_name = csv_path.split("/")[-1]
    all_results = []
    try:
        with open(csv_path, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for i, row in enumerate(reader):
                if i >= max_rows:
                    break
                if csv_name.lower().strip() == "namaste_ayurveda.csv":
                    print("ayurveda data present")
                    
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
                            icd_code = res.get("id", "").split("/")[-1]
                            title_obj = res.get("title", "")
                            icd_title = title_obj.get("value", "") if isinstance(title_obj, dict) else str(title_obj)
                            definition_obj = res.get("definition", {})
                            icd_def = definition_obj.get("value", "") if isinstance(definition_obj, dict) else ""
                            synonyms = [syn.get("label", "") for syn in res.get("synonyms", [])]

                            keyword_map[kw].append({
                                "code": icd_code,
                                "title": icd_title,
                                "definition": icd_def,
                                "synonyms": synonyms
                            })

                            print(f"[{ayush_code}] '{kw}' → {icd_code}: {icd_title}")

                        time.sleep(0.1)  # rate limit protection

                all_results.append({
                    "ayush_code": ayush_code,
                    "ayush_term": name_eng,
                    "keywords": row_keywords,
                    "icd_mapping": keyword_map
                })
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