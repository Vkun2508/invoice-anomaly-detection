## Summary

The pipeline reads invoice PDFs and scans, extracts the vendor, invoice number, date, currency, subtotal,
tax, total and line items, and sends invoices with problems to a review queue. Each flag carries a
plain-English reason. It was tuned on 73 development invoices. The rules were then frozen with a git tag,
and the pipeline ran **once** on 61 held-out test invoices. Two of the six test layouts had never been
seen during tuning.

| Held-out test set (frozen rules) | Text PDFs (32) | Scans (29) |
|---|---|---|
| All seven fields right, field by field | **84%** | **82%** |
| ... on the 4 layouts seen in tuning (15 + 17 invoices) | 100% | 98% |
| ... on the 2 layouts never seen (17 + 12 invoices) | 71% | 61% |
| Planted problems caught (duplicates, arithmetic, high amounts) | 7 of 11 | |
| Missing / unreadable fields caught | 6 of 6 | |
| Decoys correctly *not* flagged | 2 of 2 | |

*The seen/unseen split by file type is computed from the frozen outputs (`reports/test/frozen_outputs/`) with the
scorer's own matching rules; section 3 gives the standard groups.*

**The short version:** on layouts it was tuned for, the pipeline is close to perfect, on text PDFs and scans
alike. On two unfamiliar layouts it misses fields. Nearly every miss (68 of the 71 wrong values in the seven
main fields) is reported as "missing" or "unreadable" rather than read wrongly, so it mostly causes false
alarms in the review queue, not silent errors; the other 3 are described in section 5. Two general fixes
made after the test run (section 7, reported separately) raise test accuracy from 83% to 94%. They are
reported but are not the official result.

## 1. Data

All invoices are synthetic, made by `scripts/01_generate_invoices.py` (fixed seed, so every run makes the
same files). Real invoices contain private company data and have no answer key; synthetic ones let us know
every true value and every planted problem.

- **9 fictional vendors** in **6 layouts** (A to F), **4 currencies** (INR, USD, EUR, GBP), 5 date styles and
  Indian, US and European number formats. The vendors also differ in their tax styles: GST, CGST + SGST,
  IGST, VAT, US sales tax and none.
- **Formats:**
  - **Text PDFs** (53%) carry a real text layer.
  - **Scans** (47%) are pages rendered to images, then tilted, blurred, given noise and JPEG artefacts, and
    saved as JPG/PNG or as image-only PDFs.
- **Planted problems:**
  - duplicates: exact re-sends, re-scans of a PDF, a re-typed number ("SE/2026/0041" vs "SE-2026-41") and a
    revised copy
  - altered amounts: wrong total, wrong line amount, wrong subtotal
  - unusually high totals (4 to 10 times the vendor's usual amount)
  - missing fields
  - coffee stains over a value
- **Decoys** that must not be flagged: the same invoice number at two different vendors, a large invoice in a
  different currency, a vendor with too little history, and correct invoices with discounts, fees and
  round-off.

| Split | Invoices | Text PDF | Scanned PDF | Image | Duplicates | Arithmetic | High amount | Missing | Unreadable | Decoys |
|---|---|---|---|---|---|---|---|---|---|---|
| Dev (tuning) | 73 | 39 | 17 | 17 | 8 | 6 | 3 | 6 | 2 | 2 |
| Test (held out) | 61 | 32 | 16 | 13 | 4 | 4 | 3 | 4 | 2 | 2 |

Layouts D (Coastal Freight, V04) and F (Wexcombe Print, V08) appear **only in the test set**, to measure how
the rules cope with layouts they were never tuned on.

**Verifying the answer key.** The generator writes the answer key, so a generator bug would make every score
wrong. The test key was therefore checked against the documents themselves:

- **All 32 test text PDFs:** checked against their own text layer by `scripts/04_verify_answer_key.py`. That's
  160 values (invoice number, printed date, subtotal, tax, total), and all 160 agree. Two split taxes were
  confirmed as CGST + SGST halves.
- **12 test scans, covering all six layouts:** compared with the key by eye, 72 values, all agreeing. This
  check was done by the AI coding assistant used on the project.
- **10 more scans:** checked by hand by the project author, 60 values, all agreeing (`docs/SPOT_CHECK.md`).

In all, 54 of the 61 test invoices were checked against the documents. Every check is recorded in `data/truth/verified.csv`.

## 2. Method

| Step | How |
|---|---|
| Read | PyMuPDF reads the text layer. A page with under 20 characters of text is rendered at 300 DPI, cleaned up (greyscale, deskew, median filter, contrast) and read by Tesseract 5 twice: layout mode 3 suits header fields, mode 6 suits tables. |
| Extract | Words → rows → phrases. Find labels (synonyms in `config.py`). Take the value after the label, to its right, or below it in the same column. The longest label wins ("Subtotal" beats "Total"). The vendor is fuzzy-matched against the vendor master. Line items come from the table found by its column headings. |
| Normalise | Dates → ISO, using the vendor's day/month order. Amounts → exact `Decimal` (the last separator followed by exactly 3 digits marks thousands). Currency → ISO code. Matching keys for invoice numbers and vendor names. |
| Scan safeguards | When a label's value is missing, the box next to or under the label is re-read on its own. A ₹ sign misread as a leading 2, 3 or 7 is repaired **only if the invoice then adds up**. Every repair is logged and sent to the queue at low priority. |
| Check | Missing/unreadable fields · duplicates (same vendor **and** invoice-number key) · arithmetic (qty × rate, lines vs subtotal, subtotal − discount + fees + tax ± round-off vs total, tax vs rate; small rounding tolerances) · high amount (> 2× the vendor's median in the same currency **and** robust z > 3.5, only with ≥ 5 other invoices). |
| Export | `invoices.csv`, `line_items.csv`, `review_queue.csv` (priority, file, flagged fields, reasons, related file), `flags.csv`. |

**Process.** All rules were tuned on dev only. A blind code review by a second model before the freeze found
two blockers and ten other issues. Both blockers and most of the rest were fixed; the others are listed under
limitations. The rules were then frozen (`git tag rules-frozen`) and the
test set was scored once. The pipeline processes dev and test in one batch, as an AP team would, so the
duplicate and high-amount checks see all invoices received; only the scoring is split.

## 3. Extraction accuracy (held-out test set, frozen rules)

Share of invoices where the normalised value equals the answer key. Amounts must match to the cent, dates
in ISO form, the invoice number by its matching key, and the vendor by its master ID. When a field is truly
absent or stained, "missing"/"unreadable" counts as correct.

| Group | n | Vendor | Invoice no. | Date | Currency | Subtotal | Tax | Total | All |
|---|---|---|---|---|---|---|---|---|---|
| **Text PDF** | 32 | 100% | 100% | 75% | 100% | 72% | 72% | 72% | **84%** |
| **Scan** | 29 | 100% | 79% | 66% | 100% | 76% | 76% | 79% | **82%** |
| Scanned PDF | 16 | 100% | 75% | 50% | 100% | 81% | 75% | 81% | 80% |
| Image (JPG/PNG) | 13 | 100% | 85% | 85% | 100% | 69% | 77% | 77% | 85% |
| Seen layouts | 32 | 100% | 100% | 91% | 100% | 100% | 100% | 100% | 99% |
| **Unseen layouts** | 29 | 100% | 79% | 48% | 100% | 45% | 45% | 48% | **66%** |
| All | 61 | 100% | 90% | 70% | 100% | 74% | 74% | 75% | 83% |

![Field accuracy, text PDFs vs scans](test/figures/accuracy_by_field.png)
*Test set, frozen rules. Percentages are shown only for the bars below 100%; every value is in the table above.*

- **Invoice number:** exact characters (not just the key) for 53 of 59 = 90%.
- **Other money fields:** discount, fees and round-off are right on 100%, 90% and 100% of invoices.
- **Line items:** the number of lines is right on 75% of text PDFs and 48% of scans; all three numbers are
  right on 80% and 57% of lines.

On dev, where the rules were tuned, every field scored 100% for both text PDFs and scans (`reports/dev/`).

## 4. Anomaly flags (held-out test set, frozen rules)

| Flag type | Caught | False alarms | Missed | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Duplicate | 3 | 0 | 1 | 100% | 75% | 86% |
| Arithmetic | 2 | 0 | 2 | 100% | 50% | 67% |
| High amount | 2 | 1 | 1 | 67% | 67% | 67% |
| Missing field | 4 | 18 | 0 | 18% | 100% | 31% |
| Unreadable field | 1 | 51 | 1 | 2% | 50% | 4% |
| Missing *or* unreadable | 6 | 68 | 0 | 8% | 100% | 15% |

- **Decoys:** both test decoys were correctly not flagged: the same number at two vendors, and a large
  invoice in a different currency.
- **Review load:** 17 of the 40 clean test invoices (42%) still went to the review queue, all of them on the
  two unseen layouts, because of fields the pipeline couldn't find there.
- **Check coverage:** the total and tax check could run on 72% of text PDFs and 69% of scans. The line checks
  could run on 75% and 55%. The high-amount check could run on 98% of invoices.

## 5. False alarms and misses, by type

Every case is listed in `reports/test/failure_cases.md`.

| Type | Outcome | Count | Cause |
|---|---|---|---|
| Unreadable field | false alarm | 35 on text PDFs | **Layout F's totals band** (example 1): the labels sit in a row with the values about 29 pt below, beyond the 27 pt "look below" reach. The subtotal, tax and total were found as labels but read as "unreadable" on all 9 layout F text PDFs (27 cases), plus the invoice date on all 8 layout D text PDFs, whose details sit in a sidebar (example 2). |
| Unreadable / missing field | false alarm | 34 on scans | **Layout D's scans** print the invoice details as white text on a black sidebar (example 3), and **layout F's scans** use a spaced-out monospaced font that splits "Invoice Number" and "VAT Reg." into separate words (example 4). Labels or values are lost, so the fields come out missing or unreadable. |
| Arithmetic | missed ×2 | 2 | Both on layout F text PDFs: the totals band wasn't read, so the arithmetic check couldn't run. The note "total check not run: missing subtotal, tax, total" was recorded, but nothing was flagged. |
| High amount | missed ×1 | 1 | Same cause: the total of a layout F invoice wasn't read, so it couldn't be compared. |
| High amount | false alarm ×1 | 1 | A layout D scan where OCR read **₹92,256.95 as 7,92,256.95** (the ₹ sign read as a 7). The ₹ repair needs the invoice's own arithmetic to confirm a change. This invoice deliberately leaves out the tax line, so the repair couldn't confirm it, and the inflated total looked 6.8× the vendor's usual amount. |
| Duplicate | missed ×1 | 1 | A layout D re-scan: its invoice number sits in the white-on-black sidebar and wasn't read, so the copy couldn't be matched to the original. |
| Unreadable field | missed ×1 | 1 | A stain over a layout F scan's invoice number was reported as "missing" rather than "unreadable": the label itself wasn't recognised. The field still went to review, so the combined metric counts it as caught. |

**Pattern.** Every error traces to the two unseen layouts. When the pipeline can't find a value, it usually
says so instead of guessing: 68 of the 71 wrong values in the seven main fields were reported as missing or
unreadable. That's why precision for missing/unreadable fields is low (false alarms) while recall is 100%.

**Silent errors.** Three values were read wrongly with no warning, all on layout D scans. Two invoice dates
took the due date printed below them in the sidebar, and one total had its ₹ read as a 7. All three
invoices still reached the review queue (the misread total as the high-amount false alarm, the two dates
because of other flags), but the wrong dates themselves weren't pointed out. Six optional fee amounts were
also not found, five of them on layout F, where the totals band wasn't read. After the post-freeze fixes,
the three silent errors and one missed fee remain.

## 6. Failure examples

**Example 1: totals printed as a band (layout F, text PDF).** The labels are on one row and the values about
29 pt lower. The "look below" rule stopped at 27 pt, so the subtotal, tax and total came out as
"unreadable".

![Layout F totals band](figures/fail_totals_band.png)

**Example 2: invoice details in a sidebar next to the table (layout D, text PDF).** The date "2026-02-13"
sits on the same line as the table's column headings. The rule "leave the table out of the label search"
removed whole rows, and the date was removed with them.

![Layout D sidebar](figures/fail_sidebar.png)

**Example 3: white text on a black panel (layout D, scan).** Tesseract is trained on dark text on light
paper: only 1 of the 7 layout D scans had its invoice date read correctly (4 were missed and 2 took the due date instead), and the invoice number was missed on 2 of the 6 that have one. The ₹ in "₹92,256.95" was also read as a
7. Without a tax line to cross-check, the repair couldn't confirm the correction, which caused the one
high-amount false alarm.

![Layout D scan, inverted sidebar](figures/fail_inverted_sidebar.png)

**Example 4: a spaced-out monospaced font (layout F, scan).** OCR leaves wide gaps between the words, so
"Invoice Number" becomes two separate phrases. "Invoice" alone matches the ignore list (as in "TAX
INVOICE"), so the invoice number label wasn't found on any of the 5 layout F scans.

![Layout F scan, monospaced labels](figures/fail_monospace_labels.png)

**Example 5: a shaded table header on a ruled table (layout A, scans).** Both OCR readings garble the grey
header band, so no line items were extracted from any of the 8 layout A test scans. The arithmetic total and tax checks still
run, because they don't need the table.

![Layout A scan, shaded header](figures/fail_shaded_header.png)

## 7. After the test run (post-freeze; not the official result)

Two general fixes were made after the official run, for examples 1 and 2:

- The "look below" reach was raised from 27 to 36 pt.
- Only the words inside the table's width are now left out of the label search, so sidebar text survives.

They are kept in the final code, but they were made **after seeing the test results**. So the numbers below
are optimistic and are reported separately (`reports/test_after_fix/`). The frozen results can be
reproduced from the `rules-frozen` tag, and the frozen outputs are kept in `reports/test/frozen_outputs/`.

| Test set | Text PDF, all fields | Scan, all fields | Unseen layouts | Arithmetic recall | High amount P / R | Clean invoices sent to review |
|---|---|---|---|---|---|---|
| Frozen (official) | 84% | 82% | 66% | 50% | 67% / 67% | 42% |
| After the two fixes | **100%** | 87% | 88% | **100%** | 75% / 100% | 18% |

Dev results are unchanged by the fixes. Examples 3, 4 and 5 are **not** fixed; they are the next steps below.

## 8. Limitations

- **Synthetic data.** The invoices are tidier than real mail: no handwriting, no folded or photographed
  pages, no multi-invoice PDFs, English only.
- **Rule-based layout reading.** The pipeline relies on label synonyms and table headings, so a new layout
  can need new synonyms. The unseen-layout gap (99% vs 66%) shows this directly.
- **The ₹ repair.** It fixes a common OCR misread, but an alteration that is *exactly* an added leading 2, 3
  or 7 (₹9,585 → ₹39,585) would look the same. Repairs run only on scans of rupee invoices, are logged, and
  are always sent to the queue at low priority.
- **Line items on scans** are less reliable than header fields. On scans, line-level arithmetic is reported
  only when the rest of the table confirms the OCR reading; otherwise it is recorded as "not run".
- **Other gaps:**
  - Invoice-number keys ignore punctuation, so "INV-1-23" and "INV-12-3" would match.
  - A scanned PDF that already carries an OCR text layer is treated as a text PDF.

## 9. Next steps

1. Invert dark regions before OCR (example 3).
2. Match labels across neighbouring phrases, so spaced-out labels are found (example 4).
3. Learn each vendor's label positions from its past invoices.
4. Use a layout-aware document model for line items on scans (example 5).
5. Use a Tesseract model trained with the ₹ sign.
6. Test on a small set of real, anonymised invoices.

## Reproducing these numbers

```bash
python run_pipeline.py --input data/invoices --out outputs   # all 134 invoices in one batch
python scripts/02_evaluate.py --split test                   # -> reports/test/
python scripts/04_verify_answer_key.py                       # answer-key check
git checkout rules-frozen                                    # the exact code behind the official numbers
```
