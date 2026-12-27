"""Supplier Researcher – PLANNED (stage 2).

Will look up possible suppliers only in allowed sources/APIs and store each with
URL, date and verification status. It never invents suppliers or prices.
"""

from __future__ import annotations

from ..models import Product

STATUS = "not_implemented"


class SupplierResearcher:
    def find(self, product: Product) -> dict:
        return {"status": STATUS, "suppliers": [],
                "note": "Vyhledávání dodavatelů zatím neprobíhá (etapa 2)."}
