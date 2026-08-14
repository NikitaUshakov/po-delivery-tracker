"""Generate sample PO files used by the test suite and the demo walkthrough.

Two shapes are covered because the real system has to handle both:
- a clean, text-layer PDF (typical for POs sent as native PDF exports)
- a photographed/scanned PO with no text layer, requiring OCR
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

SAMPLE_PO_LINES = [
    "PO Number: PO-2026-0451",
    "PO Date: 12/08/2026",
    "",
    "Line Items:",
    "Steel Bracket 40mm         120   85.00",
    "Rubber Gasket Set           60   22.50",
    "Motor Housing Cover         15  340.00",
    "",
    "GST: 18%",
    "Validity till: 30/09/2026",
]


def make_text_pdf(path: str | Path) -> Path:
    """A clean, native-text PDF (pdfplumber reads it directly, no OCR)."""
    path = Path(path)
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Courier", 12)
    y = 800
    for line in SAMPLE_PO_LINES:
        c.drawString(50, y, line)
        y -= 20
    c.save()
    return path


def make_scanned_image(path: str | Path) -> Path:
    """A plain image (simulates a photographed PO) that must go through OCR."""
    path = Path(path)
    img = Image.new("RGB", (900, 500), color="white")
    draw = ImageDraw.Draw(img)
    y = 30
    for line in SAMPLE_PO_LINES:
        draw.text((30, y), line, fill="black")
        y += 30
    img.save(path)
    return path


if __name__ == "__main__":
    out_dir = Path(__file__).parent / "sample_pos"
    out_dir.mkdir(exist_ok=True)
    make_text_pdf(out_dir / "sample_clean.pdf")
    make_scanned_image(out_dir / "sample_scanned.png")
    print("Wrote sample_pos/sample_clean.pdf and sample_pos/sample_scanned.png")
