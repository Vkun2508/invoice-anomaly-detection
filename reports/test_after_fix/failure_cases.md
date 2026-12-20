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
| test/inv_0017.jpg | image | F | tax | expected '248.65', pipeline status 'unreadable' |
| test/inv_0033.jpg | image | F | tax | expected '258.91', pipeline status 'unreadable' |
| test/inv_0052.pdf | scanned_pdf | C | invoice_date | expected '2026-06-05', pipeline status 'missing' |
| test/inv_0072.pdf | scanned_pdf | F | invoice_number | expected 'WPC0047', pipeline status 'missing' |
| test/inv_0072.pdf | scanned_pdf | F | tax | expected '357.67', pipeline status 'unreadable' |
| test/inv_0076.jpg | image | D | invoice_number | expected 'CFL/26-27/0054', pipeline status 'missing' |
| test/inv_0076.jpg | image | D | invoice_date | expected '2026-05-02', pipeline status 'missing' |
| test/inv_0076.jpg | image | D | subtotal | expected '59119.44', pipeline status 'missing' |
| test/inv_0081.pdf | scanned_pdf | F | invoice_number | expected 'WPC0038', pipeline status 'missing' |
| test/inv_0081.pdf | scanned_pdf | F | tax | expected '366.03', pipeline status 'unreadable' |
| test/inv_0096.pdf | scanned_pdf | A | invoice_date | expected '2026-08-08', pipeline status 'missing' |
| test/inv_0098.jpg | image | D | subtotal | expected '105120.00', pipeline status 'missing' |
| test/inv_0098.jpg | image | D | tax | expected '20501.64', pipeline status 'unreadable' |
| test/inv_0098.jpg | image | D | total | expected '134399.64', pipeline status 'unreadable' |
| test/inv_0101.pdf | scanned_pdf | D | invoice_number | expected 'CFL/26-27/0046', pipeline status 'missing' |
| test/inv_0101.pdf | scanned_pdf | D | invoice_date | expected '2026-04-05', got '2026-05-05' |
| test/inv_0133.pdf | scanned_pdf | F | invoice_number | expected 'WPC0062', pipeline status 'missing' |
| test/inv_0133.pdf | scanned_pdf | F | invoice_date | expected '2026-06-08', pipeline status 'missing' |
| test/inv_0133.pdf | scanned_pdf | F | tax | expected '384.99', pipeline status 'unreadable' |
| test/inv_0134.pdf | scanned_pdf | C | invoice_date | expected '2026-06-05', pipeline status 'missing' |

## Flag errors

| anomaly type | outcome | file | type | detail |
|---|---|---|---|---|
| duplicate | missed | test/inv_0028.pdf | text_pdf |  / pipeline: line-sum check not run: no line items extracted |
| high_amount | false alarm | test/inv_0005.pdf | scanned_pdf | Total ₹7,92,256.95 is 6.8x this vendor's typical INR invoice (median ₹1,16,756.22 over 13 other invoices; the highest of those is ₹7,59,061.44). |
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
| unreadable_field | false alarm | test/inv_0017.jpg | image | The tax amount label is there but its value can't be read (read as '£248.65'). |
| unreadable_field | false alarm | test/inv_0033.jpg | image | The tax amount label is there but its value can't be read (read as '£258.91'). |
| unreadable_field | false alarm | test/inv_0072.pdf | scanned_pdf | The tax amount label is there but its value can't be read (read as '£357.67'). |
| unreadable_field | false alarm | test/inv_0081.pdf | scanned_pdf | The tax amount label is there but its value can't be read (read as '£366.03'). |
| unreadable_field | false alarm | test/inv_0098.jpg | image | The tax amount label is there but its value can't be read. |
| unreadable_field | false alarm | test/inv_0098.jpg | image | The total can't be read: no readable total line on this scan (there is a subtotal or tax line). Please check the original. |
| unreadable_field | false alarm | test/inv_0133.pdf | scanned_pdf | The tax amount label is there but its value can't be read (read as '£384.99'). |
| unreadable_field | missed | test/inv_0033.jpg | image | coffee stain over the invoice_number value / pipeline: total check not run: missing tax |
