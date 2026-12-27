# AI Product Intelligence (MVP – etapa 1)

Systém pro vyhledávání a hodnocení produktů s potenciálem pro e-commerce v EU.
Etapa 1 běží **pouze v mock režimu na DEMO datech** – nic nestojí peníze.

## Spuštění

```bash
cd ai-product-intelligence
pip install -e ".[dev]"
python scripts/run_daily.py      # denní běh -> databáze + reports/RRRR-MM-DD.md
streamlit run dashboard/app.py   # dashboard na http://localhost:8501
python -m pytest                 # testy
```

## Co umí

| Modul | Stav |
|---|---|
| Trend Hunter – sběr signálů | ✅ (demo zdroj) |
| Product Researcher – kandidáti + doložené údaje | ✅ (demo zdroj) |
| Profit Analyst – odhad marže v kódu | ✅ |
| Hodnocení 0–100 + míra jistoty | ✅ |
| Report Generator – denní report v Markdownu | ✅ |
| Dashboard se schvalováním | ✅ |
| Hlídání nákladů API (limity, pojistka placených volání) | ✅ |
| Customer Voice, Supplier Researcher, živé zdroje | ⏳ etapa 2 |

## Pravidla, která systém vynucuje

- Každý údaj má zdroj, datum a stav ověření (`ověřeno` / `neověřeno` / `odhad` / `DEMO`).
- Nic se nevymýšlí – chybějící údaj zůstane chybějící a sníží míru jistoty.
- Demo data nejsou nikdy doporučena a jsou všude označena.
- Schválit nebo odmítnout produkt může jen majitel; nic se nepublikuje automaticky.
- Placená API: vyžaduje `mode: live`, `allow_paid_api: true` **a** `APINTEL_CONFIRM_PAID=yes`;
  limity nákladů na běh/den/měsíc v `config/settings.yaml`.

Další kroky: [docs/ROADMAP.md](docs/ROADMAP.md) · Učení: [docs/LEARNING_PLAN.md](docs/LEARNING_PLAN.md)
