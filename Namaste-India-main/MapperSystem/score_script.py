from rapidfuzz import fuzz



def normalize_field(field):

    if isinstance(field, dict):
        return field.get("value", "").strip()
    elif isinstance(field, str):
        return field.strip()
    else:
        return ""
    
    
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
