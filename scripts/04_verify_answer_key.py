"""Check the answer key (data/truth/fields.csv) against the documents themselves.

The answer key is written by the generator. If the generator had a bug, the key could be wrong and
every score would be wrong with it. So the test set's key is checked against what is actually printed:

1. Text PDFs (this script): read the PDF's own text layer with PyMuPDF and check that the invoice
   number, the date as printed, and the subtotal, tax and total (digits) appear on the page.
   A value the key says is NOT printed must not appear either.
2. Scans: checked by eye, by comparing the page image with the key. Those rows are added by hand
   with method "visual" (see data/truth/verified.csv).

Run:    python scripts/04_verify_answer_key.py
Output: data/truth/verified.csv (keeps any rows with method "visual"), and a one-line summary.
"""

import csv
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from invoice_pipeline.normalize import find_amounts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TRUTH = ROOT / "data" / "truth"
OUT = TRUTH / "verified.csv"
COLUMNS = ["file", "source_type", "field", "answer_key", "found_on_document", "agrees", "method",
           "verified_by", "date"]
CHECKED = ["invoice_number", "invoice_date", "subtotal", "tax", "total"]


def digits(amount: str) -> str:
    """12279.02 -> '1227902' (any grouping or currency style prints these digits in this order)."""
    return re.sub(r"\D", "", f"{Decimal(amount):.2f}")


def main(split: str = "test") -> None:
    rows = [r for r in csv.DictReader(open(TRUTH / "fields.csv", encoding="utf-8"))
            if r["split"] == split and r["source_type"] == "text_pdf"]
    kept, previous = [], {}
    if OUT.exists():
        old = list(csv.DictReader(open(OUT, encoding="utf-8")))
        kept = [r for r in old if r["method"] != "text layer"]
        previous = {(r["file"], r["field"]): r for r in old if r["method"] == "text layer"}
    today = date.today().isoformat()
    out, disagree = [], 0
    for r in rows:
        with pymupdf.open(ROOT / "data" / "invoices" / r["file"]) as pdf:
            text = "\n".join(page.get_text() for page in pdf)
        tokens = {re.sub(r"\D", "", t) for t in text.split()}
        absent = set(filter(None, r["absent_fields"].split("|")))
        for field in CHECKED:
            if field in absent:
                key, found = "(not printed)", ""
                if field == "invoice_number":
                    found = "" if r["invoice_number"] == "" else r["invoice_number"]
                agrees = found == ""
            elif field == "invoice_number":
                key = r["invoice_number"]
                found = key if key in text else ""
                agrees = bool(found)
            elif field == "invoice_date":
                key = f"{r['invoice_date']} (printed '{r['date_printed']}')"
                found = r["date_printed"] if r["date_printed"] and r["date_printed"] in text else ""
                agrees = bool(found)
            else:
                key = r[field]
                found = key if key and digits(key) in tokens else ""
                if key and not found and field == "tax":     # split tax (CGST + SGST): two printed parts
                    amounts = find_amounts(text)
                    pairs = [(a, b) for i, a in enumerate(amounts) for b in amounts[i + 1:]
                             if a + b == Decimal(key) and a > 0 and b > 0]
                    found = f"{pairs[0][0]} + {pairs[0][1]}" if pairs else ""
                agrees = bool(found)
            disagree += not agrees
            row = {"file": r["file"], "source_type": r["source_type"], "field": field, "answer_key": key,
                   "found_on_document": found, "agrees": "yes" if agrees else "NO", "method": "text layer",
                   "verified_by": "scripts/04_verify_answer_key.py", "date": today}
            old_row = previous.get((r["file"], field))
            same = old_row and all(old_row[c] == row[c] for c in ("answer_key", "found_on_document", "agrees"))
            row["date"] = old_row["date"] if same else today     # unchanged results keep their first date
            out.append(row)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out + kept)
    print(f"{len(rows)} {split} text PDFs, {len(out)} values checked against the text layer: "
          f"{len(out) - disagree} agree, {disagree} disagree. Kept {len(kept)} visual rows. Wrote {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test")
