"""Product Researcher – turns signals into product candidates with sourced facts."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ..db import Database
from ..models import Product, ProductStatus, Signal


@dataclass
class Candidate:
    product_id: int
    name: str
    signal_ids: list[int]
    signal_strength: float | None
    evidence_count: int
    is_demo: bool


@dataclass
class ResearchResult:
    candidates: list[Candidate] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ProductResearcher:
    def __init__(self, db: Database, providers: list, max_candidates: int = 10):
        self.db = db
        self.providers = providers
        self.max_candidates = max_candidates

    @staticmethod
    def group_signals(signals: list[tuple[int, Signal]]) -> list[tuple[str, list[tuple[int, Signal]]]]:
        groups: dict[str, list[tuple[int, Signal]]] = defaultdict(list)
        for sid, s in signals:
            groups[s.normalized_keyword].append((sid, s))

        def strength(items):
            vals = [s.strength for _, s in items if s.strength is not None]
            return (max(vals) if vals else 0.0, len(items))

        return sorted(groups.items(), key=lambda kv: strength(kv[1]), reverse=True)

    def run(self, signals: list[tuple[int, Signal]], run_id: int | None = None) -> ResearchResult:
        res = ResearchResult()
        groups = self.group_signals(signals)
        if len(groups) > self.max_candidates:
            res.warnings.append(f"Zpracováno jen {self.max_candidates} z {len(groups)} kandidátů (limit).")
        for _, items in groups[: self.max_candidates]:
            first = items[0][1]
            all_demo = all(s.is_demo for _, s in items)
            description, evidence = None, []
            for prov in self.providers:
                try:
                    d, ev = prov.research(first.keyword)
                except Exception as exc:
                    res.warnings.append(f"Výzkum '{first.keyword}' u '{prov.name}' selhal: {exc}")
                    continue
                description = description or d
                evidence.extend(ev)
            is_demo = all_demo and all(e.is_demo for e in evidence)
            pid = self.db.upsert_product(Product(name=first.keyword, category=first.category,
                                                 description=description, is_demo=is_demo))
            for sid, _ in items:
                self.db.link_signal(pid, sid)
            for ev in evidence:
                self.db.add_evidence(pid, ev, run_id)
            self.db.set_status(pid, ProductStatus.ANALYZED)
            strengths = [s.strength for _, s in items if s.strength is not None]
            res.candidates.append(Candidate(
                product_id=pid, name=first.keyword, signal_ids=[sid for sid, _ in items],
                signal_strength=round(sum(strengths) / len(strengths), 3) if strengths else None,
                evidence_count=len(evidence), is_demo=is_demo))
            if not evidence:
                res.warnings.append(f"'{first.keyword}': žádná produktová data – nelze plně ohodnotit.")
        return res
