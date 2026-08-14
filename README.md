# PO Delivery Tracker

Drag-and-drop a purchase order (clean PDF or a photographed/scanned copy), and
it extracts the PO number, date, line items, and GST/validity, then tracks it
through an 11-stage delivery pipeline with a full audit trail.

Built as a working proof of concept for a [Freelancer.com brief](https://www.freelancer.com/projects/optical-character-recognition/delivery-automation-system):
lean first version, Python-Flask, propose the OCR approach.

## How it works

- **Clean PDFs** (native text layer, e.g. exported from an ERP or Word) are
  read directly with `pdfplumber`. No OCR needed, no accuracy loss.
- **Scanned or photographed POs** (no text layer, or a plain image) fall back
  to Tesseract OCR automatically. The app detects which case it's dealing
  with, callers don't need to know.
- Extracted PO number, date, GST %, validity, and line items are parsed with
  regex tuned to the sample PO layout in `sample_data.py`. **Real customer POs
  will need the regex patterns in `extractor.py` adjusted to match their
  actual field labels and layout** (or a per-customer template config, if POs
  come from several different customers with different formats, worth
  clarifying before the full build).
- Workflow stages (PO Received → ... → Closed) live in a `stages` DB table,
  not hardcoded in Python, so stages can be added or reordered later without
  a code change.
- Every stage change is appended to `status_history`, giving a full audit
  trail per PO.

## Run it

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/python app.py
```

Open http://127.0.0.1:5000, upload a PO, watch it get extracted, move it
through stages.

Requires the `tesseract-ocr` system package for the OCR fallback path
(`apt install tesseract-ocr` / `brew install tesseract`). Clean-PDF extraction
works without it.

## Try it with the sample POs

```bash
./.venv/bin/pip install -r requirements-dev.txt
./.venv/bin/python sample_data.py   # writes sample_pos/sample_clean.pdf and sample_pos/sample_scanned.png
./.venv/bin/python app.py           # then upload either file from the UI
```

## Tests

```bash
./.venv/bin/pip install -r requirements-dev.txt
./.venv/bin/python -m pytest tests/ -v
```

11 tests covering field extraction (from raw text, from a clean PDF, and from
a scanned image via OCR), the DB layer (stage seeding, PO creation, stage
advancement, filtering), and the Flask routes end to end (upload, extraction,
stage transitions, rejecting unsupported file types).

## What's a demo shortcut vs. production-ready

- SQLite is fine for a single-server first version; swap the connection in
  `db.py` for Postgres if concurrent writers or multi-server deploy come up.
- Regex field parsing works for one consistent PO layout. Multiple customer
  layouts would need either a smarter parser (LLM-assisted extraction is an
  option) or a per-customer template.
- No auth/multi-user accounts yet, single shared tracker. Easy to add with
  Flask-Login if needed.
- Email/SMS nudges on stage change (mentioned as nice-to-have in the brief)
  aren't wired up yet, the `status_history` table already has everything
  needed to trigger them from.
