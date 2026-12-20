# Evaluation summary (dev split)

73 invoices: 17 image, 17 scanned_pdf, 39 text_pdf

## Field accuracy (share of invoices with the right value)

| group | n | vendor | invoice_number | invoice_date | currency | subtotal | tax | total | all fields |
|---|---|---|---|---|---|---|---|---|---|
| text PDF | 39 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| scan | 34 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| text_pdf | 39 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| scanned_pdf | 17 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| image | 17 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| seen layout | 73 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| all | 73 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

Other money fields (empty when not printed; the pipeline must then leave them empty too):

| group | discount | fees | round_off |
|---|---|---|---|
| text PDF | 100% | 100% | 100% |
| scan | 100% | 100% | 100% |
| all | 100% | 100% | 100% |

Invoice number, exact characters (not just the matching key): 71/71 = 100%.

## Line items

| group | invoices | line count right | lines | numbers right | numbers + description right |
|---|---|---|---|---|---|
| text PDF | 39 | 100% | 264 | 100% | 100% |
| scan | 34 | 65% | 223 | 69% | 69% |

## Anomaly flags

| type | caught | false alarms | missed | precision | recall | F1 |
|---|---|---|---|---|---|---|
| duplicate | 8 | 0 | 0 | 100% | 100% | 100% |
| arithmetic | 6 | 0 | 0 | 100% | 100% | 100% |
| high_amount | 3 | 0 | 0 | 100% | 100% | 100% |
| missing_field | 6 | 0 | 0 | 100% | 100% | 100% |
| unreadable_field | 2 | 0 | 0 | 100% | 100% | 100% |
| missing or unreadable (combined) | 8 | 0 | 0 | 100% | 100% | 100% |

## Decoys: 2/2 correctly not flagged

- dev/inv_0021.png (looks like high_amount): correctly not flagged. decoy: V09 invoice about 5x its other invoices; too little history to judge
- dev/inv_0055.pdf (looks like duplicate): correctly not flagged. decoy: same invoice number at two different vendors (V02 and V06)

Other flags raised (not scored): ocr_repair x4

## Clean invoices sent to review

Invoices with no planted problem that still went to the review queue (the reviewer's wasted time).

| group | clean invoices | sent to review (any flag) | with a high/medium flag |
|---|---|---|---|
| text PDF | 21 | 0 (0%) | 0 (0%) |
| scan | 19 | 3 (16%) | 0 (0%) |
| all | 40 | 3 (8%) | 0 (0%) |

## Check coverage

On how many invoices each check could run (the rest are listed in `checks_not_run` in invoices.csv, with the reason).

| group | invoices | total and tax check | line checks | high-amount check |
|---|---|---|---|---|
| text PDF | 39 | 38 (97%) | 39 (100%) | 38 (97%) |
| scan | 34 | 33 (97%) | 22 (65%) | 32 (94%) |
| all | 73 | 71 (97%) | 61 (84%) | 70 (96%) |
