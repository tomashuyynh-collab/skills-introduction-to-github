from apintel.agents.orchestrator import Orchestrator
from apintel.db import Database
from apintel.models import ProductStatus


def test_end_to_end_mock_run(cfg):
    s = Orchestrator(cfg).run()
    assert s.status == "success"
    assert s.signals == 12 and s.candidates == 10
    assert s.recommendable == 0                  # demo data are never recommended
    assert s.cost_usd == 0.0
    db = Database(cfg.database_path)
    products = db.list_products()
    assert all(p.status == ProductStatus.PENDING_REVIEW for p in products)
    assert len(db.latest_scores()) == 10
    bottle = next(p for p in products if p.name.startswith("Skládací"))
    assert "net_margin_pct" in bottle.facts()
    text = s.report_path.read_text(encoding="utf-8")
    assert "DEMO REPORT" in text and "Termohrnek" in text
    assert "Žádný produkt nebyl publikován" in text
    run = db.list_runs()[0]
    assert run["status"] == "success" and run["report_path"]


def test_rerun_does_not_override_owner_decision(cfg):
    o = Orchestrator(cfg)
    o.run()
    db = o.db
    pid = db.list_products()[0].id
    db.record_decision(pid, ProductStatus.APPROVED, decided_by="owner")
    o.run()
    assert db.get_product(pid).status == ProductStatus.APPROVED
    assert len(db.list_products()) == 10        # no duplicates on re-run


def test_failure_is_recorded(cfg, monkeypatch):
    import apintel.agents.orchestrator as orch

    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(orch, "build_trend_sources", boom)
    s = Orchestrator(cfg).run()
    assert s.status == "failed"
    assert Database(cfg.database_path).list_runs()[0]["status"] == "failed"
