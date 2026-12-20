"""Turn messy invoice text into clean, comparable values.

Same meaning, many spellings -> one standard form:
    dates      "14/03/2026", "14 Mar 2026", "03/14/2026"  -> "2026-03-14"
    amounts    "1,234.56", "1.234,56", "₹1,23,456.00"     -> Decimal("1234.56"), Decimal("123456.00")
    currency   "₹", "Rs.", "INR"                           -> "INR"
    invoice no "SE/2026/0042", "SE-2026-42"                -> matching key "SE202642"

Money uses Decimal, not float: in Python 0.1 + 0.2 == 0.30000000000000004, and money must be exact.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")

# ---------------------------------------------------------------- amounts

# Letters OCR often reads instead of digits. Only applied to text that is otherwise a number.
_OCR_DIGIT_FIXES = str.maketrans({"O": "0", "o": "0", "D": "0", "I": "1", "l": "1", "|": "1",
                                   "S": "5", "s": "5", "B": "8", "Z": "2"})
_CURRENCY_TEXT = re.compile(r"(US\$|A\$|C\$|S\$|Rs\.?|INR|USD|EUR|GBP|[₹$€£])", re.IGNORECASE)


def round_money(value: Decimal) -> Decimal:
    """Round to 2 decimal places the way invoices do (0.005 -> 0.01, not banker's rounding)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_number(text: str | None) -> Decimal | None:
    """Read a number written in Indian, US or European style. Returns None if it isn't a number.

    The trick for the decimal point: look at the LAST separator ("." or ",").
    If exactly 3 digits follow it, it separates thousands (1,234 or 1.234 = one thousand ...).
    Otherwise it is the decimal point (1,234.56 / 1.234,56 / 2,5).
    """
    if text is None:
        return None
    s = _CURRENCY_TEXT.sub("", text).strip()
    s = re.sub(r"^%(?=\s?\d)", "", s)                 # "%5,871.60": OCR read a currency sign as %
    negative = False
    if s.startswith("(") and s.endswith(")"):        # accounting style: (550.00) means -550.00
        negative, s = True, s[1:-1].strip()
    if s[:1] in "-−–":
        negative, s = True, s[1:].strip()
    if s.endswith("-"):                               # "550.00-" style
        negative, s = True, s[:-1].strip()
    s = s.replace(" ", "").replace("'", "").replace("\u00a0", "")
    if not s or not re.search(r"\d", s):
        return None
    if re.fullmatch(r"[0-9OoDIl|SsBZ.,]+", s):        # a number with OCR letter mix-ups
        s = s.translate(_OCR_DIGIT_FIXES)
    if not re.fullmatch(r"[0-9.,]+", s):
        return None
    last_sep = max(s.rfind("."), s.rfind(","))
    if last_sep == -1:
        digits = s
    else:
        after = s[last_sep + 1:]
        before = s[:last_sep]
        if len(after) == 3 and before:                # thousands separator
            digits = s.replace(".", "").replace(",", "")
        else:                                         # decimal point
            digits = before.replace(".", "").replace(",", "") + "." + after
    try:
        value = Decimal(digits)
    except InvalidOperation:
        return None
    return -value if negative else value


def parse_amount(text: str | None) -> Decimal | None:
    """A money amount, rounded to cents."""
    value = parse_number(text)
    return None if value is None else round_money(value)


_AMOUNT_IN_TEXT = re.compile(
    r"\(?[-−–]?\s?(?:US\$|A\$|C\$|S\$|Rs\.?|INR|USD|EUR|GBP|[₹$€£])?\s?"
    r"\d[\dOoIlS]*(?:[.,]\d{2,3})*(?:[.,]\d{1,2})?\)?"
)


def find_amounts(text: str) -> list[Decimal]:
    """All money amounts that appear in a piece of text, left to right."""
    found = []
    for match in _AMOUNT_IN_TEXT.finditer(text):
        value = parse_amount(match.group().strip())
        if value is not None:
            found.append(value)
    return found


# ---------------------------------------------------------------- dates

_MONTHS = {name: i for i, names in enumerate(
    [("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",),
     ("jun", "june"), ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"),
     ("oct", "october"), ("nov", "november"), ("dec", "december")], start=1) for name in names}
_MONTH_WORD = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

_ISO = re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b")
_DAY_MONTHNAME_YEAR = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]+" + _MONTH_WORD + r"[\s\-/.,]+(\d{4})\b", re.I)
_MONTHNAME_DAY_YEAR = re.compile(r"\b" + _MONTH_WORD + r"[\s.]+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)
_NUMERIC = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b")
_SHORT_YMD = re.compile(r"\b(\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b")


@dataclass
class DateResult:
    iso: str          # "2026-03-14", or "" if no date could be read
    status: str       # ok, ambiguous (day/month order unknown) or unreadable
    raw: str          # the text the date was read from
    note: str = ""    # e.g. the two possible readings of an ambiguous date


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_date(text: str | None, date_order: str = "") -> DateResult:
    """Find a date in the text and return it in ISO form.

    date_order is the vendor's habit from the vendor master: "DMY", "MDY" or "YMD".
    It only matters when both the first and second numbers are 12 or less (03/04/2026).
    """
    if not text:
        return DateResult("", "unreadable", "")
    cleaned = re.sub(r"(?<=\d)[Oo](?=\d|\b)|(?<=\b)[Oo](?=\d)", "0", text)   # OCR: 2O26 -> 2026

    m = _ISO.search(cleaned)
    if m:
        d = _safe_date(int(m[1]), int(m[2]), int(m[3]))
        if d:
            return DateResult(d.isoformat(), "ok", m.group())
    m = _DAY_MONTHNAME_YEAR.search(cleaned)
    if m:
        d = _safe_date(int(m[3]), _MONTHS[m[2].lower()[:3]], int(m[1]))
        if d:
            return DateResult(d.isoformat(), "ok", m.group())
    m = _MONTHNAME_DAY_YEAR.search(cleaned)
    if m:
        d = _safe_date(int(m[3]), _MONTHS[m[1].lower()[:3]], int(m[2]))
        if d:
            return DateResult(d.isoformat(), "ok", m.group())
    if date_order == "YMD":                        # 26/03/14 from a year-first vendor = 2026-03-14
        m = _SHORT_YMD.search(cleaned)
        if m:
            d = _safe_date(2000 + int(m[1]), int(m[2]), int(m[3]))
            if d:
                return DateResult(d.isoformat(), "ok", m.group())

    m = _NUMERIC.search(cleaned)
    if m:
        a, b, year = int(m[1]), int(m[2]), int(m[3])
        if year < 100:
            year += 2000
        dmy, mdy = _safe_date(year, b, a), _safe_date(year, a, b)
        if dmy and not mdy:
            return DateResult(dmy.isoformat(), "ok", m.group())
        if mdy and not dmy:
            return DateResult(mdy.isoformat(), "ok", m.group())
        if dmy and mdy:
            if a == b or date_order == "DMY":
                return DateResult(dmy.isoformat(), "ok", m.group())
            if date_order == "MDY":
                return DateResult(mdy.isoformat(), "ok", m.group())
            return DateResult(dmy.isoformat(), "ambiguous", m.group(),
                              f"could be {dmy:%d %b %Y} or {mdy:%d %b %Y}")
    return DateResult("", "unreadable", text.strip())


# ---------------------------------------------------------------- currency

_CODES = ["INR", "USD", "EUR", "GBP", "AUD", "CAD", "SGD", "AED", "CHF", "JPY"]
_CODE_RE = re.compile(r"\b(" + "|".join(_CODES) + r")\b")
_SYMBOLS = [("US$", "USD"), ("A$", "AUD"), ("C$", "CAD"), ("S$", "SGD"),
            ("₹", "INR"), ("€", "EUR"), ("£", "GBP"), ("$", "USD")]
_RUPEES_WORD = re.compile(r"\bRs\.?(?=\s|\d|$)")


def detect_currency(text: str) -> str:
    """The ISO currency code shown in the text, or "" if none is shown.

    A written code (INR, USD...) wins over a symbol, because "$" alone is used by several countries.
    """
    codes = _CODE_RE.findall(text)
    if codes:
        return max(set(codes), key=codes.count)       # the most frequent code
    # Symbols: the most frequent wins (one stray OCR "₹" must not outvote three "€").
    counts: dict[str, int] = {"INR": len(_RUPEES_WORD.findall(text))}
    rest = text
    for symbol, code in _SYMBOLS:                  # longest first, so "US$" isn't also counted as "$"
        counts[code] = counts.get(code, 0) + rest.count(symbol)
        rest = rest.replace(symbol, " ")
    order = [code for _, code in _SYMBOLS]
    best = max(counts, key=lambda c: (counts[c], -order.index(c) if c in order else 0))
    return best if counts[best] else ""


CURRENCY_SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}


def format_money(amount: Decimal | None, currency: str = "") -> str:
    """Show an amount the way a reviewer expects: ₹1,23,456.00 for rupees, $1,234.56 otherwise."""
    if amount is None:
        return "(unknown)"
    sign = "-" if amount < 0 else ""
    whole, _, cents = f"{abs(round_money(amount)):.2f}".partition(".")
    if currency == "INR" and len(whole) > 3:           # Indian grouping: last 3 digits, then pairs
        head, tail = whole[:-3], whole[-3:]
        pairs = []
        while len(head) > 2:
            pairs.insert(0, head[-2:])
            head = head[:-2]
        if head:
            pairs.insert(0, head)
        whole = ",".join(pairs + [tail])
    else:
        whole = f"{int(whole):,}"
    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} " if currency else "")
    return f"{sign}{symbol}{whole}.{cents}"


# ---------------------------------------------------------------- matching keys

def invoice_number_key(number: str | None) -> str:
    """A key for comparing invoice numbers that ignores punctuation, spaces and leading zeros.

    "SE/2026/0042", "SE-2026-42" and "se 2026 042" all become "SE202642".
    An O or I/l next to a digit is treated as 0 or 1 (common OCR mix-ups).
    """
    if not number:
        return ""
    s = re.sub(r"[^0-9A-Za-z]", " ", number.upper())
    s = _fix_letters_in_digit_runs(s)
    parts = re.findall(r"[A-Z]+|\d+", s)
    return "".join((p.lstrip("0") or "0") if p.isdigit() else p for p in parts)


def _fix_letters_in_digit_runs(s: str) -> str:
    """Turn O -> 0 and I/L -> 1 only where the letter sits inside or at the edge of a digit run.

    "QS 2026 O42" -> "QS 2026 042", but "GL00042" keeps its L (a letter sits before it).
    """
    chars = list(s)
    for i, ch in enumerate(chars):
        if ch not in "OIL":
            continue
        before = chars[i - 1] if i > 0 else " "
        after = chars[i + 1] if i + 1 < len(chars) else " "
        edges_ok = (before.isdigit() or before == " ") and (after.isdigit() or after == " ")
        if edges_ok and (before.isdigit() or after.isdigit()):
            chars[i] = "0" if ch == "O" else "1"
    return "".join(chars)


_COMPANY_WORDS = {"pvt", "private", "ltd", "limited", "llc", "inc", "incorporated", "gmbh", "co",
                  "company", "corp", "corporation", "the", "and", "plc", "llp"}


def vendor_key(name: str | None) -> str:
    """A key for comparing vendor names: lower case, no punctuation, no Pvt/Ltd/Inc/GmbH."""
    if not name:
        return ""
    words = re.sub(r"[^0-9a-z]+", " ", name.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in _COMPANY_WORDS)
