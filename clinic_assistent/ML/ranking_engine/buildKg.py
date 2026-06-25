from neo4j import GraphDatabase
import json
import os
import sys
import re
from pathlib import Path
from dotenv import load_dotenv

# Environment and Path Setup
load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"

DISEASE_PATH = DATA_DIR / "diseases.json"
SYMPTOMS_PATH = DATA_DIR / "symptoms.json"
FINDINGS_PATH = DATA_DIR / "findings.json"

class GraphManager:

    def __init__(
        self,
        diseasePath: str = DISEASE_PATH,
        symptomPath: str = SYMPTOMS_PATH,
        findingPath: str = FINDINGS_PATH,
    ):
        self.symptoms = []
        self.diseases = []
        self.findings = []
        with open(diseasePath, "r") as f:
            self.diseases = json.load(f)
        with open(symptomPath, "r") as f:
            self.symptoms = json.load(f)
        with open(findingPath, "r") as f:
            self.findings = json.load(f)
        self.driver = GraphDatabase.driver(
            os.getenv("NEO4J_URI"),
            auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
        )

    def _norm(self, text):
        return " ".join(re.findall(r"[a-z0-9]+", text.lower()))

    def build_name_map(self, items):
        mp = {}
        for x in items:
            mp[self._norm(x["name"])] = x["cui"]
            for syn in x.get("synonyms", []):
                mp[self._norm(syn)] = x["cui"]
        return mp

    def infer_parent(self, name, self_cui, name_map):
        words = self._norm(name).split()
        full = " ".join(words)
        for length in range(len(words) - 1, 0, -1):
            for i in range(len(words) - length + 1):
                phrase = " ".join(words[i : i + length])
                if phrase == full:
                    continue
                parent_cui = name_map.get(phrase)
                if parent_cui and parent_cui != self_cui:
                    return parent_cui
        return None

    def rerank(self, results):
        """
        Advanced reranking using clinical heuristics.
        - Boosts common conditions.
        - Boosts 'Red Flag' conditions (Critical/Emergency).
        - Penalizes rare conditions with weak evidence.
        """
        COMMON = {"influenza", "common cold", "covid-19", "bronchitis", "pneumonia", "migraine", "sinusitis", "gastroenteritis"}
        RARE = {"dystrophy", "syndrome", "hereditary", "familial", "congenital", "degeneration"}
        RED_FLAGS = {"meningitis", "sepsis", "infarction", "aneurysm", "embolism", "ectopic", "perforation"}

        rescored = {}

        for disease, data in results.items():
            current_data = data.copy()
            score = current_data["score"]
            name_lower = disease.lower()

            if any(x in name_lower for x in COMMON):
                score *= 3.0

            if any(x in name_lower for x in RED_FLAGS):
                score *= 2.0

            is_rare = any(x in name_lower for x in RARE)
            if is_rare:
                score *= 0.15
                if current_data.get("symptomsMatched", 0) < 3:
                    score *= 0.3

            current_data["score"] = round(score, 4)
            rescored[disease] = current_data

        return dict(sorted(rescored.items(), key=lambda x: x[1]["score"], reverse=True))

    def _symptom_query(self):
        return """
        MATCH (seed:Symptom) WHERE seed.cui IN $symptomCuis
        MATCH (s:Symptom)-[:VARIANT_OF*0..1]->(seed)
        WITH DISTINCT s, $symptomCuis AS inputCuis

        MATCH (d0:Disease)-[rel:HAS_SYMPTOM]->(s)
        OPTIONAL MATCH (d0)-[:VARIANT_OF*0..1]->(dp:Disease)
        WITH COALESCE(dp, d0) AS d, s, rel, inputCuis

        /* Calculate TF-IDF weight and Cardinality Boost (x2 for cardinal symptoms) */
        WITH d, s, rel, inputCuis, COUNT { (s)<-[:HAS_SYMPTOM]-(:Disease) } AS specificity
        WITH d, inputCuis, 
             SUM(log(1000.0 / (specificity + 1)) * (CASE WHEN rel.is_cardinal THEN 2.0 ELSE 1.0 END)) AS s_score, 
             COUNT(DISTINCT s) AS matchedCount

        /* Negative Evidence Penalty: Check for cardinal symptoms NOT in input */
        OPTIONAL MATCH (d)-[m_rel:HAS_SYMPTOM]->(ms:Symptom)
        WHERE m_rel.is_cardinal = true AND NOT ms.cui IN inputCuis
        WITH d, s_score, matchedCount, COUNT(DISTINCT ms) AS missingCardinalCount

        WITH d, matchedCount,
             (s_score / (1 + (missingCardinalCount * 0.5))) * CASE WHEN d.rarity = "rare" THEN 0.90 ELSE 1.15 END AS final_score

        RETURN d.name AS disease, final_score AS score, matchedCount AS symptomCount
        ORDER BY score DESC LIMIT 5
        """

    def _finding_query(self):
        return """
        MATCH (f:Finding) WHERE f.cui IN $findingCuis
        WITH f, COUNT { (f)<-[:HAS_FINDING]-(:Disease) } AS dCount
        WITH f, log(1000.0 / (dCount + 1)) AS f_weight

        MATCH (d:Disease)-[:HAS_FINDING]->(f)
        WITH d, SUM(f_weight) AS base_score, COUNT(DISTINCT f) AS mCount
        WHERE mCount >= 1

        WITH d, mCount, base_score * CASE WHEN d.rarity = "rare" THEN 0.90 ELSE 1.15 END AS final_score
        RETURN d.name AS disease, final_score AS score, mCount AS findingCount
        ORDER BY score DESC LIMIT 5
        """

    def _combined_query(self):
        return """
        MATCH (seedS:Symptom) WHERE seedS.cui IN $symptomCuis
        MATCH (s:Symptom)-[:VARIANT_OF*0..1]->(seedS)
        WITH COLLECT(DISTINCT s) AS inputSyms, $symptomCuis AS inputCuis

        MATCH (seedF:Finding) WHERE seedF.cui IN $findingCuis
        MATCH (f:Finding)-[:VARIANT_OF*0..1]->(seedF)
        WITH inputSyms, inputCuis, COLLECT(DISTINCT f) AS inputFinds

        UNWIND inputSyms AS s
        MATCH (d:Disease)-[rel:HAS_SYMPTOM]->(s)
        WITH d, s, rel, inputFinds, inputCuis, COUNT { (s)<-[:HAS_SYMPTOM]-(:Disease) } AS sSpec
        WITH d, inputFinds, inputCuis, 
             SUM(log(1000.0 / (sSpec + 1)) * (CASE WHEN rel.is_cardinal THEN 2.0 ELSE 1.0 END)) AS s_score, 
             COUNT(DISTINCT s) AS symCount

        /* Negative Evidence Penalty */
        OPTIONAL MATCH (d)-[m_rel:HAS_SYMPTOM]->(ms:Symptom)
        WHERE m_rel.is_cardinal = true AND NOT ms.cui IN inputCuis
        WITH d, symCount, s_score, inputFinds, COUNT(DISTINCT ms) AS missingCount

        OPTIONAL MATCH (d)-[:HAS_FINDING]->(f) WHERE f IN inputFinds
        WITH d, symCount, s_score, missingCount, f, COUNT { (f)<-[:HAS_FINDING]-(:Disease) } AS fSpec
        WITH d, symCount, s_score, missingCount, COUNT(DISTINCT f) AS fCount, SUM(log(1000.0 / (fSpec + 1))) AS f_score

        WITH d, symCount, fCount,
             ((s_score + COALESCE(f_score, 0)) / (1 + (missingCount * 0.5))) *
             CASE WHEN d.rarity = "rare" THEN 0.90 ELSE 1.15 END AS final_score

        RETURN d.name AS disease, score, symCount AS symptomCount, fCount AS findingCount
        ORDER BY score DESC LIMIT 10
        """

    def setup_constraints(self):
        try:
            with self.driver.session() as session:
                session.run("CREATE CONSTRAINT disease_cui IF NOT EXISTS FOR (d:Disease) REQUIRE d.cui IS UNIQUE")
                session.run("CREATE CONSTRAINT symptom_cui IF NOT EXISTS FOR (s:Symptom) REQUIRE s.cui IS UNIQUE")
            print("INFO: Constraint setup complete", file=sys.stderr)
        except Exception as e:
            print(f"ERROR: {e}", file=sys.stderr)

    def clear_database(self):
        try:
            with self.driver.session() as session:
                session.run("MATCH (n) DETACH DELETE n")
            print("Database cleared successfully", file=sys.stderr)
        except Exception as e:
            print(f"ERROR: {str(e)}", file=sys.stderr)
            raise

    def insert_diseases(self):
        try:
            numDiseasesDone = 0
            symptom_map = {s["cui"]: s for s in self.symptoms}
            finding_map = {f["cui"]: f for f in self.findings if f is not None}

            with self.driver.session() as session:
                for disease in self.diseases:
                    # Support for 'is_cardinal' metadata in symptom list
                    diseaseSymData = []
                    for item in disease.get("symptoms", []):
                        cui = item if isinstance(item, str) else item.get("cui")
                        is_card = False if isinstance(item, str) else item.get("is_cardinal", False)
                        if cui in symptom_map:
                            diseaseSymData.append({
                                "cui": cui, 
                                "name": symptom_map[cui].get("name"),
                                "is_cardinal": is_card
                            })
                    
                    diseaseFindData = [{"cui": fCui, "name": finding_map[fCui].get("name")} 
                                      for fCui in set(disease.get("findings", [])) if fCui in finding_map]

                    query = """
                    MERGE (d:Disease {cui:$diseaseCui})
                    SET d.name = $diseaseName, d.rarity = $diseaseRarity
                    WITH d
                    UNWIND $symptoms AS sym
                    MERGE (s:Symptom {cui:sym.cui})
                    SET s.name = sym.name
                    MERGE (d)-[r:HAS_SYMPTOM]->(s)
                    SET r.is_cardinal = sym.is_cardinal
                    WITH d
                    UNWIND $findings AS find
                    MERGE (f:Finding {cui:find.cui})
                    SET f.name = find.name
                    MERGE (d)-[:HAS_FINDING]->(f)
                    """
                    session.run(query, diseaseCui=disease["cui"], diseaseName=disease["name"],
                                diseaseRarity=disease.get("rarity", "not_rare"),
                                symptoms=diseaseSymData, findings=diseaseFindData)
                    numDiseasesDone += 1
                    print(f"INFO: diseases inserted: {numDiseasesDone}", end="\r", file=sys.stderr)
            print("\nDone inserting diseases", file=sys.stderr)
        except Exception as e:
            print(f"ERROR: {str(e)}", file=sys.stderr)
            raise

    def connect_disease_variants(self):
        try:
            name_map = self.build_name_map(self.diseases)
            edges = []
            for dis in self.diseases:
                child = dis["cui"]
                parent = dis.get("parent_cui") or self.infer_parent(dis["name"], child, name_map)
                if parent and parent != child:
                    edges.append({"child": child, "parent": parent})
            with self.driver.session() as session:
                session.run("UNWIND $rows AS row MATCH (a:Disease {cui: row.child}) MATCH (b:Disease {cui: row.parent}) MERGE (a)-[:VARIANT_OF]->(b)", rows=edges)
            print(f"INFO: Connected {len(edges)} disease variants", file=sys.stderr)
        except Exception as e:
            print(f"ERROR: {e}", file=sys.stderr)
            raise

    def connect_symptom_variants(self):
        try:
            name_map = self.build_name_map(self.symptoms)
            edges = []
            for sym in self.symptoms:
                child = sym["cui"]
                parent = sym.get("parent_cui") or self.infer_parent(sym["name"], child, name_map)
                if parent and parent != child:
                    edges.append({"child": child, "parent": parent})
            with self.driver.session() as session:
                session.run("UNWIND $rows AS row MATCH (a:Symptom {cui: row.child}) MATCH (b:Symptom {cui: row.parent}) MERGE (a)-[:VARIANT_OF]->(b)", rows=edges)
            print(f"INFO: Connected {len(edges)} symptom variants", file=sys.stderr)
        except Exception as e:
            print(f"ERROR: {e}", file=sys.stderr)
            raise

    def fetchDiseases(self, symptomCuis=None, findingCuis=None):
        try:
            s_cuis = symptomCuis or []
            f_cuis = findingCuis or []
            if s_cuis and f_cuis:
                query = self._combined_query()
            elif s_cuis:
                query = self._symptom_query()
            elif f_cuis:
                query = self._finding_query()
            else:
                return {}

            params = {"symptomCuis": s_cuis, "findingCuis": f_cuis}
            with self.driver.session() as session:
                return session.execute_read(lambda tx: {
                    record["disease"]: {
                        "score": record["score"],
                        "symptomsMatched": record.get("symptomCount", 0),
                        "findingsMatched": record.get("findingCount", 0),
                    }
                    for record in tx.run(query, **params)
                })
        except Exception as e:
            print(f"ERROR: {str(e)}", file=sys.stderr)
            raise

if __name__ == "__main__":
    gm = GraphManager()
    # Execute search
    res = gm.fetchDiseases(symptomCuis=["C0278140", "C0003126", "C0948396"])
    # Apply heuristics
    res = gm.rerank(res)
    print(json.dumps(res, indent=4))