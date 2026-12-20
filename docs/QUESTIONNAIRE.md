# Questionnaire: check your understanding

Twelve questions about the project. Try each one first, then read the model answer.
They double as practice for questions an evaluator may ask.

---

**1. What does an accounts payable (AP) reviewer do? Why is paying a duplicate invoice bad even if the vendor might refund it later?**

> AP checks every supplier bill before the company pays it: is it real, correct, and not already paid?
> A duplicate payment is cash that has left the company. Getting it back takes time and effort (emails,
> credit notes, sometimes never). It can also hide fraud, and it makes the accounts wrong until it is fixed.

**2. You open a PDF and can't highlight any text with your mouse. What kind of file is it, and which tool in our pipeline reads it?**

> It is a scan (a picture wrapped in a PDF): there is no text layer, only pixels. PyMuPDF finds almost no
> text on the page (fewer than 20 characters), so `reader.py` renders the page as an image and
> **Tesseract OCR** reads it (`ocr.py`).

**3. OCR read a total as `₹1,O45.00`. What went wrong, and how does our code fix it?**

> OCR confused the digit 0 with the letter O, because they look almost the same. `normalize.parse_number`
> repairs common look-alikes (O→0, l/I→1, S→5) **only** inside text that is otherwise a number, so
> words are never changed. Result: 1045.00.

**4. An invoice says `03/04/2026`. What are the two possible dates? How does our pipeline decide?**

> 3 April 2026 (day first: India, UK, Europe) or 4 March 2026 (month first: USA). The pipeline uses
> the vendor's habit from the vendor master (`date_order` = DMY or MDY). If the vendor is unknown, it
> keeps the day-first reading but marks the date **ambiguous** and lists both options for the reviewer.

**5. Turn each into a plain number: (a) `1,234.56` (b) `1.234,56` (c) `₹1,23,456.00`. How does code tell which symbol is the decimal point?**

> (a) 1234.56 (b) 1234.56 (c) 123456.00.
> Rule: look at the **last** separator. If exactly 3 digits follow it, it separates thousands;
> otherwise it is the decimal point. The other separators are just removed.

**6. Sharma Electricals sends invoice 1001, and BlueRiver Logistics also sends invoice 1001. Duplicate or not?**

> Not a duplicate. Every vendor numbers its own invoices, so two vendors can both use 1001.
> A duplicate needs the **same vendor AND the same invoice number**. Our test data contains exactly this
> trap (two vendors with plain-number invoices), and the check must not flag it.

**7. Subtotal ₹10,000, discount 10%, shipping ₹500, GST 18% on (subtotal − discount + shipping). What's the total?**

> Discount = 1,000 → 9,000. Plus shipping → 9,500. GST 18% of 9,500 = 1,710.
> Total = 9,500 + 1,710 = **₹11,210.00**.

**8. Vendor A always bills about $3,000 and sends $12,000. Vendor B's very first invoice is $12,000. Which one gets an "unusually high" flag? Why compare only within the same currency?**

> Vendor A: $12,000 is 4x its usual, far outside its normal spread, and there is history to compare with.
> Vendor B has no history, so we can't say what "normal" is. We record "not checked" instead of guessing
> (we need at least 5 earlier invoices). Currencies: ₹1,000 and $1,000 are very different amounts, so
> comparing the bare numbers would be meaningless.

**9. Why do we use synthetic (fake) invoices? One advantage, one downside.**

> Advantage: no private data, and we know every true value and every planted problem, so we can measure
> accuracy exactly. Downside: they are tidier and more regular than real invoices (real scans have folds,
> stamps, handwriting, photos at angles), so real-world accuracy would be lower than ours.

**10. The duplicate check raised 10 flags; 8 were real duplicates; it missed 2 others. Precision? Recall? Which mistake costs more?**

> Precision = 8 / 10 = 80% (of our flags, 8 were right). Recall = 8 / (8 + 2) = 80% (of the real
> duplicates, we caught 8). A **missed duplicate** costs more: money is paid twice. A false alarm only
> costs a reviewer a couple of minutes. So for AP we prefer high recall, even at some cost in precision.

**11. Why do we freeze the rules before running the test set?**

> If we looked at test results and kept tweaking the rules, the rules would be tuned to those exact
> invoices and the score would look better than it really is. Like seeing the exam paper before the
> exam. So we tuned on the **dev** invoices only, froze the rules with a git tag (`rules-frozen`), and
> ran the test set once.

**12. Why report accuracy for text PDFs and scans separately?**

> They behave completely differently: text PDFs are read perfectly, scans go through OCR and make
> mistakes. One overall number would hide that, and the number would change just by changing the mix of
> files. Reporting them separately tells a company what to expect for each kind of document it receives.
