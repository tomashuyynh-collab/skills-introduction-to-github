from apintel.config import load_config


def test_default_config_is_safe():
    cfg = load_config()
    assert cfg.mode == "mock"
    assert cfg.settings["allow_paid_api"] is False


def test_budgets_present():
    b = load_config().settings["budget_usd"]
    assert b["per_run"] <= b["per_day"] <= b["per_month"]


def test_only_demo_source_enabled_by_default():
    assert list(load_config().enabled_sources()) == ["demo"]
