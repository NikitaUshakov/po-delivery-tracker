"""SQLite storage: POs, line items, configurable workflow stages, audit trail.

Stages live in their own table (not hardcoded in Python) so new stages can be
inserted or reordered later without touching application code.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_STAGES = [
    "PO Received", "PO Verified", "Price/Qty Approved", "Production", "QC",
    "Ready for Dispatch", "Dispatched", "Invoice Generated", "Payment Pending",
    "Payment Received", "Closed",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS stages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    sort_order INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_number TEXT,
    po_date TEXT,
    gst_percent REAL,
    validity TEXT,
    source_filename TEXT,
    extraction_source TEXT,
    current_stage_id INTEGER NOT NULL REFERENCES stages(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS line_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_id INTEGER NOT NULL REFERENCES purchase_orders(id),
    description TEXT NOT NULL,
    quantity REAL NOT NULL,
    rate REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_id INTEGER NOT NULL REFERENCES purchase_orders(id),
    stage_id INTEGER NOT NULL REFERENCES stages(id),
    changed_at TEXT NOT NULL
);
"""


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(db_path: str | Path):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: str | Path) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        existing = conn.execute("SELECT COUNT(*) AS c FROM stages").fetchone()["c"]
        if existing == 0:
            conn.executemany(
                "INSERT INTO stages (name, sort_order) VALUES (?, ?)",
                [(name, i) for i, name in enumerate(DEFAULT_STAGES)],
            )


def list_stages(conn) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM stages ORDER BY sort_order").fetchall()


def first_stage_id(conn) -> int:
    return conn.execute("SELECT id FROM stages ORDER BY sort_order LIMIT 1").fetchone()["id"]


def create_po(conn, extracted, source_filename: str) -> int:
    stage_id = first_stage_id(conn)
    cur = conn.execute(
        """INSERT INTO purchase_orders
           (po_number, po_date, gst_percent, validity, source_filename,
            extraction_source, current_stage_id, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            extracted.po_number, extracted.po_date, extracted.gst_percent,
            extracted.validity, source_filename, extracted.source, stage_id,
            _utcnow(),
        ),
    )
    po_id = cur.lastrowid
    for item in extracted.line_items:
        conn.execute(
            "INSERT INTO line_items (po_id, description, quantity, rate) VALUES (?, ?, ?, ?)",
            (po_id, item.description, item.quantity, item.rate),
        )
    conn.execute(
        "INSERT INTO status_history (po_id, stage_id, changed_at) VALUES (?, ?, ?)",
        (po_id, stage_id, _utcnow()),
    )
    return po_id


def advance_stage(conn, po_id: int, stage_id: int) -> None:
    conn.execute("UPDATE purchase_orders SET current_stage_id = ? WHERE id = ?", (stage_id, po_id))
    conn.execute(
        "INSERT INTO status_history (po_id, stage_id, changed_at) VALUES (?, ?, ?)",
        (po_id, stage_id, _utcnow()),
    )


def list_pos(conn, stage_id: int | None = None) -> list[sqlite3.Row]:
    query = """SELECT po.*, s.name AS current_stage_name
               FROM purchase_orders po JOIN stages s ON s.id = po.current_stage_id"""
    params: tuple = ()
    if stage_id is not None:
        query += " WHERE po.current_stage_id = ?"
        params = (stage_id,)
    query += " ORDER BY po.created_at DESC"
    return conn.execute(query, params).fetchall()


def get_po(conn, po_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT po.*, s.name AS current_stage_name
           FROM purchase_orders po JOIN stages s ON s.id = po.current_stage_id
           WHERE po.id = ?""",
        (po_id,),
    ).fetchone()


def get_line_items(conn, po_id: int) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM line_items WHERE po_id = ?", (po_id,)).fetchall()


def get_history(conn, po_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT sh.*, s.name AS stage_name FROM status_history sh
           JOIN stages s ON s.id = sh.stage_id
           WHERE sh.po_id = ? ORDER BY sh.changed_at""",
        (po_id,),
    ).fetchall()
