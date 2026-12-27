import pytest

from apintel.config import load_config
from apintel.models import Evidence, Method, Product, VerificationStatus as VS
from apintel.scoring import Scorer

SC = load_config().scoring


def ev(field, value, status=VS.VERIFIED):
    if status == VS.DEMO:
        return Evidence(field=field, value=value, source_name="DEMO", verification_status=VS.DEMO,
                        method=Method.MOCK)
    if status == VS.ESTIMATE:
        return Evidence(field=field, value=value, source_name="calc", verification_status=status,
                        method=Method.CALCULATION, inputs={"x": 1})
    return Evidence(field=field, value=value, source_name="x", verification_status=status,
                    method=Method.MANUAL)


def full_product(status=VS.VERIFIED):
    return Product(name="p", evidence=[
        ev("monthly_searches", 50000, status), ev("competitor_count", 5, status),
        ev("net_margin_pct", 0.4, VS.ESTIMATE if status != VS.DEMO else VS.DEMO),
        ev("avg_rating", 4.8, status), ev("regulatory_risk", "low", status),
        ev("fragile", False, status), ev("seasonal", False, status)])


def test_perfect_product_scores_100():
    s = Scorer(SC).score(full_product(), signal_strength=1.0)
    assert s.total == 100.0 and s.missing == [] and not s.is_demo


def test_deterministic():
    a = Scorer(SC).score(full_product(), 0.5)
    b = Scorer(SC).score(full_product(), 0.5)
    assert a.total == b.total and a.components == b.components


def test_missing_data_lowers_confidence_not_score_value():
    sc = Scorer(SC)
    full = sc.score(full_product(), 1.0)
    partial = sc.score(Product(name="p", evidence=[ev("monthly_searches", 50000)]), 1.0)
    assert partial.total == 100.0                         # what is known is perfect…
    assert partial.confidence < full.confidence           # …but we know much less
    assert set(partial.missing) == {"competition", "margin", "customer", "risk"}


def test_no_data_at_all():
    s = Scorer(SC).score(Product(name="p"), None)
    assert s.total == 0 and s.confidence == 0 and len(s.missing) == 6


def test_demo_never_recommendable():
    sc = Scorer(SC)
    s = sc.score(full_product(VS.DEMO), 1.0, signals_demo=True)
    assert s.is_demo and not sc.is_recommendable(s)
    assert s.confidence < SC["min_confidence_for_recommendation"]


def test_verified_full_is_recommendable():
    sc = Scorer(SC)
    assert sc.is_recommendable(sc.score(full_product(), 0.8))


def test_competition_and_risk_direction():
    sc = Scorer(SC)
    lo = sc.score(Product(name="a", evidence=[ev("competitor_count", 5)]), None).components["competition"]
    hi = sc.score(Product(name="b", evidence=[ev("competitor_count", 200)]), None).components["competition"]
    assert lo == pytest.approx(1.0) and hi == pytest.approx(0.0)
    r = sc.score(Product(name="c", evidence=[ev("regulatory_risk", "high"), ev("fragile", True)]), None)
    assert r.components["risk"] == pytest.approx(0.4)
