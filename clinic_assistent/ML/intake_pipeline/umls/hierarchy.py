"""
hierarchy.py
============
Owns everything SNOMED-tree related:
  - Loading active concepts, Is-a relationships, FSN tags, descriptions
  - Building disease / symptom / anatomy sets
  - Pruning blocklisted subtrees
  - Depth map (BFS from domain roots downward)
  - Collapsing granular concepts to their nearest clean ancestor
  - get_parent_info — returns (parent_cui, parent_name) for a given sctid
"""

import re
import os
from collections import defaultdict, deque

# ── File paths ────────────────────────────────────────────────────────────────

_SNOMED_DIR = os.path.expanduser("~/mnt/ssd1/Data/UMLS/Terminology/Terminology")
CONCEPT_FILE = os.path.join(_SNOMED_DIR, "sct2_Concept_Snapshot_US1000124_20260301.txt")
DESC_FILE = os.path.join(
    _SNOMED_DIR, "sct2_Description_Snapshot-en_US1000124_20260301.txt"
)
REL_FILE = os.path.join(
    _SNOMED_DIR, "sct2_Relationship_Snapshot_US1000124_20260301.txt"
)

# ── Stable SNOMED hierarchy roots ─────────────────────────────────────────────

DISEASE_ROOT = "64572001"
FINDING_ROOTS = {
    "404684003",  # Clinical finding
}
SYMPTOM_ROOTS = {"418799008", "404684003"}
ANATOMY_ROOTS = {"123037004", "91723000"}
RARE_PATTERNS = [
    r"\brare disease\b",
    r"\brare diseases\b",
    r"\borphan disease\b",
    r"\borphan diseases\b",
]

_IS_A_TYPE = "116680003"
ALL_ROOTS = {DISEASE_ROOT} | SYMPTOM_ROOTS | ANATOMY_ROOTS

# ── Collapsing configuration ───────────────────────────────────────────────────

_COLLAPSE_TAGS = {
    "situation",
    "context-dependent category",
    "qualifier value",
    "navigational concept",
    "observable entity",
    "attribute",
    "linkage concept",
    "special concept",
    "record artifact",
    "social concept",
    "administrative concept",
}

_KEEP_TAGS = {"disorder", "finding", "body structure", "morphologic abnormality"}

MIN_KEEP_DEPTH = 1  # depth 0 = root itself (always collapsed)

# ── Disease blocklist ─────────────────────────────────────────────────────────

DISEASE_SCTID_BLOCKLIST_ROOTS = {
    "57177007",  # Social problem
    "105590001",  # Substance dependence
    "66214007",  # Substance abuse
    "66015009",  # Harmful use of substance
    "363704007",  # Procedure
    "243796009",  # Situation with explicit context
    "413350009",  # Finding with explicit context
    "160303001",  # Disorder of occupational activity
    "405533003",  # Adverse reaction to medical treatment
}


class Hierarchy:
    """
    Loads the SNOMED RF2 snapshot and exposes:
      - disease_set / symptom_set / anatomy_set
      - depth map
      - collapse_to_clean_parent(sctid, domain_roots)
      - get_parent_info(sctid, domain_roots, sctid_to_cui, get_atoms_fn)
    """

    def __init__(self):
        self._active = self._load_active_concepts()
        self._parent_map = self._load_parent_map(self._active)
        self._children_map = self._invert_map(self._parent_map)
        self._fsn_tag = self._load_fsn_tags(self._active)
        self.snomed_desc = self._load_snomed_descriptions(self._active)

        self.disease_set, self.symptom_set, self.anatomy_set, self.finding_set = (
            self._build_semantic_sets()
        )
        self.disease_set = self._prune_blocklisted(self.disease_set)

        self._depth: dict[str, int] = self._build_depth_map(
            ALL_ROOTS, self._children_map
        )

        self._collapse_cache: dict[str, str] = {}

    # ── Public API ────────────────────────────────────────────────────────────

    def collapse_to_clean_parent(self, sctid: str, domain_roots: set) -> str:
        """
        Walk upward from `sctid` via Is-a edges.
        Return the first ancestor (or self) whose FSN tag is in _KEEP_TAGS,
        is not a domain root, and has depth >= MIN_KEEP_DEPTH.
        Memoised per (sctid, frozenset(domain_roots)) pair.
        """
        cache_key = (sctid, frozenset(domain_roots))
        if cache_key in self._collapse_cache:
            return self._collapse_cache[cache_key]
        result = self._walk_to_clean(sctid, domain_roots)
        self._collapse_cache[cache_key] = result
        return result

    def get_parent_info(
        self,
        sctid: str,
        domain_roots: set,
        sctid_to_cui: dict,
        get_atoms_fn,
    ) -> tuple[str | None, str | None]:
        """
        Return (parent_cui, parent_name) — the direct clean parent in the
        hierarchy above this concept, for storing in the output JSON.

        Parameters
        ----------
        sctid        : SNOMED CT ID of the concept whose parent we want
        domain_roots : set of root SCTIDs to stop at (e.g. {DISEASE_ROOT})
        sctid_to_cui : mapping SCTID -> CUI (supplied by Concepts)
        get_atoms_fn : callable(cui) -> (preferred_name, synonyms)
        """
        for parent_sctid in self._parent_map.get(sctid, []):
            if parent_sctid in domain_roots:
                continue
            clean = self.collapse_to_clean_parent(parent_sctid, domain_roots)
            if clean and clean != sctid:
                parent_cui = sctid_to_cui.get(clean)
                if parent_cui:
                    pref, _ = get_atoms_fn(parent_cui)
                    return parent_cui, pref
        return None, None

    def depth(self, sctid: str) -> int | None:
        return self._depth.get(sctid)

    # ── Collapsing internals ──────────────────────────────────────────────────

    def _walk_to_clean(self, sctid: str, domain_roots: set) -> str:
        visited: set[str] = set()
        queue = deque([(sctid, 0)])
        while queue:
            current, hops = queue.popleft()
            if current in visited:
                continue
            visited.add(current)
            if self._is_clean(current, domain_roots):
                return current
            for parent in self._parent_map.get(current, []):
                if parent not in visited:
                    queue.append((parent, hops + 1))
        return sctid  # fallback

    def _is_clean(self, sctid: str, domain_roots: set) -> bool:
        if sctid in domain_roots:
            return False
        tag = self._fsn_tag.get(sctid, "")
        if tag not in _KEEP_TAGS:
            return False
        return self._depth.get(sctid, 0) >= MIN_KEEP_DEPTH

    # ── Static loaders ────────────────────────────────────────────────────────

    @staticmethod
    def _load_active_concepts() -> set:
        print("Loading active SNOMED concepts ...")
        active: set[str] = set()
        with open(CONCEPT_FILE, encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 3 and p[2] == "1":
                    active.add(p[0])
        print(f"  -> {len(active):,} active concepts")
        return active

    @staticmethod
    def _load_parent_map(active: set) -> dict:
        print("Loading Is-a relationships ...")
        parent_map: dict[str, set] = defaultdict(set)
        with open(REL_FILE, encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) < 8 or p[2] != "1" or p[7] != _IS_A_TYPE:
                    continue
                if p[4] in active:
                    parent_map[p[4]].add(p[5])
        print(f"  -> {len(parent_map):,} concepts with Is-a parents")
        return dict(parent_map)

    @staticmethod
    def _invert_map(parent_map: dict) -> dict:
        children_map: dict[str, set] = defaultdict(set)
        for child, parents in parent_map.items():
            for parent in parents:
                children_map[parent].add(child)
        return dict(children_map)

    @staticmethod
    def _load_fsn_tags(active: set) -> dict:
        print("Loading FSN semantic tags ...")
        FSN_TYPE = "900000000000003001"
        tags: dict[str, str] = {}
        _tag_re = re.compile(r"\(([^)]+)\)\s*$")
        with open(DESC_FILE, encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) < 8 or p[2] != "1" or p[5] != "en":
                    continue
                concept_id, type_id, term = p[4], p[6], p[7].strip()
                if (
                    type_id != FSN_TYPE
                    or concept_id not in active
                    or concept_id in tags
                ):
                    continue
                m = _tag_re.search(term)
                if m:
                    tags[concept_id] = m.group(1).lower()
        print(f"  -> FSN tags for {len(tags):,} concepts")
        return tags

    @staticmethod
    def _load_snomed_descriptions(active: set) -> dict:
        print("Loading SNOMED descriptions ...")
        FSN = "900000000000003001"
        data: dict[str, dict] = defaultdict(lambda: {"fsn": None, "synonyms": []})
        with open(DESC_FILE, encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) < 8 or p[2] != "1" or p[5] != "en":
                    continue
                concept_id, type_id, term = p[4], p[6], p[7].strip().lower()
                if not term or concept_id not in active:
                    continue
                if type_id == FSN:
                    if data[concept_id]["fsn"] is None:
                        data[concept_id]["fsn"] = term.split(" (")[0].strip()
                else:
                    data[concept_id]["synonyms"].append(term)
        print(f"  -> descriptions for {len(data):,} concepts")
        return dict(data)

    @staticmethod
    def _compute_descendants(root_ids: set, children_map: dict) -> set:
        descendants: set[str] = set()
        queue = list(root_ids)
        while queue:
            node = queue.pop()
            for child in children_map.get(node, []):
                if child not in descendants:
                    descendants.add(child)
                    queue.append(child)
        return descendants

    @staticmethod
    def _build_depth_map(root_ids: set, children_map: dict) -> dict:
        depth: dict[str, int] = {r: 0 for r in root_ids}
        queue = deque([(r, 0) for r in root_ids])
        while queue:
            node, d = queue.popleft()
            for child in children_map.get(node, []):
                if child not in depth:
                    depth[child] = d + 1
                    queue.append((child, d + 1))
        return depth

    def _build_semantic_sets(self) -> tuple[set, set, set]:
        print("Computing semantic descendant sets ...")
        d = (
            self._compute_descendants({DISEASE_ROOT}, self._children_map)
            | {DISEASE_ROOT}
        ) & self._active
        s = (
            self._compute_descendants(SYMPTOM_ROOTS, self._children_map) | SYMPTOM_ROOTS
        ) & self._active
        a = (
            self._compute_descendants(ANATOMY_ROOTS, self._children_map) | ANATOMY_ROOTS
        ) & self._active
        f = (
            self._compute_descendants(FINDING_ROOTS, self._children_map)
            | FINDING_ROOTS & self._active
        )
        print(
            f"  -> diseases={len(d):,}  symptoms={len(s):,}  anatomy={len(a):,} findings={len(f):,}"
        )
        return d, s, a, f

    def _prune_blocklisted(self, concept_set: set) -> set:
        print("Pruning blocklisted disease subtrees ...")
        pruned = self._compute_descendants(
            DISEASE_SCTID_BLOCKLIST_ROOTS, self._children_map
        )
        pruned |= DISEASE_SCTID_BLOCKLIST_ROOTS
        before = len(concept_set)
        result = concept_set - pruned
        print(f"  -> removed {before - len(result):,} | {len(result):,} remain")
        return result
