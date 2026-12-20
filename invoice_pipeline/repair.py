"""Fix OCR misreads using the invoice's own arithmetic, and confirm unsure values the same way.

Why this exists: Tesseract's English model does not know the rupee sign. On scans it often reads
"₹7,508.80" as "27,508.80" or "77,508.80": the ₹ becomes an extra leading 2, 3 or 7.

An invoice contains its own checksums: qty x rate = amount, the lines add up to the subtotal, and
subtotal - discount + fees + tax = total. So on a scanned rupee invoice, when a number only adds up
after dropping a leading 2, 3 or 7, we drop it and note the repair.

Limits, stated honestly: a repair only happens when the invoice then adds up exactly, so a typical
altered amount (say +488.47) is never repaired away. But an alteration that is exactly a leading
2, 3 or 7 (₹9,585 changed to ₹39,585) looks the same as the OCR misread and would be "repaired".
So repairs only run on OCR'd rupee invoices, never on text PDFs, every repair is written to
`extraction_notes`, and every repaired invoice goes to the review queue as a low-priority
"ocr_repair" item quoting the value as read and as corrected.

Second job, confirm_by_arithmetic: if OCR was unsure about a money value (low confidence) but
the totals add up exactly with it, the value is confirmed and doesn't need a human.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import product

from . import config
from .models import InvoiceRecord
from .normalize import format_money, round_money

RUPEE_MISREADS = ("2", "3", "7")  # how Tesseract read ₹ on the dev scans
MONEY = ("subtotal", "tax", "total", "discount", "fees")
ZERO = Decimal("0")


def _without_rupee_misread(value: Decimal | None) -> Decimal | None:
    """27,508.80 -> 7,508.80 (only if the number starts with a likely ₹ misread)."""
    if value is None:
        return None
    text = f"{abs(value):.2f}"
    rest = text[1:]
    # The rest must be a real amount: "300.00" -> "00.00" is not a misread, it is three hundred.
    if len(text.split(".")[0]) >= 2 and text[0] in RUPEE_MISREADS and not rest.startswith("0"):
        fixed = Decimal(rest)
        return -fixed if value < 0 else fixed
    return None


def _options(value: Decimal | None) -> list[Decimal | None]:
    fixed = _without_rupee_misread(value)
    return [value] if fixed is None else [value, fixed]


def _total_ok(sub, discount, fees, tax, round_off, total) -> bool:
    expected = sub - (discount or ZERO) + (fees or ZERO) + tax + (round_off or ZERO)
    return abs(expected - total) <= config.TOTAL_TOLERANCE


def _tax_ok(rec: InvoiceRecord, sub, discount, fees, tax) -> bool:
    if not rec.tax_rates:
        return True
    tolerance = config.TAX_TOLERANCE_PER_PART * len(rec.tax_rates)
    for base in (sub - (discount or ZERO) + (fees or ZERO), sub - (discount or ZERO), sub):
        expected = sum((round_money(base * r / 100) for r in rec.tax_rates), ZERO)
        if abs(expected - tax) <= tolerance:
            return True
    return False


def _note(rec: InvoiceRecord, what: str, before: Decimal, after: Decimal) -> None:
    rec.extraction_notes.append(f"repaired OCR rupee misread in {what}: {before:.2f} -> {after:.2f}")
    rec.repairs.append((what, before, after))


def repair_rupee_misreads(rec: InvoiceRecord) -> None:
    """Scanned rupee invoices only. Each step changes a value only if the invoice then adds up."""
    if rec.source_type == "text_pdf" or rec.effective_currency != "INR":
        return
    _fix_each_line(rec)          # qty x rate = amount
    _fix_subtotal_from_lines(rec)  # the subtotal equals the line sum once its first digit is dropped
    _fix_totals(rec)             # subtotal, tax and total agree with each other and the tax rate
    _fix_one_line(rec)           # one line (and its rate) explains the gap to the final subtotal


def _complete_amounts(rec: InvoiceRecord) -> list[Decimal] | None:
    amounts = [i.amount for i in rec.line_items]
    return amounts if amounts and all(a is not None for a in amounts) else None


def _fix_each_line(rec: InvoiceRecord) -> None:
    for item in rec.line_items:
        if item.quantity is None or item.unit_price is None or item.amount is None:
            continue
        if round_money(item.quantity * item.unit_price) == item.amount:
            continue
        for price, amount in product(_options(item.unit_price), _options(item.amount)):
            if round_money(item.quantity * price) == amount:
                if price != item.unit_price:
                    _note(rec, f"line {item.line_no} rate", item.unit_price, price)
                if amount != item.amount:
                    _note(rec, f"line {item.line_no} amount", item.amount, amount)
                item.unit_price, item.amount = price, amount
                break


def _fix_subtotal_from_lines(rec: InvoiceRecord) -> None:
    amounts = _complete_amounts(rec)
    if rec.subtotal is None or amounts is None:
        return
    line_sum = sum(amounts, ZERO)
    if rec.subtotal != line_sum and _without_rupee_misread(rec.subtotal) == line_sum:
        _note(rec, "subtotal", rec.subtotal, line_sum)
        rec.subtotal = line_sum


def _fix_totals(rec: InvoiceRecord) -> None:
    """Try subtotal, tax and total with and without a dropped first digit (fewest changes first)."""
    if None in (rec.subtotal, rec.tax, rec.total):
        return
    if _total_ok(rec.subtotal, rec.discount, rec.fees, rec.tax, rec.round_off, rec.total) and \
            _tax_ok(rec, rec.subtotal, rec.discount, rec.fees, rec.tax):
        return
    combos = sorted(product(_options(rec.subtotal), _options(rec.tax), _options(rec.total)),
                    key=lambda c: (c[0] != rec.subtotal) + (c[1] != rec.tax) + (c[2] != rec.total))
    for sub, tax, total in combos:
        if _total_ok(sub, rec.discount, rec.fees, tax, rec.round_off, total) and \
                _tax_ok(rec, sub, rec.discount, rec.fees, tax):
            for name, new in (("subtotal", sub), ("tax", tax), ("total", total)):
                old = getattr(rec, name)
                if new != old:
                    _note(rec, name, old, new)
                    setattr(rec, name, new)
                    rec.status[name] = "ok"
            return


def _fix_one_line(rec: InvoiceRecord) -> None:
    """A line whose rate AND amount were misread the same way (quantity 1) still multiplies out, so
    only the subtotal reveals it: fix it if the lines then add up to the subtotal exactly."""
    amounts = _complete_amounts(rec)
    if rec.subtotal is None or amounts is None:
        return
    line_sum = sum(amounts, ZERO)
    if line_sum == rec.subtotal:
        return
    for item in rec.line_items:
        fixed = _without_rupee_misread(item.amount)
        if fixed is None or line_sum - item.amount + fixed != rec.subtotal:
            continue
        price = item.unit_price
        if item.quantity is not None and price is not None and round_money(item.quantity * price) != fixed:
            price = _without_rupee_misread(price)
            if price is None or round_money(item.quantity * price) != fixed:
                continue                          # the line wouldn't multiply out: leave it alone
        _note(rec, f"line {item.line_no} amount", item.amount, fixed)
        if price != item.unit_price:
            _note(rec, f"line {item.line_no} rate", item.unit_price, price)
        item.amount, item.unit_price = fixed, price
        return


def confirm_by_arithmetic(rec: InvoiceRecord) -> None:
    """Low-confidence money values that make the invoice add up exactly are confirmed."""
    if None in (rec.subtotal, rec.tax, rec.total):
        return
    if not (_total_ok(rec.subtotal, rec.discount, rec.fees, rec.tax, rec.round_off, rec.total)
            and _tax_ok(rec, rec.subtotal, rec.discount, rec.fees, rec.tax)):
        return
    for name in MONEY:
        if rec.status.get(name) == "low_confidence":
            rec.status[name] = "ok"
            rec.extraction_notes.append(f"{name} {format_money(getattr(rec, name), rec.effective_currency)} was unclear "
                             f"on the scan but is confirmed by the invoice's arithmetic")
