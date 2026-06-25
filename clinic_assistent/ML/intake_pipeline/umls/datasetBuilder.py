"""
dataset_builder.py
==================
BFS crawlers that build disease, symptom, and anatomy datasets.
Depends only on LocalSource (from main.py) and the hierarchy constants.
"""

import os
import json
from collections import deque
from tqdm import tqdm

from .localSource import LocalSource
from .hierarchy import DISEASE_ROOT, SYMPTOM_ROOTS, ANATOMY_ROOTS, FINDING_ROOTS


class DatasetBuilder:

    def __init__(self, source: LocalSource, output_dir: str = "./data"):
        self.source = source
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def build_all(
        self,
        disease_seeds: list[str],
        symptom_seeds: list[str],
        anatomy_seeds: list[str],
        finding_seeds: list[str],
        max_diseases: int = 3000,
        max_symptoms: int = 2000,
        max_anatomy: int = 3000,
        max_finding: int = 3000,
    ) -> dict[str, list]:
        print("\n=== Building disease dataset ===")
        diseases, symptoms_cache, findings_cache, all_symptom_cuis, all_finding_cuis = (
            self.build_diseases(disease_seeds, max_diseases)
        )

        print("\n=== Building symptom dataset ===")
        symptoms = self.build_symptoms(
            symptom_seeds,
            symptoms_cache,
            max_symptoms,
            force_include=all_symptom_cuis,
        )

        print("\n=== Building anatomy dataset ===")
        anatomy = self.build_anatomy(anatomy_seeds, max_anatomy)

        print("\n=== Building finding dataset ===")
        findings = self.build_findings(
            finding_seeds,
            findings_cache,
            max_cuis=max_finding,
            force_include=all_finding_cuis,
        )

        print(
            f"\nDone.  diseases={len(diseases)}  "
            f"symptoms={len(symptoms)}  anatomy={len(anatomy)} findings = {len(findings)}"
        )
        return {
            "diseases": diseases,
            "symptoms": symptoms,
            "anatomy": anatomy,
            "finding": findings,
        }

    # ── Entry builders ────────────────────────────────────────────────────────

    def _resolve_disease_cui(
        self, cui: str
    ) -> tuple[str, str | None, list[str]] | None:
        canon_cui = self.source.normalise_cui(cui, {DISEASE_ROOT})
        if not self.source.is_disease(canon_cui):
            return None
        preferred, synonyms = self.source.get_atoms(canon_cui)
        if not preferred:
            return None
        return canon_cui, preferred, synonyms

    def _make_disease_entry(
        self,
        cui: str,
        preferred: str,
        synonyms: list[str],
        related: list[str],
        findings: list[str],
    ) -> dict:
        sctid = self.source._cui_to_sctid.get(cui)
        parent_cui, parent_name = (None, None)
        depth = None
        if sctid:
            parent_cui, parent_name = self.source.get_parent_info(sctid, {DISEASE_ROOT})
            depth = self.source._depth.get(sctid)
        return {
            "cui": cui,
            "sctid": sctid,
            "name": preferred,
            "synonyms": synonyms,
            "symptoms": related,
            "findings": findings,
            "parent_cui": parent_cui,
            "parent_name": parent_name,
            "depth": depth,
            "rarity": "rare" if self.source.is_rare_disease(cui=cui) else "not_rare",
        }

    def _make_symptom_entry(
        self, cui: str, preferred: str, synonyms: list[str]
    ) -> dict:
        sctid = self.source._cui_to_sctid.get(cui)
        parent_cui, parent_name = (None, None)
        depth = None
        if sctid:
            parent_cui, parent_name = self.source.get_parent_info(sctid, SYMPTOM_ROOTS)
            depth = self.source._depth.get(sctid)
        return {
            "cui": cui,
            "sctid": sctid,
            "name": preferred,
            "synonyms": synonyms,
            "semantic_type": "symptom",
            "parent_cui": parent_cui,
            "parent_name": parent_name,
            "depth": depth,
        }

    def _make_anatomy_entry(
        self, cui: str, preferred: str, synonyms: list[str]
    ) -> dict:
        sctid = self.source._cui_to_sctid.get(cui)
        parent_cui, parent_name = (None, None)
        depth = None
        if sctid:
            parent_cui, parent_name = self.source.get_parent_info(sctid, ANATOMY_ROOTS)
            depth = self.source._depth.get(sctid)
        return {
            "cui": cui,
            "sctid": sctid,
            "name": preferred,
            "synonyms": synonyms,
            "semantic_type": "anatomy",
            "parent_cui": parent_cui,
            "parent_name": parent_name,
            "depth": depth,
        }

    def _make_finding_entry(self, cui: str, preferred: str, synonyms: list[str]):
        sctid = self.source._cui_to_sctid.get(cui)
        parent_cui, parent_name = (None, None)
        depth = None
        if sctid:
            parent_cui, parent_name = self.source.get_parent_info(sctid, FINDING_ROOTS)
            depth = self.source._depth.get(sctid)
            return {
                "cui": cui,
                "sctid": sctid,
                "name": preferred,
                "synonyms": synonyms,
                "semantic_type": "finding",
                "parent_cui": parent_cui,
                "parent_name": parent_name,
                "depth": depth,
            }

    # ── BFS crawlers ──────────────────────────────────────────────────────────

    def build_diseases(
        self, seed_terms: list[str], max_cuis: int = 3000
    ) -> tuple[list[dict], dict, dict]:

        all_symptom_cuis = set()
        all_finding_cuis = set()
        visited: set[str] = set()
        symptoms_cache: dict = {}
        findings_cache: dict = {}
        dataset: list = []
        pbar = tqdm(total=max_cuis, desc="Diseases")

        def _process(cui: str, is_seed: bool = False) -> bool:
            resolved = self._resolve_disease_cui(cui)
            if not resolved:
                return False
            canon_cui, preferred, synonyms = resolved
            if canon_cui in visited:
                return False

            # ── Symptoms (existing logic, ancestor walk) ──────────────────────
            related_symptoms = set(
                self.source.get_disease_symptoms(canon_cui, symptoms_cache)
            )
            sctid = self.source._cui_to_sctid.get(canon_cui)
            if sctid:
                parent_cui, _ = self.source.get_parent_info(sctid, {DISEASE_ROOT})
                if parent_cui:
                    related_symptoms.update(
                        self.source.get_disease_symptoms(parent_cui, symptoms_cache)
                    )

            # ── Findings (same ancestor walk, separate cache) ─────────────────
            related_findings = set(
                self.source.get_disease_findings(canon_cui, findings_cache)
            )
            if sctid:
                parent_cui, _ = self.source.get_parent_info(sctid, {DISEASE_ROOT})
                if parent_cui:
                    related_findings.update(
                        self.source.get_disease_findings(parent_cui, findings_cache)
                    )

            # Seed immunity — drop entries with nothing linked unless seed
            if not related_symptoms and not related_findings and not is_seed:
                return False

            all_symptom_cuis.update(related_symptoms)
            all_finding_cuis.update(related_findings)

            visited.add(canon_cui)
            dataset.append(
                self._make_disease_entry(
                    canon_cui,
                    preferred,
                    synonyms,
                    list(related_symptoms),
                    list(related_findings),
                )
            )
            pbar.update(1)
            return True

        try:
            for term in seed_terms:
                if len(visited) >= max_cuis:
                    break
                for cui in self.source.search_cuis(term):
                    if len(visited) >= max_cuis:
                        break
                    _process(cui, is_seed=True)

            for sctid in self.source._disease_set:
                if len(visited) >= max_cuis:
                    break
                cui = self.source._sctid_to_cui.get(sctid)
                if cui:
                    _process(cui, is_seed=False)

        except KeyboardInterrupt:
            print("\nInterrupted — saving partial results ...")
        finally:
            pbar.close()
            self._save(dataset, "diseases.json")

        return (
            dataset,
            symptoms_cache,
            findings_cache,
            all_symptom_cuis,
            all_finding_cuis,
        )

    def build_symptoms(
        self,
        seed_terms: list[str],
        symptoms_cache: dict | None = None,
        max_cuis: int = 2000,
        force_include: set[str] = None,
    ):
        if symptoms_cache is None:
            symptoms_cache = {}

        dataset = list(symptoms_cache.values())
        visited = {e["cui"] for e in dataset}
        queue = deque(seed_terms)
        pbar = tqdm(total=max_cuis, desc="Symptoms")

        try:
            while queue and len(visited) < max_cuis:
                term = queue.popleft()
                for cui in self.source.search_cuis(term):
                    if not self.source.is_symptom(cui):
                        continue
                    canon_cui = self.source.normalise_cui(cui, SYMPTOM_ROOTS)
                    if canon_cui in visited or len(visited) >= max_cuis:
                        continue
                    preferred, synonyms = self.source.get_atoms(canon_cui)
                    if not preferred:
                        continue
                    visited.add(canon_cui)
                    entry = self._make_symptom_entry(canon_cui, preferred, synonyms)
                    dataset.append(entry)
                    symptoms_cache[canon_cui] = entry
                    for syn in synonyms[:9]:
                        queue.append(syn)
                    pbar.update(1)

            for sctid in self.source._symptom_set:
                if len(visited) > max_cuis:
                    break
                cui = self.source._sctid_to_cui.get(sctid)
                if not cui or not self.source.is_symptom(cui):
                    continue

                canon_cui = self.source.normalise_cui(cui, SYMPTOM_ROOTS)
                if canon_cui in visited:
                    continue

                preferred, synonyms = self.source.get_atoms(canon_cui)
                if not preferred:
                    continue
                visited.add(canon_cui)
                entry = self._make_symptom_entry(
                    canon_cui, preferred=preferred, synonyms=synonyms
                )

                dataset.append(entry)
                symptoms_cache[canon_cui] = entry
                pbar.update(1)

            if force_include:
                print("Adding missing symptoms from diseases...")

                for cui in force_include:
                    if cui in visited:
                        continue
                    if not self.source.is_symptom(cui):
                        continue

                    preferred, synonyms = self.source.get_atoms(cui)
                    if not preferred:
                        continue

                    visited.add(cui)
                    entry = self._make_symptom_entry(cui, preferred, synonyms)
                    dataset.append(entry)
                    symptoms_cache[cui] = entry

        except KeyboardInterrupt:
            print("\nInterrupted — saving partial results ...")
        finally:
            pbar.close()
            self._save(dataset, "symptoms.json")

        return dataset

    def build_findings(
        self,
        seed_terms: list[str],
        findings_cache: dict = None,
        max_cuis: int = 3000,
        force_include: set[str] = None,
    ):
        visited, dataset = set(), []
        queue = deque(seed_terms)
        pbar = tqdm(total=max_cuis, desc="Finding")

        try:
            while queue and len(visited) < max_cuis:
                term = queue.popleft()
                for cui in self.source.search_cuis(term):
                    if not self.source.is_finding(cui):
                        continue
                    canon_cui = self.source.normalise_cui(cui, FINDING_ROOTS)
                    if canon_cui in visited or len(visited) >= max_cuis:
                        continue
                    preferred, synonyms = self.source.get_atoms(canon_cui)
                    if not preferred:
                        continue
                    visited.add(canon_cui)
                    entry = self._make_finding_entry(
                        canon_cui, preferred=preferred, synonyms=synonyms
                    )
                    if entry is None:
                        continue

                    dataset.append(entry)
                    findings_cache[canon_cui] = entry
                    for synonym in synonyms[:8]:
                        queue.append(synonym)

                    pbar.update(1)
            for sctid in self.source._finding_set:
                if len(visited) >= max_cuis:
                    break
                cui = self.source._sctid_to_cui.get(sctid)
                if not cui or not self.source.is_finding(cui):
                    continue
                canon_cui = self.source.normalise_cui(cui, FINDING_ROOTS)
                if canon_cui in visited:
                    continue
                preferred, synonyms = self.source.get_atoms(canon_cui)
                if not preferred:
                    continue
                visited.add(canon_cui)
                entry = self._make_finding_entry(canon_cui, preferred, synonyms)
                if entry is None:
                    continue
                dataset.append(entry)
                findings_cache[canon_cui] = entry
                pbar.update(1)

            if force_include:
                print("Adding missing findings from diseases...")

                for cui in force_include:
                    if cui in visited:
                        continue

                    preferred, synonyms = self.source.get_atoms(cui)
                    if not preferred:
                        continue

                    entry = self._make_finding_entry(cui, preferred, synonyms)
                    if entry is None:
                        continue
                    visited.add(cui)
                    dataset.append(entry)
                    findings_cache[cui] = entry

        except KeyboardInterrupt:
            print("\nInterrupted - saving partial results...")
        finally:
            pbar.close()
            self._save(dataset, "findings.json")

        return dataset

    def build_anatomy(self, seed_terms: list[str], max_cuis: int = 3000) -> list[dict]:
        visited, dataset = set(), []
        queue = deque(seed_terms)
        pbar = tqdm(total=max_cuis, desc="Anatomy")

        try:
            while queue and len(visited) < max_cuis:
                term = queue.popleft()
                for cui in self.source.search_cuis(term):
                    if not self.source.is_anatomy(cui):
                        continue
                    canon_cui = self.source.normalise_cui(cui, ANATOMY_ROOTS)
                    if canon_cui in visited or len(visited) >= max_cuis:
                        continue
                    preferred, synonyms = self.source.get_atoms(canon_cui)
                    if not preferred:
                        continue
                    visited.add(canon_cui)
                    dataset.append(
                        self._make_anatomy_entry(canon_cui, preferred, synonyms)
                    )
                    for syn in synonyms[:3]:
                        queue.append(syn)
                    pbar.update(1)
        except KeyboardInterrupt:
            print("\nInterrupted — saving partial results ...")
        finally:
            pbar.close()
            self._save(dataset, "anatomy.json")

        return dataset

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save(self, data: list, filename: str):
        path = os.path.join(self.output_dir, filename)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        print(f"  Saved {len(data)} entries -> {path}")
