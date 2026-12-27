"""Transparent product scoring. Missing data lowers confidence; it is never filled in."""

from __future__ import annotations

import math
from typing import Any, Mapping

from .models import Evidence, Product, ScoreResult

RISK_LEVEL = {"low": 1.0, "medium": 0.6, "high": 0.2}


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def _log_scale(value: float, low: float, high: float) -> float:
    value = max(value, 1e-9)
    return _clamp((math.log(value) - math.log(low)) / (math.log(high) - math.log(low)))


class Scorer:
    def __init__(self, scoring_cfg: Mapping[str, Any]):
        self.cfg = scoring_cfg
        self.weights: dict[str, float] = dict(scoring_cfg["weights"])
        self.norm = scoring_cfg["normalization"]
        self.vconf = scoring_cfg["verification_confidence"]
        self.version = str(scoring_cfg.get("version", "1"))

    def components(self, product: Product, signal_strength: float | None
                   ) -> tuple[dict[str, float], dict[str, list[Evidence]]]:
        f = product.facts()
        comp: dict[str, float] = {}
        used: dict[str, list[Evidence]] = {}

        if signal_strength is not None:
            comp["trend"] = _clamp(signal_strength)
            used["trend"] = []          # signals carry their own status; see confidence()
        if "monthly_searches" in f:
            n = self.norm["demand_monthly_searches"]
            comp["demand"] = _log_scale(float(f["monthly_searches"].value), n["low"], n["high"])
            used["demand"] = [f["monthly_searches"]]
        if "competitor_count" in f:
            n = self.norm["competitor_count"]
            comp["competition"] = 1 - _log_scale(float(f["competitor_count"].value), n["best"], n["worst"])
            used["competition"] = [f["competitor_count"]]
        if "net_margin_pct" in f:
            n = self.norm["net_margin_pct"]
            comp["margin"] = _clamp((float(f["net_margin_pct"].value) - n["low"]) / (n["high"] - n["low"]))
            used["margin"] = [f["net_margin_pct"]]
        if "avg_rating" in f:
            n = self.norm["avg_rating"]
            comp["customer"] = _clamp((float(f["avg_rating"].value) - n["low"]) / (n["high"] - n["low"]))
            used["customer"] = [f["avg_rating"]]
        risk_parts, risk_ev = [], []
        if "regulatory_risk" in f and str(f["regulatory_risk"].value) in RISK_LEVEL:
            risk_parts.append(RISK_LEVEL[str(f["regulatory_risk"].value)])
            risk_ev.append(f["regulatory_risk"])
        for flag in ("fragile", "seasonal"):
            if flag in f:
                risk_parts.append(0.6 if f[flag].value is True else 1.0)
                risk_ev.append(f[flag])
        if risk_parts:
            comp["risk"] = sum(risk_parts) / len(risk_parts)
            used["risk"] = risk_ev
        return comp, used

    def score(self, product: Product, signal_strength: float | None,
              signals_demo: bool = False) -> ScoreResult:
        comp, used = self.components(product, signal_strength)
        total_w = sum(self.weights.values())
        present_w = sum(self.weights[k] for k in comp)
        missing = [k for k in self.weights if k not in comp]

        total = (sum(self.weights[k] * v for k, v in comp.items()) / present_w * 100) if present_w else 0.0

        # confidence = data coverage (by weight) x average trust of the data used
        coverage = present_w / total_w if total_w else 0.0
        trust: list[float] = []
        for k, evs in used.items():
            if k == "trend":
                trust.append(self.vconf["demo"] if signals_demo else self.vconf["unverified"])
            else:
                trust.extend(self.vconf[e.verification_status.value] for e in evs)
        avg_trust = sum(trust) / len(trust) if trust else 0.0
        is_demo = product.is_demo or signals_demo or any(
            e.is_demo for evs in used.values() for e in evs)

        return ScoreResult(product_id=product.id, total=round(total, 1),
                           confidence=round(coverage * avg_trust, 3),
                           components={k: round(v, 3) for k, v in comp.items()},
                           missing=missing, is_demo=is_demo, scoring_version=self.version)

    def is_recommendable(self, s: ScoreResult) -> bool:
        return (not s.is_demo) and s.confidence >= self.cfg["min_confidence_for_recommendation"]
