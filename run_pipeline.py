"""Run the whole pipeline on a folder of invoices.

    python run_pipeline.py --input samples --out outputs/samples
    python run_pipeline.py --input data/invoices --out outputs

Reads every PDF/PNG/JPG under --input (sub-folders included), extracts the fields, runs the checks
and writes three CSV files to --out: invoices.csv, line_items.csv and review_queue.csv.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from invoice_pipeline import config
from invoice_pipeline.checks import run_checks
from invoice_pipeline.export import export_all
from invoice_pipeline.fields import extract_record
from invoice_pipeline.models import Flag, InvoiceRecord
from invoice_pipeline.reader import read_document


def find_invoice_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*")
                  if p.is_file() and p.suffix.lower() in config.SUPPORTED_EXTENSIONS)


def process_file(path: Path, base: Path) -> InvoiceRecord:
    name = path.relative_to(base).as_posix()
    try:
        record = extract_record(read_document(path))
    except Exception as error:          # a broken file must not stop the whole batch
        record = InvoiceRecord(source_file=name)
        record.flags.append(Flag("unreadable_file", ["file"], f"The file could not be read: {error}", "high"))
        return record
    record.source_file = name           # keep the path relative to the input folder
    return record


def run(input_dir: Path, out_dir: Path, workers: int = 4, quiet: bool = False) -> list[InvoiceRecord]:
    files = find_invoice_files(input_dir)
    if not files:
        raise SystemExit(f"No invoice files (.pdf, .png, .jpg) found under {input_dir}")
    start = time.time()
    if not quiet:
        print(f"Reading {len(files)} invoices from {input_dir} ...")
    # Several files at once: OCR waits on the Tesseract program, so threads speed this up.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        records = list(pool.map(lambda p: process_file(p, input_dir), files))
    run_checks(records)
    paths = export_all(records, out_dir)
    if not quiet:
        flagged = sum(1 for r in records if r.flags)
        print(f"Done in {time.time() - start:.0f}s. {len(records)} invoices, {flagged} sent to the review queue.")
        for kind, path in paths.items():
            print(f"  {kind:<13} {path}")
    return records


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Extract invoice fields and flag anomalies for AP review.")
    parser.add_argument("--input", default="samples", help="folder with invoice files (default: samples)")
    parser.add_argument("--out", default="outputs", help="folder for the CSV files (default: outputs)")
    parser.add_argument("--workers", type=int, default=4, help="files processed at the same time")
    args = parser.parse_args(argv)
    input_dir = Path(args.input)
    if not input_dir.is_dir():
        sys.exit(f"Input folder not found: {input_dir}")
    run(input_dir, Path(args.out), args.workers)


if __name__ == "__main__":
    main()
