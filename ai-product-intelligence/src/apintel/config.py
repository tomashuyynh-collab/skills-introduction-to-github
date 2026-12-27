"""Loading of YAML configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@dataclass
class Config:
    settings: dict[str, Any]
    sources: dict[str, Any]
    scoring: dict[str, Any]
    root: Path = field(default=PROJECT_ROOT)

    @property
    def mode(self) -> str:
        return self.settings.get("mode", "mock")

    def path(self, key: str) -> Path:
        p = Path(self.settings[key])
        return p if p.is_absolute() else self.root / p

    @property
    def database_path(self) -> Path:
        return self.path("database_path")

    @property
    def reports_dir(self) -> Path:
        return self.path("reports_dir")

    @property
    def demo_data_dir(self) -> Path:
        return self.path("demo_data_dir")

    def agent(self, name: str) -> dict[str, Any]:
        return self.settings.get("agents", {}).get(name, {})

    def enabled_sources(self) -> dict[str, dict[str, Any]]:
        return {k: v for k, v in self.sources.get("sources", {}).items() if v.get("enabled")}


def load_config(config_dir: Path | None = None, root: Path | None = None) -> Config:
    root = root or PROJECT_ROOT
    config_dir = config_dir or root / "config"
    cfg = Config(
        settings=_load_yaml(config_dir / "settings.yaml"),
        sources=_load_yaml(config_dir / "sources.yaml"),
        scoring=_load_yaml(config_dir / "scoring.yaml"),
        root=root,
    )
    # Optional overrides (used by tests and for running against another DB)
    for key, env in (("database_path", "APINTEL_DATABASE_PATH"), ("reports_dir", "APINTEL_REPORTS_DIR")):
        if os.environ.get(env):
            cfg.settings[key] = os.environ[env]
    if cfg.mode not in {"mock", "live"}:
        raise ValueError(f"Neznámý režim: {cfg.mode!r} (povoleno: mock, live)")
    return cfg
