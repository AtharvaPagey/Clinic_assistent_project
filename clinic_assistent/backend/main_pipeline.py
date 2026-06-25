import subprocess
import json
import sys
import os
import shutil
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
ML_DIR = BASE_DIR / "ML"

# ----------- ENV PATHS -----------


ENV_PATH = BASE_DIR / "ML" / "venv"

# ----------- SCRIPT PATHS -----------
intake_script = "intake_pipeline.inputDetector"
kg_script = "ranking_engine.queryKg"
rag_script = "REP.retrival_pipeline"
report_script = "intake_pipeline.cli_report"

# ----------- PYTHON RESOLUTION -----------


def is_working_python(path: Path) -> bool:
    """Check if the given path is a functioning Python executable."""
    try:
        subprocess.run(
            [str(path), "--version"], capture_output=True, check=True, timeout=5
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False


def get_venv_python(env_path: Path) -> str | None:
    """Return python path if a working local venv exists at the given path."""
    candidates = (
        [env_path / "Scripts" / "python.exe", env_path / "python.exe"]
        if sys.platform == "win32"
        else [env_path / "bin" / "python"]
    )
    for p in candidates:
        if p.exists() and is_working_python(p):
            return str(p)
    return None


def resolve_python(env_path: Path, label: str) -> str:
    """
    Resolution order:
      1. Local venv  (works for your friend)
      2. Conda env   (works for you)
    Raises if neither is found.
    """
    venv_python = get_venv_python(env_path)

    if venv_python:
        print(f"[{label}] venv  → {venv_python}")
        return venv_python

    raise FileNotFoundError(
        f"[{label}] No Python found at: {env_path}\n"
        f"  Checked venv path : {env_path / 'Scripts' / 'python.exe'}\n"
    )


def run_disease_pipeline(PYTHON, symptoms=None, symptom_cuis=None, finding_cuis=None):
    symptoms = symptoms or []
    symptom_cuis = symptom_cuis or []
    finding_cuis = finding_cuis or []

    if not symptom_cuis and not finding_cuis:
        return {"error": "No matches found", "diseases": {}}

    try:
        cmd = [PYTHON, "-m", kg_script]

        if symptom_cuis:
            cmd.extend(["--symptoms", json.dumps(symptom_cuis)])

        if finding_cuis:
            cmd.extend(["--findings", json.dumps(finding_cuis)])

        graph_output = subprocess.run(
            cmd,
            cwd=ML_DIR,
            capture_output=True,
            text=True,
        )

        print("KG STDOUT:", graph_output.stdout)
        print("KG STDERR:", graph_output.stderr)
        if graph_output.returncode != 0:
            return {"error": "KG Pipeline Crashed", "details": graph_output.stderr}

        diseases = json.loads(graph_output.stdout)
        print("KG OUTPUT:", diseases)
        print("\n\n")

    except json.JSONDecodeError:
        return {"error": "Invalid JSON from KG step", "raw": graph_output.stdout}

    results = subprocess.run(
        [
            PYTHON,
            "-m",
            rag_script,
            "--diseases",
            json.dumps(diseases),
            "--symptoms",
            json.dumps(symptoms),
        ],
        cwd=ML_DIR,
        capture_output=True,
        text=True,
    )

    print("RAG STDOUT:", results.stdout)
    print("\n\n")
    print("RAG STDERR:", results.stderr)

    if results.returncode != 0:
        return {"error": "RAG Pipeline Crashed", "details": results.stderr}

    try:
        stdout = results.stdout.strip()
        last_line = stdout.split("\n")[-1]
        raw_list = json.loads(last_line)

        disease_dict = {}
        for item in raw_list:
            name = item.get("disease", "Unknown")
            
            disease_dict[name] = {
                "definition": item.get("definition", ""),
                "logic": item.get("logic", ""),
                "risks": item.get("risks", ""),
                "doctor_advice": item.get("doctor_advice", ""),
                "recommendations": item.get("recommendations", []),
                "score": item.get("score", 0),
                "symptomsMatched": item.get("symptomsMatched", 0),
                "findingsMatched": item.get("findingsMatched", 0),
            }

        sorted_disease_dict = dict(
            sorted(
                disease_dict.items(), 
                key=lambda x: x[1]["score"], 
                reverse=True
            )
        )

        return sorted_disease_dict

    except json.JSONDecodeError:
        return {"error": "JSON Error in RAG output", "raw": results.stdout}


def run_report_pipeline(file_path: str):
    path = ENV_PATH
    PYTHON = resolve_python(path, "ML")

    result = subprocess.run(
        [PYTHON, "-m", report_script, "--file", file_path],
        cwd=ML_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )

    if result.returncode != 0:
        return {"error": "Report pipeline crashed", "details": result.stderr}

    output = result.stdout.strip()
    if not output:
        return {"error": "No output from report pipeline"}

    output = output.split("\n")[-1].strip()

    try:
        report_data = json.loads(output)
    except json.JSONDecodeError:
        return {"error": "Invalid JSON from report pipeline", "raw": output}

    symptoms = report_data.get("symptoms", [])
    normalized_findings = report_data.get("normalized_findings", [])

    # Step 1: convert plain text symptoms → CUIs via NLP (same as run_med_pipeline)
    nlp_result = subprocess.run(
        [PYTHON, "-m", intake_script, "--symptoms", json.dumps(symptoms)],
        cwd=ML_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )

    symptom_cuis = []
    if nlp_result.returncode == 0:
        try:
            symptom_cuis = json.loads(nlp_result.stdout.strip().split("\n")[-1])
        except json.JSONDecodeError:
            pass

    # Step 2: extract CUIs from normalized findings matches
    finding_cuis = []
    for f in normalized_findings:
        for match in f.get("matches", []):
            cui = match.get("cui")
            if cui:
                finding_cuis.append(cui)

    print("SYMPTOM CUIS:", symptom_cuis)
    print("FINDING CUIS:", finding_cuis)

    disease_results = run_disease_pipeline(
        PYTHON,
        symptoms=symptoms,
        symptom_cuis=symptom_cuis,
        finding_cuis=finding_cuis
    )

    return {"report_data": report_data, "diseases": disease_results}

def run_med_pipeline(symptoms):
    path = ENV_PATH
    PYTHON = resolve_python(path, "ML")

    result = subprocess.run(
        [PYTHON, "-m", intake_script, "--symptoms", json.dumps(symptoms)],
        cwd=ML_DIR,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return {"error": "NLP Pipeline Crashed", "details": result.stderr}

    try:
        cuis = json.loads(result.stdout.strip().split("\n")[-1])
        print("NLP RAW:", cuis)
    except json.JSONDecodeError:
        return {"error": "Failed to decode NLP output"}

    return run_disease_pipeline(PYTHON, symptoms, cuis)


if __name__ == "__main__":
    run_med_pipeline(sys.argv[1])
