import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import app as app_module
from sample_data import make_text_pdf


@pytest.fixture
def client(tmp_path):
    application = app_module.create_app(
        db_path=tmp_path / "tracker.db",
        upload_dir=tmp_path / "uploads",
    )
    application.config["TESTING"] = True
    with application.test_client() as c:
        yield c


def test_index_empty(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"No orders yet" in resp.data


def test_upload_extracts_and_creates_po(client, tmp_path):
    pdf_path = make_text_pdf(tmp_path / "sample.pdf")
    with open(pdf_path, "rb") as f:
        data = {"po_file": (io.BytesIO(f.read()), "sample.pdf")}
        resp = client.post("/upload", data=data, content_type="multipart/form-data", follow_redirects=True)

    assert resp.status_code == 200
    assert b"PO-2026-0451" in resp.data
    assert b"Steel Bracket" in resp.data
    assert b"PO Received" in resp.data


def test_advance_stage_via_form(client, tmp_path):
    pdf_path = make_text_pdf(tmp_path / "sample.pdf")
    with open(pdf_path, "rb") as f:
        data = {"po_file": (io.BytesIO(f.read()), "sample.pdf")}
        resp = client.post("/upload", data=data, content_type="multipart/form-data")
    po_id = int(resp.headers["Location"].rstrip("/").split("/")[-1])

    with app_module.db.connect(app_module.app.config["DB_PATH"]) as conn:
        stages = app_module.db.list_stages(conn)
    production_id = stages[3]["id"]

    resp = client.post(f"/po/{po_id}/advance", data={"stage_id": production_id}, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Production" in resp.data


def test_upload_rejects_unsupported_extension(client, tmp_path):
    bad_file = tmp_path / "notes.txt"
    bad_file.write_text("hello")
    with open(bad_file, "rb") as f:
        data = {"po_file": (io.BytesIO(f.read()), "notes.txt")}
        resp = client.post("/upload", data=data, content_type="multipart/form-data")

    assert resp.status_code == 200
    assert b"Unsupported file type" in resp.data
