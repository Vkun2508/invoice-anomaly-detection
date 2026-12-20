"""Checks for invoice_pipeline/checks.py: each anomaly rule, including the traps it must NOT fall into."""

from decimal import Decimal as D

from invoice_pipeline.checks import check_arithmetic, check_duplicates, check_fields, check_high_amounts
from invoice_pipeline.models import InvoiceRecord, LineItem

OK = {f: "ok" for f in ["vendor", "invoice_number", "invoice_date", "currency", "total", "subtotal", "tax"]}


def make(file="a.pdf", vendor="V01", number="SE/2026/0001", date="2026-03-14", total="12567.00",
         currency="INR", **money):
    rec = InvoiceRecord(source_file=file, vendor_id=vendor, vendor_name=vendor, invoice_number=number,
                        invoice_date=date, currency=currency, total=D(total) if total else None,
                        status=dict(OK))
    for name, value in money.items():
        setattr(rec, name, value)
    return rec


def types(rec):
    return [f.flag_type for f in rec.flags]


# ---------------------------------------------------------------- arithmetic

def lesson_invoice(**changes):
    """The worked example from the lesson: 11,000 - 5% + 200 shipping + 18% GST = 12,567."""
    rec = make(subtotal=D("11000.00"), discount=D("550.00"), fees=D("200.00"), tax=D("1917.00"),
               tax_rates=[D("18")],
               line_items=[LineItem(1, "LED panel 40W", D("10"), D("850.00"), D("8500.00")),
                           LineItem(2, "Copper wire 90m", D("2"), D("1250.00"), D("2500.00"))])
    for name, value in changes.items():
        setattr(rec, name, value)
    return rec


def test_correct_invoice_with_discount_and_fees_is_not_flagged():
    rec = lesson_invoice()
    check_arithmetic(rec)
    assert rec.flags == []


def test_altered_total_is_flagged_with_numbers_in_the_reason():
    rec = lesson_invoice(total=D("13567.00"))
    check_arithmetic(rec)
    assert types(rec) == ["arithmetic"]
    assert "₹12,567.00" in rec.flags[0].reason and "₹13,567.00" in rec.flags[0].reason


def test_line_amount_not_equal_qty_times_price_is_flagged():
    rec = lesson_invoice(line_items=[LineItem(1, "LED panel 40W", D("10"), D("850.00"), D("8950.00")),
                                     LineItem(2, "Copper wire 90m", D("2"), D("1250.00"), D("2050.00"))])
    check_arithmetic(rec)
    assert types(rec) == ["arithmetic"] and "Line 1" in rec.flags[0].reason


def test_lines_not_adding_up_to_subtotal_is_flagged():
    rec = lesson_invoice(line_items=[LineItem(1, "LED panel 40W", D("10"), D("850.00"), D("8500.00"))])
    check_arithmetic(rec)
    assert types(rec) == ["arithmetic"] and "subtotal" in rec.flags[0].fields


def test_round_off_and_split_tax_are_allowed():
    # 10,000.37 + CGST 9% 900.03 + SGST 9% 900.03 = 11,800.43; round-off -0.43 -> 11,800.00
    rec = make(subtotal=D("10000.37"), tax=D("1800.06"), round_off=D("-0.43"), total="11800.00",
               tax_rates=[D("9"), D("9")])
    check_arithmetic(rec)
    assert rec.flags == []


def test_one_paisa_rounding_difference_is_allowed():
    rec = make(subtotal=D("100.00"), tax=D("18.00"), total="118.01")
    check_arithmetic(rec)
    assert rec.flags == []


def test_missing_tax_means_total_check_is_skipped_not_flagged():
    rec = make(subtotal=D("11000.00"), tax=None, total="12980.00")
    check_arithmetic(rec)
    assert rec.flags == [] and any("total check not run" in n for n in rec.notes)


# ---------------------------------------------------------------- missing / unreadable

def test_missing_and_unreadable_fields_are_flagged():
    rec = make(subtotal=D("1"), tax=D("1"))
    rec.status.update(invoice_number="missing", total="unreadable")
    check_fields(rec)
    assert sorted(types(rec)) == ["missing_field", "unreadable_field"]


def test_missing_currency_mentions_the_assumed_currency():
    rec = make(currency="")
    rec.assumed_currency = "INR"
    rec.status["currency"] = "missing"
    check_fields(rec)
    assert types(rec) == ["missing_field"] and "Assumed INR" in rec.flags[0].reason


# ---------------------------------------------------------------- duplicates

def test_duplicate_needs_same_vendor_and_same_number():
    original = make("inv_0001.pdf", "V01", "SE/2026/0042")
    resend = make("inv_0077.jpg", "V01", "SE-2026-42")           # same invoice, number written differently
    other_vendor = make("inv_0003.pdf", "V06", "SE/2026/0042")   # same number, different vendor: fine
    check_duplicates([original, resend, other_vendor])
    assert types(original) == [] and types(other_vendor) == []
    assert types(resend) == ["duplicate"] and resend.flags[0].related_file == "inv_0001.pdf"
    assert "Totals match" in resend.flags[0].reason


def test_duplicate_with_different_total_says_so():
    a = make("inv_0001.pdf", total="1000.00")
    b = make("inv_0002.pdf", total="1500.00")
    check_duplicates([a, b])
    assert "totals differ" in b.flags[0].reason


# ---------------------------------------------------------------- high amounts

def history(n, currency="USD", vendor="V06", base=2400):
    return [make(f"h{i}.pdf", vendor, f"{1000 + i}", total=f"{base + 50 * i}.00", currency=currency)
            for i in range(n)]


def test_high_amount_is_flagged_with_a_plain_reason():
    big = make("big.pdf", "V06", "2000", total="18400.00", currency="USD")
    check_high_amounts(history(8) + [big])
    assert types(big) == ["high_amount"]
    assert "median" in big.flags[0].reason and "8 other invoices" in big.flags[0].reason


def test_normal_amounts_are_not_flagged():
    records = history(8)
    check_high_amounts(records)
    assert all(r.flags == [] for r in records)


def test_high_amount_needs_five_comparable_invoices():
    big = make("big.pdf", "V06", "2000", total="18400.00", currency="USD")
    check_high_amounts(history(4) + [big])
    assert types(big) == [] and any("not run" in n for n in big.notes)


def test_other_currency_is_not_compared():
    # A USD vendor's single INR invoice is numerically huge but must not be compared with dollars.
    inr = make("inr.pdf", "V06", "2001", total="210000.00", currency="INR")
    check_high_amounts(history(10) + [inr])
    assert types(inr) == []
