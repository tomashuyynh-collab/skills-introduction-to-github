"""Report Generator – builds the daily Markdown report from the database (no LLM)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from ..db import Database
from ..models import Product, ProductStatus

STATUS_CZ = {"verified": "ověřeno", "unverified": "neověřeno", "estimate": "odhad", "demo": "DEMO"}
PRODUCT_STATUS_CZ = {"discovered": "nalezeno", "analyzed": "analyzováno",
                     "pending_review": "čeká na schválení", "approved": "schváleno",
                     "rejected": "odmítnuto"}
COMPONENT_CZ = {"trend": "trend", "demand": "poptávka", "competition": "konkurence",
                "margin": "marže", "customer": "zákazníci", "risk": "riziko"}
KEY_FACTS = [("retail_price_eur", "Prodejní cena"), ("supplier_unit_cost_eur", "Nákupní cena"),
             ("net_margin_pct", "Čistá marže"), ("net_profit_per_unit_eur", "Zisk/ks"),
             ("monthly_searches", "Hledanost"), ("competitor_count", "Konkurence"),
             ("avg_rating", "Hodnocení"), ("regulatory_risk", "Regulační riziko")]

DEMO_BANNER = ("> ⚠️ **DEMO REPORT** – vychází z ukázkových, smyšlených dat (`data/demo/`).\n"
               "> Žádné číslo zde není skutečné měření. Nepoužívat pro obchodní rozhodnutí.\n")


def _fmt(field: str, value: Any, unit: str | None) -> str:
    if field == "net_margin_pct":
        return f"{float(value) * 100:.1f} %"
    if isinstance(value, float):
        return f"{value:,.2f}".replace(",", " ") + (f" {unit}" if unit else "")
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}".replace(",", " ") + (f" {unit}" if unit else "")
    return f"{value}" + (f" {unit}" if unit else "")


class ReportGenerator:
    def __init__(self, db: Database, reports_dir: Path):
        self.db = db
        self.reports_dir = reports_dir

    def build(self, *, run_id: int, mode: str, warnings: list[str], cost: dict[str, float],
              recommendable: set[int], not_implemented: list[str], now: datetime) -> str:
        products = {p.id: p for p in self.db.list_products()}
        scores = self.db.latest_scores()
        ranked = sorted((pid for pid in scores if pid in products),
                        key=lambda pid: scores[pid]["total"], reverse=True)
        any_demo = any(products[pid].is_demo for pid in ranked)

        L: list[str] = [f"# Denní report produktů – {now:%Y-%m-%d}", ""]
        if any_demo:
            L += [DEMO_BANNER, ""]
        L += [f"- Běh č. **{run_id}**, režim **{mode}**, vytvořeno {now:%Y-%m-%d %H:%M} UTC",
              f"- Kandidátů: **{len(ranked)}**, čeká na schválení: "
              f"**{sum(1 for p in products.values() if p.status == ProductStatus.PENDING_REVIEW)}**",
              f"- Náklady API v tomto běhu: **${cost.get('run', 0):.4f}** "
              f"(dnes ${cost.get('day', 0):.4f}, tento měsíc ${cost.get('month', 0):.4f})", ""]

        L += ["## Přehled kandidátů", "",
              "| # | Produkt | Skóre | Jistota | Stav | Chybí údaje |",
              "|---|---|---|---|---|---|"]
        for i, pid in enumerate(ranked, 1):
            p, s = products[pid], scores[pid]
            flag = " 🟢" if pid in recommendable else (" (DEMO)" if p.is_demo else "")
            missing = ", ".join(COMPONENT_CZ.get(m, m) for m in s["missing"]) or "–"
            L.append(f"| {i} | {p.name}{flag} | {s['total']:.1f} | {s['confidence']:.2f} | "
                     f"{PRODUCT_STATUS_CZ[p.status.value]} | {missing} |")
        L += ["", "🟢 = dostatečně podložené k doporučení. Demo data se nedoporučují nikdy.", ""]

        L += ["## Detail kandidátů", ""]
        for pid in ranked:
            L += self._product_section(products[pid], scores[pid])

        L += ["## Co v tomto běhu neproběhlo", ""]
        L += [f"- {x}" for x in not_implemented] or ["- –"]
        L += ["", "## Varování", ""]
        L += [f"- {w}" for w in warnings] or ["- žádná"]
        L += ["", "---", "_Žádný produkt nebyl publikován. O schválení rozhoduje výhradně majitel "
              "v dashboardu._", ""]
        return "\n".join(L)

    def _product_section(self, p: Product, s: dict[str, Any]) -> list[str]:
        facts = p.facts()
        L = [f"### {p.name}" + (" — DEMO" if p.is_demo else ""), ""]
        if p.description:
            L += [p.description, ""]
        comps = ", ".join(f"{COMPONENT_CZ.get(k, k)} {v:.2f}" for k, v in s["components"].items())
        L += [f"**Skóre {s['total']:.1f}/100**, jistota {s['confidence']:.2f}. Složky (0–1): {comps or '–'}", ""]
        rows = [(label, facts[f]) for f, label in KEY_FACTS if f in facts]
        if rows:
            L += ["| Údaj | Hodnota | Stav | Zdroj | Datum |", "|---|---|---|---|---|"]
            for label, e in rows:
                src = f"[{e.source_name}]({e.source_url})" if e.source_url else e.source_name
                L.append(f"| {label} | {_fmt(e.field, e.value, e.unit)} | "
                         f"{STATUS_CZ[e.verification_status.value]} | {src} | {e.retrieved_at:%Y-%m-%d} |")
            notes = [f"- {e.field}: {e.note}" for e in facts.values()
                     if e.note and e.field == "regulatory_risk"]
            if notes:
                L += ["", "Poznámky k riziku:"] + notes
        else:
            L += ["_Žádné produktové údaje – kandidát nelze plně posoudit._"]
        L.append("")
        return L

    def write(self, content: str, now: datetime) -> Path:
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        path = self.reports_dir / f"{now:%Y-%m-%d}.md"
        path.write_text(content, encoding="utf-8")
        return path
