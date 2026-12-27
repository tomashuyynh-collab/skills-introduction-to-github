"""SQLite storage. All results are persisted here; the dashboard reads only from here."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .models import Evidence, Product, ProductStatus, ScoreResult, Signal, utcnow

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,              -- running / success / failed / budget_stopped
    summary TEXT,                      -- JSON
    report_path TEXT
);

CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER REFERENCES runs(id),
    keyword TEXT NOT NULL,
    normalized_keyword TEXT NOT NULL,
    category TEXT,
    signal_type TEXT NOT NULL,
    strength REAL,
    source_name TEXT NOT NULL,
    source_url TEXT,
    observed_at TEXT,
    retrieved_at TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    method TEXT NOT NULL,
    raw TEXT
);
CREATE INDEX IF NOT EXISTS idx_signals_kw ON signals(normalized_keyword);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL UNIQUE,
    category TEXT,
    description TEXT,
    status TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_signals (
    product_id INTEGER NOT NULL REFERENCES products(id),
    signal_id INTEGER NOT NULL REFERENCES signals(id),
    PRIMARY KEY (product_id, signal_id)
);

CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    run_id INTEGER REFERENCES runs(id),
    field TEXT NOT NULL,
    value TEXT NOT NULL,               -- JSON-encoded
    unit TEXT,
    source_name TEXT NOT NULL,
    source_url TEXT,
    retrieved_at TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    method TEXT NOT NULL,
    note TEXT,
    inputs TEXT                        -- JSON
);
CREATE INDEX IF NOT EXISTS idx_evidence_product ON evidence(product_id, field);

CREATE TABLE IF NOT EXISTS scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    run_id INTEGER REFERENCES runs(id),
    total REAL NOT NULL,
    confidence REAL NOT NULL,
    components TEXT NOT NULL,          -- JSON
    missing TEXT NOT NULL,             -- JSON
    is_demo INTEGER NOT NULL,
    scoring_version TEXT NOT NULL,
    computed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    decision TEXT NOT NULL,            -- approved / rejected
    note TEXT,
    decided_by TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER REFERENCES runs(id),
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    web_searches INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL,
    is_mock INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _ts(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat() if dt else None


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as c:
            c.executescript(SCHEMA)
            c.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)",
                      (str(SCHEMA_VERSION),))

    # ---- runs -------------------------------------------------------------
    def start_run(self, mode: str) -> int:
        with self.connect() as c:
            cur = c.execute("INSERT INTO runs(started_at, mode, status) VALUES (?, ?, 'running')",
                            (_ts(utcnow()), mode))
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, status: str, summary: dict[str, Any],
                   report_path: str | None = None) -> None:
        with self.connect() as c:
            c.execute("UPDATE runs SET finished_at=?, status=?, summary=?, report_path=? WHERE id=?",
                      (_ts(utcnow()), status, json.dumps(summary, ensure_ascii=False),
                       report_path, run_id))

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as c:
            rows = c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---- signals ----------------------------------------------------------
    def add_signal(self, s: Signal, run_id: int | None = None) -> int:
        with self.connect() as c:
            cur = c.execute(
                """INSERT INTO signals(run_id, keyword, normalized_keyword, category, signal_type,
                   strength, source_name, source_url, observed_at, retrieved_at,
                   verification_status, method, raw) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (run_id, s.keyword, s.normalized_keyword, s.category, s.signal_type, s.strength,
                 s.source_name, s.source_url, _ts(s.observed_at), _ts(s.retrieved_at),
                 s.verification_status.value, s.method.value,
                 json.dumps(s.raw, ensure_ascii=False) if s.raw else None))
            return int(cur.lastrowid)

    def signals_for_product(self, product_id: int) -> list[dict[str, Any]]:
        with self.connect() as c:
            rows = c.execute(
                """SELECT s.* FROM signals s JOIN product_signals ps ON ps.signal_id = s.id
                   WHERE ps.product_id = ? ORDER BY s.retrieved_at DESC""", (product_id,)).fetchall()
        return [dict(r) for r in rows]

    # ---- products ---------------------------------------------------------
    def upsert_product(self, p: Product) -> int:
        """Insert or update by normalized name. Never touches an owner decision."""
        now = _ts(utcnow())
        with self.connect() as c:
            row = c.execute("SELECT id, status FROM products WHERE normalized_name=?",
                            (p.normalized_name,)).fetchone()
            if row:
                c.execute("""UPDATE products SET category=COALESCE(?, category),
                             description=COALESCE(?, description), updated_at=? WHERE id=?""",
                          (p.category, p.description, now, row["id"]))
                return int(row["id"])
            cur = c.execute(
                """INSERT INTO products(name, normalized_name, category, description, status,
                   is_demo, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)""",
                (p.name, p.normalized_name, p.category, p.description, p.status.value,
                 int(p.is_demo), now, now))
            return int(cur.lastrowid)

    def link_signal(self, product_id: int, signal_id: int) -> None:
        with self.connect() as c:
            c.execute("INSERT OR IGNORE INTO product_signals(product_id, signal_id) VALUES (?,?)",
                      (product_id, signal_id))

    def set_status(self, product_id: int, status: ProductStatus) -> None:
        """System-driven status change. Cannot set approved/rejected – see record_decision."""
        if status in (ProductStatus.APPROVED, ProductStatus.REJECTED):
            raise PermissionError("Schválit/odmítnout může jen majitel přes record_decision().")
        with self.connect() as c:
            c.execute("""UPDATE products SET status=?, updated_at=? WHERE id=?
                         AND status NOT IN ('approved', 'rejected')""",
                      (status.value, _ts(utcnow()), product_id))

    def record_decision(self, product_id: int, decision: ProductStatus, decided_by: str,
                        note: str | None = None) -> None:
        if decision not in (ProductStatus.APPROVED, ProductStatus.REJECTED):
            raise ValueError("Rozhodnutí musí být approved nebo rejected")
        if not decided_by.strip():
            raise ValueError("Musí být uvedeno, kdo rozhodl")
        now = _ts(utcnow())
        with self.connect() as c:
            c.execute("INSERT INTO decisions(product_id, decision, note, decided_by, decided_at) "
                      "VALUES (?,?,?,?,?)", (product_id, decision.value, note, decided_by, now))
            c.execute("UPDATE products SET status=?, updated_at=? WHERE id=?",
                      (decision.value, now, product_id))

    def decisions_for_product(self, product_id: int) -> list[dict[str, Any]]:
        with self.connect() as c:
            rows = c.execute("SELECT * FROM decisions WHERE product_id=? ORDER BY id DESC",
                             (product_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_product(self, product_id: int) -> Product | None:
        with self.connect() as c:
            row = c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not row:
                return None
            ev_rows = c.execute("SELECT * FROM evidence WHERE product_id=? ORDER BY id",
                                (product_id,)).fetchall()
        return self._row_to_product(row, ev_rows)

    def list_products(self, status: ProductStatus | None = None) -> list[Product]:
        with self.connect() as c:
            if status:
                rows = c.execute("SELECT * FROM products WHERE status=? ORDER BY id",
                                 (status.value,)).fetchall()
            else:
                rows = c.execute("SELECT * FROM products ORDER BY id").fetchall()
            out = []
            for r in rows:
                ev = c.execute("SELECT * FROM evidence WHERE product_id=? ORDER BY id",
                               (r["id"],)).fetchall()
                out.append(self._row_to_product(r, ev))
        return out

    @staticmethod
    def _row_to_product(row: sqlite3.Row, ev_rows: list[sqlite3.Row]) -> Product:
        evidence = [
            Evidence(field=e["field"], value=json.loads(e["value"]), unit=e["unit"],
                     source_name=e["source_name"], source_url=e["source_url"],
                     retrieved_at=datetime.fromisoformat(e["retrieved_at"]),
                     verification_status=e["verification_status"], method=e["method"],
                     note=e["note"], inputs=json.loads(e["inputs"]) if e["inputs"] else None)
            for e in ev_rows
        ]
        return Product(id=row["id"], name=row["name"], category=row["category"],
                       description=row["description"], status=row["status"],
                       is_demo=bool(row["is_demo"]),
                       created_at=datetime.fromisoformat(row["created_at"]),
                       updated_at=datetime.fromisoformat(row["updated_at"]), evidence=evidence)

    # ---- evidence ---------------------------------------------------------
    def add_evidence(self, product_id: int, ev: Evidence, run_id: int | None = None) -> int:
        with self.connect() as c:
            cur = c.execute(
                """INSERT INTO evidence(product_id, run_id, field, value, unit, source_name,
                   source_url, retrieved_at, verification_status, method, note, inputs)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (product_id, run_id, ev.field, json.dumps(ev.value), ev.unit, ev.source_name,
                 ev.source_url, _ts(ev.retrieved_at), ev.verification_status.value,
                 ev.method.value, ev.note,
                 json.dumps(ev.inputs, ensure_ascii=False) if ev.inputs else None))
            return int(cur.lastrowid)

    # ---- scores -----------------------------------------------------------
    def add_score(self, s: ScoreResult, run_id: int | None = None) -> int:
        with self.connect() as c:
            cur = c.execute(
                """INSERT INTO scores(product_id, run_id, total, confidence, components, missing,
                   is_demo, scoring_version, computed_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (s.product_id, run_id, s.total, s.confidence, json.dumps(s.components),
                 json.dumps(s.missing), int(s.is_demo), s.scoring_version, _ts(s.computed_at)))
            return int(cur.lastrowid)

    def latest_scores(self) -> dict[int, dict[str, Any]]:
        with self.connect() as c:
            rows = c.execute(
                """SELECT s.* FROM scores s JOIN (SELECT product_id, MAX(id) mid FROM scores
                   GROUP BY product_id) m ON m.mid = s.id""").fetchall()
        out = {}
        for r in rows:
            d = dict(r)
            d["components"] = json.loads(d["components"])
            d["missing"] = json.loads(d["missing"])
            out[d["product_id"]] = d
        return out

    # ---- api usage --------------------------------------------------------
    def add_api_usage(self, *, run_id: int | None, agent: str, model: str, input_tokens: int,
                      output_tokens: int, web_searches: int, cost_usd: float, is_mock: bool) -> None:
        with self.connect() as c:
            c.execute(
                """INSERT INTO api_usage(run_id, agent, model, input_tokens, output_tokens,
                   web_searches, cost_usd, is_mock, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (run_id, agent, model, input_tokens, output_tokens, web_searches, cost_usd,
                 int(is_mock), _ts(utcnow())))

    def spent_usd(self, *, run_id: int | None = None, since: datetime | None = None,
                  include_mock: bool = False) -> float:
        q = "SELECT COALESCE(SUM(cost_usd), 0) FROM api_usage WHERE 1=1"
        args: list[Any] = []
        if not include_mock:
            q += " AND is_mock = 0"
        if run_id is not None:
            q += " AND run_id = ?"
            args.append(run_id)
        if since is not None:
            q += " AND created_at >= ?"
            args.append(_ts(since))
        with self.connect() as c:
            return float(c.execute(q, args).fetchone()[0])

    def api_usage_rows(self, limit: int = 200) -> list[dict[str, Any]]:
        with self.connect() as c:
            rows = c.execute("SELECT * FROM api_usage ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
