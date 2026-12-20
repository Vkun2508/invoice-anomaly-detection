"""Every tunable setting in one place, so the rules are easy to find, explain and change.

These were tuned on the DEV invoices only, then frozen (git tag `rules-frozen`) before the single
run on the held-out TEST invoices.
"""

from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENDOR_MASTER = PROJECT_ROOT / "data" / "vendors.csv"
OCR_CACHE_DIR = PROJECT_ROOT / "data" / "cache" / "ocr"

# ---------------------------------------------------------------- reading
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
MIN_TEXT_CHARS = 20          # a PDF page with fewer real characters than this is treated as a scan
OCR_DPI = 300                # scanned PDF pages are rendered at this resolution before OCR
OCR_MIN_WIDTH_PX = 2000      # small images are enlarged to at least this width before OCR
LOW_CONFIDENCE = 40          # OCR word confidence (0-100) below which a value counts as unclear
# Tesseract settings, chosen by comparing options on the DEV scans (reports/dev/ocr_experiments.md):
# page-layout mode 3 (automatic) reads header fields best, mode 6 (one block) reads table rows best,
# so both are run. Erasing table lines before OCR was tried and made results worse, so it is off.
OCR_PSM_FIELDS = 3
OCR_PSM_TABLE = 6
OCR_REMOVE_LINES = False

# ---------------------------------------------------------------- checks
LINE_TOLERANCE = Decimal("0.01")          # qty x price vs line amount
MIN_SUM_TOLERANCE = Decimal("0.02")       # lines vs subtotal (0.01 per line, at least 0.02)
TOTAL_TOLERANCE = Decimal("0.05")         # subtotal - discount + fees + tax + round-off vs total
TAX_TOLERANCE_PER_PART = Decimal("0.02")  # each tax part (CGST, SGST, ...) is rounded on its own
HIGH_AMOUNT_MIN_HISTORY = 5               # need at least this many other invoices to judge "unusual"
HIGH_AMOUNT_MIN_RATIO = Decimal("2")      # ... and the total must be more than 2x the vendor's median
HIGH_AMOUNT_MIN_Z = Decimal("3.5")        # ... and far outside the vendor's usual spread

# ---------------------------------------------------------------- labels
# Words that introduce each field, in lower case. The longest label that a phrase starts with wins,
# so "subtotal" beats "total" and "total tax" beats "total". Punctuation is ignored when matching.
FIELD_LABELS = {
    "invoice_number": ["invoice no", "invoice number", "invoice #", "invoice ref", "invoice id",
                       "bill no", "bill number", "bill #", "inv no", "inv #"],
    "invoice_date": ["invoice date", "date of issue", "issue date", "bill date", "date"],
    "subtotal": ["subtotal", "sub total", "taxable value", "taxable amount", "total before tax",
                 "amount before tax", "net amount", "net total", "total excl vat", "total excluding vat",
                 "total excl tax", "total excluding tax", "total exclusive of tax", "total net"],
    "discount": ["discount", "less discount", "trade discount"],
    "fees": ["shipping and handling", "shipping & handling", "shipping", "freight", "handling",
             "delivery", "delivery charge", "delivery charges", "fuel surcharge", "surcharge",
             "packing", "courier"],
    "tax": ["cgst", "sgst", "igst", "utgst", "gst", "vat", "sales tax", "tax", "mwst"],
    "total_tax": ["total tax", "tax total", "total gst", "total vat"],
    "round_off": ["round off", "rounding", "rounded off"],
    "total": ["total", "grand total", "total due", "amount due", "invoice total", "balance due",
              "total amount", "total payable", "amount payable", "net payable", "net amount payable",
              "total amount payable", "amount to pay", "total incl vat", "total including vat",
              "total incl tax", "total including tax"],
}
# Labels that look like ours but are something else; matching them stops a wrong match.
IGNORE_LABELS = ["due date", "po date", "order date", "delivery date", "dispatch date", "po no", "po number",
                 "order no", "order number", "gstin", "gst no", "gst number", "gst reg", "vat no", "vat number",
                 "vat reg", "tax id", "pan", "total in words", "amount in words", "in words", "account no",
                 "account number", "a/c no", "ifsc", "iban", "swift", "sort code", "phone", "tel", "email",
                 "payment terms", "terms", "total items", "total qty", "total quantity",
                 "tax invoice", "gst invoice", "vat invoice", "invoice", "tax registration", "tax reg",
                 # Added after the pre-freeze review: look like ours, but aren't.
                 "total amount in words", "amount chargeable in words", "tax point", "tax date", "tax period",
                 "tax no", "tax number", "total pages", "date of supply", "supply date", "ship date",
                 "shipping date", "service period", "order ref"]

# Line-items table: words that can head each column.
TABLE_HEADERS = {
    "description": ["description", "item", "items", "particulars", "product", "service", "details",
                    "item description", "description of goods", "line item description", "line item"],
    "quantity": ["qty", "quantity", "units", "hours", "hrs", "menge"],
    "unit_price": ["unit price", "rate", "price", "unit cost", "price/unit", "unit rate", "rate/unit"],
    "amount": ["amount", "line total", "total", "net", "value", "amount (inr)"],
    # Columns we don't need. They are listed so their numbers aren't mistaken for quantities or prices.
    "skip": ["#", "s no", "s.no", "sl", "sl no", "sr", "sr no", "no", "hsn", "hsn/sac", "sac", "uom",
             "unit", "gst %", "tax %", "vat %", "tax rate", "disc", "disc %", "code", "sku", "item code"],
}
