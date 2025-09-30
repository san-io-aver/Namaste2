import csv
import json
import re
import time
from pathlib import Path
import requests
import spacy
from rapidfuzz import fuzz  # make sure installed: pip install rapidfuzz
from icd_data import get_icd_token, search_icd
from nam_keywords import create_token_lists, get_keywords
from score_script import normalize_field. better_score_candidate

nlp = spacy.load("en_core_web_sm")





def extract_and_map(csv_path, token, max_rows=50, threshold=0.55):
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

                            if score >= threshold:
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
    NAMASTE_CSV_PATH = "H:\\EVERYTHING\\NAMASTE\\NAMASTE FILES\\namaste_ayurveda.csv"
    tkn = get_icd_token()
    extract_and_map(NAMASTE_CSV_PATH, tkn, max_rows=50, threshold=0.55)
