"""Optical character recognition (OCR) for scanned pages and photos, using Tesseract.

Tesseract looks at an image and returns every word it sees, with a box (where it is) and a
confidence from 0 to 100 (how sure it is). Before OCR we clean the image up:
    greyscale -> enlarge small images -> straighten a slightly tilted scan -> stretch the contrast.
Straightening matters: on a page tilted by 1.5 degrees, the right end of a line sits about one
whole line lower than the left end, so a label and its value would no longer look like one line.

Results are cached on disk (data/cache/ocr/), so only the first run is slow.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from . import config

# LSTM engine. Page layout mode 3 (automatic) reads the header fields best; mode 6 (one block of
# text) reads table rows best. We run both: see config.OCR_PSM_FIELDS / OCR_PSM_TABLE.
_SETTINGS = "--oem 3 --psm {psm}"
_CACHE_VERSION = f"v4-p{config.OCR_PSM_FIELDS}-{config.OCR_PSM_TABLE}-lines{int(config.OCR_REMOVE_LINES)}"


def find_tesseract() -> str | None:
    """Path to the Tesseract program: TESSERACT_CMD, then PATH, then the default Windows folder."""
    from_env = os.environ.get("TESSERACT_CMD")
    if from_env and Path(from_env).exists():
        return from_env
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    for candidate in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                      r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                      os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")):
        if Path(candidate).exists():
            return candidate
    return None


def _pytesseract():
    import pytesseract
    path = find_tesseract()
    if path is None:
        raise RuntimeError("Tesseract OCR is not installed or not found. See README, 'Install Tesseract'.")
    pytesseract.pytesseract.tesseract_cmd = path
    return pytesseract


def estimate_skew(image: Image.Image, max_angle: float = 3.0, step: float = 0.1) -> float:
    """Find the small rotation that makes text lines horizontal (projection-profile method).

    Idea: when lines are perfectly horizontal, each pixel row is either full of ink (text) or empty
    (gap between lines), so the row sums vary a lot. We try angles and keep the one with the most
    variation. Done on a shrunken copy so it is quick.
    """
    small = image.convert("L")
    scale = 800 / max(small.width, 1)
    if scale < 1:
        small = small.resize((int(small.width * scale), int(small.height * scale)))
    ink = np.asarray(small) < 160                           # True where there is dark ink
    ink_img = Image.fromarray((ink * 255).astype("uint8"))
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-max_angle, max_angle + step / 2, step):
        rotated = np.asarray(ink_img.rotate(float(angle), resample=Image.Resampling.NEAREST, fillcolor=0))
        score = float(np.var(rotated.sum(axis=1)))
        if score > best_score:
            best_angle, best_score = float(angle), score
    return round(best_angle, 2)


def _runs(mask: np.ndarray, length: int, axis: int) -> np.ndarray:
    """True for pixels that belong to an unbroken run of at least `length` True pixels along `axis`."""
    m = np.moveaxis(mask, axis, -1).astype(np.int32)
    cs = np.cumsum(np.pad(m, [(0, 0), (1, 0)]), axis=-1)
    full = (cs[:, length:] - cs[:, :-length]) == length          # windows that are completely dark
    starts = np.pad(full, [(0, 0), (0, length - 1)]).astype(np.int32)
    cs2 = np.cumsum(np.pad(starts, [(0, 0), (1, 0)]), axis=-1)
    covered = (cs2[:, length:] - cs2[:, :-length]) > 0          # inside any full window
    covered = np.pad(covered, [(0, 0), (length - 1, 0)])[:, : m.shape[-1]]
    return np.moveaxis(covered, -1, axis)


def remove_lines(grey: Image.Image, max_thickness: int = 6) -> Image.Image:
    """Erase thin, long horizontal and vertical lines (table rules, boxes), which confuse Tesseract's
    page layout analysis.

    Only THIN lines are erased: a long dark run that is also thick (a filled header bar with white
    text, or a tall letter in a big heading) is left alone, so no text is lost.
    """
    arr = np.asarray(grey).copy()
    dark = arr < 140
    horizontal = _runs(dark, grey.width // 8, axis=1)               # at least 1/8 of the page wide
    horizontal &= ~_runs(horizontal, max_thickness + 1, axis=0)     # ... and thin
    vertical = _runs(dark, grey.width // 12, axis=0)                # taller than any letter
    vertical &= ~_runs(vertical, max_thickness + 1, axis=1)
    arr[horizontal | vertical] = 255
    return Image.fromarray(arr)


def prepare(image: Image.Image) -> tuple[Image.Image, float]:
    """Clean a scan up for OCR. Returns the cleaned image and the rotation applied."""
    grey = image.convert("L")
    if grey.width < config.OCR_MIN_WIDTH_PX:
        factor = config.OCR_MIN_WIDTH_PX / grey.width
        grey = grey.resize((int(grey.width * factor), int(grey.height * factor)), Image.Resampling.LANCZOS)
    angle = estimate_skew(grey)
    if abs(angle) >= 0.1:
        grey = grey.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=255)
    grey = grey.filter(ImageFilter.MedianFilter(3))         # remove salt-and-pepper noise
    grey = ImageOps.autocontrast(grey, cutoff=1)            # dark text, white paper
    if config.OCR_REMOVE_LINES:
        grey = remove_lines(grey)                           # table rules confuse the layout analysis
    return grey, angle


def _words(pytesseract, image: Image.Image, psm: int) -> list[dict]:
    data = pytesseract.image_to_data(image, lang="eng", config=_SETTINGS.format(psm=psm),
                                     output_type=pytesseract.Output.DICT)
    words = []
    for i, text in enumerate(data["text"]):
        text = (text or "").strip()
        conf = float(data["conf"][i])
        if not text or conf < 0:
            continue
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append({"text": text, "box": [x, y, x + w, y + h], "conf": conf})
    return words


def ocr_image(image: Image.Image, cache_key: str | None = None) -> dict:
    """OCR one page image.

    Returns {"width", "height", "angle", "words", "table_words"}; each word is {text, box, conf}
    with the box in pixels of the prepared image. "words" come from layout mode OCR_PSM_FIELDS,
    "table_words" from OCR_PSM_TABLE.
    """
    cache_file = None
    if cache_key:
        config.OCR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(f"{_CACHE_VERSION}|{cache_key}".encode()).hexdigest()
        cache_file = config.OCR_CACHE_DIR / f"{digest}.json"
        if cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))

    prepared, angle = prepare(image)
    pytesseract = _pytesseract()
    words = _words(pytesseract, prepared, config.OCR_PSM_FIELDS)
    table_words = (words if config.OCR_PSM_TABLE == config.OCR_PSM_FIELDS
                   else _words(pytesseract, prepared, config.OCR_PSM_TABLE))
    result = {"width": prepared.width, "height": prepared.height, "angle": angle,
              "words": words, "table_words": table_words}
    if cache_file:                     # write then rename, so a half-written file is never read
        tmp = cache_file.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(result), encoding="utf-8")
        os.replace(tmp, cache_file)
    return result


def read_box(prepared: Image.Image, box: tuple[int, int, int, int]) -> tuple[str, float]:
    """OCR one small box of an already prepared page image as a single line of text.

    Used when a label was found but no value next to it: Tesseract's whole-page layout analysis
    sometimes drops a word inside a ruled box, while the same word read on its own comes out fine.
    Returns (text, lowest word confidence).
    """
    x0, y0, x1, y1 = box
    crop = prepared.crop((max(0, x0), max(0, y0), min(prepared.width, x1), min(prepared.height, y1)))
    if crop.width < 5 or crop.height < 5:
        return "", 0.0
    crop = ImageOps.expand(crop, border=20, fill=255)       # Tesseract reads better with a margin
    words = _words(_pytesseract(), crop, 7)                  # 7 = treat the image as one text line
    if not words:
        return "", 0.0
    return " ".join(w["text"] for w in words), min(w["conf"] for w in words)
