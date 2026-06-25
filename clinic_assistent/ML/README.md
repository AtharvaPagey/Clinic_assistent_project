# 🧠 ML Module (Clinical Decision Support System)

This folder contains the core machine learning and knowledge graph pipeline for the project, including:

* 🧾 Intake pipeline (report parsing + symptom/finding extraction)
* 🧬 UMLS-based dataset builder
* 🕸️ Knowledge Graph construction (Neo4j)
* 📊 Ranking engine (disease prediction)

---

# ⚠️ IMPORTANT: How to Run This Code

> ❗ **Always run from the project root**
> ❗ **Always use `python -m` (module mode)**

---

## ✅ Correct way to run

From project root:

```bash
python -m ML.intake_pipeline.inputDetector
python -m ML.intake_pipeline.umls.main
python -m ML.ranking_engine.buildKg
```

---

## ❌ DO NOT DO THIS

```bash
python ML/intake_pipeline/inputDetector.py
```

This will break imports (`ModuleNotFoundError`) because Python loses package context.

---

# 🧠 Why `-m` is required

The project uses **package-relative imports** like:

```python
from .symptomsIndex import SymptomsIndex
```

These only work when Python knows the module is part of a package.

---

# 📦 Setup Instructions

## 1. Create virtual environment (from project root)

```bash
python -m venv venv
source venv/bin/activate        # Linux / Mac
venv\Scripts\activate           # Windows
```

---

## 2. Install dependencies

Install all requirements (recommended: unified requirements.txt at root):

```bash
pip install -r requirements.txt
```
# IF PIP FAILS, try downgrading to older version
```bash
python -m pip install "pip<24.1"
```
---

# 📁 Project Structure (relevant parts)

```text
ML/
│
├── intake_pipeline/
│   ├── inputDetector.py
│   ├── reportExtractor.py
│   ├── symptomsIndex.py
│   └── umls/
│       ├── datasetBuilder.py
│       ├── localSource.py
│       ├── hierarchy.py
│       └── main.py
│
├── ranking_engine/
│   └── buildKg.py
```

---

# 🔄 Pipelines

## 🧾 Intake Pipeline

Extracts:

* symptoms
* findings

```bash
python -m ML.intake_pipeline.inputDetector
```

---

## 🧬 UMLS Dataset Builder

Builds:

* diseases.json
* symptoms.json
* findings.json

```bash
python -m ML.intake_pipeline.umls.main
```

---

## 🕸️ Knowledge Graph Builder

* Inserts data into Neo4j
* Creates Disease → Symptom / Finding relationships

```bash
python -m ML.ranking_engine.buildKg
```

---

# 🧠 Notes

* All paths assume execution from **project root**
* JSON files are read from `/data/`
* Neo4j must be running and credentials set in `.env`

---

# 🚨 Common Errors

## ❌ `ModuleNotFoundError`

Cause:

```bash
python file.py
```

Fix:

```bash
python -m package.module
```

---

## ❌ Empty results from KG

Possible reasons:

* CUIs not present in graph
* findings not inserted
* strict query filters

---

# 🧠 One-line rule

> If imports break → you're not using `-m`

---

# 🚀 You're good to go

This module is designed to be:

* modular
* extensible
* runnable from a single entry point

---

Feel free to extend:

* ranking logic
* dataset coverage
* KG relationships
