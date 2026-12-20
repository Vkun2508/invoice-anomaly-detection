"""Checks on the synthetic dataset. They only READ data/truth/*.csv and data/invoices/ (no regeneration):
run `python scripts/01_generate_invoices.py` first."""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
TRUTH = ROOT / "data" / "truth"
INVOICES = ROOT / "data" / "invoices"

FIELDS_COLS = ["file", "split", "source_type", "pages", "vendor_id", "vendor_name", "layout", "seen_layout", "invoice_number",
               "invoice_date", "date_printed", "currency", "subtotal", "discount", "fees", "tax", "round_off", "total",
               "tax_rates", "line_item_count", "absent_fields", "unreadable_fields", "hidden_values"]
LINE_COLS = ["file", "line_no", "description", "quantity", "unit_price", "amount"]
ANOM_COLS = ["file", "anomaly_type", "fields", "related_file", "is_decoy", "note"]


def read(name):
    return pd.read_csv(TRUTH / name, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def fields():
    return read("fields.csv")


@pytest.fixture(scope="module")
def items():
    return read("line_items.csv")


@pytest.fixture(scope="module")
def anoms():
    return read("anomalies.csv")


def dec(s):
    return Decimal(s) if s else Decimal(0)


def q2(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def lines_by_file(items):
    out = defaultdict(list)
    for r in items.itertuples():
        out[r.file].append((dec(r.quantity), dec(r.unit_price), dec(r.amount)))
    return out


def total_relation(row):
    return dec(row.subtotal) - dec(row.discount) + dec(row.fees) + dec(row.tax) + dec(row.round_off)


def test_columns(fields, items, anoms):
    assert list(fields.columns) == FIELDS_COLS
    assert list(items.columns) == LINE_COLS
    assert list(anoms.columns) == ANOM_COLS


def test_files_exist(fields):
    missing = [f for f in fields["file"] if not (INVOICES / f).is_file()]
    assert not missing, missing[:5]
    assert fields["file"].is_unique


def test_money_invariants_clean_invoices(fields, items, anoms):
    arith = set(anoms.loc[(anoms.anomaly_type == "arithmetic") & (anoms.is_decoy == "0"), "file"])
    lines = lines_by_file(items)
    checked = 0
    for row in fields.itertuples():
        absent, unreadable = set(row.absent_fields.split("|")), set(row.unreadable_fields.split("|"))
        if row.file in arith or (absent | unreadable) & {"tax", "total"}:
            continue
        ls = lines[row.file]
        assert len(ls) == int(row.line_item_count), row.file
        assert sum(a for _, _, a in ls) == dec(row.subtotal), f"{row.file}: lines do not sum to subtotal"
        for q, p, a in ls:
            assert q2(q * p) == a, f"{row.file}: line amount != round(qty*price)"
        assert total_relation(row) == dec(row.total), f"{row.file}: total relation broken"
        checked += 1
    assert checked > 100


def test_arithmetic_anomalies_break_exactly_their_relation(fields, items, anoms):
    lines = lines_by_file(items)
    byfile = fields.set_index("file")
    rows = anoms[(anoms.anomaly_type == "arithmetic") & (anoms.is_decoy == "0")]
    assert len(rows) == 10
    kinds = defaultdict(int)
    for a in rows.itertuples():
        row, ls = byfile.loc[a.file], lines[a.file]
        sum_ok = sum(x for _, _, x in ls) == dec(row.subtotal)
        bad_lines = [i for i, (q, p, x) in enumerate(ls) if q2(q * p) != x]
        tot_ok = total_relation(row) == dec(row.total)
        kind = a.note.split(":")[0]
        kinds[kind] += 1
        if kind == "total_mismatch":
            assert sum_ok and not bad_lines and not tot_ok, a.file
        elif kind == "line_amount_mismatch":
            assert len(bad_lines) == 1 and sum_ok and tot_ok, a.file
            assert f"line {bad_lines[0] + 1} " in a.note
        elif kind == "subtotal_mismatch":
            assert not sum_ok and not bad_lines and tot_ok, a.file
        else:
            pytest.fail(f"unknown arithmetic note: {a.note}")
    assert dict(kinds) == {"total_mismatch": 4, "line_amount_mismatch": 3, "subtotal_mismatch": 3}


def test_split_minimums_and_rules(fields, anoms):
    split = dict(zip(fields["file"], fields["split"]))
    real = anoms[anoms.is_decoy == "0"]
    test = lambda t, d=real: sum(split[f] == "test" for f in d.loc[d.anomaly_type == t, "file"])
    for t, n in (("duplicate", 3), ("arithmetic", 3), ("high_amount", 2), ("missing_field", 3), ("unreadable_field", 2)):
        assert test(t) >= n, f"test split has {test(t)} {t}, needs {n}"
    collisions = anoms[(anoms.is_decoy == "1") & (anoms.anomaly_type == "duplicate")]
    assert sum(split[f] == "test" for f in collisions["file"]) >= 1
    assert set(fields.loc[fields.vendor_id.isin(["V04", "V08"]), "split"]) == {"test"}
    assert not set(fields.loc[fields.split == "dev", "vendor_id"]) & {"V04", "V08"}
    for a in real[real.anomaly_type == "duplicate"].itertuples():
        assert split[a.file] == split[a.related_file], a.file


def test_planted_counts(anoms):
    real = anoms[anoms.is_decoy == "0"].anomaly_type.value_counts().to_dict()
    assert real == {"duplicate": 12, "arithmetic": 10, "high_amount": 6, "missing_field": 10, "unreadable_field": 4}
    decoys = anoms[anoms.is_decoy == "1"].anomaly_type.value_counts().to_dict()
    assert decoys == {"duplicate": 2, "high_amount": 2}


def test_text_layers(fields):
    for row in fields.itertuples():
        path = INVOICES / row.file
        if row.source_type == "image":
            assert path.suffix in (".png", ".jpg")
            continue
        with pymupdf.open(path) as doc:
            assert len(doc) == int(row.pages), row.file
            text = "".join(p.get_text() for p in doc)
        if row.source_type == "text_pdf":
            assert row.vendor_name in text, f"{row.file}: vendor name not in text layer"
        else:
            assert len(text.strip()) < 10, f"{row.file}: scanned PDF has a text layer"
