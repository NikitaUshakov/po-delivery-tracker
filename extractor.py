"""Extract PO number, date, line items and GST info from a purchase order file.

Clean PDFs (with a text layer) are read directly via pdfplumber. Scanned or
photographed POs (no text layer, or plain images) fall back to Tesseract OCR.
Both paths converge on the same regex-based field parser, so callers don't
need to know which path was used.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
import pytesseract
from PIL import Image

PO_NUMBER_RE = re.compile(r"PO\s*(?:Number|No\.?|#)\s*[:\-]?\s*([A-Za-z0-9\-/]+)", re.IGNORECASE)
PO_DATE_RE = re.compile(r"PO\s*Date\s*[:\-]?\s*([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4})", re.IGNORECASE)
GST_RE = re.compile(r"GST\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*%", re.IGNORECASE)
VALIDITY_RE = re.compile(r"Valid(?:ity)?\s*(?:till|until|upto|up to)?\s*[:\-]?\s*([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4})", re.IGNORECASE)
# "  Widget A   10   250.00" style line items: description, qty, rate
LINE_ITEM_RE = re.compile(r"^(.{3,60}?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s*$")


@dataclass
class LineItem:
    description: str
    quantity: float
    rate: float


@dataclass
class ExtractedPO:
    po_number: str | None
    po_date: str | None
    gst_percent: float | None
    validity: str | None
    line_items: list[LineItem] = field(default_factory=list)
    raw_text: str = ""
    source: str = "text"  # "text" (native PDF layer) or "ocr" (Tesseract)


def _pdf_text_layer(path: Path) -> str:
    text_parts = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts)


def _ocr_text(path: Path) -> str:
    image = Image.open(path)
    return pytesseract.image_to_string(image)


def _pdf_is_scanned(path: Path) -> bool:
    """A PDF with (almost) no extractable text is treated as a scan."""
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            if (page.extract_text() or "").strip():
                return False
    return True


def extract_text(path: str | Path) -> tuple[str, str]:
    """Return (text, source) where source is 'text' or 'ocr'."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        if _pdf_is_scanned(path):
            # No embedded text: convert first page to an image and OCR it.
            with pdfplumber.open(str(path)) as pdf:
                page_image = pdf.pages[0].to_image(resolution=300)
                tmp_png = path.with_suffix(".ocr_tmp.png")
                page_image.save(str(tmp_png))
                try:
                    text = _ocr_text(tmp_png)
                finally:
                    tmp_png.unlink(missing_ok=True)
            return text, "ocr"
        return _pdf_text_layer(path), "text"

    # Plain image (photographed PO)
    return _ocr_text(path), "ocr"


def parse_fields(text: str) -> tuple[str | None, str | None, float | None, str | None, list[LineItem]]:
    po_number = m.group(1) if (m := PO_NUMBER_RE.search(text)) else None
    po_date = m.group(1) if (m := PO_DATE_RE.search(text)) else None
    gst = float(m.group(1)) if (m := GST_RE.search(text)) else None
    validity = m.group(1) if (m := VALIDITY_RE.search(text)) else None

    line_items = []
    for line in text.splitlines():
        m = LINE_ITEM_RE.match(line.strip())
        if m:
            desc, qty, rate = m.groups()
            line_items.append(LineItem(description=desc.strip(), quantity=float(qty), rate=float(rate)))

    return po_number, po_date, gst, validity, line_items


def extract_po(path: str | Path) -> ExtractedPO:
    text, source = extract_text(path)
    po_number, po_date, gst, validity, line_items = parse_fields(text)
    return ExtractedPO(
        po_number=po_number,
        po_date=po_date,
        gst_percent=gst,
        validity=validity,
        line_items=line_items,
        raw_text=text,
        source=source,
    )
