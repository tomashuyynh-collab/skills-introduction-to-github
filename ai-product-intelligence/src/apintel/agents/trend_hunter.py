"""Trend Hunter – collects product/trend signals from enabled sources."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..db import Database
from ..models import Signal


@dataclass
class TrendHunterResult:
    signals: list[tuple[int, Signal]] = field(default_factory=list)   # (db id, signal)
    warnings: list[str] = field(default_factory=list)
    duplicates_skipped: int = 0


class TrendHunter:
    def __init__(self, db: Database, sources: list, max_signals: int = 25):
        self.db = db
        self.sources = sources
        self.max_signals = max_signals

    def run(self, run_id: int | None = None) -> TrendHunterResult:
        res = TrendHunterResult()
        seen: set[tuple[str, str, str]] = set()
        for src in self.sources:
            try:
                batch = src.fetch_signals(self.max_signals)
            except Exception as exc:   # one broken source must not stop the run
                res.warnings.append(f"Zdroj '{getattr(src, 'name', src)}' selhal: {exc}")
                continue
            for s in batch:
                key = (s.normalized_keyword, s.source_name, s.signal_type)
                if key in seen:
                    res.duplicates_skipped += 1
                    continue
                if len(res.signals) >= self.max_signals:
                    res.warnings.append(f"Dosažen limit {self.max_signals} signálů.")
                    return res
                seen.add(key)
                res.signals.append((self.db.add_signal(s, run_id), s))
        return res
