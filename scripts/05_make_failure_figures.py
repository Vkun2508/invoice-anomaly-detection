"""Crop the parts of a few test invoices that show typical failures, for the evaluation report.

Run:    python scripts/05_make_failure_figures.py
Output: reports/figures/fail_*.png
Boxes are in PDF points (A4 page = 595 x 842), the same units the pipeline uses.
"""

import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports" / "figures"
A4_WIDTH = 595.0

CROPS = {
    "fail_totals_band": ("test/inv_0019.pdf", (40, 690, 560, 760)),     # layout F: values 29 pt below labels
    "fail_sidebar": ("test/inv_0020.pdf", (40, 40, 595, 215)),          # layout D: details beside the table
    "fail_inverted_sidebar": ("test/inv_0005.pdf", (180, 60, 595, 340)),  # layout D scan: white on black
    "fail_monospace_labels": ("test/inv_0017.jpg", (30, 120, 330, 195)),  # layout F scan: spaced-out labels
    "fail_shaded_header": ("test/inv_0104.jpg", (35, 220, 565, 300)),    # layout A scan: shaded table header
}


def page_image(path: Path, dpi: int = 150) -> Image.Image:
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as pdf:
            return Image.open(io.BytesIO(pdf[0].get_pixmap(dpi=dpi).tobytes("png"))).convert("RGB")
    return Image.open(path).convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (file, (x0, y0, x1, y1)) in CROPS.items():
        img = page_image(ROOT / "data" / "invoices" / file)
        s = img.width / A4_WIDTH
        crop = img.crop((round(x0 * s), round(y0 * s), round(x1 * s), round(y1 * s)))
        if crop.width > 1100:
            crop = crop.resize((1100, round(crop.height * 1100 / crop.width)), Image.Resampling.LANCZOS)
        ImageOps.expand(crop, border=1, fill=(200, 200, 200)).save(OUT / f"{name}.png")
        print(f"{name}.png  <- {file}")


if __name__ == "__main__":
    main()
