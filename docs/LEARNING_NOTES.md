# Learning notes

Plain-language notes on what this project does, why, and where each part lives in the code.
Read these before your presentation. The real numbers are in `reports/test/summary.md` and the
evaluation report; the **Results** section at the end summarises them.

---

## 1. The business problem

A company buys from suppliers, called **vendors**. Each vendor sends an **invoice**: "you owe us X".
The **accounts payable (AP)** team types every invoice into the accounts system, checks it, and approves
payment. Typing is slow, and three mistakes slip through:

- **Paying the same bill twice.** The vendor emails a PDF and later posts a paper copy that gets scanned.
- **Numbers that don't add up.** The items plus tax don't equal the total (a typo, or padding).
- **A bill far bigger than usual.** An extra zero, or fraud.

Our program does the typing and the first round of checks. **A human still decides**, but only for the
invoices we flag, and each flag says why in plain English.

## 2. What's on an invoice

```
SHARMA ELECTRICALS PVT LTD            ← vendor
                Invoice No: SE/2026/0042  ← invoice number
                Date: 14/03/2026          ← invoice date
Bill to: Nilgiri Fresh Foods Pvt Ltd  ← the BUYER (us), not the vendor
Description        Qty    Rate      Amount   ← line items
LED panel 40W       10    850.00   8,500.00
Copper wire 90m      2  1,250.00   2,500.00
                 Subtotal         11,000.00
                 Discount 5%        -550.00
                 Shipping            200.00
                 GST 18%           1,917.00   (18% of 10,650)
                 TOTAL (INR)    ₹ 12,567.00   ← currency + total
```

The brief asks for 7 fields (vendor, invoice number, date, currency, subtotal, tax, total) plus the line
items where the layout allows. Discounts and fees matter because the arithmetic check must include them.

## 3. Two kinds of file → `reader.py`, `ocr.py`

- **Text-based PDF** (made by software): real letters and their positions are inside.
  **PyMuPDF** (`import pymupdf`) reads every word and its box exactly, in milliseconds.
- **Scan or photo**: only pixels, even inside a PDF. **Tesseract OCR** guesses the words.
- **How the code tells them apart:** if PyMuPDF finds fewer than 20 characters on a page, the page is a
  picture: we render it at 300 DPI and OCR it.
- **OCR output:** every word, with a box and a **confidence** from 0 to 100.
- **Why OCR makes mistakes:** look-alike characters (0/O, 1/l, 5/S), the ₹ sign (often not recognised),
  blur, noise, stains and tilt.
- **Our clean-up before OCR** (`ocr.prepare`): greyscale → enlarge small images → **straighten** (a
  1.5° tilt moves the right end of a line down by a whole line, so the label and its value would no
  longer be "on the same line") → remove speckles → stretch the contrast.
- **The cache:** OCR results are saved in `data/cache/ocr/`, so only the first run is slow.

Both paths produce the same list of `Word(text, x0, y0, x1, y1, conf)` in points (A4 = 595 × 842), so
everything after this step works the same for text PDFs and scans.

## 4. Finding the fields → `layout.py`, `fields.py`, `line_items.py`

- **Rows and phrases.** Words at the same height form a **row**. Inside a row, a wide gap starts a new
  **phrase**, so `Invoice No.: SE/2026/0042      Date: 14/03/2026` is two phrases.
- **Labels, not positions.** Every vendor puts things in different places, so we never hard-code
  positions. We look for **labels** (all synonyms are listed in `config.FIELD_LABELS`) and take the value
  that comes **after the label in the same phrase**, else the **next phrase to the right**, else the
  phrase **just below**.
- **The longest label wins.** "Subtotal" beats "Total", "Total tax" beats "Total", and "Due date" (an
  ignored label) beats "Date".
- **Validation.** A value only counts if it looks right: an amount must parse as a number, a date must be
  a real date, and an invoice number must contain a digit.
- **Field status.** Every field gets a status: ok / missing (no label at all) / unreadable (label found,
  value not readable) / low_confidence (OCR unsure).
- **Vendor.** We match the page text against the **vendor master** (`data/vendors.csv`), the list of
  approved suppliers every AP team keeps, using fuzzy matching (Python's `difflib`), so OCR typos still
  match. The buyer's name is not in the vendor master, so it can't be mistaken for the vendor.
- **Total.** The bottom-most "total" label wins, because the grand total sits last.
- **Tax.** CGST + SGST are added up. The stated rate (e.g. 18%) is kept for the tax check.
- **Line items.** We find the header row by its column words (Description, Qty, Rate, Amount). Each
  word below goes into the column it sits under. A row of only words continues the previous description.
  Reading stops at "Subtotal". The table area is then excluded from the label search, so a "Total"
  column heading isn't mistaken for the invoice total.

### 4b. Extra safeguards for scans (added while tuning on the dev scans)

The first dev run showed scans at 82% against 94% for text PDFs. Each fix below came from a dev failure,
and each one follows the same idea: **only trust a scan reading when something else confirms it.**

| Problem seen on dev scans | Fix | Where |
|---|---|---|
| Tesseract's automatic layout mode garbled ruled tables; its "one block" mode read tables well but dropped some header fields | Run **both** modes on every scan: mode 3 for fields, mode 6 for the table, and each is the fallback for the other. Chosen by comparing six settings on dev. Erasing the table lines first was tried and made things worse, so it is off. | `ocr.py`, `config.OCR_PSM_*` |
| A label was found but its value was dropped (e.g. a date inside a ruled box) | **Zoom in:** crop just the box right of the label, then the box under it, and OCR that small crop on its own as one line | `fields._reread_near`, `ocr.read_box` |
| Box borders read as `|` or `/` and taken as values | Phrases with no letter or digit are never values | `layout.value_candidates` |
| The rupee sign ₹ read as an extra leading 2, 3 or 7 (`₹7,508.80` → `27,508.80`), or as `%` | `%` right before a number is treated as a currency sign. A leading 2/3/7 is dropped **only if the invoice then adds up** (qty × rate = amount, lines = subtotal, subtotal + tax = total at the printed tax rate). Every repair is written to the `extraction_notes` column. Text PDFs are never repaired. | `repair.py` |
| An unsure OCR amount (low confidence) that makes the invoice add up exactly | Confirmed by the arithmetic, so it doesn't need a human | `repair.confirm_by_arithmetic` |
| A misread table line looked like an arithmetic error | On scans, a line problem is only reported when the rest of the table confirms the reading (see section 6) | `checks.check_arithmetic` |
| The "Total" line in a coloured band wasn't read at all | On a scan with a subtotal or tax line but no readable total line, the total is "unreadable", not "missing": every invoice prints a total | `fields._fill_fields` |

**The honest weak spot of the repair:** someone who turns ₹9,585 into ₹39,585 by adding a leading 3 looks
exactly like the OCR misread. Planted errors in our data are never of that form, and a test proves a
normal wrong total stays wrong, but the report lists this as a limitation.

## 5. Normalising → `normalize.py`

| Field | Examples on invoices | Normalised |
|---|---|---|
| Date | 14/03/2026 · 03/14/2026 · 14 Mar 2026 · Mar 14, 2026 · 14.03.2026 | `2026-03-14` |
| Amount | 1,234.56 · 1.234,56 · ₹1,23,456.00 · (550.00) | `1234.56` · `1234.56` · `123456.00` · `-550.00` |
| Currency | ₹ · Rs. · INR · € · £ · $ | `INR` · `EUR` · `GBP` · `USD` |
| Invoice no. (matching key) | SE/2026/0042 · SE-2026-42 | `SE202642` |
| Vendor (matching key) | Sharma Electricals Pvt. Ltd. · SHARMA ELECTRICALS | `sharma electricals` |

- **Decimal point rule:** look at the **last** separator. If exactly 3 digits follow it, it separates
  thousands; otherwise it is the decimal point.
- **03/04/2026** could be 3 April or 4 March. The vendor master says whether the vendor writes the day
  first (DMY) or the month first (MDY).
- **Money uses `Decimal`, never float:** `0.1 + 0.2` is `0.30000000000000004` as a float.
- **Currency:** a written code wins over a symbol, because `$` is used by several countries. A symbol
  only counts when it sits right before a number, so OCR noise doesn't create currencies.

## 6. The checks → `checks.py`

| Check | Rule | Why this way |
|---|---|---|
| Missing / unreadable | A required field (vendor, invoice no., date, currency, total) not found or not readable. A missing subtotal or tax is low priority, but means "arithmetic can't be checked". | We can't safely pay without them. |
| Duplicate | Same vendor key **and** same invoice-number key as an earlier invoice (earlier = by date, then file name). Only the later copies are flagged. | Two vendors may both use number 1001. Formatting differences (SE/2026/0042 vs SE-2026-42) shouldn't hide a duplicate. |
| Arithmetic | (1) qty × price = line amount (±0.01) · (2) lines add up to the subtotal (±0.01 per line) · (3) subtotal − discount + fees + tax ± round-off = total (±0.05) · (4) tax = base × stated rate (±0.02 per tax part). A check only runs when its numbers are present; otherwise we note "not checked". | Each line and tax part is rounded to the paisa/cent separately, so tiny differences are normal. |
| High amount | Compare with the **same vendor in the same currency** (excluding this invoice and its duplicates). Needs **≥ 5** other invoices. Flag if total > 2× the median **and** robust z-score > 3.5. | Median: one big invoice can't drag it. MAD (median absolute deviation): the vendor's normal spread. Different currencies can't be compared. With too little history, "normal" is unknown. |

**Arithmetic on scans.** A line that doesn't add up on a scan may just be a misread digit. So a bad line is
reported only if the line amounts still add up to the subtotal (the amounts are then confirmed), and a bad
line sum only if every line multiplies out (the lines are then confirmed). Otherwise `checks_not_run`
says "line checks not run: the line items on this scan couldn't be confirmed (OCR)". The total and tax
checks don't use the table, so they always run.

**Robust z-score** = 0.6745 × (total − median) / MAD. It answers "how many 'normal spreads' above
typical is this?", in a way that a few outliers can't distort.

## 7. Outputs → `export.py`

- `invoices.csv`: one clean row per file, including every field's status, `checks_not_run` (which
  checks couldn't run, and why) and `extraction_notes` (second OCR reading used, re-read boxes, repairs).
- `line_items.csv`: one row per item.
- `review_queue.csv`: only the invoices a human must check, most urgent first, with the flagged fields
  and the reasons.
- `flags.csv`: one row per flag.

## 8. Data and honest testing → `scripts/01_generate_invoices.py`, `docs/DATASET_SPEC.md`

- **Synthetic invoices:** 9 fictional vendors, 6 layouts, 4 currencies, 5 date styles and 3 number
  styles, made with PyMuPDF. **Scans** are made by rendering a page to an image, then tilting it, blurring
  it, adding noise and JPEG compression.
- **Planted problems** (recorded in `data/truth/anomalies.csv`): duplicates (exact re-sends, re-scans,
  re-formatted numbers, a revised copy), altered amounts, unusually high totals, missing fields and
  coffee-stained values.
- **Decoys** must NOT be flagged:
  - the same invoice number at two vendors
  - a huge amount in a different currency
  - a vendor with too little history
  - all the correct invoices with discounts, fees and round-off
- **Dev vs test** is like practice papers vs the final exam:
  - The rules were tuned only on dev, then frozen with `git tag rules-frozen`, then the test set was run once.
  - Two vendors' layouts appear **only** in test, to see how the rules cope with layouts they were never tuned on.

## 9. Measuring → `scripts/02_evaluate.py`

- **Field accuracy:** the share of invoices with the right value, for each field. It is reported
  **separately for text PDFs and scans**, because they behave completely differently. When a field is
  truly absent, "missing" is the right answer.
- **Precision:** of the flags we raised, how many were real problems?
- **Recall:** of the real problems, how many did we catch?
- **Failure review:** every false alarm and every miss is listed in `reports/test/failure_cases.md`.

## Results

Full numbers: `reports/test/summary.md` and `reports/Evaluation_Report.pdf`.

| Held-out test set, frozen rules | Text PDFs | Scans |
|---|---|---|
| Fields right, layouts seen in tuning | 100% | 98% |
| Fields right, 2 layouts never seen | 71% | 61% |
| Fields right, all | 84% | 82% |

- **Planted problems:** 7 of 11 duplicates, arithmetic errors and high amounts caught, with 1 false alarm.
  All 6 missing or unreadable fields were caught. Both decoys were correctly not flagged.
- **What went wrong:** only the two unseen layouts, plus one ₹ misread:
  - a totals band whose values sit further below the labels than the rules looked
  - details in a sidebar beside the table
  - white text on a black sidebar (scans)
  - a spaced-out monospaced font (scans)

  The pipeline reported almost all of those fields as missing or unreadable instead of guessing, so they
  went to a person: many false alarms, but only 3 silent errors (two scan dates took the due date, and
  one ₹ was read as a 7).
- **After two general fixes made after the test run** (reported separately): 94% of fields right on test,
  text PDFs 100%.

**The lesson:** a held-out set with unseen layouts is what shows how a rule-based system really
generalises. Dev said 100%; the honest answer is "100% on layouts it knows, about 66% on new ones until
their labels are added".
