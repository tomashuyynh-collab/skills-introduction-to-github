from pathlib import Path

import pytest

from apintel.agents.orchestrator import Orchestrator
from apintel.db import Database
from apintel.models import ProductStatus

APP = str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py")


@pytest.fixture
def app_env(cfg, monkeypatch):
    monkeypatch.setenv("APINTEL_DATABASE_PATH", str(cfg.database_path))
    monkeypatch.setenv("APINTEL_REPORTS_DIR", str(cfg.reports_dir))
    return cfg


def test_dashboard_empty_db(app_env):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert "run_daily" in at.info[0].value


def test_dashboard_with_data_and_decision(app_env):
    from streamlit.testing.v1 import AppTest
    Orchestrator(app_env).run()
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("DEMO" in w.value for w in at.warning)
    at.text_area[0].input("test rozhodnutí")
    at.button[1].click().run()              # first form button = Odmítnout is index 1
    assert not at.exception
    db = Database(app_env.database_path)
    rejected = db.list_products(ProductStatus.REJECTED)
    assert len(rejected) == 1
    assert db.decisions_for_product(rejected[0].id)[0]["note"] == "test rozhodnutí"
