#!/usr/bin/env python3
"""Daily run: collect signals, analyse candidates, store results, write report.

Usage:  python scripts/run_daily.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from apintel.agents.orchestrator import Orchestrator  # noqa: E402
from apintel.config import load_config  # noqa: E402
from apintel.llm.cost_guard import PaidApiNotAllowed, ensure_paid_allowed  # noqa: E402


def main() -> int:
    cfg = load_config()
    if cfg.mode == "live":
        try:
            ensure_paid_allowed(cfg.settings)
        except PaidApiNotAllowed as exc:
            print(f"⛔ Live režim zablokován: {exc}")
            return 2
        b = cfg.settings["budget_usd"]
        print(f"💰 POZOR: live režim může stát peníze. Limity: běh ${b['per_run']}, "
              f"den ${b['per_day']}, měsíc ${b['per_month']}.")
    else:
        print("🧪 Mock režim – žádná placená volání, jen DEMO data.")

    s = Orchestrator(cfg).run()
    print(f"\nBěh #{s.run_id}: {s.status}")
    print(f"  signálů: {s.signals}, kandidátů: {s.candidates}, k doporučení: {s.recommendable}")
    print(f"  náklady API: ${s.cost_usd:.4f}")
    if s.report_path:
        print(f"  report: {s.report_path}")
    if s.warnings:
        print(f"  varování ({len(s.warnings)}):")
        for w in s.warnings:
            print(f"   - {w}")
    print("\nDashboard: streamlit run dashboard/app.py")
    return 0 if s.status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
