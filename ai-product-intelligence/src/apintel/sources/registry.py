"""Builds the enabled sources from configuration."""

from __future__ import annotations

from ..config import Config
from .claude_web_search import ClaudeWebSearchSource
from .mock import MockResearchProvider, MockTrendSource


def build_trend_sources(cfg: Config) -> tuple[list, list[str]]:
    """Return (sources, warnings). Unavailable sources become warnings, not crashes."""
    sources, warnings = [], []
    for name, spec in cfg.enabled_sources().items():
        kind = spec.get("type")
        if kind == "mock":
            sources.append(MockTrendSource(cfg.demo_data_dir))
        elif cfg.mode != "live":
            warnings.append(f"Zdroj '{name}' přeskočen: v mock režimu jsou povolena jen demo data.")
        elif kind == "claude_web_search":
            try:
                sources.append(ClaudeWebSearchSource(cfg))
            except NotImplementedError as exc:
                warnings.append(f"Zdroj '{name}': {exc}")
        else:
            warnings.append(f"Zdroj '{name}': neznámý typ {kind!r}.")
    return sources, warnings


def build_research_providers(cfg: Config) -> list:
    providers = []
    if "demo" in cfg.enabled_sources():
        providers.append(MockResearchProvider(cfg.demo_data_dir))
    return providers
