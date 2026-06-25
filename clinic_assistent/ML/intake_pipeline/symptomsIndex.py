import numpy as np
import json
import torch
from dotenv import load_dotenv
from transformers import AutoTokenizer, AutoModel
import traceback
import chromadb
from pathlib import Path

load_dotenv()


class SapBERTWrapper:
    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(
            "cambridgeltl/SapBERT-from-PubMedBERT-fulltext"
        )
        self.model = AutoModel.from_pretrained(
            "cambridgeltl/SapBERT-from-PubMedBERT-fulltext"
        )

    def encode(self, texts, normalize=True):
        try:
            if isinstance(texts, str):
                texts = [texts]

            inputs = self.tokenizer(
                texts,
                padding=True,
                truncation=True,
                return_tensors="pt",
                max_length=512,
            )

            with torch.no_grad():
                outputs = self.model(**inputs)

            embeddings = outputs.last_hidden_state[:, 0, :]

            if normalize:
                embeddings = torch.nn.functional.normalize(embeddings, p=2, dim=1)

            return embeddings.cpu().numpy()
        except Exception as e:
            print(f"ERROR: encoding failed: {str(e)}")
            raise

    def batch_encode(self, texts, batch_size=32):
        try:
            allEmbeddings = []
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                emb = self.encode(batch)
                allEmbeddings.append(emb)

            return np.vstack(allEmbeddings)
        except Exception as e:
            print(f"ERROR: batch encoding failed: {str(e)}")
            raise


class SymptomsIndex:
    def __init__(self):
        self.dim = 768
        self.model = SapBERTWrapper()
        self.BATCH_LIMIT = 1000

        BASE_DIR = Path(__file__).resolve().parent.parent.parent
        CHROMA_DIR = BASE_DIR / "data" / "chroma"
        self.client = chromadb.PersistentClient(path=CHROMA_DIR)

        self.symptomCollection = self.client.get_or_create_collection(
            "symptoms", metadata={"hnsw:space": "cosine"}
        )
        self.findingCollection = self.client.get_or_create_collection(
            "findings", metadata={"hnsw:space": "cosine"}
        )
        self.anatomyCollection = self.client.get_or_create_collection(
            "anatomy", metadata={"hnsw:space": "cosine"}
        )

        # print("COLLECTION COUNT:", self.symptomCollection.count())

    def resetCollections(self):
        try:
            self.client.delete_collection("symptoms")
        except Exception:
            pass

        try:
            self.client.delete_collection("anatomy")
        except Exception:
            pass

        try:
            self.client.delete_collection("findings")
        except Exception:
            pass

        # recreate
        self.symptomCollection = self.client.get_or_create_collection("symptoms")
        self.anatomyCollection = self.client.get_or_create_collection("anatomy")
        self.findingCollection = self.client.get_or_create_collection("findings")

    def populateSymptomCollection(self):
        """Populates symptoms collection in chroma db from symptoms.json/mongodb collection in the future"""
        try:

            with open("data/symptoms.json", "r") as f:
                symptoms = json.load(f)

            phrases = []
            labels = []
            cuis = []
            # print("INFO: extracting symptom data")
            for symptom in symptoms:
                cui = symptom.get("cui")
                name = symptom.get("name")
                synonyms = symptom.get("synonyms", [])

                for s in synonyms:
                    phrases.append(s)
                    labels.append(name)
                    cuis.append(cui)

            if phrases == [] or labels == [] or cuis == []:
                return

            embeddings = self.model.batch_encode(phrases)
            # print("INFO: adding to db")
            for i in range(0, len(embeddings), self.BATCH_LIMIT):
                self.symptomCollection.add(
                    embeddings=embeddings[i : i + self.BATCH_LIMIT].tolist(),
                    documents=phrases[i : i + self.BATCH_LIMIT],
                    metadatas=[
                        {"name": labels[i + j], "cui": cuis[i + j]}
                        for j in range(len(phrases[i : i + self.BATCH_LIMIT]))
                    ],
                    ids=[
                        f"symptom_{i+j}"
                        for j in range(len(phrases[i : i + self.BATCH_LIMIT]))
                    ],
                )
            # print("INFO: done!")
        except Exception as e:
            print(f"ERROR: creating symptom index failed {str(e)}")
            traceback.print_exc()
            raise

    def populateAnatomyCollection(self):
        """Populates anatomy chromadb collection from anatomy.json"""
        try:
            with open("data/anatomy.json", "r") as f:
                anatomies = json.load(f)

            anatomyPhrases = []
            anatomyLabels = []
            anatomyCuis = []

            print("INFO: extracting anatomy data")
            for anatomy in anatomies:
                cui = anatomy.get("cui")
                name = anatomy.get("name")
                synonyms = anatomy.get("synonyms", [])
                for synonym in synonyms:
                    anatomyCuis.append(cui)
                    anatomyLabels.append(name)
                    anatomyPhrases.append(synonym)

            if anatomyPhrases == [] or anatomyLabels == [] or anatomyCuis == []:
                return

            anatomyEmbeddings = self.model.batch_encode(anatomyPhrases)
            print("INFO: adding to db")
            for i in range(0, len(anatomyEmbeddings), self.BATCH_LIMIT):
                self.anatomyCollection.add(
                    embeddings=anatomyEmbeddings[i : i + self.BATCH_LIMIT].tolist(),
                    documents=anatomyPhrases[i : i + self.BATCH_LIMIT],
                    metadatas=[
                        {"name": anatomyLabels[j + i], "cui": anatomyCuis[j + i]}
                        for j in range(len(anatomyPhrases[i : i + self.BATCH_LIMIT]))
                    ],
                    ids=[
                        f"anatomy_{j+i}"
                        for j in range(len(anatomyPhrases[i : i + self.BATCH_LIMIT]))
                    ],
                )
            print("INFO: done!")
        except Exception as e:
            print(f"ERROR: populateAnatomyCollection failed: {str(e)}")
            raise

    def populateFindingCollection(self):
        """Populates finding chromadb collection using data from findings.json"""
        try:
            with open("data/findings.json", "r") as f:
                findings = json.load(f)

            findingPhrases = []
            findingsLabels = []
            findingCuis = []
            print("INFO: extracting finding data")
            for finding in findings:
                cui = finding.get("cui")
                name = finding.get("name")
                synonyms = finding.get("synonyms", [])
                for synonym in synonyms:
                    findingCuis.append(cui)
                    findingsLabels.append(name)
                    findingPhrases.append(synonym)

            if findingPhrases == [] or findingsLabels == [] or findingCuis == []:
                return

            findingEmbeddings = self.model.batch_encode(findingPhrases)

            print("INFO: adding to db")
            for i in range(0, len(findingEmbeddings), self.BATCH_LIMIT):
                self.findingCollection.add(
                    embeddings=findingEmbeddings[i : i + self.BATCH_LIMIT].tolist(),
                    documents=findingPhrases[i : i + self.BATCH_LIMIT],
                    metadatas=[
                        {"name": findingsLabels[j + i], "cui": findingCuis[j + i]}
                        for j in range(len(findingPhrases[i : i + self.BATCH_LIMIT]))
                    ],
                    ids=[
                        f"finding_{j+i}"
                        for j in range(len(findingPhrases[i : i + self.BATCH_LIMIT]))
                    ],
                )
            print("INFO: done!")
        except Exception as e:
            print(f"ERROR: populateFindingCollection failed: {str(e)}")
            raise

    def cleanPopulateAll(self):
        """Clears old data and populates new one to indices
        ONLY USE THIS IF YOU WANT TO CLEAR OLD DATA
        """
        try:
            print("INFO: resetting collections")
            self.resetCollections()
            print("INFO: populating symptoms")
            self.populateSymptomCollection()
            print("INFO:populating findings")
            self.populateFindingCollection()
            print("INFO:populating anatomies")
            self.populateAnatomyCollection()
            print("INFO: Success!!!")
        except Exception as e:
            print()
            raise

    def querySymptomIndex(self, query: str, top_k: int = 5):
        try:
            # print("INFO: encoding query")
            queryVector = self.model.encode([query])

            # print("INFO: querying chroma")
            results = self.symptomCollection.query(
                query_embeddings=queryVector.tolist(), n_results=top_k
            )

            formatted = []

            for i in range(len(results["documents"][0])):
                formatted.append(
                    {
                        "phrase": results["documents"][0][i],
                        "name": results["metadatas"][0][i]["name"],
                        "cui": results["metadatas"][0][i]["cui"],
                        "dist": results["distances"][0][i],
                    }
                )

            return formatted

        except Exception as e:
            print(f"ERROR: querying symptom index failed: {str(e)}")
            traceback.print_exc()
            return []

    def queryAnatomyIndex(self, query: str, top_k: int = 5):
        """Query the anatomy index"""
        try:
            # print("INFO: encoding query")
            queryVector = self.model.encode([query])

            # print("INFO: querying chroma")
            results = self.anatomyCollection.query(
                query_embeddings=queryVector.tolist(), n_results=top_k
            )

            formatted = []

            for i in range(len(results["documents"][0])):
                formatted.append(
                    {
                        "phrase": results["documents"][0][i],
                        "name": results["metadatas"][0][i]["name"],
                        "cui": results["metadatas"][0][i]["cui"],
                        "dist": results["distances"][0][i],
                    }
                )

            return formatted
        except Exception as e:
            print(f"ERROR: querying anatomy index failed: {str(e)}")
            traceback.print_exc()
            return []

    def queryFindingIndex(self, query: str, top_k: int = 5):
        """Query the anatomy index"""
        try:
            # print("INFO: encoding query")
            queryVector = self.model.encode([query])

            # print("INFO: querying chroma")
            results = self.findingCollection.query(
                query_embeddings=queryVector.tolist(), n_results=top_k
            )

            formatted = []

            for i in range(len(results["documents"][0])):
                formatted.append(
                    {
                        "phrase": results["documents"][0][i],
                        "name": results["metadatas"][0][i]["name"],
                        "cui": results["metadatas"][0][i]["cui"],
                        "dist": results["distances"][0][i],
                    }
                )

            return formatted
        except Exception as e:
            print(f"ERROR: querying anatomy index failed: {str(e)}")
            traceback.print_exc()
            return []


if __name__ == "__main__":
    index = SymptomsIndex()
    index.cleanPopulateAll()
    results = index.querySymptomIndex("fever")
    for res in results:
        print(res)
    pass
