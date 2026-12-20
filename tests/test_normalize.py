"""Checks for invoice_pipeline/normalize.py: dates, amounts, currency and matching keys."""

from decimal import Decimal

import pytest

from invoice_pipeline.normalize import (detect_currency, find_amounts, format_money, invoice_number_key,
                                        parse_amount, parse_date, parse_number, vendor_key)


@pytest.mark.parametrize("text, expected", [
    ("1,234.56", "1234.56"),          # US
    ("1.234,56", "1234.56"),          # European
    ("₹1,23,456.00", "123456.00"),    # Indian grouping with rupee sign
    ("Rs. 12,567.00", "12567.00"),
    ("$ 18,400.00", "18400.00"),
    ("€3.800,50", "3800.50"),
    ("12,567", "12567.00"),           # thousands separator, no decimals
    ("(550.00)", "-550.00"),          # accounting-style negative
    ("-550.00", "-550.00"),
    ("1,O45.00", "1045.00"),          # OCR read 0 as O
    ("850", "850.00"),
])
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "abc", "Total", None, "%"])
def test_parse_amount_rejects_non_numbers(text):
    assert parse_amount(text) is None


def test_parse_number_keeps_decimal_quantities():
    assert parse_number("2,5") == Decimal("2.5")
    assert parse_number("2.5") == Decimal("2.5")


def test_find_amounts_in_a_line():
    assert find_amounts("Discount (550.00)  Subtotal 11,000.00") == [Decimal("-550.00"), Decimal("11000.00")]


@pytest.mark.parametrize("text, order, iso", [
    ("Date: 14/03/2026", "DMY", "2026-03-14"),
    ("14-03-2026", "", "2026-03-14"),          # 14 can't be a month, so no ambiguity
    ("03/14/2026", "MDY", "2026-03-14"),
    ("14 Mar 2026", "", "2026-03-14"),
    ("Mar 14, 2026", "", "2026-03-14"),
    ("14 September 2026", "", "2026-09-14"),
    ("2026-03-14", "", "2026-03-14"),
    ("14.03.2026", "DMY", "2026-03-14"),
    ("03/04/2026", "DMY", "2026-04-03"),        # vendor writes day first
    ("03/04/2026", "MDY", "2026-03-04"),        # vendor writes month first
    ("2O26-03-14", "", "2026-03-14"),           # OCR read 0 as O
])
def test_parse_date(text, order, iso):
    result = parse_date(text, order)
    assert result.iso == iso and result.status == "ok"


def test_ambiguous_date_without_vendor_habit():
    result = parse_date("03/04/2026")
    assert result.status == "ambiguous"
    assert "03 Apr 2026" in result.note and "04 Mar 2026" in result.note


def test_unreadable_date():
    assert parse_date("31/31/2026").status == "unreadable"
    assert parse_date("").status == "unreadable"


@pytest.mark.parametrize("text, code", [
    ("TOTAL (INR) ₹ 12,567.00", "INR"), ("Rs. 450.00", "INR"), ("₹ 450", "INR"),
    ("€ 3.800,00", "EUR"), ("£1,900.00", "GBP"), ("$2,400.00", "USD"), ("Total USD 6,500.00", "USD"),
    ("Amount (INR)", "INR"), ("Total 12,567.00", ""),
])
def test_detect_currency(text, code):
    assert detect_currency(text) == code


def test_format_money():
    assert format_money(Decimal("123456.5"), "INR") == "₹1,23,456.50"
    assert format_money(Decimal("1234.5"), "USD") == "$1,234.50"
    assert format_money(Decimal("-550"), "EUR") == "-€550.00"
    assert format_money(None, "GBP") == "(unknown)"


def test_invoice_number_key_ignores_formatting():
    assert invoice_number_key("SE/2026/0042") == invoice_number_key("SE-2026-42") == "SE202642"
    assert invoice_number_key("QS-2026-O42") == invoice_number_key("QS-2026-042")   # OCR O vs 0
    assert invoice_number_key("GL00042") == "GL42"                                 # the L stays a letter
    assert invoice_number_key("1042") == "1042"
    assert invoice_number_key("") == ""


def test_vendor_key_ignores_company_suffixes():
    assert vendor_key("Sharma Electricals Pvt. Ltd.") == vendor_key("SHARMA ELECTRICALS") == "sharma electricals"
    assert vendor_key("Coastal Freight & Logistics") == vendor_key("Coastal Freight and Logistics")


def test_percent_before_number_is_a_misread_currency_sign():
    assert parse_number("%5,871.60") == Decimal("5871.60")
    assert parse_number("18%") is None


def test_most_frequent_currency_symbol_wins():
    assert detect_currency("€ 10 € 20 € 30 ₹ 5") == "EUR"
    assert detect_currency("US$ 10") == "USD"


def test_year_first_vendor_short_date():
    assert parse_date("26/03/14", "YMD").iso == "2026-03-14"
    assert parse_date("2026/03/14", "YMD").iso == "2026-03-14"
