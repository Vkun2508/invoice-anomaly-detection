# Evaluation summary (test split)

61 invoices: 13 image, 16 scanned_pdf, 32 text_pdf

## Field accuracy (share of invoices with the right value)

| group | n | vendor | invoice_number | invoice_date | currency | subtotal | tax | total | all fields |
|---|---|---|---|---|---|---|---|---|---|
| text PDF | 32 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| scan | 29 | 100% | 79% | 66% | 100% | 93% | 76% | 93% | 87% |
| text_pdf | 32 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| scanned_pdf | 16 | 100% | 75% | 50% | 100% | 100% | 75% | 94% | 85% |
| image | 13 | 100% | 85% | 85% | 100% | 85% | 77% | 92% | 89% |
| seen layout | 32 | 100% | 100% | 91% | 100% | 100% | 100% | 100% | 99% |
| unseen layout | 29 | 100% | 79% | 76% | 100% | 93% | 76% | 93% | 88% |
| all | 61 | 100% | 90% | 84% | 100% | 97% | 88% | 97% | 94% |

Other money fields (empty when not printed; the pipeline must then leave them empty too):

| group | discount | fees | round_off |
|---|---|---|---|
| text PDF | 100% | 100% | 100% |
| scan | 100% | 97% | 100% |
| all | 100% | 98% | 100% |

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
| arithmetic | 4 | 0 | 0 | 100% | 100% | 100% |
| high_amount | 3 | 1 | 0 | 75% | 100% | 86% |
| missing_field | 4 | 18 | 0 | 18% | 100% | 31% |
| unreadable_field | 1 | 7 | 1 | 12% | 50% | 20% |
| missing or unreadable (combined) | 6 | 24 | 0 | 20% | 100% | 33% |

## Decoys: 2/2 correctly not flagged

- test/inv_0024.pdf (looks like duplicate): correctly not flagged. decoy: same invoice number at two different vendors (V02 and V06)
- test/inv_0068.jpg (looks like high_amount): correctly not flagged. decoy: V06 invoice billed in INR; large number but different currency, no INR history

Other flags raised (not scored): ocr_repair x1

## Clean invoices sent to review

Invoices with no planted problem that still went to the review queue (the reviewer's wasted time).

| group | clean invoices | sent to review (any flag) | with a high/medium flag |
|---|---|---|---|
| text PDF | 23 | 0 (0%) | 0 (0%) |
| scan | 17 | 7 (41%) | 6 (35%) |
| all | 40 | 7 (18%) | 6 (15%) |

## Check coverage

On how many invoices each check could run (the rest are listed in `checks_not_run` in invoices.csv, with the reason).

| group | invoices | total and tax check | line checks | high-amount check |
|---|---|---|---|---|
| text PDF | 32 | 32 (100%) | 24 (75%) | 32 (100%) |
| scan | 29 | 20 (69%) | 16 (55%) | 28 (97%) |
| all | 61 | 52 (85%) | 40 (66%) | 60 (98%) |
