"""Source interfaces. A source returns signals or facts – always with provenance."""

from __future__ import annotations

from typing import Protocol

from ..models import Evidence, Signal


class TrendSource(Protocol):
    name: str

    def fetch_signals(self, limit: int) -> list[Signal]: ...


class ResearchProvider(Protocol):
    """Provides facts (evidence) about a product candidate."""

    name: str

    def research(self, product_name: str) -> tuple[str | None, list[Evidence]]:
        """Return (description, evidence). Empty evidence = nothing known."""
        ...


class SourceNotImplemented(NotImplementedError):
    pass
