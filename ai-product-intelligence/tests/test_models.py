import pytest
from pydantic import ValidationError

from apintel.models import Evidence, Method, Product, Signal, VerificationStatus as VS, normalize_name


def test_web_evidence_requires_url():
    with pytest.raises(ValidationError):
        Evidence(field="price", value=10, source_name="x", verification_status=VS.UNVERIFIED,
                 method=Method.WEB_SEARCH)


def test_evidence_requires_source_name():
    with pytest.raises(ValidationError):
        Evidence(field="price", value=10, source_name="", verification_status=VS.UNVERIFIED,
                 method=Method.MANUAL)


def test_mock_must_be_demo():
    with pytest.raises(ValidationError):
        Evidence(field="price", value=10, source_name="DEMO", verification_status=VS.VERIFIED,
                 method=Method.MOCK)


def test_real_method_cannot_claim_demo():
    with pytest.raises(ValidationError):
        Evidence(field="price", value=10, source_name="x", source_url="https://x",
                 verification_status=VS.DEMO, method=Method.API)


def test_calculation_is_never_verified_and_needs_inputs():
    with pytest.raises(ValidationError):
        Evidence(field="margin", value=0.2, source_name="calc", verification_status=VS.VERIFIED,
                 method=Method.CALCULATION, inputs={"a": 1})
    with pytest.raises(ValidationError):
        Evidence(field="margin", value=0.2, source_name="calc", verification_status=VS.ESTIMATE,
                 method=Method.CALCULATION)
    ok = Evidence(field="margin", value=0.2, source_name="calc", verification_status=VS.ESTIMATE,
                  method=Method.CALCULATION, inputs={"a": 1})
    assert not ok.is_demo


def test_signal_mock_demo():
    s = Signal(keyword="Skládací Láhev", signal_type="search_trend", source_name="DEMO",
               verification_status=VS.DEMO, method=Method.MOCK, strength=0.5)
    assert s.normalized_keyword == "skladaci lahev"
    with pytest.raises(ValidationError):
        Signal(keyword="x", signal_type="t", source_name="DEMO", strength=1.5,
               verification_status=VS.DEMO, method=Method.MOCK)


def test_product_facts_latest_wins():
    from datetime import datetime, timedelta, timezone
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    p = Product(name="A", evidence=[
        Evidence(field="price", value=1, source_name="D", verification_status=VS.DEMO,
                 method=Method.MOCK, retrieved_at=t + timedelta(days=1)),
        Evidence(field="price", value=2, source_name="D", verification_status=VS.DEMO,
                 method=Method.MOCK, retrieved_at=t),
    ])
    assert p.facts()["price"].value == 1


def test_normalize_name():
    assert normalize_name("  Ořechová  Pasta!! ") == "orechova pasta"
