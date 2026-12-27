"""Streamlit dashboard – review candidates, approve/reject, see costs and reports.

Run:  streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from apintel.agents.report_generator import (COMPONENT_CZ, PRODUCT_STATUS_CZ,  # noqa: E402
                                             STATUS_CZ, _fmt)
from apintel.config import load_config  # noqa: E402
from apintel.db import Database  # noqa: E402
from apintel.models import ProductStatus  # noqa: E402

st.set_page_config(page_title="AI Product Intelligence", page_icon="📦", layout="wide")

cfg = load_config()
db = Database(cfg.database_path)

st.title("📦 AI Product Intelligence")
st.caption(f"Režim: **{cfg.mode}** · databáze: `{cfg.database_path.name}`")

products = db.list_products()
scores = db.latest_scores()

if not products:
    st.info("Zatím žádná data. Spusť nejdřív `python scripts/run_daily.py`.")
    st.stop()

if any(p.is_demo for p in products):
    st.warning("⚠️ **DEMO data** – část nebo všechna data jsou smyšlená ukázková data. "
               "Nejde o skutečná měření; nepoužívat pro obchodní rozhodnutí.")

tab_overview, tab_detail, tab_costs, tab_report = st.tabs(
    ["Přehled", "Detail a schválení", "Běhy a náklady", "Poslední report"])

# ---------------------------------------------------------------- overview
with tab_overview:
    status_filter = st.multiselect(
        "Stav", options=[s.value for s in ProductStatus],
        default=[s.value for s in ProductStatus],
        format_func=lambda v: PRODUCT_STATUS_CZ[v])
    rows = []
    for p in products:
        if p.status.value not in status_filter:
            continue
        s = scores.get(p.id, {})
        facts = p.facts()
        margin = facts.get("net_margin_pct")
        rows.append({
            "ID": p.id, "Produkt": p.name, "Kategorie": p.category,
            "Skóre": s.get("total"), "Jistota": s.get("confidence"),
            "Marže": f"{float(margin.value) * 100:.1f} %" if margin else "–",
            "Stav": PRODUCT_STATUS_CZ[p.status.value],
            "DEMO": "ano" if p.is_demo else "ne",
            "Chybí": ", ".join(COMPONENT_CZ.get(m, m) for m in s.get("missing", [])) or "–",
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("Skóre", ascending=False)
    st.dataframe(df, hide_index=True, use_container_width=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Kandidátů", len(products))
    c2.metric("Čeká na schválení", sum(p.status == ProductStatus.PENDING_REVIEW for p in products))
    c3.metric("Schváleno", sum(p.status == ProductStatus.APPROVED for p in products))
    c4.metric("Odmítnuto", sum(p.status == ProductStatus.REJECTED for p in products))

# ---------------------------------------------------------------- detail
with tab_detail:
    ranked = sorted(products, key=lambda p: scores.get(p.id, {}).get("total", -1), reverse=True)
    choice = st.selectbox("Produkt", ranked, format_func=lambda p: f"{p.name} (#{p.id})")
    p = db.get_product(choice.id)
    s = scores.get(p.id)
    st.subheader(p.name + (" — DEMO" if p.is_demo else ""))
    if p.description:
        st.write(p.description)
    st.write(f"Stav: **{PRODUCT_STATUS_CZ[p.status.value]}**")

    if s:
        c1, c2 = st.columns(2)
        c1.metric("Skóre", f"{s['total']:.1f} / 100")
        c2.metric("Jistota", f"{s['confidence']:.2f}")
        comp = pd.DataFrame([{"Složka": COMPONENT_CZ.get(k, k), "Hodnota (0–1)": v}
                             for k, v in s["components"].items()])
        if not comp.empty:
            st.bar_chart(comp, x="Složka", y="Hodnota (0–1)", horizontal=True)
        if s["missing"]:
            st.info("Chybí údaje pro: " + ", ".join(COMPONENT_CZ.get(m, m) for m in s["missing"]))

    st.markdown("#### Údaje a jejich zdroje")
    ev_rows = [{"Údaj": e.field, "Hodnota": _fmt(e.field, e.value, e.unit),
                "Stav": STATUS_CZ[e.verification_status.value], "Metoda": e.method.value,
                "Zdroj": e.source_name, "URL": e.source_url or "",
                "Datum": e.retrieved_at.strftime("%Y-%m-%d %H:%M"), "Poznámka": e.note or ""}
               for e in p.facts().values()]
    st.dataframe(pd.DataFrame(ev_rows), hide_index=True, use_container_width=True)
    calc = p.facts().get("net_margin_pct")
    if calc and calc.inputs:
        with st.expander("Jak byla spočítána marže (vstupy)"):
            st.json(calc.inputs)

    sig = db.signals_for_product(p.id)
    if sig:
        st.markdown("#### Signály")
        st.dataframe(pd.DataFrame(sig)[["signal_type", "strength", "source_name", "source_url",
                                        "retrieved_at", "verification_status"]],
                     hide_index=True, use_container_width=True)

    st.markdown("#### Rozhodnutí majitele")
    if p.is_demo:
        st.caption("Jde o DEMO produkt – rozhodnutí se uloží, ale slouží jen k vyzkoušení.")
    with st.form(f"decision_{p.id}"):
        who = st.text_input("Kdo rozhoduje", value="majitel")
        note = st.text_area("Poznámka (proč)")
        a, r = st.columns(2)
        approve = a.form_submit_button("✅ Schválit", use_container_width=True)
        reject = r.form_submit_button("❌ Odmítnout", use_container_width=True)
    if approve or reject:
        try:
            db.record_decision(p.id, ProductStatus.APPROVED if approve else ProductStatus.REJECTED,
                               decided_by=who, note=note or None)
            st.success("Rozhodnutí uloženo. Nic se nepublikuje automaticky.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    hist = db.decisions_for_product(p.id)
    if hist:
        st.dataframe(pd.DataFrame(hist)[["decided_at", "decision", "decided_by", "note"]],
                     hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- costs
with tab_costs:
    b = cfg.settings["budget_usd"]
    st.write(f"Limity: běh **${b['per_run']:.2f}**, den **${b['per_day']:.2f}**, "
             f"měsíc **${b['per_month']:.2f}** · placená API: "
             f"**{'povolena' if cfg.settings.get('allow_paid_api') else 'vypnuta'}**")
    st.metric("Skutečně utraceno celkem (bez mock)", f"${db.spent_usd():.4f}")
    runs = db.list_runs()
    if runs:
        rdf = pd.DataFrame(runs)
        rdf["summary"] = rdf["summary"].apply(lambda x: json.loads(x) if x else {})
        rdf["kandidátů"] = rdf["summary"].apply(lambda d: d.get("candidates"))
        rdf["náklady $"] = rdf["summary"].apply(lambda d: d.get("cost_usd"))
        rdf["varování"] = rdf["summary"].apply(lambda d: len(d.get("warnings", [])))
        st.dataframe(rdf[["id", "started_at", "mode", "status", "kandidátů", "náklady $",
                          "varování", "report_path"]], hide_index=True, use_container_width=True)
    usage = db.api_usage_rows()
    if usage:
        st.markdown("#### Volání API")
        st.dataframe(pd.DataFrame(usage), hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- report
with tab_report:
    runs = [r for r in db.list_runs() if r.get("report_path")]
    if runs and Path(runs[0]["report_path"]).exists():
        st.markdown(Path(runs[0]["report_path"]).read_text(encoding="utf-8"))
    else:
        st.info("Žádný report zatím není.")
