from datetime import datetime, timezone

import pytest

from apintel.db import Database
from apintel.llm.client import ClaudeClient, LLMResult, MockLLMClient
from apintel.llm.cost_guard import (BudgetExceeded, CostGuard, PaidApiNotAllowed, UnknownPrice,
                                    ensure_paid_allowed)

SETTINGS = {
    "mode": "live", "allow_paid_api": True,
    "budget_usd": {"per_run": 1.0, "per_day": 3.0, "per_month": 30.0},
    "pricing_usd_per_mtok": {"claude-opus-5-6": {"input": 4.0, "output": 20.0}},
    "web_search_usd_per_call": None,
}


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "t.db")


def test_paid_gate_needs_all_three():
    with pytest.raises(PaidApiNotAllowed):
        ensure_paid_allowed({**SETTINGS, "mode": "mock"}, env={"APINTEL_CONFIRM_PAID": "yes"})
    with pytest.raises(PaidApiNotAllowed):
        ensure_paid_allowed({**SETTINGS, "allow_paid_api": False}, env={"APINTEL_CONFIRM_PAID": "yes"})
    with pytest.raises(PaidApiNotAllowed):
        ensure_paid_allowed(SETTINGS, env={})
    ensure_paid_allowed(SETTINGS, env={"APINTEL_CONFIRM_PAID": "yes"})


def test_default_project_settings_block_paid():
    from apintel.config import load_config
    with pytest.raises(PaidApiNotAllowed):
        ensure_paid_allowed(load_config().settings, env={"APINTEL_CONFIRM_PAID": "yes"})


def test_cost_calculation(db):
    g = CostGuard(db, SETTINGS)
    assert g.cost_for("claude-opus-5-6", 1_000_000, 100_000) == pytest.approx(6.0)


def test_unknown_prices_block(db):
    g = CostGuard(db, SETTINGS)
    with pytest.raises(UnknownPrice):
        g.cost_for("some-unknown-model", 10, 10)
    with pytest.raises(UnknownPrice):
        g.cost_for("claude-opus-5-6", 10, 10, web_searches=1)


def test_budget_per_run_stops(db):
    run = db.start_run("live")
    g = CostGuard(db, SETTINGS, run_id=run)
    g.record(agent="t", model="claude-opus-5-6", input_tokens=150_000, output_tokens=10_000,
             is_mock=False)   # $0.80
    g.check(0.1)
    with pytest.raises(BudgetExceeded):
        g.check(0.3)
    assert g.remaining()["per_run"] == pytest.approx(0.2)


def test_mock_usage_does_not_consume_budget(db):
    run = db.start_run("mock")
    g = CostGuard(db, SETTINGS, run_id=run)
    client = MockLLMClient(g, [LLMResult(text="x", data=None, input_tokens=5_000_000, output_tokens=0)])
    client.complete(agent="t", model="claude-opus-5-6", prompt="p", max_tokens=100, est_input_tokens=1)
    g.check(0.5)   # would fail if the $20 mock call counted
    assert db.spent_usd(run_id=run, include_mock=True) == pytest.approx(20.0)


def test_live_client_refuses_without_consent(db, monkeypatch):
    monkeypatch.delenv("APINTEL_CONFIRM_PAID", raising=False)
    with pytest.raises(PaidApiNotAllowed):
        ClaudeClient(CostGuard(db, SETTINGS), SETTINGS)


def test_live_client_checks_budget_then_stops(db, monkeypatch):
    monkeypatch.setenv("APINTEL_CONFIRM_PAID", "yes")
    run = db.start_run("live")
    c = ClaudeClient(CostGuard(db, SETTINGS, run_id=run), SETTINGS)
    with pytest.raises(BudgetExceeded):
        c.complete(agent="t", model="claude-opus-5-6", prompt="p", max_tokens=64_000,
                   est_input_tokens=10)   # 64k*20/1e6 = $1.28 > $1
    with pytest.raises(NotImplementedError):
        c.complete(agent="t", model="claude-opus-5-6", prompt="p", max_tokens=1000,
                   est_input_tokens=10)
