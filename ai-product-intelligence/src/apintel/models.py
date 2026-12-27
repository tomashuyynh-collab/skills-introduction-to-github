"""Domain model. Every fact carries its source, date and verification status."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_name(name: str) -> str:
    """Lowercase, strip accents and punctuation – used for de-duplication."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.split())


class VerificationStatus(str, Enum):
    VERIFIED = "verified"        # checked against the primary source
    UNVERIFIED = "unverified"    # taken from a source, not cross-checked
    ESTIMATE = "estimate"        # computed / estimated, not measured
    DEMO = "demo"                # sample data, never real


class Method(str, Enum):
    API = "api"
    WEB_SEARCH = "web_search"
    CALCULATION = "calculation"
    MANUAL = "manual"
    MOCK = "mock"


class ProductStatus(str, Enum):
    DISCOVERED = "discovered"
    ANALYZED = "analyzed"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class Evidence(BaseModel):
    """A single fact about a product, with provenance."""

    field: str
    value: float | int | str | bool
    unit: str | None = None
    source_name: str = Field(min_length=1)
    source_url: str | None = None
    retrieved_at: datetime = Field(default_factory=utcnow)
    verification_status: VerificationStatus
    method: Method
    note: str | None = None
    inputs: dict[str, Any] | None = None   # for calculations: what went in

    @model_validator(mode="after")
    def _check_provenance(self) -> "Evidence":
        if self.method in (Method.API, Method.WEB_SEARCH) and not self.source_url:
            raise ValueError(f"{self.field}: údaj z {self.method.value} musí mít source_url")
        if self.method == Method.MOCK and self.verification_status != VerificationStatus.DEMO:
            raise ValueError(f"{self.field}: mock údaj musí mít stav 'demo'")
        if self.verification_status == VerificationStatus.DEMO and self.method != Method.MOCK \
                and not (self.method == Method.CALCULATION):
            raise ValueError(f"{self.field}: stav 'demo' je jen pro mock data nebo výpočty z nich")
        if self.method == Method.CALCULATION:
            if self.verification_status not in (VerificationStatus.ESTIMATE, VerificationStatus.DEMO):
                raise ValueError(f"{self.field}: výpočet je vždy odhad (estimate), ne měření")
            if not self.inputs:
                raise ValueError(f"{self.field}: výpočet musí uvést vstupy (inputs)")
        return self

    @property
    def is_demo(self) -> bool:
        return self.verification_status == VerificationStatus.DEMO


class Signal(BaseModel):
    """A product/trend signal from one source (e.g. rising search term)."""

    keyword: str = Field(min_length=1)
    category: str | None = None
    signal_type: str                       # search_trend, marketplace_bestseller, social_mention…
    strength: float | None = Field(default=None, ge=0.0, le=1.0)
    source_name: str = Field(min_length=1)
    source_url: str | None = None
    observed_at: datetime | None = None
    retrieved_at: datetime = Field(default_factory=utcnow)
    verification_status: VerificationStatus
    method: Method
    raw: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _check(self) -> "Signal":
        if self.method == Method.MOCK and self.verification_status != VerificationStatus.DEMO:
            raise ValueError("mock signál musí mít stav 'demo'")
        if self.method in (Method.API, Method.WEB_SEARCH) and not self.source_url:
            raise ValueError("signál z API/webu musí mít source_url")
        return self

    @property
    def normalized_keyword(self) -> str:
        return normalize_name(self.keyword)

    @property
    def is_demo(self) -> bool:
        return self.verification_status == VerificationStatus.DEMO


class Product(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1)
    category: str | None = None
    description: str | None = None
    status: ProductStatus = ProductStatus.DISCOVERED
    is_demo: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    evidence: list[Evidence] = Field(default_factory=list)

    @property
    def normalized_name(self) -> str:
        return normalize_name(self.name)

    def facts(self) -> dict[str, Evidence]:
        """Latest evidence per field."""
        out: dict[str, Evidence] = {}
        for ev in sorted(self.evidence, key=lambda e: e.retrieved_at):
            out[ev.field] = ev
        return out


class ScoreResult(BaseModel):
    product_id: int | None = None
    total: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    components: dict[str, float]           # component -> 0..1
    missing: list[str]
    is_demo: bool
    scoring_version: str
    computed_at: datetime = Field(default_factory=utcnow)
