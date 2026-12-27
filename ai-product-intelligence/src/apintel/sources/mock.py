"""Mock sources backed by data/demo/*.yaml. Everything they return is marked DEMO."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ..models import Evidence, Method, Signal, VerificationStatus, normalize_name

UNITS = {"retail_price_eur": "EUR", "supplier_unit_cost_eur": "EUR", "shipping_cost_eur": "EUR",
         "monthly_searches": "hledání/měsíc", "competitor_count": "nabídek", "avg_rating": "★/5",
         "review_count": "recenzí", "weight_kg": "kg", "vat_rate": "podíl"}


def _load(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


class MockTrendSource:
    name = "demo"

    def __init__(self, demo_dir: Path):
        self.data = _load(demo_dir / "signals.yaml")

    def fetch_signals(self, limit: int) -> list[Signal]:
        src = self.data["source_name"]
        out = []
        for s in self.data.get("signals", [])[:limit]:
            out.append(Signal(keyword=s["keyword"], category=s.get("category"),
                              signal_type=s["signal_type"], strength=s.get("strength"),
                              source_name=src, verification_status=VerificationStatus.DEMO,
                              method=Method.MOCK, raw=s))
        return out


class MockResearchProvider:
    name = "demo"

    def __init__(self, demo_dir: Path):
        data = _load(demo_dir / "products.yaml")
        self.source_name = data["source_name"]
        self.products = {normalize_name(k): v for k, v in data.get("products", {}).items()}

    def research(self, product_name: str) -> tuple[str | None, list[Evidence]]:
        entry = self.products.get(normalize_name(product_name))
        if not entry:
            return None, []
        notes = entry.get("notes", {})
        ev = [Evidence(field=k, value=v, unit=UNITS.get(k), source_name=self.source_name,
                       verification_status=VerificationStatus.DEMO, method=Method.MOCK,
                       note=notes.get(k))
              for k, v in entry.get("facts", {}).items()]
        return entry.get("description"), ev
