"""Checks for the scan-only safety rules: rupee-misread repair, and line checks on scans.

The key promise: a repair only happens when the invoice's own arithmetic confirms it, so a real
(planted) error is never repaired away.
"""

from decimal import Decimal as D

from invoice_pipeline.checks import check_arithmetic
from invoice_pipeline.line_items import _split_headings
from invoice_pipeline.layout import Phrase
from invoice_pipeline.models import InvoiceRecord, LineItem
from invoice_pipeline.reader import Word
from invoice_pipeline.repair import confirm_by_arithmetic, repair_rupee_misreads


def scan(**fields):
    rec = InvoiceRecord(source_file="s.jpg", source_type="image", currency="INR",
                        status={"subtotal": "ok", "tax": "ok", "total": "ok"})
    for name, value in fields.items():
        setattr(rec, name, value)
    return rec


def lines():
    return [LineItem(1, "Tea", D("282"), D("61.26"), D("17275.32")),
            LineItem(2, "Staff", D("7"), D("838.80"), D("5871.60"))]


def test_rupee_read_as_leading_digit_is_repaired_when_the_totals_confirm_it():
    # True: 23,146.92 + 5% = 24,304.27. OCR read the rupee sign in front of the total as a "2".
    rec = scan(subtotal=D("23146.92"), tax=D("1157.35"), total=D("224304.27"), tax_rates=[D("5")],
               line_items=lines())
    repair_rupee_misreads(rec)
    assert rec.total == D("24304.27")
    assert any("total" in n for n in rec.extraction_notes)


def test_a_real_wrong_total_is_not_repaired_away():
    # Off by 488.47 (like a planted error): dropping a digit can't make it add up, so it stays.
    rec = scan(subtotal=D("23146.92"), tax=D("1157.35"), total=D("24792.74"), tax_rates=[D("5")],
               line_items=lines())
    repair_rupee_misreads(rec)
    assert rec.total == D("24792.74")
    check_arithmetic(rec)
    assert [f.flag_type for f in rec.flags] == ["arithmetic"]


def test_text_pdfs_are_never_repaired():
    rec = scan(subtotal=D("23146.92"), tax=D("1157.35"), total=D("224304.27"), tax_rates=[D("5")])
    rec.source_type = "text_pdf"
    repair_rupee_misreads(rec)
    assert rec.total == D("224304.27")


def test_line_with_rate_and_amount_misread_is_fixed_against_the_subtotal():
    items = lines() + [LineItem(3, "Biryani", D("1"), D("21452.90"), D("21452.90"))]  # true 1,452.90
    rec = scan(subtotal=D("24599.82"), line_items=items)
    repair_rupee_misreads(rec)
    assert (items[2].unit_price, items[2].amount) == (D("1452.90"), D("1452.90"))


def test_unsure_amount_is_confirmed_when_the_invoice_adds_up():
    rec = scan(subtotal=D("23146.92"), tax=D("1157.35"), total=D("24304.27"), tax_rates=[D("5")])
    rec.status["total"] = "low_confidence"
    confirm_by_arithmetic(rec)
    assert rec.status["total"] == "ok"


def test_scan_line_sum_not_checked_when_a_line_does_not_multiply_out():
    # Line 2 was misread (7 x 838.80 is not 9,871.60), so the line sum proves nothing: no flag, a note.
    items = [lines()[0], LineItem(2, "Staff", D("7"), D("838.80"), D("9871.60"))]
    rec = scan(subtotal=D("23146.92"), line_items=items)
    check_arithmetic(rec)
    assert rec.flags == []
    assert any("couldn't be confirmed" in n for n in rec.notes)


def test_scan_bad_line_is_reported_when_the_lines_still_add_up_to_the_subtotal():
    items = [lines()[0], LineItem(2, "Staff", D("7"), D("838.80"), D("6371.60"))]   # +500 on the invoice
    rec = scan(subtotal=D("23646.92"), line_items=items)
    check_arithmetic(rec)
    assert [f.flag_type for f in rec.flags] == ["arithmetic"]
    assert "Line 2" in rec.flags[0].reason


def _phrase(*texts):
    words, x = [], 40.0
    for t in texts:
        words.append(Word(t, x, 100, x + 8 * len(t), 110))
        x += 8 * len(t) + 4
    return Phrase(words, 1)


def test_merged_header_phrase_splits_into_headings():
    assert [name for name, _, _ in _split_headings(_phrase("S.No", "Description"))] == ["skip", "description"]
    assert [name for name, _, _ in _split_headings(_phrase("Unit", "Price"))] == ["unit_price"]
    assert _split_headings(_phrase("Copper", "Wire", "coil")) == []


# ---------------------------------------------------------------- fixes from the pre-freeze review

from invoice_pipeline.checks import check_repairs                      # noqa: E402
from invoice_pipeline.layout import build_rows                         # noqa: E402
from invoice_pipeline.line_items import extract_line_items             # noqa: E402
from invoice_pipeline.reader import Page                               # noqa: E402
from invoice_pipeline.repair import _without_rupee_misread            # noqa: E402


def test_round_amounts_are_never_treated_as_misreads():
    assert _without_rupee_misread(D("300.00")) is None                 # not "₹00.00"
    assert _without_rupee_misread(D("2000.00")) is None
    # a real line error (2 x 300 printed as 700) stays an error
    rec = scan(subtotal=D("700.00"), line_items=[LineItem(1, "Cable", D("2"), D("300.00"), D("700.00"))])
    repair_rupee_misreads(rec)
    assert rec.line_items[0].amount == D("700.00") and rec.repairs == []


def test_every_repair_goes_to_the_review_queue_at_low_priority():
    rec = scan(subtotal=D("23146.92"), tax=D("1157.35"), total=D("224304.27"), tax_rates=[D("5")])
    repair_rupee_misreads(rec)
    check_repairs(rec)
    assert [(f.flag_type, f.priority) for f in rec.flags] == [("ocr_repair", "low")]
    assert "₹2,24,304.27" in rec.flags[0].reason and "₹24,304.27" in rec.flags[0].reason


def _page(rows):
    """rows: list of [(text, x0)] at 20 pt spacing -> a text page."""
    words = []
    for i, row in enumerate(rows):
        y = 100 + 20 * i
        for text, x in row:
            words.append(Word(text, x, y, x + 6 * len(text), y + 10))
    return Page(1, 595, 842, "text", words)


def test_item_called_delivery_charges_does_not_end_the_table():
    page = _page([[("Description", 40), ("Qty", 300), ("Rate", 400), ("Amount", 500)],
                  [("Cable", 40), ("2", 310), ("300.00", 400), ("600.00", 500)],
                  [("Delivery", 40), ("charges", 95), ("1", 310), ("150.00", 400), ("150.00", 500)],
                  [("Subtotal", 300), ("750.00", 500)]])
    items, _ = extract_line_items([build_rows(page)])
    assert [i.amount for i in items] == [D("600.00"), D("150.00")]


def test_unknown_column_is_kept_apart():
    page = _page([[("Description", 40), ("Qty", 250), ("Rate", 330), ("VAT", 410), ("Amount", 500)],
                  [("Cable", 40), ("2", 260), ("5.00", 330), ("2.00", 410), ("12.00", 500)]])
    items, _ = extract_line_items([build_rows(page)])
    assert (items[0].unit_price, items[0].amount) == (D("5.00"), D("12.00"))
