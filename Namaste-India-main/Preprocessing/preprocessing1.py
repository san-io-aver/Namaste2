import csv
import json
import re
from pathlib import Path
import spacy

# ------------------------------
# Load spaCy model
# ------------------------------
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    raise RuntimeError("⚠️ Please run: python -m spacy download en_core_web_sm")

# ------------------------------
# Utility functions
# ------------------------------
def clean_text(text: str) -> str:
    """Normalize text by stripping, removing HTML tags, collapsing spaces."""
    if not text:
        return ""
    text = re.sub(r"<.*?>", " ", text)  # remove HTML tags
    text = re.sub(r"\s+", " ", text)    # collapse whitespace
    return text.strip()

def create_token_lists(sentence: str):
    """Split sentences by commas into simple tokens."""
    return [s.lower().strip() for s in sentence.split(",") if s.strip()]

def extract_keywords(text: str):
    """Extract structured keywords using spaCy patterns."""
    doc = nlp(text)
    keywords = set()

    for token in doc:
        # Pattern 1: NOUN + prep + NOUN
        if token.pos_ == "NOUN":
            for child in token.children:
                if child.dep_ == "prep":
                    for obj in child.children:
                        if obj.pos_ == "NOUN":
                            keywords.add(f"{token.text} {child.text} {obj.text}".lower())

        # Pattern 2: VERB + dobj
        if token.pos_ == "VERB":
            for child in token.children:
                if child.dep_ == "dobj" and child.pos_ == "NOUN":
                    keywords.add(f"{token.text} {child.text}".lower())

        # Pattern 3: Adjective + Noun
        if token.pos_ == "NOUN":
            for child in token.children:
                if child.dep_ == "amod":
                    keywords.add(f"{child.text} {token.text}".lower())

    return list(keywords)

# ------------------------------
# Main preprocessing
# ------------------------------
def preprocess_namaste(csv_path: Path, output_path: Path, max_rows=None):
    preprocessed = []

    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)

        for i, row in enumerate(reader):
            if max_rows and i >= max_rows:
                break

            ayush_code = clean_text(row.get("namc_code", ""))
            name_eng   = clean_text(row.get("name_english", ""))
            long_def   = clean_text(row.get("long_definition", ""))

            if not ayush_code or not name_eng:
                continue  # skip incomplete rows

            # Tokenize
            sent_list = create_token_lists(name_eng) + create_token_lists(long_def)

            # Keyword extraction
            row_keywords = set()
            for sent in sent_list:
                row_keywords.update(extract_keywords(sent))

            preprocessed.append({
                "ayush_code": ayush_code,
                "ayush_term": name_eng,
                "long_definition": long_def,
                "keywords": sorted(row_keywords)
            })

    # Save JSON
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(preprocessed, f, indent=2, ensure_ascii=False)

    print(f"✅ Preprocessing complete. {len(preprocessed)} entries saved → {output_path}")

# ------------------------------
# Entry point
# ------------------------------
if __name__ == "__main__":
    INPUT_CSV = Path("./NAMASTE/namaste_ayurveda.csv")
    OUTPUT_JSON = Path("./NAMASTE/namaste_preprocessed.json")

    preprocess_namaste(INPUT_CSV, OUTPUT_JSON, max_rows=None)
