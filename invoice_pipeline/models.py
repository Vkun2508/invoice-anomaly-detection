"""The data shapes the pipeline passes around.

A dataclass is a class that mainly holds data: Python writes the __init__ for us.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

# The fields every invoice should have. A missing one is flagged for review.
REQUIRED_FIELDS = ["vendor", "invoice_number", "invoice_date", "currency", "total"]
# Money fields the arithmetic check needs. Discount, fees and round-off are optional lines.
MONEY_FIELDS = ["subtotal", "discount", "fees", "tax", "round_off", "total"]


@dataclass
class LineItem:
    line_no: int
    description: str
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None


@dataclass
class Flag:
    """One reason an invoice needs a human to look at it."""

    flag_type: str          # missing_field, unreadable_field, duplicate, arithmetic, high_amount, ...
    fields: list[str]       # which fields the flag is about
    reason: str             # plain-English explanation with the real numbers
    priority: str = "high"  # high, medium or low
    related_file: str = ""  # for duplicates: the earlier copy


@dataclass
class InvoiceRecord:
    """Everything we extracted from one invoice file."""

    source_file: str
    source_type: str = ""            # text_pdf, scanned_pdf or image
    pages: int = 0
    vendor_raw: str = ""             # the vendor name as read from the page
    vendor_id: str = ""              # matched vendor-master id, e.g. V01 ("" if unknown)
    vendor_name: str = ""            # vendor-master name (or the raw name if unknown)
    invoice_number: str = ""
    invoice_date: str = ""           # ISO, e.g. 2026-03-14
    currency: str = ""               # ISO code as printed, e.g. INR ("" if not printed)
    assumed_currency: str = ""       # vendor-master currency, used only when none is printed
    subtotal: Decimal | None = None
    discount: Decimal | None = None
    fees: Decimal | None = None
    tax: Decimal | None = None
    round_off: Decimal | None = None
    total: Decimal | None = None
    tax_rates: list[Decimal] = field(default_factory=list)   # stated rates, e.g. [9, 9] for CGST+SGST
    line_items: list[LineItem] = field(default_factory=list)
    line_items_status: str = ""      # "extracted" or "not extracted (layout)"
    raw: dict[str, str] = field(default_factory=dict)        # raw text per field
    status: dict[str, str] = field(default_factory=dict)     # ok / missing / unreadable / low_confidence / ambiguous
    confidence: dict[str, float] = field(default_factory=dict)  # OCR confidence 0-100 per field
    notes: list[str] = field(default_factory=list)            # checks that could not run, and why
    extraction_notes: list[str] = field(default_factory=list) # how a value was read: second reading, repairs
    repairs: list[tuple] = field(default_factory=list)        # (what, value as read, corrected value)
    flags: list[Flag] = field(default_factory=list)

    @property
    def effective_currency(self) -> str:
        """The printed currency, or the vendor's usual one if none is printed."""
        return self.currency or self.assumed_currency
