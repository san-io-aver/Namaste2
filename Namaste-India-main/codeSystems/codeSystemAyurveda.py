import csv
import json
from pathlib import Path

def unani_to_codesystem(csv_path, output_path):
    codesystem = {
        "resourceType": "CodeSystem",
        "id": "namaste-unani",
        "url": "http://example.org/fhir/CodeSystem/namaste-unani",
        "name": "NAMASTE_Unani",
        "title": "NAMASTE – Unani Terminology",
        "status": "draft",
        "publisher": "NAMASTE Project",
        "content": "complete",
        "concept": []
    }

    with open(csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            concept = {
                "code": row["numc_code"].strip(),
                "display": row["short_definition_translation"].strip() or row["numc_term_word"].strip(),
                "designation": []
            }

            # Arabic original term
            if row.get("arabic_term_word", "").strip():
                concept["designation"].append({
                    "language": "ar",
                    "value": row["arabic_term_word"].strip()
                })

            # English transliteration
            if row.get("numc_term_word", "").strip():
                concept["designation"].append({
                    "language": "en",
                    "value": row["numc_term_word"].strip()
                })

            # Full definition
            if row.get("definition", "").strip() and row["definition"] != "-":
                concept["definition"] = row["definition"].strip()

            codesystem["concept"].append(concept)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(codesystem, f, ensure_ascii=False, indent=2)

    print(f"✅ CodeSystem created with {len(codesystem['concept'])} concepts → {output_path}")


if __name__ == "__main__":
    # Input CSV and output JSON path
    csv_file = Path("./namaste/namaste_unani.csv")  # <-- your Unani CSV
    output_file = Path("./unani_codesystem.json")

    unani_to_codesystem(csv_file, output_file)
