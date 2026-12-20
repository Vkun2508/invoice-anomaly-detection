"""Write the three CSV files: invoice records, line items, and the review queue.

Files are written as UTF-8 with a byte-order mark ("utf-8-sig") so Excel shows ₹, € and £ correctly.
"""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from .models import InvoiceRecord

INVOICE_COLUMNS = [
    "source_file", "source_type", "pages", "vendor", "vendor_id", "vendor_as_read", "invoice_number",
    "invoice_date", "currency", "currency_assumed", "subtotal", "discount", "fees", "tax", "tax_rates",
    "round_off", "total", "line_item_count", "line_items_status", "field_status", "checks_not_run", "extraction_notes",
    "needs_review", "flag_types",
]
LINE_ITEM_COLUMNS = ["source_file", "line_no", "description", "quantity", "unit_price", "amount"]
REVIEW_COLUMNS = ["priority", "source_file", "vendor", "invoice_number", "invoice_date", "total", "currency",
                  "flag_types", "flagged_fields", "reasons", "related_file"]
FLAG_COLUMNS = ["source_file", "flag_type", "fields", "priority", "reason", "related_file"]
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
STATUS_FIELDS = ["vendor", "invoice_number", "invoice_date", "currency", "subtotal", "tax", "total"]


def _fmt(value) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return str(value)


def _write(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def invoice_row(rec: InvoiceRecord) -> dict:
    return {
        "source_file": rec.source_file, "source_type": rec.source_type, "pages": rec.pages,
        "vendor": rec.vendor_name, "vendor_id": rec.vendor_id, "vendor_as_read": rec.vendor_raw,
        "invoice_number": rec.invoice_number, "invoice_date": rec.invoice_date, "currency": rec.currency,
        "currency_assumed": "" if rec.currency else rec.assumed_currency,
        "subtotal": _fmt(rec.subtotal), "discount": _fmt(rec.discount), "fees": _fmt(rec.fees),
        "tax": _fmt(rec.tax), "tax_rates": "+".join(f"{r.normalize():f}" for r in rec.tax_rates),
        "round_off": _fmt(rec.round_off), "total": _fmt(rec.total),
        "line_item_count": len(rec.line_items), "line_items_status": rec.line_items_status,
        "field_status": "; ".join(f"{f}={rec.status.get(f, 'missing')}" for f in STATUS_FIELDS),
        "checks_not_run": "; ".join(rec.notes),
        "extraction_notes": "; ".join(rec.extraction_notes),
        "needs_review": "yes" if rec.flags else "no",
        "flag_types": "|".join(sorted({f.flag_type for f in rec.flags})),
    }


def review_row(rec: InvoiceRecord) -> dict:
    flags = sorted(rec.flags, key=lambda f: PRIORITY_ORDER.get(f.priority, 3))
    fields = []
    for flag in flags:
        fields += [f for f in flag.fields if f not in fields]
    return {
        "priority": flags[0].priority, "source_file": rec.source_file, "vendor": rec.vendor_name,
        "invoice_number": rec.invoice_number, "invoice_date": rec.invoice_date, "total": _fmt(rec.total),
        "currency": rec.effective_currency, "flag_types": "|".join(dict.fromkeys(f.flag_type for f in flags)),
        "flagged_fields": "|".join(fields),
        "reasons": " | ".join(f"[{f.flag_type}] {f.reason}" for f in flags),
        "related_file": "|".join(dict.fromkeys(f.related_file for f in flags if f.related_file)),
    }


def export_all(records: list[InvoiceRecord], out_dir: str | Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    paths = {"invoices": out_dir / "invoices.csv", "line_items": out_dir / "line_items.csv",
             "review_queue": out_dir / "review_queue.csv", "flags": out_dir / "flags.csv"}
    _write(paths["invoices"], INVOICE_COLUMNS, [invoice_row(r) for r in records])
    _write(paths["line_items"], LINE_ITEM_COLUMNS, [
        {"source_file": r.source_file, "line_no": i.line_no, "description": i.description,
         "quantity": "" if i.quantity is None else f"{i.quantity.normalize():f}",
         "unit_price": _fmt(i.unit_price), "amount": _fmt(i.amount)}
        for r in records for i in r.line_items])
    flagged = [r for r in records if r.flags]
    flagged.sort(key=lambda r: (min(PRIORITY_ORDER.get(f.priority, 3) for f in r.flags), r.source_file))
    _write(paths["review_queue"], REVIEW_COLUMNS, [review_row(r) for r in flagged])
    # One row per flag (an invoice can have several): handy for filtering and for the evaluation.
    _write(paths["flags"], FLAG_COLUMNS, [
        {"source_file": r.source_file, "flag_type": f.flag_type, "fields": "|".join(f.fields),
         "priority": f.priority, "reason": f.reason, "related_file": f.related_file}
        for r in records for f in r.flags])
    return paths
