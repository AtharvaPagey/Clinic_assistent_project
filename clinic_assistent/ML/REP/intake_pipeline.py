import os
import json
import time
import requests
import xml.etree.ElementTree as ET

from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from dotenv import load_dotenv

load_dotenv()
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

MEDLINEPLUS_PATH = BASE_DIR / "data" / "medlineplus_parsed.json"
STORAGE_DIRECTORY = BASE_DIR / "data" / "chroma_db"
BATCH_SIZE = 50
PUBMED_MAX = 10


# ── PubMed ────────────────────────────────────────────────────────────────────


def fetch_pubmed_abstracts(disease_name, max_results=PUBMED_MAX):
    """Search PubMed and return up to max_results abstracts for a disease."""
    search_url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=pubmed&term={disease_name}[Title/Abstract]"
        f"&retmode=json&retmax={max_results}"
    )
    try:
        search_resp = requests.get(search_url, timeout=10).json()
        pmids = search_resp["esearchresult"]["idlist"]
    except Exception as e:
        print(f"  [PubMed] Search failed for '{disease_name}': {e}")
        return []

    if not pmids:
        print(f"  [PubMed] No results for '{disease_name}'")
        return []

    ids_str = ",".join(pmids)
    fetch_url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        f"?db=pubmed&id={ids_str}&retmode=xml"
    )
    try:
        fetch_resp = requests.get(fetch_url, timeout=15)
        root = ET.fromstring(fetch_resp.content)
    except Exception as e:
        print(f"  [PubMed] Fetch failed for '{disease_name}': {e}")
        return []

    results = []
    for article in root.iter("PubmedArticle"):
        pmid_el = article.find(".//PMID")
        pmid = pmid_el.text if pmid_el is not None else "unknown"

        abstract_parts = [el.text for el in article.iter("AbstractText") if el.text]
        abstract = " ".join(abstract_parts).strip()

        if not abstract:
            continue

        results.append(
            {
                "id": f"pubmed_{pmid}",
                "title": disease_name,
                "also_called": [],
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "content": abstract,
            }
        )

    time.sleep(1)  # stay within NCBI rate limit (3 req/sec without API key)
    print(f"  [PubMed] '{disease_name}' → {len(results)} abstracts")
    return results


# ── MedlinePlus ───────────────────────────────────────────────────────────────


def load_medlineplus(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"MedlinePlus file not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        documents = json.load(f)

    print(f"[MedlinePlus] Loaded {len(documents)} documents")
    return documents


# ── Chunking ──────────────────────────────────────────────────────────────────


def chunk_text(text, chunk_size=500, overlap=100):
    start = 0
    chunks = []

    while start < len(text):
        end = start + chunk_size

        if end < len(text):
            last_prd = text.rfind(".", start, end)
            if last_prd != -1 and last_prd > start + (chunk_size // 2):
                end = last_prd

        chunks.append(text[start:end].strip())
        start += chunk_size - overlap

    return chunks


def docs_to_chunks(documents, source_tag):
    """Convert a list of document dicts into chunk dicts."""
    all_chunks = []
    for doc in documents:
        for i, chunk in enumerate(chunk_text(doc["content"])):
            also_called = doc.get("also_called") or []
            all_chunks.append(
                {
                    "chunk_id": f"{doc['id']}_{i}",
                    "title": doc["title"],
                    "also_called": also_called,
                    "url": doc["url"],
                    "source": source_tag,  # "medlineplus" or "pubmed"
                    "text": chunk,
                }
            )
    return all_chunks


# ── ChromaDB ──────────────────────────────────────────────────────────────────


def store_chunks(chunks):
    documents = []
    for chunk in chunks:
        also_called_str = (
            ", ".join(chunk["also_called"]) if chunk["also_called"] else "N/A"
        )
        documents.append(
            Document(
                page_content=chunk["text"],
                metadata={
                    "chunk_id": chunk["chunk_id"],
                    "title": chunk["title"],
                    "also_called": also_called_str,
                    "url": chunk["url"],
                    "source": chunk["source"],
                },
            )
        )

    embed_model = OllamaEmbeddings(model="mxbai-embed-large")

    vectorstore = None
    total_batches = (len(documents) + BATCH_SIZE - 1) // BATCH_SIZE

    for i in range(0, len(documents), BATCH_SIZE):
        batch = documents[i : i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1
        print(f"[ChromaDB] Batch {batch_num}/{total_batches} ({len(batch)} docs)")

        if vectorstore is None:
            vectorstore = Chroma.from_documents(
                documents=batch,
                embedding=embed_model,
                persist_directory=STORAGE_DIRECTORY,
                collection_metadata={"hnsw:space": "cosine"},
            )
        else:
            vectorstore.add_documents(batch)

    print(f"[ChromaDB] Done — {len(documents)} chunks embedded")


if __name__ == "__main__":

    # 1. Load MedlinePlus
    medline_docs = load_medlineplus(MEDLINEPLUS_PATH)

    # 2. Extract unique disease names from MedlinePlus to query PubMed
    disease_names = list({doc["title"] for doc in medline_docs})
    print(f"[PubMed] Fetching abstracts for {len(disease_names)} diseases...\n")

    # 3. Fetch PubMed abstracts for every disease
    pubmed_docs = []
    for name in disease_names:
        pubmed_docs.extend(fetch_pubmed_abstracts(name))

    print(f"\n[PubMed] Total abstracts fetched: {len(pubmed_docs)}")

    # 4. Chunk both sources
    medline_chunks = docs_to_chunks(medline_docs, source_tag="medlineplus")
    pubmed_chunks = docs_to_chunks(pubmed_docs, source_tag="pubmed")
    all_chunks = medline_chunks + pubmed_chunks

    print(f"\n[Chunking] MedlinePlus: {len(medline_chunks)} chunks")
    print(f"[Chunking] PubMed:      {len(pubmed_chunks)} chunks")
    print(f"[Chunking] Total:       {len(all_chunks)} chunks\n")

    # 5. Embed and store everything into one ChromaDB
    store_chunks(all_chunks)
