import csv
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
# Keyword extraction (exactly your logic)
# ------------------------------
def create_token_lists(sentence):
    sent_list = sentence.split(",")
    for sent in sent_list:
        sent = sent.lower()
    return sent_list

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
