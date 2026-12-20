# Failure cases (test split)

Every extraction error, false alarm and missed anomaly, so the causes can be reviewed.

## Extraction errors

| file | type | layout | field | problem |
|---|---|---|---|---|
| test/inv_0005.pdf | scanned_pdf | D | invoice_date | expected '2026-01-30', pipeline status 'missing' |
| test/inv_0005.pdf | scanned_pdf | D | total | expected '92256.95', got '792256.95' |
| test/inv_0008.pdf | scanned_pdf | D | invoice_date | expected '2026-04-20', pipeline status 'missing' |
| test/inv_0012.pdf | scanned_pdf | D | invoice_date | expected '2026-08-26', got '2026-09-25' |
| test/inv_0012.pdf | scanned_pdf | D | tax | expected '16068.18', pipeline status 'missing' |
| test/inv_0012.pdf | scanned_pdf | D | fees | expected '5180.00', got '' |
| test/inv_0016.jpg | image | D | invoice_date | expected '2026-11-14', pipeline status 'missing' |
| test/inv_0017.jpg | image | F | invoice_number | expected 'WPC0072', pipeline status 'missing' |
| test/inv_0017.jpg | image | F | subtotal | expected '1243.25', pipeline status 'unreadable' |
| test/inv_0017.jpg | image | F | tax | expected '248.65', pipeline status 'unreadable' |
| test/inv_0017.jpg | image | F | total | expected '1491.90', pipeline status 'unreadable' |
| test/inv_0019.pdf | text_pdf | F | subtotal | expected '1848.05', pipeline status 'unreadable' |
| test/inv_0019.pdf | text_pdf | F | tax | expected '369.61', pipeline status 'unreadable' |
| test/inv_0019.pdf | text_pdf | F | total | expected '2217.66', pipeline status 'unreadable' |
| test/inv_0020.pdf | text_pdf | D | invoice_date | expected '2026-02-13', pipeline status 'unreadable' |
| test/inv_0028.pdf | text_pdf | D | invoice_date | expected '2026-04-05', pipeline status 'unreadable' |
| test/inv_0033.jpg | image | F | subtotal | expected '1284.54', pipeline status 'unreadable' |
| test/inv_0033.jpg | image | F | tax | expected '258.91', pipeline status 'unreadable' |
| test/inv_0033.jpg | image | F | total | expected '1553.45', pipeline status 'unreadable' |
| test/inv_0033.jpg | image | F | fees | expected '10.00', got '' |
| test/inv_0037.pdf | text_pdf | F | subtotal | expected '1491.18', pipeline status 'unreadable' |
| test/inv_0037.pdf | text_pdf | F | tax | expected '298.24', pipeline status 'unreadable' |
| test/inv_0037.pdf | text_pdf | F | total | expected '1789.42', pipeline status 'unreadable' |
| test/inv_0038.pdf | text_pdf | D | invoice_date | expected '2026-04-26', pipeline status 'unreadable' |
| test/inv_0040.pdf | text_pdf | D | invoice_date | expected '2026-10-08', pipeline status 'unreadable' |
| test/inv_0043.pdf | text_pdf | D | invoice_date | expected '2026-11-17', pipeline status 'unreadable' |
| test/inv_0045.pdf | text_pdf | F | subtotal | expected '2099.07', pipeline status 'unreadable' |
| test/inv_0045.pdf | text_pdf | F | tax | expected '419.81', pipeline status 'unreadable' |
| test/inv_0045.pdf | text_pdf | F | total | expected '2518.88', pipeline status 'unreadable' |
| test/inv_0052.pdf | scanned_pdf | C | invoice_date | expected '2026-06-05', pipeline status 'missing' |
| test/inv_0054.pdf | text_pdf | F | subtotal | expected '1596.18', pipeline status 'unreadable' |
| test/inv_0054.pdf | text_pdf | F | tax | expected '319.24', pipeline status 'unreadable' |
| test/inv_0054.pdf | text_pdf | F | total | expected '1915.42', pipeline status 'unreadable' |
| test/inv_0065.pdf | text_pdf | F | subtotal | expected '10222.52', pipeline status 'unreadable' |
| test/inv_0065.pdf | text_pdf | F | tax | expected '2046.50', pipeline status 'unreadable' |
| test/inv_0065.pdf | text_pdf | F | total | expected '12279.02', pipeline status 'unreadable' |
| test/inv_0065.pdf | text_pdf | F | fees | expected '10.00', got '' |
| test/inv_0072.pdf | scanned_pdf | F | invoice_number | expected 'WPC0047', pipeline status 'missing' |
| test/inv_0072.pdf | scanned_pdf | F | subtotal | expected '1788.34', pipeline status 'unreadable' |
| test/inv_0072.pdf | scanned_pdf | F | tax | expected '357.67', pipeline status 'unreadable' |
| test/inv_0072.pdf | scanned_pdf | F | total | expected '2146.01', pipeline status 'unreadable' |
| test/inv_0076.jpg | image | D | invoice_number | expected 'CFL/26-27/0054', pipeline status 'missing' |
| test/inv_0076.jpg | image | D | invoice_date | expected '2026-05-02', pipeline status 'missing' |
| test/inv_0076.jpg | image | D | subtotal | expected '59119.44', pipeline status 'missing' |
| test/inv_0079.pdf | text_pdf | F | subtotal | expected '1711.43', pipeline status 'unreadable' |
| test/inv_0079.pdf | text_pdf | F | tax | expected '346.09', pipeline status 'unreadable' |
| test/inv_0079.pdf | text_pdf | F | total | expected '2076.52', pipeline status 'unreadable' |
| test/inv_0079.pdf | text_pdf | F | fees | expected '19.00', got '' |
| test/inv_0081.pdf | scanned_pdf | F | invoice_number | expected 'WPC0038', pipeline status 'missing' |
| test/inv_0081.pdf | scanned_pdf | F | subtotal | expected '1806.17', pipeline status 'unreadable' |
| test/inv_0081.pdf | scanned_pdf | F | tax | expected '366.03', pipeline status 'unreadable' |
| test/inv_0081.pdf | scanned_pdf | F | fees | expected '24.00', got '' |
| test/inv_0082.pdf | text_pdf | F | subtotal | expected '1284.01', pipeline status 'unreadable' |
| test/inv_0082.pdf | text_pdf | F | tax | expected '256.80', pipeline status 'unreadable' |
| test/inv_0082.pdf | text_pdf | F | total | expected '1540.81', pipeline status 'unreadable' |
| test/inv_0096.pdf | scanned_pdf | A | invoice_date | expected '2026-08-08', pipeline status 'missing' |
| test/inv_0098.jpg | image | D | subtotal | expected '105120.00', pipeline status 'missing' |
| test/inv_0098.jpg | image | D | tax | expected '20501.64', pipeline status 'unreadable' |
| test/inv_0098.jpg | image | D | total | expected '134399.64', pipeline status 'unreadable' |
| test/inv_0101.pdf | scanned_pdf | D | invoice_number | expected 'CFL/26-27/0046', pipeline status 'missing' |
| test/inv_0101.pdf | scanned_pdf | D | invoice_date | expected '2026-04-05', got '2026-05-05' |
| test/inv_0107.pdf | text_pdf | F | subtotal | expected '2385.30', pipeline status 'unreadable' |
| test/inv_0107.pdf | text_pdf | F | tax | expected '479.46', pipeline status 'unreadable' |
| test/inv_0107.pdf | text_pdf | F | total | expected '2790.78', pipeline status 'unreadable' |
| test/inv_0107.pdf | text_pdf | F | fees | expected '12.00', got '' |
| test/inv_0114.pdf | text_pdf | D | invoice_date | expected '2026-02-03', pipeline status 'unreadable' |
| test/inv_0116.pdf | text_pdf | D | invoice_date | expected '2026-07-11', pipeline status 'unreadable' |
| test/inv_0130.pdf | text_pdf | F | subtotal | expected '1115.40', pipeline status 'unreadable' |
| test/inv_0130.pdf | text_pdf | F | tax | expected '223.08', pipeline status 'unreadable' |
| test/inv_0130.pdf | text_pdf | F | total | expected '1338.48', pipeline status 'unreadable' |
| test/inv_0131.pdf | text_pdf | D | invoice_date | expected '2026-01-06', pipeline status 'unreadable' |
| test/inv_0133.pdf | scanned_pdf | F | invoice_number | expected 'WPC0062', pipeline status 'missing' |
| test/inv_0133.pdf | scanned_pdf | F | invoice_date | expected '2026-06-08', pipeline status 'missing' |
| test/inv_0133.pdf | scanned_pdf | F | subtotal | expected '1924.93', pipeline status 'unreadable' |
| test/inv_0133.pdf | scanned_pdf | F | tax | expected '384.99', pipeline status 'unreadable' |
| test/inv_0133.pdf | scanned_pdf | F | total | expected '2309.92', pipeline status 'unreadable' |
| test/inv_0134.pdf | scanned_pdf | C | invoice_date | expected '2026-06-05', pipeline status 'missing' |

## Flag errors

| anomaly type | outcome | file | type | detail |
|---|---|---|---|---|
| duplicate | missed | test/inv_0028.pdf | text_pdf |  / pipeline: line-sum check not run: no line items extracted |
| arithmetic | missed | test/inv_0079.pdf | text_pdf | subtotal_mismatch: printed subtotal differs from the sum of the line amounts by 138.29 / pipeline: total check not run: missing subtotal, tax, total |
| arithmetic | missed | test/inv_0107.pdf | text_pdf | total_mismatch: printed total differs from subtotal-discount+fees+tax(+round off) by -85.98 / pipeline: total check not run: missing subtotal, tax, total |
| high_amount | false alarm | test/inv_0005.pdf | scanned_pdf | Total ₹7,92,256.95 is 6.8x this vendor's typical INR invoice (median ₹1,16,756.22 over 13 other invoices; the highest of those is ₹7,59,061.44). |
| high_amount | missed | test/inv_0065.pdf | text_pdf | total about 6.5x the vendor's typical invoice / pipeline: total check not run: missing subtotal, tax, total |
| missing_field | false alarm | test/inv_0005.pdf | scanned_pdf | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0008.pdf | scanned_pdf | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0012.pdf | scanned_pdf | No tax amount found on the invoice, so the arithmetic can't be fully checked. |
| missing_field | false alarm | test/inv_0016.jpg | image | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0017.jpg | image | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0033.jpg | image | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0052.pdf | scanned_pdf | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0072.pdf | scanned_pdf | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0076.jpg | image | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0076.jpg | image | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0076.jpg | image | No subtotal found on the invoice, so the arithmetic can't be fully checked. |
| missing_field | false alarm | test/inv_0081.pdf | scanned_pdf | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0096.pdf | scanned_pdf | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0098.jpg | image | No subtotal found on the invoice, so the arithmetic can't be fully checked. |
| missing_field | false alarm | test/inv_0101.pdf | scanned_pdf | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0133.pdf | scanned_pdf | No invoice date found on the invoice. |
| missing_field | false alarm | test/inv_0133.pdf | scanned_pdf | No invoice number found on the invoice. |
| missing_field | false alarm | test/inv_0134.pdf | scanned_pdf | No invoice date found on the invoice. |
| unreadable_field | false alarm | test/inv_0017.jpg | image | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0017.jpg | image | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0017.jpg | image | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0019.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0019.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0019.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0020.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0028.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0033.jpg | image | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0033.jpg | image | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0033.jpg | image | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0037.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0037.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0037.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0038.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0040.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0043.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0045.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0045.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0045.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0054.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0054.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0054.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0065.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0065.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0065.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0072.pdf | scanned_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0072.pdf | scanned_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0072.pdf | scanned_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0079.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0079.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0079.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0081.pdf | scanned_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0081.pdf | scanned_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0082.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0082.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0082.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0098.jpg | image | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0098.jpg | image | The total can't be read: no readable total line on this scan (there is a subtotal or tax line). Please check the original. |
| unreadable_field | false alarm | test/inv_0107.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0107.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0107.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0114.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0116.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0130.pdf | text_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0130.pdf | text_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0130.pdf | text_pdf | The total label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0131.pdf | text_pdf | The invoice date label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0133.pdf | scanned_pdf | The subtotal label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0133.pdf | scanned_pdf | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0133.pdf | scanned_pdf | The total can't be read: no readable total line on this scan (there is a subtotal or tax line). Please check the original. |
| unreadable_field | missed | test/inv_0033.jpg | image | coffee stain over the invoice_number value / pipeline: total check not run: missing subtotal, tax, total |
