from apintel.agents.trend_hunter import TrendHunter
from apintel.db import Database
from apintel.models import Method, Signal, VerificationStatus as VS
from apintel.sources.mock import MockTrendSource
from apintel.sources.registry import build_trend_sources


class Broken:
    name = "broken"

    def fetch_signals(self, limit):
        raise RuntimeError("timeout")


class Dupes:
    name = "dupes"

    def fetch_signals(self, limit):
        s = Signal(keyword="A b", signal_type="t", source_name="DEMO", verification_status=VS.DEMO,
                   method=Method.MOCK)
        return [s, s.model_copy(update={"keyword": "a  B!"})]


def test_demo_signals_all_marked_demo(cfg):
    sigs = MockTrendSource(cfg.demo_data_dir).fetch_signals(100)
    assert sigs and all(s.is_demo and s.source_name.startswith("DEMO") for s in sigs)


def test_trend_hunter_saves_and_survives_broken_source(cfg):
    db = Database(cfg.database_path)
    res = TrendHunter(db, [Broken(), MockTrendSource(cfg.demo_data_dir)], 100).run()
    assert len(res.signals) == 12
    assert any("broken" in w for w in res.warnings)


def test_dedup_and_limit(tmp_path):
    db = Database(tmp_path / "t.db")
    res = TrendHunter(db, [Dupes()], 10).run()
    assert len(res.signals) == 1 and res.duplicates_skipped == 1


def test_limit(cfg):
    db = Database(cfg.database_path)
    res = TrendHunter(db, [MockTrendSource(cfg.demo_data_dir)], 3).run()
    assert len(res.signals) == 3


def test_registry_mock_mode_skips_live_sources(cfg):
    cfg.sources = {"sources": {"demo": {"enabled": True, "type": "mock"},
                               "claude_web_search": {"enabled": True, "type": "claude_web_search"}}}
    sources, warnings = build_trend_sources(cfg)
    assert [s.name for s in sources] == ["demo"]
    assert warnings and "mock" in warnings[0]


def test_registry_live_web_search_not_implemented_is_warning(cfg):
    cfg.settings["mode"] = "live"
    cfg.sources = {"sources": {"claude_web_search": {"enabled": True, "type": "claude_web_search"}}}
    sources, warnings = build_trend_sources(cfg)
    assert sources == [] and "etapa 2" in warnings[0]
