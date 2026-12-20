"""The four checks an accounts-payable reviewer cares about.

1. Missing / unreadable fields  - can we even process this invoice?
2. Duplicates                   - same vendor AND same invoice number as an earlier invoice
3. Arithmetic                   - do the numbers add up (allowing for rounding, discounts, fees)?
4. Unusually high amounts       - compared with this vendor's other invoices in the same currency

Every flag carries a plain-English reason with the real numbers, so a reviewer can act on it
without opening the code. When a check cannot run (a number is missing, too little history),
we record a note instead of guessing.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from statistics import median

from . import config
from .models import Flag, InvoiceRecord
from .normalize import format_money, invoice_number_key, round_money, vendor_key

FIELD_NAMES = {
    "vendor": "vendor name", "invoice_number": "invoice number", "invoice_date": "invoice date",
    "currency": "currency", "total": "total", "subtotal": "subtotal", "tax": "tax amount",
}
# How urgent a missing/unreadable field is. Without these three we cannot pay safely at all.
FIELD_PRIORITY = {"vendor": "high", "invoice_number": "high", "total": "high",
                  "invoice_date": "medium", "currency": "medium", "subtotal": "low", "tax": "low"}


def money(rec: InvoiceRecord, amount: Decimal | None) -> str:
    return format_money(amount, rec.effective_currency)


# ---------------------------------------------------------------- 1. missing / unreadable

def check_fields(rec: InvoiceRecord) -> None:
    for name in ["vendor", "invoice_number", "invoice_date", "currency", "total", "subtotal", "tax"]:
        status = rec.status.get(name, "missing")
        label = FIELD_NAMES[name]
        priority = FIELD_PRIORITY[name]
        if status == "missing":
            if name == "currency" and rec.assumed_currency:
                reason = (f"No currency is shown anywhere on the invoice. Assumed {rec.assumed_currency} "
                          f"from the vendor record; please confirm.")
            elif name in ("subtotal", "tax"):
                reason = f"No {label} found on the invoice, so the arithmetic can't be fully checked."
            elif name == "total":
                reason = "No total found on the invoice (no recognised total label)."
            else:
                reason = f"No {label} found on the invoice."
            rec.flags.append(Flag("missing_field", [name], reason, priority))
        elif status == "unreadable":
            raw = rec.raw.get(name, "")
            seen = f" (read as '{raw}')" if raw else ""
            if rec.raw.get(name + "_note"):
                reason = f"The {label} can't be read: {rec.raw[name + '_note']}. Please check the original."
            else:
                reason = f"The {label} label is there but its value can't be read{seen}."
            rec.flags.append(Flag("unreadable_field", [name], reason, priority))
        elif status == "low_confidence":
            conf = rec.confidence.get(name)
            rec.flags.append(Flag("unreadable_field", [name],
                                  f"The {label} was read as '{rec.raw.get(name, '')}' but the scan is unclear "
                                  f"there (OCR confidence {conf:.0f}%); please confirm.", priority))
        elif status == "ambiguous":
            rec.flags.append(Flag("ambiguous_field", [name],
                                  f"The {label} '{rec.raw.get(name, '')}' is ambiguous: "
                                  f"{rec.raw.get(name + '_note', 'day and month order unknown')}.", "medium"))
    if rec.vendor_raw and not rec.vendor_id:
        rec.flags.append(Flag("unknown_vendor", ["vendor"],
                              f"Vendor '{rec.vendor_raw}' is not in the vendor master; check it is an approved "
                              f"supplier before paying.", "high"))


# ---------------------------------------------------------------- 3. arithmetic

def check_arithmetic(rec: InvoiceRecord) -> None:
    problems: list[str] = []
    fields: set[str] = set()

    items = rec.line_items
    amounts = [i.amount for i in items]
    line_sum = sum((a for a in amounts if a is not None), Decimal("0"))
    sum_tolerance = max(config.LINE_TOLERANCE * len(amounts), config.MIN_SUM_TOLERANCE)

    def multiplies_out(item) -> bool:
        return abs(round_money(item.quantity * item.unit_price) - item.amount) <= config.LINE_TOLERANCE

    complete = [i for i in items if None not in (i.quantity, i.unit_price, i.amount)]
    every_line_ok = bool(items) and len(complete) == len(items) and all(multiplies_out(i) for i in complete)
    sum_ok = (rec.subtotal is not None and bool(amounts) and None not in amounts
              and abs(line_sum - rec.subtotal) <= sum_tolerance)

    # On a scan, a line that doesn't add up may just be an OCR misread (a rupee sign read as a digit,
    # a smudged quantity). So a line-level problem is only reported when the rest of the table
    # confirms the reading: a bad line only if the line amounts still add up to the subtotal, and a
    # bad line sum only if every line multiplies out. Text PDFs are always checked.
    scan = rec.source_type != "text_pdf"
    run_line_check = not scan or sum_ok
    run_sum_check = not scan or every_line_ok
    if scan and items and not (run_line_check or run_sum_check):
        rec.notes.append("line checks not run: the line items on this scan couldn't be confirmed (OCR)")

    # (1) each line: quantity x unit price = line amount
    for item in complete if run_line_check else []:
        if not multiplies_out(item):
            expected = round_money(item.quantity * item.unit_price)
            problems.append(f"Line {item.line_no} ({item.description[:40]}): {_qty(item.quantity)} x "
                            f"{money(rec, item.unit_price)} = {money(rec, expected)}, but the invoice says "
                            f"{money(rec, item.amount)}.")
            fields.add("line_items")

    # (2) the lines add up to the subtotal
    if rec.subtotal is not None and amounts and None not in amounts:
        if run_sum_check and not sum_ok:
            problems.append(f"The {len(amounts)} line amounts add up to {money(rec, line_sum)}, but the "
                            f"subtotal says {money(rec, rec.subtotal)} "
                            f"({_difference(rec, rec.subtotal - line_sum)}).")
            fields.add("subtotal")
    elif rec.subtotal is not None and not items:
        rec.notes.append("line-sum check not run: no line items extracted")

    # (3) subtotal - discount + fees + tax + round-off = total
    needed = {"subtotal": rec.subtotal, "tax": rec.tax, "total": rec.total}
    missing = [name for name, value in needed.items() if value is None]
    if missing:
        rec.notes.append(f"total check not run: missing {', '.join(missing)}")
    else:
        discount = rec.discount or Decimal("0")
        fees = rec.fees or Decimal("0")
        round_off = rec.round_off or Decimal("0")
        expected_total = rec.subtotal - discount + fees + rec.tax + round_off
        if abs(expected_total - rec.total) > config.TOTAL_TOLERANCE:
            steps = [f"Subtotal {money(rec, rec.subtotal)}"]
            if discount:
                steps.append(f"- discount {money(rec, discount)}")
            if fees:
                steps.append(f"+ fees {money(rec, fees)}")
            steps.append(f"+ tax {money(rec, rec.tax)}")
            if round_off:
                steps.append(f"+ round-off {money(rec, round_off)}")
            problems.append(f"{' '.join(steps)} = {money(rec, expected_total)}, but the invoice total says "
                            f"{money(rec, rec.total)} ({_difference(rec, rec.total - expected_total)}).")
            fields.add("total")

    # (4) tax = base x stated rate(s). Each tax part is rounded separately, so allow 0.02 per part.
    if rec.tax_rates and rec.tax is not None and rec.subtotal is not None:
        discount = rec.discount or Decimal("0")
        fees = rec.fees or Decimal("0")
        bases = [rec.subtotal - discount + fees, rec.subtotal - discount, rec.subtotal]
        tolerance = config.TAX_TOLERANCE_PER_PART * len(rec.tax_rates)

        def tax_on(base: Decimal) -> Decimal:
            return sum((round_money(base * rate / 100) for rate in rec.tax_rates), Decimal("0"))

        if not any(abs(tax_on(base) - rec.tax) <= tolerance for base in bases):
            rates = " + ".join(f"{_qty(r)}%" for r in rec.tax_rates)
            base = bases[0]
            problems.append(f"Tax at {rates} of {money(rec, base)} should be {money(rec, tax_on(base))}, but the "
                            f"invoice says {money(rec, rec.tax)}.")
            fields.add("tax")

    if problems:
        rec.flags.append(Flag("arithmetic", sorted(fields), " ".join(problems), "high"))


def _qty(value: Decimal) -> str:
    """10.00 -> '10', 2.50 -> '2.5'"""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _difference(rec: InvoiceRecord, diff: Decimal) -> str:
    return f"{money(rec, abs(diff))} {'more' if diff > 0 else 'less'}"


# ---------------------------------------------------------------- 2. duplicates

def record_vendor_key(rec: InvoiceRecord) -> str:
    return rec.vendor_id or vendor_key(rec.vendor_raw)


def duplicate_key(rec: InvoiceRecord) -> tuple[str, str] | None:
    """(vendor, invoice number) key, or None if either is unknown."""
    v, n = record_vendor_key(rec), invoice_number_key(rec.invoice_number)
    return (v, n) if v and n else None


def check_duplicates(records: list[InvoiceRecord]) -> None:
    groups: dict[tuple[str, str], list[InvoiceRecord]] = defaultdict(list)
    for rec in records:
        key = duplicate_key(rec)
        if key:
            groups[key].append(rec)
    for group in groups.values():
        if len(group) < 2:
            continue
        # The earliest invoice (by date, then file name) is treated as the original.
        group.sort(key=lambda r: (r.invoice_date or "9999-99-99", r.source_file))
        original = group[0]
        for copy in group[1:]:
            reason = (f"Same vendor ({copy.vendor_name or copy.vendor_raw}) and invoice number "
                      f"{copy.invoice_number} as {original.source_file}.")
            if copy.total is not None and original.total is not None:
                if copy.total == original.total:
                    reason += f" Totals match ({money(copy, copy.total)}), so this looks like a re-submission."
                else:
                    reason += (f" The totals differ ({money(copy, copy.total)} here vs "
                               f"{money(original, original.total)}); check which copy is correct.")
            else:
                reason += " The totals could not both be read, so compare them by hand."
            copy.flags.append(Flag("duplicate", ["vendor", "invoice_number"], reason, "high",
                                   related_file=original.source_file))


# ---------------------------------------------------------------- 4. unusually high amounts

def check_high_amounts(records: list[InvoiceRecord]) -> None:
    """Compare each total with the same vendor's other invoices in the same currency.

    We use the median (the middle value) because one huge invoice can't drag it around the way it
    drags an average. MAD (median absolute deviation) measures how spread out the vendor's totals
    usually are. A total is flagged only if it is more than 2x the median AND far outside that
    usual spread (robust z-score above 3.5), and only when there are at least 5 other invoices.
    """
    by_vendor_currency: dict[tuple[str, str], list[InvoiceRecord]] = defaultdict(list)
    for rec in records:
        if rec.total is not None and record_vendor_key(rec) and rec.effective_currency:
            by_vendor_currency[(record_vendor_key(rec), rec.effective_currency)].append(rec)

    for (_, currency), group in by_vendor_currency.items():
        for rec in group:
            my_key = duplicate_key(rec)
            others = [o.total for o in group
                      if o is not rec and (my_key is None or duplicate_key(o) != my_key)]
            if len(others) < config.HIGH_AMOUNT_MIN_HISTORY:
                rec.notes.append(f"high-amount check not run: only {len(others)} other {currency} invoices "
                                 f"from this vendor (need {config.HIGH_AMOUNT_MIN_HISTORY})")
                continue
            mid = median(others)
            mad = median(abs(x - mid) for x in others)
            ratio = rec.total / mid if mid > 0 else Decimal("0")
            if mad > 0:
                robust_z = Decimal("0.6745") * (rec.total - mid) / mad
            else:
                robust_z = Decimal("999") if rec.total > mid else Decimal("0")
            if ratio > config.HIGH_AMOUNT_MIN_RATIO and robust_z > config.HIGH_AMOUNT_MIN_Z:
                rec.flags.append(Flag(
                    "high_amount", ["total"],
                    f"Total {money(rec, rec.total)} is {ratio:.1f}x this vendor's typical {currency} invoice "
                    f"(median {money(rec, mid)} over {len(others)} other invoices; the highest of those is "
                    f"{money(rec, max(others))}).", "high"))


# ---------------------------------------------------------------- all together

def check_repairs(rec: InvoiceRecord) -> None:
    """Values corrected on a scan (see repair.py) always go to a person, at low priority."""
    if not rec.repairs:
        return
    parts = [f"{what} read as {money(rec, before)}, corrected to {money(rec, after)}"
             for what, before, after in rec.repairs]
    fields = sorted({what.split()[0] if not what.startswith("line") else "line_items" for what, _, _ in rec.repairs})
    rec.flags.append(Flag("ocr_repair", fields,
                          "OCR seems to have read the rupee sign as a digit: " + "; ".join(parts) +
                          ". The corrected values make the invoice add up; please confirm against the original.",
                          "low"))


def run_checks(records: list[InvoiceRecord]) -> list[InvoiceRecord]:
    for rec in records:
        check_fields(rec)
        check_repairs(rec)
        check_arithmetic(rec)
    check_duplicates(records)
    check_high_amounts(records)
    return records
