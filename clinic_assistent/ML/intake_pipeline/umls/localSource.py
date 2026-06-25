from .hierarchy import (
    Hierarchy,
    DISEASE_ROOT,
    SYMPTOM_ROOTS,
    ANATOMY_ROOTS,
    FINDING_ROOTS,
    ALL_ROOTS,
)
from .concepts import Concepts
from .semmeddb import SemMedDB


class LocalSource:
    """
    Public interface used by DatasetBuilder.

    Attribute / method surface is identical to the original monolithic
    LocalSource so DatasetBuilder needs no changes.
    """

    def __init__(self):
        print("=== Initialising LocalSource ===")
        # Build order matters: Hierarchy first (no deps), then Concepts
        # (needs Hierarchy), then SemMedDB (needs Concepts).
        self._hierarchy = Hierarchy()
        self._concepts = Concepts(self._hierarchy)
        self._db = SemMedDB(self._concepts)

        # Expose sets and mappings that DatasetBuilder accesses directly
        self._disease_set = self._hierarchy.disease_set
        self._symptom_set = self._hierarchy.symptom_set
        self._anatomy_set = self._hierarchy.anatomy_set
        self._finding_set = self._hierarchy.finding_set
        self._cui_to_sctid = self._concepts.cui_to_sctid
        self._sctid_to_cui = self._concepts.sctid_to_cui
        self._depth = self._hierarchy._depth  # {sctid -> int}

    # ── Concept lookups ───────────────────────────────────────────────────────

    def search_cuis(self, term: str) -> list[str]:
        return self._concepts.search_cuis(term)

    def get_atoms(self, cui: str) -> tuple[str | None, list[str]]:
        return self._concepts.get_atoms(cui)

    def is_rare_disease(self, cui: str) -> tuple[str | None, list[str]]:
        return self._concepts.is_rare_disease(cui=cui)

    def is_disease(self, cui: str) -> bool:
        return self._concepts.is_disease(cui)

    def is_symptom(self, cui: str) -> bool:
        return self._concepts.is_symptom(cui)

    def is_anatomy(self, cui: str) -> bool:
        return self._concepts.is_anatomy(cui)

    def is_finding(self, cui: str) -> bool:
        return self._concepts.is_finding(cui)

    def normalise_cui(self, cui: str, domain_roots: set) -> str:
        return self._concepts.normalise_cui(cui, domain_roots)

    def get_parent_info(
        self, sctid: str, domain_roots: set
    ) -> tuple[str | None, str | None]:
        return self._concepts.get_parent_info(sctid, domain_roots)

    # ── DB queries ────────────────────────────────────────────────────────────

    def get_disease_symptoms(self, cui: str, symptoms_cache: dict) -> list[str]:
        return self._db.get_disease_symptoms(cui, symptoms_cache)

    def get_disease_findings(self, cui: str, findings_cache: dict) -> list[str]:
        return self._db.get_disease_findings(cui, findings_cache)

    def close(self):
        self._db.close()
