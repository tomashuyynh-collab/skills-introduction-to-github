import pytest

from apintel.db import Database
from apintel.models import Evidence, Method, Product, ProductStatus, ScoreResult, Signal, VerificationStatus as VS


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "t.db")


def demo_ev(field, value):
    return Evidence(field=field, value=value, source_name="DEMO", verification_status=VS.DEMO,
                    method=Method.MOCK)


def test_product_roundtrip_with_evidence(db):
    pid = db.upsert_product(Product(name="Skládací láhev", category="outdoor", is_demo=True))
    db.add_evidence(pid, demo_ev("retail_price_eur", 19.9))
    p = db.get_product(pid)
    assert p.name == "Skládací láhev" and p.is_demo
    assert p.facts()["retail_price_eur"].value == 19.9
    assert p.facts()["retail_price_eur"].verification_status == VS.DEMO


def test_upsert_dedupes_by_normalized_name(db):
    a = db.upsert_product(Product(name="Skládací Láhev"))
    b = db.upsert_product(Product(name="skladaci lahev!"))
    assert a == b and len(db.list_products()) == 1


def test_system_cannot_approve(db):
    pid = db.upsert_product(Product(name="X"))
    with pytest.raises(PermissionError):
        db.set_status(pid, ProductStatus.APPROVED)


def test_owner_decision_is_logged_and_sticky(db):
    pid = db.upsert_product(Product(name="X"))
    db.record_decision(pid, ProductStatus.REJECTED, decided_by="owner", note="malá marže")
    db.set_status(pid, ProductStatus.PENDING_REVIEW)   # system must not override owner
    assert db.get_product(pid).status == ProductStatus.REJECTED
    assert db.decisions_for_product(pid)[0]["note"] == "malá marže"
    with pytest.raises(ValueError):
        db.record_decision(pid, ProductStatus.APPROVED, decided_by=" ")


def test_signals_link_and_scores(db):
    run = db.start_run("mock")
    sid = db.add_signal(Signal(keyword="x", signal_type="search_trend", source_name="DEMO",
                               verification_status=VS.DEMO, method=Method.MOCK), run)
    pid = db.upsert_product(Product(name="x"))
    db.link_signal(pid, sid)
    db.link_signal(pid, sid)
    assert len(db.signals_for_product(pid)) == 1
    db.add_score(ScoreResult(product_id=pid, total=50, confidence=0.3, components={"trend": .5},
                             missing=[], is_demo=True, scoring_version="1"), run)
    db.add_score(ScoreResult(product_id=pid, total=60, confidence=0.3, components={"trend": .6},
                             missing=[], is_demo=True, scoring_version="1"), run)
    assert db.latest_scores()[pid]["total"] == 60
    db.finish_run(run, "success", {"n": 1})
    assert db.list_runs()[0]["status"] == "success"


def test_spent_excludes_mock_by_default(db):
    run = db.start_run("mock")
    db.add_api_usage(run_id=run, agent="a", model="m", input_tokens=1, output_tokens=1,
                     web_searches=0, cost_usd=0.5, is_mock=True)
    db.add_api_usage(run_id=run, agent="a", model="m", input_tokens=1, output_tokens=1,
                     web_searches=0, cost_usd=0.25, is_mock=False)
    assert db.spent_usd(run_id=run) == 0.25
    assert db.spent_usd(run_id=run, include_mock=True) == 0.75
