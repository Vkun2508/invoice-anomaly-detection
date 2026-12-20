"""Read an invoice file into pages of words with positions.

Two kinds of file:
  * a text-based PDF (made by software) has real letters inside. PyMuPDF reads every word and its
    exact position, perfectly and instantly.
  * a scan or photo is only pixels, even when it is wrapped in a PDF. Tesseract OCR has to guess
    the words (see ocr.py).
How we tell them apart: ask PyMuPDF for the page's text. Almost none means it is a picture.

Both paths produce the same thing, a list of Word objects in "points" (1/72 inch; an A4 page is
about 595 x 842 points), so one extractor works for both.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from PIL import Image

from . import config
from .ocr import ocr_image, prepare, read_box

A4_WIDTH_PT = 595.0


@dataclass
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float = 100.0     # OCR confidence; 100 for words from a real text layer

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Page:
    number: int             # 1-based
    width: float
    height: float
    source: str             # "text" (PDF text layer) or "ocr"
    words: list[Word] = field(default_factory=list)
    table_words: list[Word] | None = None   # OCR only: a second reading tuned for tables
    image: Image.Image | None = field(default=None, repr=False)   # OCR only: the page image
    _prepared: Image.Image | None = field(default=None, repr=False, init=False)

    @property
    def words_for_table(self) -> list[Word]:
        return self.table_words if self.table_words is not None else self.words

    def reread(self, x0: float, y0: float, x1: float, y1: float) -> tuple[str, float]:
        """OCR just this box (in points) again, on its own. Returns ("", 0) for text pages."""
        if self.image is None:
            return "", 0.0
        if self._prepared is None:
            self._prepared, _ = prepare(self.image)        # the same clean-up the page OCR used
        scale = self._prepared.width / self.width
        return read_box(self._prepared, (round(x0 * scale), round(y0 * scale), round(x1 * scale), round(y1 * scale)))


@dataclass
class Document:
    path: Path
    source_type: str        # text_pdf, scanned_pdf or image
    pages: list[Page] = field(default_factory=list)


def _file_hash(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def _ocr_page(image: Image.Image, page_no: int, page_width_pt: float, cache_key: str) -> Page:
    result = ocr_image(image, cache_key=cache_key)
    scale = page_width_pt / result["width"]               # pixels -> points

    def to_words(items: list[dict]) -> list[Word]:
        return [Word(w["text"], w["box"][0] * scale, w["box"][1] * scale, w["box"][2] * scale,
                     w["box"][3] * scale, w["conf"]) for w in items]

    return Page(page_no, page_width_pt, result["height"] * scale, "ocr",
                to_words(result["words"]), to_words(result["table_words"]), image)


def read_document(path: str | Path) -> Document:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in config.SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {path.name}")

    if ext != ".pdf":                                       # a photo or scanned image
        with Image.open(path) as img:
            img.load()
            page = _ocr_page(img.copy(), 1, A4_WIDTH_PT, f"{_file_hash(path)}|1")
        return Document(path, "image", [page])

    pages: list[Page] = []
    used_ocr = False
    file_hash = None
    with pymupdf.open(path) as pdf:
        for index, pdf_page in enumerate(pdf, start=1):
            raw_words = pdf_page.get_text("words")
            text_chars = sum(len(w[4]) for w in raw_words)
            if text_chars >= config.MIN_TEXT_CHARS:
                words = [Word(w[4], w[0], w[1], w[2], w[3]) for w in raw_words]
                pages.append(Page(index, pdf_page.rect.width, pdf_page.rect.height, "text", words))
                continue
            used_ocr = True                                 # no real text: OCR a rendered image
            file_hash = file_hash or _file_hash(path)
            pix = pdf_page.get_pixmap(dpi=config.OCR_DPI)
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            pages.append(_ocr_page(image, index, pdf_page.rect.width, f"{file_hash}|{index}"))
    return Document(path, "scanned_pdf" if used_ocr else "text_pdf", pages)
