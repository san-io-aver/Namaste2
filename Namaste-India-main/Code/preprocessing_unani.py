# preprocessing_unani.py

import pandas as pd
import re
import spacy
from pathlib import Path

# -----------------------------
# Load spaCy English model
# -----------------------------
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Model en_core_web_sm not found. Run: python -m spacy download en_core_web_sm")
    raise

# -----------------------------
# Helper functions
# -----------------------------

def clean_text(text: str) -> str:
    if pd.isna(text):
        return ""
    text = re.sub(r'[\n\r]', ' ', text)
    text = re.sub(r'[^a-zA-Z0-9\s]', '', text)   # keep only alphanum + space
    text = re.sub(r'\s+', ' ', text).strip()
    return text.lower()

def lemmatize_text(text: str) -> str:
    if not text:
        return ""
    doc = nlp(text)
    return ' '.join([token.lemma_ for token in doc if not token.is_stop])

def generate_ontology_branches(code: str) -> list:
    if pd.isna(code) or not code:
        return []
    parts = re.split(r'(\d+)', code)
    branches = []
    current = ""
    for p in parts:
        if p:
            current += p
            branches.append(current)
    return branches

def extract_entities(text: str) -> list:
    if not text:
        return []
    doc = nlp(text)
    return [(ent.text, ent.label_) for ent in doc.ents]

# -----------------------------
# Unani preprocessing function
# -----------------------------

def preprocess_unani(csv_path: str, output_json: str):
    print(f"Reading CSV from: {csv_path}")
    df = pd.read_csv(csv_path)
    print(f"Columns in CSV: {df.columns.tolist()}")
    print(f"Number of rows read: {len(df)}")

    if df.empty:
        print("CSV is empty! Check the file.")
        return

    # Clean Arabic + Romanized terms
    df['arabic_term_clean'] = df['arabic_term_word'].fillna('').str.strip()
    df['numc_term_word_clean'] = df['numc_term_word'].apply(clean_text)

    # Clean + lemmatize English definitions
    df['short_definition_clean'] = df['short_definition_translation'].apply(clean_text)
    df['short_definition_lem'] = df['short_definition_clean'].apply(lemmatize_text)

    df['definition_clean'] = df['definition'].apply(clean_text)
    df['definition_lem'] = df['definition_clean'].apply(lemmatize_text)

    # Generate ontology branches
    df['ontology_branches'] = df['numc_code'].apply(generate_ontology_branches)

    # Extract entities
    df['entities'] = df['definition'].apply(extract_entities)

    print("Columns after processing:", df.columns.tolist())

    # Keep relevant columns
    preprocessed_df = df[[
        'ser', 'numc_id', 'numc_code', 'arabic_term_clean', 'numc_term_word_clean',
        'short_definition_clean', 'short_definition_lem',
        'definition_clean', 'definition_lem',
        'ontology_branches', 'entities'
    ]]

    print("Preview of preprocessed data:")
    print(preprocessed_df.head())

    # Save to JSON
    Path(output_json).parent.mkdir(parents=True, exist_ok=True)
    preprocessed_df.to_json(output_json, orient='records', force_ascii=False, indent=2)
    print(f"Preprocessed Unani dataset saved to: {output_json}")

# -----------------------------
# Example usage
# -----------------------------
if __name__ == "__main__":
    preprocess_unani(
        r"C:\Users\ragha\Namaste-India\NAMASTE\namaste_unani.csv",
        r"/NAMASTE/Preprocessing/unani_preprocessed.json"
    )
