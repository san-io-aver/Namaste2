# preprocessing_siddha.py

import pandas as pd
import re
import spacy
from pathlib import Path

# -----------------------------
# Load spaCy English model
# -----------------------------
nlp = spacy.load("en_core_web_sm")

# -----------------------------
# Helper functions
# -----------------------------

def clean_text(text: str) -> str:
    """Remove unwanted characters, punctuation, and normalize whitespace"""
    if pd.isna(text):
        return ""
    text = re.sub(r'[\n\r]', ' ', text)  # remove newlines
    text = re.sub(r'[^a-zA-Z0-9\s]', '', text)  # keep alphanumeric only
    text = re.sub(r'\s+', ' ', text).strip()
    return text.lower()

def lemmatize_text(text: str) -> str:
    """Lemmatize English text and remove stopwords"""
    if not text:
        return ""
    doc = nlp(text)
    return ' '.join([token.lemma_ for token in doc if not token.is_stop])

def generate_ontology_branches(code: str) -> list:
    """Split code into hierarchical branches, e.g., AAA1.1 -> ['AAA', 'AAA1', 'AAA1.1']"""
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
    """Optional: extract named entities from definition"""
    if not text:
        return []
    doc = nlp(text)
    return [(ent.text, ent.label_) for ent in doc.ents]

# -----------------------------
# Siddha preprocessing function
# -----------------------------

def preprocess_siddha(csv_path: str, output_json: str):
    df = pd.read_csv(csv_path)

    # Clean Tamil + Romanized terms
    df['tamil_term_clean'] = df['tamil_term'].fillna('').str.strip()
    df['namc_term_word_clean'] = df['namc_term_word'].apply(clean_text)

    # Clean and lemmatize English definitions
    df['short_definition_clean'] = df['short_definition_translation'].apply(clean_text)
    df['short_definition_lem'] = df['short_definition_clean'].apply(lemmatize_text)

    df['definition_clean'] = df['definition'].apply(clean_text)
    df['definition_lem'] = df['definition_clean'].apply(lemmatize_text)

    # Generate ontology branches
    df['ontology_branches'] = df['namc_code'].apply(generate_ontology_branches)

    # Extract entities from definitions
    df['entities'] = df['definition'].apply(extract_entities)

    # Keep relevant columns for mapping/searching
    preprocessed_df = df[[
        'ser', 'namc_id', 'namc_code', 'tamil_term_clean', 'namc_term_word_clean',
        'short_definition_clean', 'short_definition_lem',
        'definition_clean', 'definition_lem', 'ontology_branches', 'entities', 'refn'
    ]]

    # Save to JSON (UTF-8)
    Path(output_json).parent.mkdir(parents=True, exist_ok=True)
    preprocessed_df.to_json(output_json, orient='records', force_ascii=False, indent=2)
    print(f"Preprocessed Siddha dataset saved to {output_json}")

# -----------------------------
# Example usage
# -----------------------------
if __name__ == "_main_":
    preprocess_siddha(
        r"C:\Users\ragha\Namaste-India\NAMASTE\namaste_siddha.csv",
        r"C:\Users\ragha\Namaste-India\NAMASTE\siddha_preprocessed.json"
    ) 