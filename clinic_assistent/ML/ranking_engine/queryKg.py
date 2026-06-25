import json
import argparse
import traceback
import sys
from .buildKg import GraphManager


def extract_cuis(items):
    """
    Extract CUI values from normalized pipeline output.
    Supports:
    [
      {"input": "...", "matches": [{"cui":"C001"}]}
    ]
    """
    cuis = []

    for item in items:
        for match in item.get("matches", []):
            cui = match.get("cui")
            if cui:
                cuis.append(cui)

    return list(set(cuis))


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--symptoms", type=str)
        parser.add_argument("--findings", type=str)

        args = parser.parse_args()

        symptomCuis = []
        findingCuis = []

        if args.symptoms:
            symptoms_data = json.loads(args.symptoms)
            symptomCuis = extract_cuis(symptoms_data)

        if args.findings:
            findings_data = json.loads(args.findings)
            findingCuis = extract_cuis(findings_data)

        print("symptomCuis:", symptomCuis, file=sys.stderr)
        print("findingCuis:", findingCuis, file=sys.stderr)

        gm = GraphManager()

        diseases = gm.fetchDiseases(symptomCuis=symptomCuis, findingCuis=findingCuis)

        print(json.dumps(diseases))

    except Exception:
        print("FATAL ERROR in queryKg.py", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
