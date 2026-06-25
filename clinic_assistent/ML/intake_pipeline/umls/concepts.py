"""
concepts.py
===========
Owns everything CUI-level:
  - Loading MRCONSO.RRF to build CUI <-> SCTID mappings, atom index, term index
  - search_cuis     — term string -> list of CUIs
  - get_atoms       — CUI -> (preferred_name, synonyms)
  - is_disease / is_symptom / is_anatomy
  - normalise_cui   — collapses a CUI to its clean-parent CUI via Hierarchy

Requires a Hierarchy instance so it can delegate tree-walking to it.
"""

import os
import re
from collections import defaultdict

from .hierarchy import Hierarchy, DISEASE_ROOT, SYMPTOM_ROOTS, ANATOMY_ROOTS

# ── MRCONSO path ──────────────────────────────────────────────────────────────

MRCONSO_PATH = os.path.expanduser("~/mnt/ssd1/Data/UMLS/2025AB/META/MRCONSO.RRF")

_VALID_SABS = {"SNOMEDCT_US", "MSH"}

# ── Junk-name filter ──────────────────────────────────────────────────────────

_JUNK_NAME_RE = re.compile(
    r"^(disease|disorder|condition|syndrome|finding|observation|"
    r"problem|situation|context|nos|unspecified|other specified|"
    r"chronic disease|acute disease)$"
    r"|\b(nos|unspecified|nec|not elsewhere classified|navigational concept)\b"
)

RARE_PATTERNS = [
    r"\brare disease\b",
    r"\brare diseases\b",
    r"\borphan disease\b",
    r"\borphan diseases\b",
]


class Concepts:
    """
    CUI-level lookup layer.

    Parameters
    ----------
    hierarchy : Hierarchy
        Fully initialised Hierarchy instance (disease_set, symptom_set, etc.)
    """

    def __init__(self, hierarchy: Hierarchy):
        self._hierarchy = hierarchy

        (
            self.cui_to_sctid,
            self.sctid_to_cui,
            self._atom_index,
            self._term_index,
            self._rare_diseases,
        ) = self._load_mrconso()

    # ── Public API ────────────────────────────────────────────────────────────

    def search_cuis(self, term: str) -> list[str]:
        key, seen, out = term.lower().strip(), set(), []
        for cui in self._term_index.get(key, []):
            if cui not in seen:
                seen.add(cui)
                out.append(cui)
        return out

    def _get_rare_diseases(self, path: str):
        pass

    def get_atoms(self, cui: str) -> tuple[str | None, list[str]]:
        sctid = self.cui_to_sctid.get(cui)
        synonyms: set[str] = set()
        preferred = None

        entry = self._atom_index.get(cui)
        if entry:
            preferred = entry["preferred"]
            synonyms.update(entry["synonyms"])

        if sctid and (sdesc := self._hierarchy.snomed_desc.get(sctid)):
            if preferred is None:
                preferred = sdesc["fsn"]
            if sdesc["fsn"]:
                synonyms.add(sdesc["fsn"])
            synonyms.update(sdesc["synonyms"])

        if preferred is None:
            return None, []
        synonyms.discard(preferred)
        return preferred, sorted(synonyms)

    def is_rare_disease(self, cui: str) -> bool:
        return cui in self._rare_diseases

    def is_disease(self, cui: str) -> bool:
        sctid = self.cui_to_sctid.get(cui)
        if not sctid or sctid not in self._hierarchy.disease_set:
            return False
        pref, _ = self.get_atoms(cui)
        if pref and _JUNK_NAME_RE.search(pref.lower()):
            return False
        return True

    def is_symptom(self, cui: str) -> bool:
        sctid = self.cui_to_sctid.get(cui)
        return sctid in self._hierarchy.symptom_set if sctid else False

    def is_anatomy(self, cui: str) -> bool:
        sctid = self.cui_to_sctid.get(cui)
        return sctid in self._hierarchy.anatomy_set if sctid else False

    def is_finding(self, cui: str) -> bool:
        sctid = self.cui_to_sctid.get(cui)
        if not sctid:
            return False
        if self.is_disease(cui) or self.is_symptom(cui) or self.is_anatomy(cui):
            return False

        pref, _ = self.get_atoms(cui)
        if pref and _JUNK_NAME_RE.search(pref.lower()):
            return False

        return True

    def normalise_cui(self, cui: str, domain_roots: set) -> str:
        """
        Collapse a CUI to its clean-parent CUI.
        Returns the canonical CUI (may be the same if already clean).
        """
        sctid = self.cui_to_sctid.get(cui)
        if not sctid:
            return cui
        clean_sctid = self._hierarchy.collapse_to_clean_parent(sctid, domain_roots)
        if clean_sctid == sctid:
            return cui
        canon_cui = self.sctid_to_cui.get(clean_sctid)
        return canon_cui if canon_cui else cui

    def get_parent_info(
        self, sctid: str, domain_roots: set
    ) -> tuple[str | None, str | None]:
        """Convenience wrapper — delegates to Hierarchy with our mappings."""
        return self._hierarchy.get_parent_info(
            sctid, domain_roots, self.sctid_to_cui, self.get_atoms
        )

    # ── MRCONSO loader ────────────────────────────────────────────────────────

    @staticmethod
    def _load_mrconso() -> tuple[dict, dict, dict, dict]:
        print("Loading MRCONSO.RRF ...")
        cui_to_sctid: dict[str, str] = {}
        sctid_to_cui: dict[str, str] = {}
        _names: dict[str, set] = defaultdict(set)
        _preferred: dict[str, str] = {}
        term_index: dict[str, list] = defaultdict(list)
        rare_diseases: set[str] = set()

        with open(MRCONSO_PATH, encoding="utf-8") as fh:
            for line in fh:
                p = line.rstrip("\n").split("|")
                if len(p) < 15 or p[1] != "ENG" or not p[14].strip():
                    continue
                cui, ispref, scui, sab, tty, term = (
                    p[0],
                    p[6],
                    p[9],
                    p[11],
                    p[12],
                    p[14].strip(),
                )
                lower = term.lower()

                if cui not in term_index.get(lower, []):
                    term_index[lower].append(cui)

                if sab == "SNOMEDCT_US" and scui:
                    cui_to_sctid.setdefault(cui, scui)
                    sctid_to_cui.setdefault(scui, cui)

                if sab == "MSH":
                    termLower = term.lower()
                    if any(p in termLower for p in RARE_PATTERNS):
                        rare_diseases.add(cui)

                if sab not in _VALID_SABS:
                    continue
                _names[cui].add(lower)
                if tty == "PT":
                    if ispref == "Y":
                        _preferred.setdefault(cui, lower)
                    elif cui not in _preferred:
                        _preferred[cui] = lower

        atom_index: dict[str, dict] = {}
        for cui in set(_names) | set(_preferred):
            names = list(_names.get(cui, set()))
            pref = _preferred.get(cui) or (names[0] if names else None)
            if pref:
                atom_index[cui] = {"preferred": pref, "synonyms": names}

        print(
            f"  -> {len(cui_to_sctid):,} CUI->SCTID | "
            f"{len(atom_index):,} atoms | {len(term_index):,} terms"
        )
        return cui_to_sctid, sctid_to_cui, atom_index, dict(term_index), rare_diseases
