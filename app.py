from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

import db
from extractor import extract_po

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "instance" / "uploads"
DB_PATH = BASE_DIR / "instance" / "tracker.db"
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}

app = Flask(__name__)


def create_app(db_path: Path | None = None, upload_dir: Path | None = None) -> Flask:
    app.config["DB_PATH"] = db_path or DB_PATH
    app.config["UPLOAD_DIR"] = upload_dir or UPLOAD_DIR
    app.config["DB_PATH"].parent.mkdir(parents=True, exist_ok=True)
    app.config["UPLOAD_DIR"].mkdir(parents=True, exist_ok=True)
    db.init_db(app.config["DB_PATH"])
    return app


@app.route("/", methods=["GET"])
def index():
    stage_id = request.args.get("stage_id", type=int)
    with db.connect(app.config["DB_PATH"]) as conn:
        stages = db.list_stages(conn)
        pos = db.list_pos(conn, stage_id=stage_id)
    return render_template("index.html", pos=pos, stages=stages, selected_stage=stage_id)


@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template("upload.html")

    file = request.files.get("po_file")
    if not file or not file.filename:
        return render_template("upload.html", error="Choose a file first.")

    filename = secure_filename(file.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        return render_template("upload.html", error=f"Unsupported file type: {suffix}")

    dest = app.config["UPLOAD_DIR"] / filename
    file.save(dest)

    extracted = extract_po(dest)
    with db.connect(app.config["DB_PATH"]) as conn:
        po_id = db.create_po(conn, extracted, filename)

    return redirect(url_for("detail", po_id=po_id))


@app.route("/po/<int:po_id>", methods=["GET"])
def detail(po_id: int):
    with db.connect(app.config["DB_PATH"]) as conn:
        po = db.get_po(conn, po_id)
        if po is None:
            return "PO not found", 404
        line_items = db.get_line_items(conn, po_id)
        history = db.get_history(conn, po_id)
        stages = db.list_stages(conn)
    return render_template("detail.html", po=po, line_items=line_items, history=history, stages=stages)


@app.route("/po/<int:po_id>/advance", methods=["POST"])
def advance(po_id: int):
    stage_id = request.form.get("stage_id", type=int)
    if stage_id is not None:
        with db.connect(app.config["DB_PATH"]) as conn:
            db.advance_stage(conn, po_id, stage_id)
    return redirect(url_for("detail", po_id=po_id))


if __name__ == "__main__":
    create_app()
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG") == "1"
    # use_reloader would otherwise watch instance/uploads and instance/tracker.db
    # and restart mid-request every time a PO is saved.
    app.run(host="0.0.0.0", port=port, debug=debug, use_reloader=False)
