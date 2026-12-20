# Likely evaluator questions, with answers

Short answers you can say out loud. The numbers are in `reports/test/summary.md` and `Evaluation_Report.pdf`.

## The problem

**1. What does your system do, in one sentence?**
It reads invoice files (text PDFs, scanned PDFs and photos), turns each one into a clean record (vendor,
invoice number, date, currency, subtotal, tax, total, line items), and sends the ones an accounts-payable
clerk must look at to a review queue, each with a plain-English reason.

**2. What is accounts payable (AP), and why does this matter to it?**
AP is the team that pays the company's suppliers. They type invoices into the accounts system and check
them before paying. The costly mistakes are paying the same bill twice, paying a bill whose numbers don't
add up, and paying an unusually large bill without noticing. Our pipeline does the typing and the first
round of checking, so people only look at the invoices that need them.

**3. Does the system decide whether to pay?**
No. It flags and explains; a person decides. That's why every flag has a reason with the actual numbers.

## Reading the files

**4. How do you tell a text PDF from a scan?**
PyMuPDF reads the text layer. If a page has fewer than 20 characters of real text, it is a picture, so we
render it at 300 DPI and run Tesseract OCR on it. Image files (JPG/PNG) always go to OCR.

**5. What does OCR give you, and why does it make mistakes?**
Words, each with a box (position) and a confidence from 0 to 100. It confuses look-alike characters (0/O,
1/l, 5/S), struggles with blur, stains, tilt and coloured bands, and the English model doesn't know the
rupee sign ₹ at all: it reads it as 2, 3, 7, % or £.

**6. What clean-up do you do before OCR?**
Greyscale, enlarge small images, straighten the tilt (projection-profile deskew, ±3°), remove speckles
with a median filter, and stretch the contrast.

**7. Why do you run Tesseract twice on each scan?**
Tesseract has page-layout modes. On the dev scans, mode 3 (automatic layout) read the header fields best
and mode 6 (one block of text) read table rows best, so we keep both readings: mode 3 for fields, mode 6
for the table, and each one is the fallback for the other. I compared six settings on the dev scans before
choosing; erasing table lines before OCR was tried and made results worse.

**8. A label is found but its value isn't. What happens?**
On a scan, we crop just the box next to the label, then the box under it, and OCR that small crop on its
own as a single line. Ruled boxes confuse Tesseract's whole-page layout analysis; the same word read on its
own usually comes out fine. If it still can't be read, the field is marked "unreadable" and flagged.

## Finding the fields

**9. How do you find the invoice number without knowing the layout?**
We search for labels (all synonyms are in `config.FIELD_LABELS`: "Invoice No.", "Invoice #", "Bill No."...)
and take the value after the label in the same phrase, else the next phrase to the right, else the phrase
just below in the same column. The value must look right (an invoice number must contain a digit).

**10. How do you avoid confusing "Subtotal" with "Total", or "Due Date" with "Invoice Date"?**
The longest matching label wins: "Subtotal" beats "Total", and "Due Date" (on an ignore list, with "PO No.",
"GSTIN" and others) beats "Date". For the total, the bottom-most total line wins, because the grand total
sits last.

**11. How do you find the vendor?**
We fuzzy-match the page text (Python's `difflib`) against the vendor master, the list of approved suppliers
every AP team keeps. The vendor master also tells us the vendor's usual date order (DMY/MDY) and currency.
If nothing matches, we take the largest text near the top and flag the vendor as unknown.

**12. How do you read line items?**
Find the table's header row by its column words (Description, Qty, Rate, Amount), put each word below into
the column it sits under, and stop at the subtotal. A header phrase can hold several headings ("S.No
Description" splits into two). The table area is then excluded from the label search, so a "Total" column
heading isn't mistaken for the invoice total.

## Normalising

**13. How do you handle 1,234.56 vs 1.234,56 vs 1,23,456.00?**
Look at the last separator. If exactly three digits follow it, it separates thousands; otherwise it is the
decimal point. That one rule reads US, European and Indian formats. Amounts are stored as `Decimal`, never
floats, so money adds up exactly.

**14. Is 03/04/2026 the 3rd of April or the 4th of March?**
On its own you can't tell. We use the vendor's date order from the vendor master. For an unknown vendor,
the date is flagged as ambiguous instead of guessed.

**15. How do you decide the currency?**
A written code (INR, USD, EUR, GBP) wins. Otherwise the symbol right before a number decides (₹/Rs. → INR,
€, £, $). If nothing is printed, the currency is flagged missing and the vendor's usual currency is offered
as a suggestion, not silently filled in.

## The checks

**16. How do you detect duplicates?**
Same vendor and same invoice number. Both are normalised first: the vendor by its master ID, and the
invoice number by dropping punctuation and leading zeros, so "INV 42", "INV-0042" and "inv/042" match. The
earliest copy (by invoice date, then file name) is the original; later copies are flagged, and the reason
says whether the totals match (a re-send) or differ (which copy is right?).

**17. Why vendor AND invoice number, not just invoice number?**
Different vendors can use the same number: "1001" from two suppliers are two different bills. Our test data
includes that trap on purpose, and the pipeline correctly doesn't flag it.

**18. What does the arithmetic check do?**
Four checks, each only when its inputs are present: quantity × rate = line amount (±0.01); lines add up to
the subtotal (±0.01 per line); subtotal − discount + fees + tax ± round-off = total (±0.05); tax = base ×
stated rate (±0.02 per tax part, tried on the base with and without discount and fees). The tolerances
allow for normal rounding.

**19. Why are the line checks different on scans?**
On a scan, a line that doesn't add up may just be a misread digit. So a line-level problem is only
reported when the rest of the table confirms the reading: a bad line only if the line amounts still add up
to the subtotal, and a bad line sum only if every line multiplies out. Otherwise the check is recorded as
"not run" with the reason. Text PDFs are always fully checked.

**20. How does the high-amount check work?**
Compare the total with the same vendor's other invoices in the same currency (excluding this one and its
duplicates). It needs at least 5 such invoices. Flag when the total is more than 2× the median AND the
robust z-score, 0.6745 × (x − median) / MAD, is above 3.5. The reason says how many times the usual
amount it is and how many invoices that's based on.

**21. Why median and MAD instead of mean and standard deviation?**
One huge invoice pulls the mean and standard deviation up, which can hide itself and the next one. The
median and the median absolute deviation barely move because of one outlier.

**22. Why "same currency" and "at least 5"?**
₹50,000 and $50,000 are very different amounts, so mixing currencies is meaningless. With only two past
invoices, "unusual" can't be judged, so the check says "not run: only N invoices" instead of guessing. Our
data includes a vendor with too little history and a vendor billing in a second currency; neither is
flagged.

## The rupee repair (be ready for this one)

**23. You change numbers read from a scan. Isn't that dangerous?**
Only in one narrow, logged case. Tesseract reads ₹7,508.80 as 27,508.80: the ₹ becomes an extra leading
digit. An invoice has its own checksums (qty × rate = amount, lines = subtotal, subtotal + tax = total, tax
= rate × base). On a scanned rupee invoice, if a number only adds up after dropping a leading 2, 3 or 7, we
drop it and write the repair into the `extraction_notes` column. Text PDFs are never repaired.

**24. Could it hide a real fraud?**
A real alteration almost never matches: the planted errors in our data (e.g. +488.47) can't be fixed by
dropping a digit, and a test proves a wrong total stays wrong and is flagged. The weak spot: someone who
changes ₹9,585 into ₹39,585 by adding a leading 3 would look exactly like the OCR misread. That's in the
report's limitations; in production, every repaired invoice should go to the queue at low priority.

## Data and testing

**25. Why synthetic invoices?**
Real invoices contain private company data, and nobody has written down their correct values. With a
generator we know every true value and every planted problem, so we can measure exactly. The downside is
that they are tidier than real ones; we roughen the scans (tilt, blur, noise, JPEG, stains) and say so in
the limitations.

**26. What's in the dataset?**
134 invoices from 9 fictional vendors in 6 layouts and 4 currencies: text PDFs, scanned PDFs and photos.
Planted cases: duplicates (exact re-sends, re-scans, and numbers written differently), altered amounts,
unusually high totals, missing fields and stains over values. Plus decoys that must NOT be flagged.

**27. How did you split dev and test, and why does it matter?**
Two vendors' layouts appear only in test, so the test also measures layouts the rules never saw. Duplicate
pairs stay in one split. I tuned every rule on dev only, then froze the rules with a git tag
(`rules-frozen`) and ran the test set once. Tuning on the test set would be marking your own exam.

**28. What is a held-out, manually verified set?**
The test split, whose answer key I checked by eye against the rendered invoices (`data/truth/verified.csv`
records who checked what). Generated answers can be wrong if the generator has a bug; checking them by eye
guards against that.

## Measuring

**29. How do you measure extraction?**
Field-level accuracy: for each field, the share of invoices where our normalised value equals the true one
(amounts to the cent, dates in ISO form, invoice number by its key; a strict exact-characters version is
reported too). Reported separately for text PDFs and scans, and for seen vs unseen layouts. When a field is
truly absent, "missing" is the correct answer.

**30. Why report text PDFs and scans separately?**
They are different problems. Text PDFs give exact text, so errors there are rule errors; scans add OCR
errors. One blended number would hide how much worse scans are.

**31. Precision and recall for the flags: which matters more for AP?**
Precision: of the invoices we flagged, how many really had that problem. Recall: of the real problems, how
many we caught. For duplicates and arithmetic, recall matters more, because a missed duplicate is money
paid twice, while a false alarm costs a clerk a minute. But too many false alarms and people stop reading
the queue, so both are reported, per flag type.

**32. What did you do with the false alarms and misses?**
Every one is listed in `reports/test/failure_cases.md` with its cause, and the report groups them by type.

## Limitations and next steps

**33. What are the main limitations?**
Synthetic data is cleaner than real mail; the labels and table headers are rule-based, so a very unusual
layout needs new synonyms; the rupee repair has the weak spot in Q24; scan line items are less reliable
than header fields; one language (English) only.

**34. What would you do next?**
Test on a small set of real, anonymised invoices; learn label positions per vendor from past invoices;
use a layout-aware model (e.g. a document-understanding transformer) for line items on scans; add a
Tesseract model trained with the ₹ sign; and send every repaired invoice to the queue at low priority.

## Results (held-out test set, rules frozen before the run)

**35. What are your headline numbers?**
On the 61 held-out test invoices, 84% of fields were right on text PDFs and 82% on scans. On the four
layouts the rules were tuned on, that's 100% and 98%; on the two layouts never seen before, 71% and 61%.
7 of 11 planted duplicates, arithmetic errors and high amounts were caught, with 1 false alarm, plus all 6
missing or unreadable fields. Both decoys were correctly left alone.

**36. Why so much worse on the unseen layouts?**
Rule-based extraction relies on labels and positions it has seen. Layout F prints the totals as a band with
the values further below the labels than the rules looked, and layout D prints the invoice details in a
sidebar next to the table (in white on black on the scans). The pipeline mostly didn't guess there: it
reported the fields as missing or unreadable, so they went to a person. That's why the precision of those flags is
low (false alarms), while their recall is 100%.

**37. Did you change anything after seeing the test results?**
Yes, two general fixes (look a bit further below a label; leave only the table's own words out of the label
search). They're reported separately as "after the fixes": 94% of test fields right, text PDFs 100%. They
are not the official result, because they were made after seeing the test set. The official numbers can be
reproduced from the `rules-frozen` git tag.

**38. Why is precision for missing/unreadable fields so low?**
When the pipeline can't find a value on an unfamiliar layout, it raises "missing" or "unreadable" instead of
guessing. On the test set that's 68 false alarms, all on the two unseen layouts. Only 3 values were read
wrongly without a warning: two scan dates that took the due date printed below them, and one total whose ₹
was read as a 7 (that one was caught as a high-amount alarm). For AP, a false alarm costs a minute of
checking; a silently wrong total costs money.

**39. How do you know your answer key is right?**
All 160 key values on the 32 test text PDFs were checked against the PDFs' own text layer by a script, and
all agree. 12 scans (72 values) were compared by eye, and all agree. I then checked 10 more scans by hand
myself (60 values, `docs/SPOT_CHECK.md`), and all agree too. So 54 of the 61 test invoices were checked
against the documents themselves.

**40. What did the code review before the freeze find?**
Two blockers. First, the ₹ repair could turn a round amount like ₹300.00 into ₹0.00 and hide a real error.
Second, nothing was committed yet, so the freeze couldn't be proven. Plus ten smaller issues: decimal tax
rates like 8.875% were misread, repairs weren't visible in the review queue, and some labels could be
mistaken on new layouts. All the important ones were fixed before the freeze, with tests.
