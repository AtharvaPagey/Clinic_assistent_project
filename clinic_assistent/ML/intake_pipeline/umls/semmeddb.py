"""
semmeddb.py
===========
Owns all SemMedDB / MySQL interaction.

Depends on a Concepts instance for:
  - cui_to_sctid      (to check symptom membership)
  - symptom_set       (via concepts._hierarchy.symptom_set)
  - normalise_cui     (collapse to clean parent)
  - get_atoms         (preferred name + synonyms)
  - get_parent_info   (parent CUI + name for the output JSON)
  - depth             (via concepts._hierarchy.depth)
"""

import os
import mysql.connector
from dotenv import load_dotenv

from .concepts import Concepts
from .hierarchy import SYMPTOM_ROOTS, FINDING_ROOTS

load_dotenv()

DB_HOST = os.getenv("DB_URL")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DATABASE_NAME")


class SemMedDB:
    """
    MySQL interface for SemMedDB PREDICATION table.

    Parameters
    ----------
    concepts : Concepts
        Fully initialised Concepts instance.
    """

    def __init__(self, concepts: Concepts):
        self._concepts = concepts
        self._conn, self._cursor = self._connect_db()

    # ── Public API ────────────────────────────────────────────────────────────
    def get_disease_findings(self, cui: str, findings_cache: dict) -> list[str]:
        if cui in findings_cache:
            return findings_cache[cui]
        try:
            self._cursor.execute(
                """
                SELECT DISTINCT OBJECT_CUI
                FROM PREDICATION
                WHERE SUBJECT_CUI = %s
                  AND PREDICATE IN ('CAUSES', 'PRODUCES', 'HAS_MANIFESTATION')
                  AND OBJECT_SEMTYPE IN ('fndg')
                """,
                (cui,),
            )
            rows = self._cursor.fetchall()
        except Exception as exc:
            print(f"[DB] error for {cui}: {exc}")
            return []

        related: list[str] = []
        seen: set[str] = set()

        hierarchy = self._concepts._hierarchy
        cui_to_sctid = self._concepts.cui_to_sctid

        for row in rows:
            finding_cui = row.get("OBJECT_CUI")
            finding_name = row.get("OBJECT_NAME", "")
            if not finding_cui:
                continue
            finding_sctid = cui_to_sctid.get(finding_cui)
            if finding_sctid and finding_sctid not in hierarchy.finding_set:
                continue

            canon_cui = self._concepts.normalise_cui(finding_cui, FINDING_ROOTS)
            if canon_cui in seen:
                continue
            seen.add(canon_cui)

            related.append(canon_cui)

            if canon_cui not in findings_cache:
                pref, syns = self._concepts.get_atoms(canon_cui)
                canon_sctid = cui_to_sctid.get(canon_cui)
                parent_cui, parent_name = (
                    self._concepts.get_parent_info(canon_sctid, SYMPTOM_ROOTS)
                    if canon_sctid
                    else (None, None)
                )
                findings_cache[canon_cui] = {
                    "cui": canon_cui,
                    "sctid": canon_sctid,
                    "name": pref or finding_name.lower() or canon_cui,
                    "synonyms": syns,
                    "semantic_type": "symptom",
                    "parent_cui": parent_cui,
                    "parent_name": parent_name,
                    "depth": hierarchy.depth(canon_sctid),
                }
        return related

    def get_disease_symptoms(self, cui: str, symptoms_cache: dict) -> list[str]:
        try:
            self._cursor.execute(
                """
                SELECT DISTINCT OBJECT_CUI, OBJECT_NAME
                FROM PREDICATION
                WHERE  SUBJECT_CUI     = %s
                  AND  SUBJECT_SEMTYPE = 'dsyn'
                  AND  OBJECT_SEMTYPE  = 'sosy'
                  AND  PREDICATE IN ('CAUSES', 'ASSOCIATED_WITH', 'PREDISPOSES', 'COMPLICATES')
                """,
                (cui,),
            )
            rows = self._cursor.fetchall()
        except Exception as exc:
            print(f"  [DB] error for {cui}: {exc}")
            return []

        related: list[str] = []
        seen: set[str] = set()

        hierarchy = self._concepts._hierarchy
        cui_to_sctid = self._concepts.cui_to_sctid

        for row in rows:
            sym_cui = row.get("OBJECT_CUI")
            sym_name = row.get("OBJECT_NAME", "")
            if not sym_cui:
                continue

            sym_sctid = cui_to_sctid.get(sym_cui)
            if sym_sctid and sym_sctid not in hierarchy.symptom_set:
                continue

            # Collapse to clean parent
            canon_cui = self._concepts.normalise_cui(sym_cui, SYMPTOM_ROOTS)
            if canon_cui in seen:
                continue
            seen.add(canon_cui)
            related.append(canon_cui)

            if canon_cui not in symptoms_cache:
                pref, syns = self._concepts.get_atoms(canon_cui)
                canon_sctid = cui_to_sctid.get(canon_cui)
                parent_cui, parent_name = (
                    self._concepts.get_parent_info(canon_sctid, SYMPTOM_ROOTS)
                    if canon_sctid
                    else (None, None)
                )
                symptoms_cache[canon_cui] = {
                    "cui": canon_cui,
                    "sctid": canon_sctid,
                    "name": pref or sym_name.lower() or canon_cui,
                    "synonyms": syns,
                    "semantic_type": "symptom",
                    "parent_cui": parent_cui,
                    "parent_name": parent_name,
                    "depth": hierarchy.depth(canon_sctid),
                }

        return related

    def close(self):
        try:
            self._cursor.close()
            self._conn.close()
        except Exception:
            pass

    # ── DB connection ─────────────────────────────────────────────────────────

    @staticmethod
    def _connect_db():
        conn = mysql.connector.connect(
            host=DB_HOST, user="root", password=DB_PASSWORD, database=DB_NAME
        )
        return conn, conn.cursor(dictionary=True)
