import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import db
from extractor import ExtractedPO, LineItem


def make_extracted():
    return ExtractedPO(
        po_number="PO-1",
        po_date="01/01/2026",
        gst_percent=18.0,
        validity="01/03/2026",
        line_items=[LineItem("Widget", 10, 5.0), LineItem("Gadget", 2, 40.0)],
        raw_text="...",
        source="text",
    )


def test_init_db_seeds_default_stages(tmp_path):
    db_path = tmp_path / "t.db"
    db.init_db(db_path)
    with db.connect(db_path) as conn:
        stages = db.list_stages(conn)
    names = [s["name"] for s in stages]
    assert names[0] == "PO Received"
    assert names[-1] == "Closed"
    assert len(names) == 11


def test_create_po_starts_at_first_stage_with_history(tmp_path):
    db_path = tmp_path / "t.db"
    db.init_db(db_path)
    with db.connect(db_path) as conn:
        po_id = db.create_po(conn, make_extracted(), "po1.pdf")
        po = db.get_po(conn, po_id)
        items = db.get_line_items(conn, po_id)
        history = db.get_history(conn, po_id)

    assert po["current_stage_name"] == "PO Received"
    assert len(items) == 2
    assert len(history) == 1
    assert history[0]["stage_name"] == "PO Received"


def test_advance_stage_updates_current_and_appends_history(tmp_path):
    db_path = tmp_path / "t.db"
    db.init_db(db_path)
    with db.connect(db_path) as conn:
        po_id = db.create_po(conn, make_extracted(), "po1.pdf")
        stages = db.list_stages(conn)
        target = stages[3]["id"]  # "Production"
        db.advance_stage(conn, po_id, target)
        po = db.get_po(conn, po_id)
        history = db.get_history(conn, po_id)

    assert po["current_stage_name"] == "Production"
    assert [h["stage_name"] for h in history] == ["PO Received", "Production"]


def test_list_pos_filters_by_stage(tmp_path):
    db_path = tmp_path / "t.db"
    db.init_db(db_path)
    with db.connect(db_path) as conn:
        po1 = db.create_po(conn, make_extracted(), "po1.pdf")
        po2 = db.create_po(conn, make_extracted(), "po2.pdf")
        stages = db.list_stages(conn)
        db.advance_stage(conn, po2, stages[3]["id"])

        all_pos = db.list_pos(conn)
        received_only = db.list_pos(conn, stage_id=stages[0]["id"])
        production_only = db.list_pos(conn, stage_id=stages[3]["id"])

    assert len(all_pos) == 2
    assert [p["id"] for p in received_only] == [po1]
    assert [p["id"] for p in production_only] == [po2]
