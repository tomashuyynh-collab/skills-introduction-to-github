import pytest

from apintel.agents.product_researcher import ProductResearcher
from apintel.agents.profit_analyst import ProfitAnalyst
from apintel.agents.trend_hunter import TrendHunter
from apintel.config import load_config
from apintel.db import Database
from apintel.models import Evidence, Method, Product, ProductStatus, VerificationStatus as VS
from apintel.sources.mock import MockResearchProvider, MockTrendSource

ECON = load_config().settings["economics"]


def run_research(cfg, max_candidates=50):
    db = Database(cfg.database_path)
    th = TrendHunter(db, [MockTrendSource(cfg.demo_data_dir)], 100).run()
    rr = ProductResearcher(db, [MockResearchProvider(cfg.demo_data_dir)], max_candidates).run(th.signals)
    return db, rr


def test_signals_grouped_into_candidates(cfg):
    db, rr = run_research(cfg)
    assert len(rr.candidates) == 10                 # 12 signals, 10 distinct keywords
    first = rr.candidates[0]
    assert first.name == "Termohrnek s displejem teploty"   # strongest signal first
    bottle = next(c for c in rr.candidates if c.name.startswith("Skládací"))
    assert len(bottle.signal_ids) == 2
    assert all(p.status == ProductStatus.ANALYZED for p in db.list_products())


def test_every_fact_has_provenance_and_is_demo(cfg):
    db, _ = run_research(cfg)
    for p in db.list_products():
        assert p.is_demo
        for e in p.evidence:
            assert e.source_name and e.retrieved_at and e.verification_status == VS.DEMO


def test_missing_data_is_reported_not_invented(cfg):
    db, rr = run_research(cfg)
    pot = next(c for c in rr.candidates if "kvetinac" in c.name.lower().replace("ě", "e")
               or "květináč" in c.name)
    assert pot.evidence_count == 0
    assert any("žádná produktová data" in w for w in rr.warnings)


def test_candidate_limit(cfg):
    _, rr = run_research(cfg, max_candidates=3)
    assert len(rr.candidates) == 3 and "limit" in rr.warnings[0]


def ev(field, value, status=VS.DEMO):
    if status == VS.DEMO:
        return Evidence(field=field, value=value, source_name="DEMO", verification_status=VS.DEMO,
                        method=Method.MOCK)
    return Evidence(field=field, value=value, source_name="x", verification_status=status,
                    method=Method.MANUAL)


def test_profit_math():
    p = Product(name="x", evidence=[ev("retail_price_eur", 24.2, VS.VERIFIED),
                                    ev("supplier_unit_cost_eur", 5.0, VS.VERIFIED),
                                    ev("shipping_cost_eur", 2.0, VS.VERIFIED)])
    res = ProfitAnalyst(ECON).analyze(p)
    facts = {e.field: e for e in res.evidence}
    # net 20.0; fees 24.2*0.17=4.114; returns 1.0 -> profit 7.886
    assert facts["net_profit_per_unit_eur"].value == pytest.approx(7.89, abs=0.01)
    assert facts["net_margin_pct"].value == pytest.approx(0.3943, abs=0.0001)
    assert facts["net_margin_pct"].verification_status == VS.ESTIMATE   # never "verified"
    assert facts["net_margin_pct"].inputs["vat_rate"] == 0.21


def test_profit_from_demo_inputs_stays_demo():
    p = Product(name="x", evidence=[ev("retail_price_eur", 20), ev("supplier_unit_cost_eur", 2),
                                    ev("shipping_cost_eur", 1)])
    res = ProfitAnalyst(ECON).analyze(p)
    assert all(e.verification_status == VS.DEMO for e in res.evidence)


def test_profit_missing_inputs():
    res = ProfitAnalyst(ECON).analyze(Product(name="x", evidence=[ev("retail_price_eur", 20)]))
    assert res.evidence == [] and set(res.missing) == {"supplier_unit_cost_eur", "shipping_cost_eur"}
