"""Invoice processing pipeline: read invoices, extract fields, normalise them, flag anomalies.

Modules, in the order data flows through them:
    reader.py      file -> pages of words with positions (text layer, or OCR for scans)
    fields.py      words -> header fields (vendor, invoice number, date, currency, amounts)
    line_items.py  words -> line items table
    normalize.py   messy text -> clean values (dates, amounts, currency codes, matching keys)
    checks.py      records -> flags with plain-English reasons
    export.py      records -> CSV files
"""
