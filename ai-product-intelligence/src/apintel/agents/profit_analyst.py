"""Profit Analyst – unit economics computed in code. Results are always estimates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from ..models import Evidence, Method, Product, VerificationStatus

REQUIRED = ("retail_price_eur", "supplier_unit_cost_eur", "shipping_cost_eur")


@dataclass
class ProfitResult:
    evidence: list[Evidence]
    missing: list[str]


class ProfitAnalyst:
    def __init__(self, economics: Mapping[str, Any]):
        self.econ = economics

    def analyze(self, product: Product) -> ProfitResult:
        facts = product.facts()
        missing = [f for f in REQUIRED if f not in facts]
        if missing:
            return ProfitResult([], missing)

        price = float(facts["retail_price_eur"].value)          # gross, incl. VAT
        unit = float(facts["supplier_unit_cost_eur"].value)
        ship = float(facts["shipping_cost_eur"].value)
        vat = float(facts["vat_rate"].value) if "vat_rate" in facts else self.econ["default_vat_rate"]
        mp_fee = self.econ["default_marketplace_fee_pct"]
        pay_fee = self.econ["default_payment_fee_pct"]
        returns = self.econ["default_return_rate"]

        net_price = price / (1 + vat)
        fees = price * (mp_fee + pay_fee)              # fees are charged on the gross price
        return_cost = net_price * returns
        profit = net_price - unit - ship - fees - return_cost
        margin = profit / net_price if net_price else 0.0

        used = [facts[f] for f in REQUIRED] + ([facts["vat_rate"]] if "vat_rate" in facts else [])
        status = (VerificationStatus.DEMO if any(e.is_demo for e in used)
                  else VerificationStatus.ESTIMATE)
        inputs = {
            "retail_price_eur": price, "supplier_unit_cost_eur": unit, "shipping_cost_eur": ship,
            "vat_rate": vat, "marketplace_fee_pct": mp_fee, "payment_fee_pct": pay_fee,
            "return_rate": returns,
            "input_statuses": {e.field: e.verification_status.value for e in used},
        }
        src = "Profit Analyst (výpočet z uložených údajů)"
        note = "Odhad – ne měření. Poplatky a vratky jsou předpoklady z config/settings.yaml."
        ev = [
            Evidence(field="net_profit_per_unit_eur", value=round(profit, 2), unit="EUR",
                     source_name=src, verification_status=status, method=Method.CALCULATION,
                     inputs=inputs, note=note),
            Evidence(field="net_margin_pct", value=round(margin, 4), unit="podíl",
                     source_name=src, verification_status=status, method=Method.CALCULATION,
                     inputs=inputs, note=note),
        ]
        return ProfitResult(ev, [])
