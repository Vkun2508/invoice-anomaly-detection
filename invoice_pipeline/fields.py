"""Words -> one InvoiceRecord: vendor, invoice number, date, currency, money fields, line items.

For each field we look for its label (see config.FIELD_LABELS) and read the value to its right or
just below. Every field gets a status:
    ok              found and read
    missing         its label isn't on the page at all
    unreadable      the label is there, but no valid value next to it (smudged, cut off...)
    low_confidence  read, but OCR was unsure (confidence below config.LOW_CONFIDENCE)
    ambiguous       a date whose day/month order can't be told (only for unknown vendors)
"""

from __future__ import annotations

import csv
import re
from difflib import SequenceMatcher
from decimal import Decimal
from functools import lru_cache

from . import config
from .layout import LabelHit, Row, build_rows, find_label_hits, match_label, value_candidates
from .line_items import extract_line_items
from .models import InvoiceRecord
from .normalize import detect_currency, find_amounts, parse_date, vendor_key
from .reader import Document
from .repair import confirm_by_arithmetic, repair_rupee_misreads

ALL_LABELS = dict(config.FIELD_LABELS, ignore=config.IGNORE_LABELS)
_PERCENT = re.compile(r"\d+(?:[.,]\d+)?\s?%")
_INVOICE_NO = re.compile(r"[A-Za-z0-9][A-Za-z0-9/\-_.]*\d[A-Za-z0-9/\-_.]*|\d+")
_SYMBOL_BEFORE_NUMBER = re.compile(r"(US\$|A\$|C\$|S\$|₹|€|£|\$|\bRs\.?)\s?\d")


@lru_cache(maxsize=1)
def load_vendor_master() -> list[dict]:
    with open(config.VENDOR_MASTER, encoding="utf-8") as f:
        vendors = list(csv.DictReader(f))
    for v in vendors:
        names = [v["name"]] + [a for a in v["aliases"].split("|") if a]
        v["keys"] = [vendor_key(n) for n in names]
    return vendors


# ---------------------------------------------------------------- vendor

def match_vendor(rows: list[Row]) -> tuple[dict | None, str, float]:
    """Find the vendor-master entry named on the page: (vendor, text it matched, score 0-1)."""
    best: tuple[dict | None, str, float] = (None, "", 0.0)
    for row in rows:
        for phrase in row.phrases:
            key = vendor_key(phrase.text)
            if len(key) < 4:
                continue
            for vendor in load_vendor_master():
                for vkey in vendor["keys"]:
                    score = 1.0 if vkey in key and len(key) < len(vkey) + 25 else SequenceMatcher(None, key, vkey).ratio()
                    if score > best[2]:
                        best = (vendor, phrase.text, score)
    return best if best[2] >= 0.85 else (None, best[1], best[2])


def largest_text_near_top(rows: list[Row]) -> str:
    """Fallback vendor guess: the biggest text in the top 30% of page 1 that isn't 'INVOICE'."""
    if not rows:
        return ""
    page_top = rows[0].y0
    page_bottom = max(r.y1 for r in rows)
    limit = page_top + 0.3 * (page_bottom - page_top)
    candidates = [p for r in rows if r.y0 <= limit for p in r.phrases
                  if not re.fullmatch(r"(tax\s+)?invoice|bill|receipt", p.text.strip(), re.I) and len(p.text) > 3
                  and re.search(r"[A-Za-z]{3}", p.text)]
    return max(candidates, key=lambda p: p.height).text if candidates else ""


# ---------------------------------------------------------------- helpers

def _amount_from(text: str) -> Decimal | None:
    amounts = find_amounts(_PERCENT.sub(" ", text))
    return amounts[-1] if amounts else None


def _read_value(hit: LabelHit, rows: list[Row], parse) -> tuple[object, str, float, bool]:
    """Try the value candidates in order. Returns (value, raw text, confidence, found_any_text)."""
    candidates = value_candidates(hit, rows, ALL_LABELS)
    for text, conf in candidates:
        value = parse(text)
        if value is not None:
            return value, text, conf, True
    return None, (candidates[0][0] if candidates else ""), 0.0, bool(candidates)


def _set(rec: InvoiceRecord, name: str, value, raw: str, conf: float, source_ocr: bool) -> None:
    rec.raw[name] = raw
    rec.confidence[name] = conf
    rec.status[name] = "low_confidence" if source_ocr and conf < config.LOW_CONFIDENCE else "ok"
    setattr(rec, name, value)


def _parse_invoice_number(text: str) -> str | None:
    for token in text.split():
        token = token.strip(".,:;")
        if _INVOICE_NO.fullmatch(token) and 2 <= len(token) <= 25:
            return token
    return None


# ---------------------------------------------------------------- main

# Fields that a second OCR reading may fill in when the first reading missed them.
SECOND_READING_FIELDS = ("vendor", "invoice_number", "invoice_date", "currency",
                         "subtotal", "discount", "fees", "tax", "round_off", "total")


def extract_record(doc: Document) -> InvoiceRecord:
    rec = InvoiceRecord(source_file=doc.path.name, source_type=doc.source_type, pages=len(doc.pages))
    ocr = doc.source_type != "text_pdf"
    rows_by_page = [build_rows(page) for page in doc.pages]

    # Line items first: their table area is then excluded from the label search,
    # so a "Total" or "GST" column heading isn't mistaken for the invoice total or tax.
    # (Scans have a second OCR reading tuned for tables; text PDFs use the same words.)
    table_rows_by_page = [build_rows(page, words=page.words_for_table) for page in doc.pages]
    rec.line_items, regions = extract_line_items(table_rows_by_page, rows_by_page)
    rec.line_items_status = "extracted" if rec.line_items else "not extracted (layout)"

    _fill_fields(rec, rows_by_page, regions, ocr, pages=doc.pages if ocr else None)

    # Scans: Tesseract reads a page differently in its two layout modes, and each mode sometimes
    # drops a word the other one gets. If a field wasn't read cleanly, try the second reading.
    if ocr:
        weak = [name for name in SECOND_READING_FIELDS if rec.status.get(name, "missing") not in ("ok", "ambiguous")]
        if weak:
            alt = InvoiceRecord(source_file=rec.source_file, source_type=rec.source_type, pages=rec.pages)
            _fill_fields(alt, table_rows_by_page, regions, ocr)
            for name in weak:
                if alt.status.get(name) != "ok":
                    continue
                if name == "vendor":
                    rec.vendor_id, rec.vendor_name, rec.vendor_raw = alt.vendor_id, alt.vendor_name, alt.vendor_raw
                    rec.assumed_currency = alt.assumed_currency
                else:
                    setattr(rec, name, getattr(alt, name))
                    rec.raw[name], rec.confidence[name] = alt.raw.get(name, ""), alt.confidence.get(name, 0.0)
                if name == "tax":
                    rec.tax_rates = alt.tax_rates
                rec.status[name] = "ok"
                rec.extraction_notes.append(f"{name} taken from the second OCR reading")

    # Scans only: fix rupee-sign misreads and confirm unsure amounts with the invoice's own arithmetic.
    repair_rupee_misreads(rec)
    confirm_by_arithmetic(rec)
    return rec


def _reread_near(hit: LabelHit, pages, parse) -> tuple[object, str, float]:
    """Scans only: OCR the box to the right of a label, then the box under it, each on its own."""
    page = pages[hit.row.page - 1]
    label, h = hit.phrase, max(hit.row.height, 6.0)
    next_label = [p.x0 for p in hit.row.phrases[hit.phrase_index + 1:] if match_label(p.text, ALL_LABELS)]
    right_limit = min(next_label + [page.width - 5, label.x1 + 220])
    boxes = [(label.x1 + 2, label.y0 - 0.4 * h, right_limit - 2, label.y1 + 0.4 * h),                # right
             (label.x0 - 4, label.y1 + 1, min(page.width - 5, label.x0 + 170), label.y1 + 1 + max(3.2 * h, 20))]  # below
    for box in boxes:
        if box[2] - box[0] < 10:
            continue
        text, conf = page.reread(*box)
        value = parse(text) if text else None
        if value is not None:
            return value, text, conf
    return None, "", 0.0


def _fill_fields(rec: InvoiceRecord, rows_by_page: list[list[Row]], regions, ocr: bool, pages=None) -> None:
    """Fill the header and money fields of `rec` from one reading of the pages.
    With `pages` (scans), a label whose value can't be found gets its box re-read on its own."""
    all_rows = [row for rows in rows_by_page for row in rows]

    # Leave the line-items table out of the label search, so a "Total" or "GST" column heading isn't
    # taken for the invoice total or tax. Only the words INSIDE the table's width are left out: some
    # layouts print the invoice details in a sidebar next to the table, on the same rows.
    def outside_table(row: Row) -> Row | None:
        tables = [r for r in regions if r.page == row.page and r.top - 1 <= row.cy <= r.bottom + 1]
        if not tables:
            return row
        keep = [p for p in row.phrases if all(p.x0 > t.right + 5 or p.x1 < t.left - 5 for t in tables)]
        if not keep:
            return None
        return Row(row.page, [w for p in keep for w in p.words], keep)

    label_rows = [r for r in (outside_table(row) for row in all_rows) if r is not None]
    hits = [h for h in find_label_hits(label_rows, ALL_LABELS) if h.field != "ignore"]
    by_field: dict[str, list[LabelHit]] = {}
    for hit in hits:
        by_field.setdefault(hit.field, []).append(hit)

    # Vendor (needed first: its date habit helps read the date)
    vendor, matched_text, _ = match_vendor(rows_by_page[0] if rows_by_page else [])
    date_order = ""
    if vendor:
        rec.vendor_id, rec.vendor_name, rec.vendor_raw = vendor["vendor_id"], vendor["name"], matched_text
        rec.assumed_currency, date_order = vendor["default_currency"], vendor["date_order"]
        rec.status["vendor"] = "ok"
    else:
        rec.vendor_raw = largest_text_near_top(rows_by_page[0] if rows_by_page else [])
        rec.vendor_name = rec.vendor_raw
        rec.status["vendor"] = "ok" if rec.vendor_raw else "missing"

    # Invoice number and date: the first label that has a valid value
    for name, parse in (("invoice_number", _parse_invoice_number),
                        ("invoice_date", lambda t: parse_date(t, date_order) if parse_date(t, date_order).iso else None)):
        def store(value, raw, conf, name=name):
            if name == "invoice_date":
                _set(rec, name, value.iso, value.raw, conf, ocr)
                if value.status == "ambiguous":
                    rec.status[name] = "ambiguous"
                    rec.raw["invoice_date_note"] = value.note
            else:
                _set(rec, name, value, raw, conf, ocr)

        rec.status[name] = "missing"
        for hit in by_field.get(name, []):
            value, raw, conf, found_text = _read_value(hit, label_rows, parse)
            if value is not None:
                store(value, raw, conf)
                break
            rec.status[name] = "unreadable"          # label seen, value not readable (keep looking)
            rec.raw[name] = raw
        if rec.status[name] == "unreadable" and pages is not None:
            for hit in by_field.get(name, []):
                value, raw, conf = _reread_near(hit, pages, parse)
                if value is not None:
                    store(value, raw, conf)
                    rec.extraction_notes.append(f"{name} re-read on its own from the scan")
                    break

    # Money fields
    def amounts_for(field_name: str) -> list[tuple[Decimal, LabelHit, str, float]]:
        found = []
        for hit in by_field.get(field_name, []):
            value, raw, conf, _ = _read_value(hit, label_rows, _amount_from)
            found.append((value, hit, raw, conf))
        return found

    for name in ("subtotal", "discount", "round_off"):
        found = [f for f in amounts_for(name) if f[0] is not None]
        if found:
            value, hit, raw, conf = found[0]
            if name == "discount":
                value = abs(value)
            _set(rec, name, value, raw, conf, ocr)
        else:
            rec.status[name] = "unreadable" if by_field.get(name) else "missing"

    fees = [f for f in amounts_for("fees") if f[0] is not None]
    if fees:
        _set(rec, "fees", sum((abs(f[0]) for f in fees), Decimal("0")), " + ".join(f[2] for f in fees),
             min(f[3] for f in fees), ocr)

    # Tax: a "Total tax" line if there is one, otherwise the sum of the tax lines (CGST + SGST ...)
    total_tax = [f for f in amounts_for("total_tax") if f[0] is not None]
    tax_lines = amounts_for("tax")
    readable_tax = [f for f in tax_lines if f[0] is not None]
    if total_tax:
        _set(rec, "tax", total_tax[0][0], total_tax[0][2], total_tax[0][3], ocr)
    elif readable_tax:
        _set(rec, "tax", sum((f[0] for f in readable_tax), Decimal("0")), " + ".join(f[2] for f in readable_tax),
             min(f[3] for f in readable_tax), ocr)
        if len(readable_tax) < len(tax_lines):           # one tax line couldn't be read:
            rec.status["tax"] = "unreadable"              # the sum would be wrong, so don't use it
            rec.raw["tax"], rec.tax = rec.raw.get("tax", ""), None
    else:
        rec.status["tax"] = "unreadable" if tax_lines else "missing"
    for _, hit, _, _ in tax_lines:
        for rate_text in re.findall(r"(\d+(?:[.,]\d+)?)\s?%", hit.phrase.text + " " + hit.remainder):
            rate = Decimal(rate_text.replace(",", "."))      # a rate's separator is always decimal: 8.875%
            if rate is not None and 0 < rate < 50:
                rec.tax_rates.append(rate)
                break

    # Total: the bottom-most "total"-type label with a readable amount (a grand total sits last)
    totals = amounts_for("total")
    readable = [f for f in totals if f[0] is not None]
    # A "Balance due 0.00" under a paid invoice's grand total is not the invoice total.
    readable = [f for f in readable if f[0] != 0] or readable
    if readable:
        value, hit, raw, conf = max(readable, key=lambda f: (f[1].row.page, f[1].row.cy))
        _set(rec, "total", value, raw, conf, ocr)
        # A total label lower down whose value couldn't be read means the real total is unreadable.
        lowest = max(totals, key=lambda f: (f[1].row.page, f[1].row.cy))
        if lowest[0] is None and (lowest[1].row.page, lowest[1].row.cy) > (hit.row.page, hit.row.cy):
            rec.status["total"] = "unreadable"
            rec.raw["total"] = lowest[2]
            rec.total = None
    else:
        rec.status["total"] = "unreadable" if totals else "missing"
        if totals:
            rec.raw["total"] = totals[-1][2]
        elif ocr and (by_field.get("subtotal") or by_field.get("tax")):
            # Every invoice prints a total. On a scan that shows a subtotal or tax line but no
            # readable total line, the total is there but OCR couldn't read it (smudge, coloured band).
            rec.status["total"] = "unreadable"
            rec.raw["total_note"] = "no readable total line on this scan (there is a subtotal or tax line)"

    # Currency: a written code (INR, USD...) or a symbol right before a number, anywhere in the document
    all_text = "\n".join(row.text for row in all_rows)
    if ocr:
        # A % sign BEFORE a number is never a percentage; it is how OCR usually reads the rupee sign.
        all_text = re.sub(r"%(?=\d)", "₹", all_text)
    symbol_text = " ".join(m.group(1) for m in _SYMBOL_BEFORE_NUMBER.finditer(all_text))
    codes = detect_currency(re.sub(r"[₹$€£]", " ", all_text))   # codes only
    rec.currency = codes or detect_currency(symbol_text)
    rec.status["currency"] = "ok" if rec.currency else "missing"
    rec.raw["currency"] = rec.currency
