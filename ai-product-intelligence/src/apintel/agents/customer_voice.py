"""Customer Voice Agent – PLANNED (stage 2).

Will summarise PUBLIC customer reviews from allowed sources only, aggregated
(themes, pros/cons) with links. It must never generate, paraphrase into fake
quotes, or invent reviews. In stage 1 it only reports that it did not run.
"""

from __future__ import annotations

from ..models import Product

STATUS = "not_implemented"


class CustomerVoiceAgent:
    def analyze(self, product: Product) -> dict:
        return {"status": STATUS, "note": "Analýza recenzí zatím neprobíhá (etapa 2)."}
