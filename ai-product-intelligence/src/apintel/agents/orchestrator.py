"""Orchestrator – runs the daily pipeline and records everything in the database."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timezone
from pathlib import Path

from ..config import Config
from ..db import Database
from ..llm.cost_guard import BudgetExceeded, CostGuard
from ..models import ProductStatus, utcnow
from ..scoring import Scorer
from ..sources.registry import build_research_providers, build_trend_sources
from .customer_voice import CustomerVoiceAgent
from .product_researcher import ProductResearcher
from .profit_analyst import ProfitAnalyst
from .report_generator import ReportGenerator
from .supplier_researcher import SupplierResearcher
from .trend_hunter import TrendHunter


@dataclass
class RunSummary:
    run_id: int
    status: str
    signals: int = 0
    candidates: int = 0
    recommendable: int = 0
    warnings: list[str] = field(default_factory=list)
    report_path: Path | None = None
    cost_usd: float = 0.0


class Orchestrator:
    def __init__(self, cfg: Config, db: Database | None = None):
        self.cfg = cfg
        self.db = db or Database(cfg.database_path)

    def run(self) -> RunSummary:
        cfg, db = self.cfg, self.db
        run_id = db.start_run(cfg.mode)
        summary = RunSummary(run_id=run_id, status="running")
        guard = CostGuard(db, cfg.settings, run_id)
        status = "success"
        try:
            sources, warns = build_trend_sources(cfg)
            summary.warnings += warns
            if not sources:
                summary.warnings.append("Žádný použitelný zdroj signálů.")

            th = TrendHunter(db, sources, cfg.agent("trend_hunter").get("max_signals", 25)).run(run_id)
            summary.warnings += th.warnings
            summary.signals = len(th.signals)

            pr = ProductResearcher(db, build_research_providers(cfg),
                                   cfg.agent("product_researcher").get("max_candidates", 10)
                                   ).run(th.signals, run_id)
            summary.warnings += pr.warnings
            summary.candidates = len(pr.candidates)

            profit = ProfitAnalyst(cfg.settings["economics"])
            voice, suppliers = CustomerVoiceAgent(), SupplierResearcher()
            scorer = Scorer(cfg.scoring)
            recommendable: set[int] = set()
            for cand in pr.candidates:
                product = db.get_product(cand.product_id)
                pres = profit.analyze(product)
                for ev in pres.evidence:
                    db.add_evidence(cand.product_id, ev, run_id)
                if pres.missing:
                    summary.warnings.append(f"'{cand.name}': marži nelze spočítat, chybí "
                                            f"{', '.join(pres.missing)}.")
                voice.analyze(product)
                suppliers.find(product)
                product = db.get_product(cand.product_id)
                signals_demo = all(s["verification_status"] == "demo"
                                   for s in db.signals_for_product(cand.product_id))
                score = scorer.score(product, cand.signal_strength, signals_demo)
                db.add_score(score, run_id)
                if scorer.is_recommendable(score):
                    recommendable.add(cand.product_id)
                db.set_status(cand.product_id, ProductStatus.PENDING_REVIEW)
            summary.recommendable = len(recommendable)
        except BudgetExceeded as exc:
            status = "budget_stopped"
            summary.warnings.append(f"Běh zastaven limitem nákladů: {exc}")
            recommendable = set()
        except Exception as exc:
            status = "failed"
            summary.warnings.append(f"Běh selhal: {exc!r}")
            recommendable = set()

        now = utcnow().astimezone(timezone.utc)
        spent = guard.spent(now)
        summary.cost_usd = spent["per_run"]
        try:
            rg = ReportGenerator(db, cfg.reports_dir)
            content = rg.build(run_id=run_id, mode=cfg.mode, warnings=summary.warnings,
                               cost={"run": spent["per_run"], "day": spent["per_day"],
                                     "month": spent["per_month"]},
                               recommendable=recommendable, now=now,
                               not_implemented=[
                                   "Customer Voice – analýza veřejných recenzí (etapa 2)",
                                   "Supplier Researcher – vyhledání dodavatelů (etapa 2)",
                                   "Živé zdroje dat (Claude web search a další API) – etapa 2"])
            summary.report_path = rg.write(content, now)
        except Exception as exc:
            summary.warnings.append(f"Report se nepodařilo vytvořit: {exc!r}")
            if status == "success":
                status = "failed"

        summary.status = status
        db.finish_run(run_id, status, {
            "signals": summary.signals, "candidates": summary.candidates,
            "recommendable": summary.recommendable, "warnings": summary.warnings,
            "cost_usd": summary.cost_usd},
            str(summary.report_path) if summary.report_path else None)
        return summary
