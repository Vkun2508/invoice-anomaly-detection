"""Words -> rows -> phrases, and "find the value next to this label".

Row: words at the same height on the page (one visual line, across the whole page width).
Phrase: words in a row that sit close together. A wide gap starts a new phrase, so
"Invoice No.: SE/2026/0042        Date: 14/03/2026" becomes two phrases.

Every vendor puts its labels in different places, so we never hard-code positions. We look for a
label and take the value written to its right, or just below it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from statistics import median

from .reader import Page, Word


@dataclass
class Phrase:
    words: list[Word]
    page: int

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @property
    def y0(self) -> float:
        return min(w.y0 for w in self.words)

    @property
    def y1(self) -> float:
        return max(w.y1 for w in self.words)

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return median(w.height for w in self.words)

    @property
    def conf(self) -> float:
        return min(w.conf for w in self.words)


@dataclass
class Row:
    page: int
    words: list[Word] = field(default_factory=list)
    phrases: list[Phrase] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "   ".join(p.text for p in self.phrases)

    @property
    def cy(self) -> float:
        return median(w.cy for w in self.words)

    @property
    def y0(self) -> float:
        return min(w.y0 for w in self.words)

    @property
    def y1(self) -> float:
        return max(w.y1 for w in self.words)

    @property
    def height(self) -> float:
        return median(w.height for w in self.words)


def build_rows(page: Page, gap_factor: float = 0.9, words: list[Word] | None = None) -> list[Row]:
    """Group a page's words into rows (top to bottom), then split each row into phrases."""
    rows: list[Row] = []
    for word in sorted(page.words if words is None else words, key=lambda w: (w.cy, w.x0)):
        # Join the row whose middle is closest, if it is within 0.6 of a word height.
        # (Words with descenders such as "Aug" sit a little lower than "06, 2026" on the same line;
        # separate lines are always at least 1.2 word heights apart.)
        best = None
        for row in rows[-4:]:                      # only recent rows can be on the same line
            tolerance = 0.6 * min(word.height, row.height)
            if abs(row.cy - word.cy) <= tolerance and (best is None or abs(row.cy - word.cy) < abs(best.cy - word.cy)):
                best = row
        if best is None:
            best = Row(page.number)
            rows.append(best)
        best.words.append(word)
    for row in rows:
        row.words.sort(key=lambda w: w.x0)
        threshold = gap_factor * row.height
        current = [row.words[0]]
        for prev, word in zip(row.words, row.words[1:]):
            if word.x0 - prev.x1 > threshold:
                row.phrases.append(Phrase(current, page.number))
                current = []
            current.append(word)
        row.phrases.append(Phrase(current, page.number))
    rows.sort(key=lambda r: r.cy)
    return rows


# ---------------------------------------------------------------- labels

def label_pattern(label: str) -> re.Pattern:
    """'invoice no' -> a regex that also matches 'Invoice No.:', 'INVOICE NO -', 'Invoice  No'."""
    tokens = [re.escape(t) for t in label.split()]
    body = r"[\s.:\-/]*".join(tokens)
    return re.compile(r"^\s*" + body + r"(?![a-z0-9])[\s.:#\-]*", re.IGNORECASE)


@dataclass
class LabelHit:
    field: str           # which field this label belongs to ("ignore" for labels we skip)
    label: str
    row: Row
    phrase_index: int
    remainder: str       # text in the same phrase after the label
    remainder_conf: float

    @property
    def phrase(self) -> Phrase:
        return self.row.phrases[self.phrase_index]


def match_label(text: str, labels: dict[str, list[str]]) -> tuple[str, str, re.Match] | None:
    """The longest label that the text starts with, as (field, label, match)."""
    best = None
    for field_name, options in labels.items():
        for label in options:
            m = label_pattern(label).match(text)
            if m and (best is None or len(label) > len(best[1])):
                best = (field_name, label, m)
    return best


def find_label_hits(rows: list[Row], labels: dict[str, list[str]]) -> list[LabelHit]:
    hits = []
    for row in rows:
        for i, phrase in enumerate(row.phrases):
            found = match_label(phrase.text, labels)
            if not found:
                continue
            field_name, label, m = found
            remainder = phrase.text[m.end():].strip()
            # Confidence of the words that make up the remainder.
            consumed, rest_words = 0, []
            for w in phrase.words:
                if consumed >= m.end():
                    rest_words.append(w)
                consumed += len(w.text) + 1
            conf = min((w.conf for w in rest_words), default=phrase.conf)
            hits.append(LabelHit(field_name, label, row, i, remainder, conf))
    return hits


def _has_alnum(text: str) -> bool:
    return any(ch.isalnum() for ch in text)


def value_candidates(hit: LabelHit, rows: list[Row], labels: dict[str, list[str]]) -> list[tuple[str, float]]:
    """Where the value could be, in order of preference, as (text, OCR confidence):
    1. the rest of the label's own phrase, 2. the next phrase to the right, 3. the phrase just below."""
    out = []
    if hit.remainder:
        out.append((hit.remainder, hit.remainder_conf))
    # Phrases with no letters or digits at all ("|", "/", "=") are box borders or specks read by OCR.
    right_phrases = [p for p in hit.row.phrases[hit.phrase_index + 1:] if _has_alnum(p.text)]
    if right_phrases and not match_label(right_phrases[0].text, labels):
        out.append((right_phrases[0].text, right_phrases[0].conf))
    # Below: the nearest phrase under the label (same column), within about three lines.
    # Another row may sit in between (e.g. a large vendor name beside a small label grid).
    label_phrase = hit.phrase
    max_drop = max(3 * hit.row.height, 36.0)          # a totals band can print values ~30 pt below
    for row in rows:
        if row.page != hit.row.page or not 0 < row.cy - hit.row.cy <= max_drop:
            continue
        under = [p for p in row.phrases
                 if p.x0 < label_phrase.x1 + 10 and p.x1 > label_phrase.x0 - 10 and _has_alnum(p.text)]
        if under:
            phrase = min(under, key=lambda p: abs(p.x0 - label_phrase.x0))
            if not match_label(phrase.text, labels):
                out.append((phrase.text, phrase.conf))
            break
    return out
