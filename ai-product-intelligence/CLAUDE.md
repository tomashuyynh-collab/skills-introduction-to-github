# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

AI Product Intelligence – a modular Python system that finds and evaluates product candidates for
EU e-commerce, stores everything in SQLite, writes a daily report and lets the owner approve/reject
candidates in a Streamlit dashboard. Stage 1 (MVP) runs in **mock mode on DEMO data only**.
Reports and dashboard UI are in Czech; code and comments are in English.

## Commands

```bash
pip install -e ".[dev]"                 # deps: pydantic, PyYAML, streamlit, pandas, pytest
python scripts/run_daily.py             # full daily run -> data/apintel.db + reports/YYYY-MM-DD.md
streamlit run dashboard/app.py          # dashboard (reads only from the DB)
python -m pytest                        # all tests
python -m pytest tests/test_scoring.py::test_demo_never_recommendable   # single test
```

`APINTEL_DATABASE_PATH` / `APINTEL_REPORTS_DIR` override paths from `config/settings.yaml`
(tests use this to keep the real DB untouched).

## Architecture

Pipeline driven by `src/apintel/agents/orchestrator.py` (plain Python, not an autonomous agent):

1. `TrendHunter` pulls `Signal`s from sources built by `sources/registry.py` (only sources enabled
   in `config/sources.yaml`; in mock mode only `type: mock`). A failing source becomes a warning.
2. `ProductResearcher` groups signals by normalized keyword into products (upsert by
   `normalized_name`, so re-runs don't duplicate) and attaches `Evidence` from research providers.
3. `ProfitAnalyst` computes unit economics **in code** and stores them as `Method.CALCULATION`
   evidence with `inputs`.
4. `Scorer` (`scoring.py`, weights in `config/scoring.yaml`) produces score 0–100 + confidence.
   Missing components are excluded (weights renormalized) and lower confidence; never imputed.
5. Products move to `pending_review`; `ReportGenerator` writes the Markdown report.

`CustomerVoiceAgent`, `SupplierResearcher`, `sources/claude_web_search.py` and
`llm/client.py:ClaudeClient` are deliberate stage-2 stubs – do not implement them against an
unverified API; follow the planned design documented in their docstrings and `docs/ROADMAP.md`.

## Invariants (enforced in code and tests – keep them)

- **Provenance:** every `Evidence`/`Signal` has `source_name`, `retrieved_at`,
  `verification_status`, `method` (validated in `models.py`). API/web data require `source_url`.
  Mock data must be `demo`; calculations are always `estimate` (or `demo` if built from demo inputs).
- **Never invent** prices, suppliers, statistics or reviews; missing data stays missing.
- **Demo data is never recommendable** (`Scorer.is_recommendable`) and is bannered in report/UI.
- **Only the owner approves/rejects**: `Database.set_status` refuses `approved`/`rejected`; use
  `Database.record_decision` (logged in `decisions`). Pipeline never overrides an owner decision.
  Nothing is ever published automatically.
- **Costs:** every paid call goes through `llm/cost_guard.py`. Paid calls require
  `mode: live` + `allow_paid_api: true` + env `APINTEL_CONFIRM_PAID=yes`. Unknown model price or
  unverified web-search price blocks the call. Budgets per run/day/month in `settings.yaml`.
  The owner wants to be told **before** anything that costs money is enabled.
