# Your 10-invoice spot-check (about 15 minutes)

The answer key in `data/truth/fields.csv` was written by the generator. 32 test text PDFs were checked
against their own text layer (`scripts/04_verify_answer_key.py`) and 12 test scans by eye. These 10 scans
haven't been checked yet: a human check by you makes the held-out set "manually verified", as the brief asks.

For each one: open the file (double-click it in `data/invoices/test/`), compare the printed values with the
row below, and tick the box. Amounts are written without thousands separators; the date is shown as
printed and in ISO form. "(not printed)" means the field is deliberately missing from the invoice.

| ✓ | file | invoice no. | date (as printed) | currency | subtotal | tax | total |
|---|---|---|---|---|---|---|---|
| ☐ | `test/inv_0025.jpg` | SE/2026/0041 | 08/08/2026 | INR | 34633.50 | 6234.03 | 40867.53 |
| ☐ | `test/inv_0033.jpg` | (stained: unreadable) | 30/05/2026 | GBP | 1284.54 | 258.91 | 1553.45 |
| ☐ | `test/inv_0074.pdf` | SE/2026/0022 | 26/02/2026 | INR | 49344.62 | 8437.93 | 55315.32 |
| ☐ | `test/inv_0076.jpg` | CFL/26-27/0054 | 2026-05-02 | INR | 59119.44 | 11411.90 | 74811.34 |
| ☐ | `test/inv_0081.pdf` | WPC0038 | 07/03/2026 | GBP | 1806.17 | 366.03 | (stained: unreadable) |
| ☐ | `test/inv_0096.pdf` | SE-2026-41 | 08/08/2026 | INR | 34633.50 | 6234.03 | 40867.53 |
| ☐ | `test/inv_0103.jpg` | SE/2026/0047 | 24/09/2026 | INR | 28463.98 | 5123.52 | 33587.50 |
| ☐ | `test/inv_0111.jpg` | 3173 | Oct 30, 2026 | USD | 2606.51 | 187.08 | 2859.59 |
| ☐ | `test/inv_0132.pdf` | SE/2026/0022 | 26/02/2026 | INR | 49344.62 | 8437.93 | 55315.32 |
| ☐ | `test/inv_0134.pdf` | GL-00064 | 05 Jun 2026 | INR | 14728.16 | 2579.36 | 16909.11 |

When you're done, tell Claude (or run this yourself) so the rows are added to `data/truth/verified.csv`
with `method = visual` and `verified_by = Vinochan R`. If a value disagrees, note the file and field: that
is a bug in the answer key, and the affected scores must be recomputed.
