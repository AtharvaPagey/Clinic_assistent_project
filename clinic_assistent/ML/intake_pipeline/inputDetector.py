import re
import os
import fitz as pymupdf
import pytesseract
import sys
import json
import argparse
import traceback
from PIL import Image
import numpy as np
import cv2
from .symptomsIndex import SymptomsIndex
from .reportExtractor import ReportExtractor
import warnings

warnings.filterwarnings("ignore")

if not os.path.exists(pytesseract.pytesseract.tesseract_cmd):
    pytesseract.pytesseract.tesseract_cmd = "tesseract"


class InputProcessor:
    def _ocr_pdf(self, filepath: str):
        """Performs fitz ocr on pdf which contain images as a fallback"""
        doc = pymupdf.open(filepath)
        fullText = ""
        for page in doc:
            pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3))
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            imgCv = np.array(img)
            gray = cv2.cvtColor(imgCv, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
            text = pytesseract.image_to_string(thresh, config="--oem 3 --psm 6")
            fullText += text + "\n"
        return fullText

    def get_extension_type(self, filename: str):
        """Get the type of the input file"""
        match = re.search(r"\.(.+)$", filename)
        if match:
            extension = match.group(1).lower()
            if extension == "pdf":
                return "pdf"
            if extension in ["png", "jpg", "jpeg"]:
                return "image"

    def extract_text(self, filepath: str):
        """Extract text by reading file or OCR"""
        try:
            type = self.get_extension_type(os.path.basename(filepath))
            if type == "pdf":
                doc = pymupdf.open(filepath)
                text = ""
                for page in doc:
                    text += page.get_text()

                if len(text.strip()) < 50:
                    print(
                        "WARN: Low text detected, using OCR fallback", file=sys.stderr
                    )
                    text = self._ocr_pdf(filepath)
                return text

            elif type == "image":
                img = Image.open(filepath)
                text = pytesseract.image_to_string(img)
                return text
        except Exception as e:
            print(
                f"ERROR: failed to extract text from file {filepath}: {str(e)}",
                file=sys.stderr,
            )
            raise


class NLPProcessor:
    def __init__(self):
        self.index = SymptomsIndex()

    def preprocess_query(self, text: str) -> str:
        """Clean and normalize medical text for better matching"""
        text = text.lower()
        noise_words = ["is", "are", "was", "were", "the", "a", "an"]
        words = [w for w in text.split() if w not in noise_words]
        return " ".join(words)

    def process_text(self, symptoms: list, threshold: float = 0.3):
        """Process multiple symptoms and return normalized CUIs with similarity filtering"""
        results = []
        for chunk in symptoms:
            clean_chunk = self.preprocess_query(chunk)
            matches = self.index.querySymptomIndex(clean_chunk)
            print("RAW MATCHES:", matches)
            filtered_matches = []
            if matches:
                for m in matches:
                    similarity = 1 - m.get("dist", 1.0)
                    if similarity >= threshold:
                        m["similarity"] = similarity
                        filtered_matches.append(m)

            results.append({"input": chunk, "matches": filtered_matches})
        return results

    def process_findings(self, findings: list, top_k: int = 5, threshold: float = 0.7):
        results = []
        for finding in findings:
            clean_finding = self.preprocess_query(finding)
            matches = self.index.queryFindingIndex(clean_finding, top_k=top_k)

            if matches and "dist" in matches[0]:
                filtered_matches = []
                for m in matches:
                    similarity = 1 - m["dist"]
                    if similarity >= threshold:
                        m["similarity"] = similarity
                        filtered_matches.append(m)
                matches = filtered_matches

            results.append(
                {"input": finding, "clean_input": clean_finding, "matches": matches}
            )
        return results


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--symptoms", type=str)
        arg = parser.parse_args()

        if arg.symptoms:
            symptoms_data = json.loads(arg.symptoms)
        else:
            symptoms_data = ["fever", "cough", "cold"]

        nlp = NLPProcessor()
        norm = nlp.process_text(symptoms=symptoms_data)

        print(json.dumps(norm))

    except Exception as e:
        print(f"\nFATAL ERROR in intake_pipeline.inputDetector:", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
