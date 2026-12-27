"""API cost control: paid-call gate, price calculation, budget limits."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Mapping

from ..db import Database
from ..models import utcnow

CONFIRM_ENV = "APINTEL_CONFIRM_PAID"


class PaidApiNotAllowed(RuntimeError):
    """Raised when something tries to make a paid call without explicit owner consent."""


class BudgetExceeded(RuntimeError):
    pass


class UnknownPrice(ValueError):
    """We never guess a price – unknown model or unverified price blocks the call."""


def ensure_paid_allowed(settings: Mapping[str, Any], env: Mapping[str, str] | None = None) -> None:
    env = os.environ if env is None else env
    if settings.get("mode") != "live":
        raise PaidApiNotAllowed("Režim není 'live' – placená volání jsou vypnutá.")
    if settings.get("allow_paid_api") is not True:
        raise PaidApiNotAllowed("allow_paid_api není true v config/settings.yaml.")
    if env.get(CONFIRM_ENV) != "yes":
        raise PaidApiNotAllowed(f"Chybí potvrzení: nastav {CONFIRM_ENV}=yes pro tento běh.")


class CostGuard:
    def __init__(self, db: Database, settings: Mapping[str, Any], run_id: int | None = None):
        self.db = db
        self.settings = settings
        self.run_id = run_id
        self.budget = settings.get("budget_usd", {})
        self.pricing = settings.get("pricing_usd_per_mtok", {})

    # -- prices ------------------------------------------------------------
    def cost_for(self, model: str, input_tokens: int, output_tokens: int,
                 web_searches: int = 0) -> float:
        price = self.pricing.get(model)
        if not price:
            raise UnknownPrice(f"Model {model!r} nemá v konfiguraci cenu – volání zablokováno.")
        cost = input_tokens / 1e6 * price["input"] + output_tokens / 1e6 * price["output"]
        if web_searches:
            per = self.settings.get("web_search_usd_per_call")
            if per is None:
                raise UnknownPrice("Cena webového vyhledávání není ověřená (web_search_usd_per_call).")
            cost += web_searches * per
        return round(cost, 6)

    # -- limits ------------------------------------------------------------
    def spent(self, now: datetime | None = None) -> dict[str, float]:
        now = now or utcnow()
        day_start = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = day_start.replace(day=1)
        return {
            "per_run": self.db.spent_usd(run_id=self.run_id) if self.run_id else 0.0,
            "per_day": self.db.spent_usd(since=day_start),
            "per_month": self.db.spent_usd(since=month_start),
        }

    def check(self, estimated_cost_usd: float, now: datetime | None = None) -> None:
        """Raise BudgetExceeded if the next call (worst case) would break any limit."""
        for period, spent in self.spent(now).items():
            limit = self.budget.get(period)
            if limit is not None and spent + estimated_cost_usd > limit:
                raise BudgetExceeded(
                    f"Limit {period} = ${limit:.2f} by byl překročen "
                    f"(utraceno ${spent:.4f} + odhad ${estimated_cost_usd:.4f}).")

    def remaining(self, now: datetime | None = None) -> dict[str, float]:
        return {p: round(self.budget[p] - s, 6) for p, s in self.spent(now).items()
                if p in self.budget}

    def record(self, *, agent: str, model: str, input_tokens: int, output_tokens: int,
               web_searches: int = 0, is_mock: bool) -> float:
        cost = self.cost_for(model, input_tokens, output_tokens, web_searches)
        self.db.add_api_usage(run_id=self.run_id, agent=agent, model=model,
                              input_tokens=input_tokens, output_tokens=output_tokens,
                              web_searches=web_searches, cost_usd=cost, is_mock=is_mock)
        return cost

