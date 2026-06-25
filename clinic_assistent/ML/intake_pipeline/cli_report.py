from .inputDetector import InputProcessor, NLPProcessor
from .reportExtractor import ReportExtractor
import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument("--file")
args = parser.parse_args()

if not args.file:
    print(json.dumps({"error": "No file provided", "symptoms": [], "findings": [], "normalized_findings": []}))
    exit(1)

inp = InputProcessor()
text = inp.extract_text(args.file)

print("EXTRACTED TEXT:", text[:200] if text else "EMPTY", flush=True)

extractor = ReportExtractor()
report = extractor.extractReportData(text)


symptoms = report.get("symptoms", [])
findings = report.get("findings", [])

nlp = NLPProcessor()
normalized_findings = []
if findings:
    normalized_findings = nlp.process_findings(findings)

output = {
    "symptoms": symptoms,
    "findings": findings,
    "normalized_findings": normalized_findings,
    "raw_text": text,
}

print(json.dumps(output))
