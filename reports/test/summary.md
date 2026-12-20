# Evaluation summary (test split)

61 invoices: 13 image, 16 scanned_pdf, 32 text_pdf

## Field accuracy (share of invoices with the right value)

| group | n | vendor | invoice_number | invoice_date | currency | subtotal | tax | total | all fields |
|---|---|---|---|---|---|---|---|---|---|
| text PDF | 32 | 100% | 100% | 75% | 100% | 72% | 72% | 72% | 84% |
| scan | 29 | 100% | 79% | 66% | 100% | 76% | 76% | 79% | 82% |
| text_pdf | 32 | 100% | 100% | 75% | 100% | 72% | 72% | 72% | 84% |
| scanned_pdf | 16 | 100% | 75% | 50% | 100% | 81% | 75% | 81% | 80% |
| image | 13 | 100% | 85% | 85% | 100% | 69% | 77% | 77% | 85% |
| seen layout | 32 | 100% | 100% | 91% | 100% | 100% | 100% | 100% | 99% |
| unseen layout | 29 | 100% | 79% | 48% | 100% | 45% | 45% | 48% | 66% |
| all | 61 | 100% | 90% | 70% | 100% | 74% | 74% | 75% | 83% |

Other money fields (empty when not printed; the pipeline must then leave them empty too):

| group | discount | fees | round_off |
|---|---|---|---|
| text PDF | 100% | 91% | 100% |
| scan | 100% | 90% | 100% |
| all | 100% | 90% | 100% |

Invoice number, exact characters (not just the matching key): 53/59 = 90%.

## Line items

| group | invoices | line count right | lines | numbers right | numbers + description right |
|---|---|---|---|---|---|
| text PDF | 32 | 75% | 164 | 80% | 80% |
| scan | 29 | 48% | 151 | 57% | 57% |

## Anomaly flags

| type | caught | false alarms | missed | precision | recall | F1 |
|---|---|---|---|---|---|---|
| duplicate | 3 | 0 | 1 | 100% | 75% | 86% |
| arithmetic | 2 | 0 | 2 | 100% | 50% | 67% |
| high_amount | 2 | 1 | 1 | 67% | 67% | 67% |
| missing_field | 4 | 18 | 0 | 18% | 100% | 31% |
| unreadable_field | 1 | 51 | 1 | 2% | 50% | 4% |
| missing or unreadable (combined) | 6 | 68 | 0 | 8% | 100% | 15% |

## Decoys: 2/2 correctly not flagged

- test/inv_0024.pdf (looks like duplicate): correctly not flagged. decoy: same invoice number at two different vendors (V02 and V06)
- test/inv_0068.jpg (looks like high_amount): correctly not flagged. decoy: V06 invoice billed in INR; large number but different currency, no INR history

Other flags raised (not scored): ocr_repair x1

## Clean invoices sent to review

Invoices with no planted problem that still went to the review queue (the reviewer's wasted time).

| group | clean invoices | sent to review (any flag) | with a high/medium flag |
|---|---|---|---|
| text PDF | 23 | 10 (43%) | 10 (43%) |
| scan | 17 | 7 (41%) | 6 (35%) |
| all | 40 | 17 (42%) | 16 (40%) |

## Check coverage

On how many invoices each check could run (the rest are listed in `checks_not_run` in invoices.csv, with the reason).

| group | invoices | total and tax check | line checks | high-amount check |
|---|---|---|---|---|
| text PDF | 32 | 23 (72%) | 24 (75%) | 32 (100%) |
| scan | 29 | 20 (69%) | 16 (55%) | 28 (97%) |
| all | 61 | 43 (70%) | 40 (66%) | 60 (98%) |
