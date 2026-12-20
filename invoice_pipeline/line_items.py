"""Read the line-items table: description, quantity, unit price and amount for each row.

How it works, the same way for text PDFs and scans:
  1. Find the header row: a row with at least three known column headings
     (e.g. "Description", "Qty", "Rate", "Amount").
  2. Each heading's horizontal position defines a column. Every word in the rows below is put into
     the column it sits under.
  3. Keep reading rows until the totals start ("Subtotal", "Total", "Tax"...).
  4. A row with only words (no numbers) continues the previous item's description.
Tables that continue on page 2 repeat their header, so we simply do the same on every page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import config
from .layout import Row, match_label
from .models import LineItem
from .normalize import parse_amount, parse_number

NUMERIC_COLUMNS = ("quantity", "unit_price", "amount")


@dataclass
class TableRegion:
    page: int
    top: float       # top of the header row
    bottom: float    # bottom of the last item row
    left: float = 0.0       # left edge of the first column heading
    right: float = 1e9      # right edge of the last column heading


def _whole_heading(text: str) -> str | None:
    """The column name if `text` is exactly one table heading (a unit such as "(INR)" may follow)."""
    found = match_label(text, config.TABLE_HEADERS)
    if not found:
        return None
    rest = text[found[2].end():].strip()
    if rest and not re.fullmatch(r"\(?\s*[\w₹$€£.%]{0,5}\s*\)?", rest):
        return None
    return found[0]


def _split_headings(phrase) -> list[tuple[str, float, float]]:
    """Split a phrase into headings, longest first: "S.No Description" -> [skip, description].
    Returns [] unless every word belongs to a heading (so ordinary text is never a header)."""
    words, out, i = phrase.words, [], 0
    while i < len(words):
        for j in range(min(len(words), i + 3), i, -1):
            name = _whole_heading(" ".join(w.text for w in words[i:j]))
            if name:
                out.append((name, words[i].x0, words[j - 1].x1))
                i = j
                break
        else:
            return []
    return out


def _header_columns(row: Row) -> dict[str, tuple[float, float]] | None:
    """If this row is a table header, return {column: (x0, x1)}; otherwise None."""
    columns: dict[str, tuple[float, float]] = {}
    unknown = []
    for phrase in row.phrases:
        headings = _split_headings(phrase) if len(phrase.words) <= 6 else []
        if not headings and sum(ch.isalpha() for ch in phrase.text) >= 2:
            unknown.append(phrase)
        for name, x0, x1 in headings:
            key = name if name != "skip" else f"skip{len(columns)}"
            if key not in columns:
                columns[key] = (x0, x1)
    real = [c for c in columns if not c.startswith("skip")]
    if "description" in real and len(real) >= 3:
        # Headings we don't know ("VAT", "GST amount"...) still get their own column, so their
        # numbers aren't merged into a neighbouring column.
        for phrase in unknown:
            columns[f"skip{len(columns)}"] = (phrase.x0, phrase.x1)
        return columns
    return None


def _assign(row: Row, columns: dict[str, tuple[float, float]]) -> dict[str, list]:
    """Put each word of a row into the column whose heading is horizontally closest."""
    centres = sorted(((x0 + x1) / 2, name) for name, (x0, x1) in columns.items())
    cells: dict[str, list] = {name: [] for name in columns}
    for word in row.words:
        wx = (word.x0 + word.x1) / 2
        # Numbers are usually right-aligned under their heading, so also compare right edges.
        best = min(centres, key=lambda c: min(abs(wx - c[0]), abs(word.x1 - columns[c[1]][1])))
        cells[best[1]].append(word)
    return cells


def _is_totals_row(row: Row) -> bool:
    first = row.phrases[0].text
    found = match_label(first, config.FIELD_LABELS)
    return bool(found and found[0] in ("subtotal", "total", "tax", "total_tax", "discount", "fees", "round_off"))


def _find_header(rows: list[Row]) -> tuple[Row | None, dict | None]:
    for row in rows:
        columns = _header_columns(row)
        if columns:
            return row, columns
    return None, None


def extract_line_items(rows_by_page: list[list[Row]],
                       header_rows_by_page: list[list[Row]] | None = None) -> tuple[list[LineItem], list[TableRegion]]:
    """Read the line-item table(s). `header_rows_by_page` is a second reading of the same pages
    (scans), used only to find the header row when the main reading lost it."""
    items: list[LineItem] = []
    regions: list[TableRegion] = []
    for page_index, rows in enumerate(rows_by_page):
        header, columns = _find_header(rows)
        if header is None and header_rows_by_page:
            header, columns = _find_header(header_rows_by_page[page_index])
        if header is None:
            continue
        region = TableRegion(header.page, header.y0, header.y1,
                             min(x0 for x0, _ in columns.values()), max(x1 for _, x1 in columns.values()))
        last_y = header.y1
        for row in (r for r in rows if r.cy > header.y1):
            cells = _assign(row, columns)
            # "Subtotal", "Shipping"... end the table, unless the row has a quantity or a rate:
            # then it is an item called e.g. "Delivery charges".
            if _is_totals_row(row) and not (cells.get("quantity") or cells.get("unit_price")):
                break
            if items and row.y0 - last_y > 4 * row.height:     # a big gap: the table has ended
                break
            words = {name: " ".join(w.text for w in cells[name]) for name in cells}
            quantity = parse_number(words.get("quantity", "")) if words.get("quantity") else None
            unit_price = parse_amount(words.get("unit_price")) if words.get("unit_price") else None
            amount = parse_amount(words.get("amount")) if words.get("amount") else None
            description = re.sub(r"^\d{1,3}[.)]?\s+", "", words.get("description", "")).strip()
            if amount is not None and (quantity is not None or unit_price is not None):
                items.append(LineItem(len(items) + 1, description, quantity, unit_price, amount))
            elif description and not any(words.get(c) for c in NUMERIC_COLUMNS) and items:
                items[-1].description += " " + description          # wrapped description
            elif not description and amount is None:
                continue
            else:
                break                                                # not part of the table any more
            last_y = row.y1
        region.bottom = last_y
        regions.append(region)
    return items, regions
