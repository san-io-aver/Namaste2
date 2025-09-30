import csv
import json

csv_file = "namaste_unani.csv"

# ---- Load CSV ----
with open(csv_file, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    rows = list(reader)

nodes = {}
tree = {}

# ---- Create nodes ----
for row in rows:
    code = row["numc_code"].strip()
    arabic_term = row["arabic_term_word"].strip()
    translit = row["numc_term_word"].strip()
    english = row["short_definition_translation"].strip()
    definition = row["definition"].strip()

    node = {
        "code": code,
        "display": english or arabic_term or translit,
        "designation": []
    }

    # Multilingual designations
    if arabic_term:
        node["designation"].append({
            "language": "ar",
            "use": {"code": "display"},
            "value": arabic_term
        })
    if translit:
        node["designation"].append({
            "language": "x-transliteration",
            "use": {"code": "synonym"},
            "value": translit
        })
    if english:
        node["designation"].append({
            "language": "en",
            "use": {"code": "preferred"},
            "value": english
        })
    if definition:
        node["definition"] = definition

    nodes[code] = node

# ---- Build hierarchy ----
for row in rows:
    code = row["numc_code"].strip()
    parent_code = None

    # infer parent
    if "." in code:  # e.g. A-5.1 → A-5
        parent_code = code.rsplit(".", 1)[0]
    elif "-" in code and code.count("-") > 1:  # e.g. UM-DIS-1 → UM-DIS
        parent_code = "-".join(code.split("-")[:-1])

    if parent_code and parent_code in nodes:
        parent = nodes[parent_code]
        parent.setdefault("concept", []).append(nodes[code])
    else:
        tree[code] = nodes[code]

# ---- Build CodeSystem ----
codesystem = {
    "resourceType": "CodeSystem",
    "id": "unani-ontology",
    "url": "http://example.org/fhir/CodeSystem/unani-ontology",
    "version": "1.0.0",
    "name": "UnaniOntology",
    "status": "active",
    "content": "complete",
    "hierarchyMeaning": "is-a",
    "concept": list(tree.values())
}

# ---- Save to file ----
with open("unani_codesystem.json", "w", encoding="utf-8") as f:
    json.dump(codesystem, f, ensure_ascii=False, indent=2)

print("✅ Unani CodeSystem written to unani_codesystem.json")
