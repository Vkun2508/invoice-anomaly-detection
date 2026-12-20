# Synthetic invoice dataset: specification

This file defines exactly what `scripts/01_generate_invoices.py` produces. The pipeline and the
evaluation rely on the file formats described here, so the formats are a contract.

All companies are **fictional**. The buyer on every invoice ("Bill to") is
**Nilgiri Fresh Foods Pvt Ltd, 41 Race Course Road, Coimbatore 641018**.

Command: `python scripts/01_generate_invoices.py` (fixed seed 2026; `--seed` to change).
It deletes and rebuilds `data/invoices/`, `data/truth/` and `samples/`, then prints a summary.
Same seed → byte-identical answer keys and identical documents.

## 1. Vendors (`data/vendors.csv` is the vendor master the pipeline may use)

| id | name | layout | currency as printed | date as printed | numbers | tax lines | extras | invoice no. label → example | typical total | invoices | split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V01 | Sharma Electricals Pvt Ltd | A | `₹` on amounts + "INR" on total line | `14/03/2026` | Indian `1,23,456.78` | `GST @ 18%` | discount 5/10% on ~30% | `Invoice No.` → `SE/2026/0042` | ₹55,000 | 15 | dev+test |
| V02 | Deccan Packaging Industries | B | `Rs.` | `14-03-2026` | Indian | `CGST @ 9%` + `SGST @ 9%` | **Round Off** line (total rounded to whole rupee); freight on ~40% | `Bill No.` → `1042` (plain number) | ₹1,20,000 | 15 | dev+test |
| V03 | Greenleaf Office Supplies | C | column header `Amount (INR)`, no symbol | `14 Mar 2026` | `1,234.56` | `GST 18%` | shipping charge always; discount on ~30% | `Invoice #` → `GL-00042` | ₹18,000 | 15 | dev+test |
| V04 | Coastal Freight & Logistics | D | `₹` | `2026-03-14` | Indian | `IGST 18%` | fuel surcharge (fee) always | `Invoice Ref.` → `CFL/26-27/0042` | ₹85,000 | 14 | **test only** |
| V05 | Quillstone Software LLC | E | `$` + "USD" on total line | `03/14/2026` (month first) | `1,234.56` | `Sales Tax (8.875%)` | discount on ~30%; **2 invoices run to 2 pages** (28–35 lines) | `Invoice #` → `QS-2026-042` | $6,500 | 15 | dev+test |
| V06 | Harbor Point Hardware Inc | A (different label words) | `$` | `Mar 14, 2026` | `1,234.56` | `Sales Tax 7%` | `Shipping & Handling` always | `Invoice Number` → `1042` (plain number) | $2,400 | 15 (+1 INR decoy) | dev+test |
| V07 | Elbtal Maschinenteile GmbH | B (different label words) | `€` + "EUR" on total line | `14.03.2026` | European `1.234,56` | `VAT 19%` | freight on ~40%; some quantities are decimals (`2,5`) | `Invoice No.` → `RE-2026-0042` | €3,800 | 15 | dev+test |
| V08 | Wexcombe Print Co Ltd | F | `£` | `14/03/2026` | `1,234.56` | `VAT 20%` | delivery fee on ~50% | `Invoice Number` → `WPC0042` | £1,900 | 14 | **test only** |
| V09 | Lotus Catering Services | C (different label words) | `₹` | `14/03/2026` | Indian | `GST 5%` | none | `Invoice No.` → `LC-042` | ₹9,000 | 3 | dev |

Layouts A–F must look clearly different: position of vendor name/logo block, where the
invoice number/date block sits (top right, top left under the name, a boxed grid, a right
sidebar…), table style (ruled grid, header-underline only, zebra rows, no rules), and where the
totals block sits. Layouts D and F appear **only** in the test split (unseen layouts).

## 2. Money rules (all `Decimal`, ROUND_HALF_UP to 2 places)
- `amount = round(qty × unit_price)` per line; `subtotal = Σ amounts`.
- `discount = round(subtotal × pct)` (printed as a positive number on a "Discount (x%)" line, shown with a minus sign or brackets depending on layout).
- `fees` = sum of shipping/freight/handling/delivery/surcharge lines.
- tax base = `subtotal − discount + fees`; each tax component = `round(base × rate)`; `tax` = Σ components.
- `total = subtotal − discount + fees + tax (+ round_off)`. V02 only: `round_off = round(x) − x` to the whole rupee, printed as `Round Off  (0.37)` or `0.63`.
- Normal totals: typical total × lognormal(σ = 0.25), clipped to 0.6–1.7× typical.
- Dates: 2026-01-05 to 2026-12-12.

## 3. File formats (per invoice; chosen at random, fixed seed)
- `text_pdf` (~55%): a PDF with a real text layer.
- `scanned_pdf` (~20%): every page rendered to an image, then degraded and put into an image-only PDF.
- `image` (~25%, single-page invoices only): the degraded page saved as `.png` or `.jpg`.
- Degradation: render at 150–200 DPI; rotate uniform(−1.5°, 1.5°) on a white background; paper tone 235–250;
  Gaussian blur radius 0.3–0.9; Gaussian noise σ 4–12; JPEG quality 40–75 for `.jpg` and inside scanned PDFs.
- File names are neutral: `inv_0001.pdf`, `inv_0002.jpg` … numbered in shuffled order across the whole set,
  so nothing about the vendor, split or anomaly can be read from the name.

## 4. Planted cases (at most one per base invoice; originals of duplicates are clean)
| type | count | how |
|---|---|---|
| duplicate | 12 extra files | 5 exact re-sends (byte copy under a new name) · 4 same invoice in a different format (text PDF ↔ scan) · 2 re-issued with the invoice number written differently (`SE/2026/0042` → `SE-2026-42`) · 1 "revised" copy: same vendor + number, different but internally consistent amounts |
| arithmetic | 10 | 4 × printed total ≠ computed total · 3 × one line amount ≠ qty × price (subtotal still equals the printed lines) · 3 × printed subtotal ≠ sum of lines (total still consistent with the printed subtotal) |
| high_amount | 6 | total 4–10× the vendor's typical (quantities scaled, so the arithmetic stays correct); vendors with ≥ 10 invoices only |
| missing_field | 10 | 3 × no invoice number · 3 × no date · 2 × no tax line (total still includes the tax) · 2 × no currency anywhere on the page |
| unreadable_field | 4 | scans only: an opaque brown "coffee stain" over the **value** (not the label): 2 × total, 1 × invoice number, 1 × date |

Decoys (must **not** be flagged; listed in `anomalies.csv` with `is_decoy = 1`):
- 2 × same invoice number at two different vendors (V02 and V06 both use plain numbers; one pair in dev, one in test).
- 1 × V06 invoice billed in **INR** (₹ 1,90,000–2,20,000): numerically huge, but a different currency with no INR history.
- 1 × V09 invoice at ~5× its other two invoices: too little history to judge.
- Every invoice with a discount, fees, round-off or per-line rounding is an implicit arithmetic decoy.

## 5. Split
Test = all V04 and V08 invoices + ~30% of the other vendors' invoices (stratified by format).
Duplicates stay in the same split as their original. The test split must contain at least:
3 duplicates, 3 arithmetic, 2 high_amount, 3 missing_field, 2 unreadable_field and 1 number-collision decoy.
Files live in `data/invoices/dev/` and `data/invoices/test/`.

## 6. Answer keys (`data/truth/`)
Amounts are plain decimals with 2 places (`123456.00`), dates ISO (`2026-03-14`); empty = not applicable / absent.

**`fields.csv`**: one row per file:
`file` (path relative to `data/invoices/`, e.g. `test/inv_0042.jpg`), `split`, `source_type`, `pages`,
`vendor_id`, `vendor_name`, `layout`, `seen_layout` (yes/no), `invoice_number` (exactly as printed),
`invoice_date`, `date_printed`, `currency`, `subtotal`, `discount`, `fees`, `tax`, `round_off`, `total`,
`tax_rates` (e.g. `18` or `9+9`), `line_item_count`, `absent_fields` and `unreadable_fields`
(`|`-separated field names: invoice_number, invoice_date, currency, tax, total), `hidden_values`
(JSON with the true values of absent/unreadable fields).
For an absent or unreadable field the main column is **empty**.

**`line_items.csv`**: `file, line_no, description, quantity, unit_price, amount` (as printed, normalised).

**`anomalies.csv`**: `file, anomaly_type, fields, related_file, is_decoy, note`.
`anomaly_type` ∈ duplicate · arithmetic · high_amount · missing_field · unreadable_field.
Duplicates: `file` = the copy, `related_file` = the original. One row per missing/unreadable field.

**`summary.json`**: counts by split × source_type × anomaly type.

## 7. Samples (`samples/`, copied from dev)
About 15 files for a quick demo: 6 normal V06 invoices + 1 high-amount V06 invoice (so the high-amount
check has history), 1 duplicate pair, 1 arithmetic case, 1 missing-field case, 1 unreadable scan,
1 clean scanned PDF, 1 clean image, and 1 V02 invoice whose number matches one of the sample V06 numbers
(collision decoy). `samples/expected.csv` (`file, expected_flags, note`) lists what each one demonstrates.
