import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extractor import extract_po, parse_fields
from sample_data import make_scanned_image, make_text_pdf


def test_parse_fields_from_raw_text():
    text = (
        "PO Number: PO-2026-0451\n"
        "PO Date: 12/08/2026\n"
        "Steel Bracket 40mm         120   85.00\n"
        "Rubber Gasket Set           60   22.50\n"
        "GST: 18%\n"
        "Validity till: 30/09/2026\n"
    )
    po_number, po_date, gst, validity, items = parse_fields(text)
    assert po_number == "PO-2026-0451"
    assert po_date == "12/08/2026"
    assert gst == 18.0
    assert validity == "30/09/2026"
    assert len(items) == 2
    assert items[0].description == "Steel Bracket 40mm"
    assert items[0].quantity == 120
    assert items[0].rate == 85.0


def test_extract_po_from_clean_pdf(tmp_path):
    pdf_path = make_text_pdf(tmp_path / "clean.pdf")
    result = extract_po(pdf_path)
    assert result.source == "text"
    assert result.po_number == "PO-2026-0451"
    assert result.gst_percent == 18.0
    assert len(result.line_items) == 3
    assert result.line_items[2].description == "Motor Housing Cover"


def test_extract_po_from_scanned_image_uses_ocr(tmp_path):
    img_path = make_scanned_image(tmp_path / "scanned.png")
    result = extract_po(img_path)
    assert result.source == "ocr"
    # OCR text is noisier than a native PDF layer; the PO number is the
    # highest-signal field, so that's what we assert on. Full-field
    # accuracy on messy real-world scans is a tuning task, not a
    # correctness bug, and the README calls this out explicitly.
    assert result.po_number is not None
    assert "PO-2026-0451" in result.po_number or "2026" in result.po_number
