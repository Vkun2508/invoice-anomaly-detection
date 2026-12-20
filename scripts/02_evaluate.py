"""Measure how well the pipeline did, against the answer keys in data/truth/.

    python run_pipeline.py --input data/invoices --out outputs      (run the pipeline on everything)
    python scripts/02_evaluate.py --split test                       (score the current code -> reports/test_after_fix/)
    python scripts/02_evaluate.py --split test --outputs reports/test/frozen_outputs   (official -> reports/test/)

Two questions:
  1. Extraction: for each field, what share of invoices got the right value?
     Reported separately for text PDFs and scans, because they behave very differently.
  2. Flags: for each anomaly type, precision (of the flags we raised, how many were real?) and
     recall (of the real problems, how many did we catch?). Every false alarm and every miss is
     listed in failure_cases.md so we can see WHY it happened.

Writes reports/<split>/ (frozen outputs) or reports/<split>_after_fix/ (anything else): extraction_accuracy.csv, line_items.csv, flag_metrics.csv, decoys.csv,
failure_cases.md, summary.md and figures/accuracy_by_field.png.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from invoice_pipeline.normalize import invoice_number_key  # noqa: E402

FIELDS = ["vendor", "invoice_number", "invoice_date", "currency", "subtotal", "tax", "total"]
MONEY = {"subtotal", "tax", "total"}
# Extracted and used by the arithmetic check, but not on the brief's list: scored in their own table.
# Empty in the answer key means "not printed", and then the pipeline must also leave it empty.
EXTRA_FIELDS = ["discount", "fees", "round_off"]
FLAG_TYPES = ["duplicate", "arithmetic", "high_amount", "missing_field", "unreadable_field"]
SCAN_TYPES = {"scanned_pdf", "image"}
NOT_READ = {"missing", "unreadable", "low_confidence"}


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def dec(text: str) -> Decimal | None:
    return Decimal(text) if text not in ("", None) else None


def group_of(source_type: str) -> str:
    return "scan" if source_type in SCAN_TYPES else "text PDF"


# ---------------------------------------------------------------- extraction

def field_correct(field: str, truth: dict, pred: dict, status: str) -> tuple[bool, str]:
    """Is the pipeline's value right? Returns (correct, short explanation when wrong)."""
    hidden = set(filter(None, truth["absent_fields"].split("|"))) | set(filter(None, truth["unreadable_fields"].split("|")))
    if field in hidden:
        ok = status in NOT_READ
        return ok, "" if ok else f"not on the page / not readable, but pipeline read '{pred_value(field, pred)}'"
    expected = truth_value(field, truth)
    got = pred_value(field, pred)
    if field == "invoice_number":
        ok = bool(got) and invoice_number_key(got) == invoice_number_key(expected)
    elif field in MONEY:
        ok = dec(got) is not None and dec(got) == dec(expected)
    else:
        ok = got == expected
    if ok:
        return True, ""
    if not got:
        return False, f"expected '{expected}', pipeline status '{status}'"
    return False, f"expected '{expected}', got '{got}'"


def truth_value(field: str, truth: dict) -> str:
    return truth["vendor_id"] if field == "vendor" else truth[field]


def pred_value(field: str, pred: dict) -> str:
    return pred["vendor_id"] if field == "vendor" else pred[field]


def parse_status(text: str) -> dict:
    return dict(part.split("=", 1) for part in text.split("; ") if "=" in part)


# ---------------------------------------------------------------- flags

def flag_units(rows: list[dict], kind: str) -> set:
    """What one 'item' is for each anomaly type: a (file, field) pair for field problems, else a file."""
    units = set()
    for r in rows:
        if r["kind"] != kind:
            continue
        if kind in ("missing_field", "unreadable_field"):
            units |= {(r["file"], f) for f in r["fields"].split("|") if f}
        else:
            units.add(r["file"])
    return units


def prf(tp: int, fp: int, fn: int) -> tuple[float | None, float | None, float | None]:
    """Precision, recall, F1. None ("n/a") when there is nothing to divide by: no flags raised gives
    no precision, no real cases gives no recall."""
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p is not None and r is not None and p + r else None
    return p, r, f


def fmt(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def pct(text: str) -> str:
    return "n/a" if text == "n/a" else f"{float(text):.0%}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="test", choices=["dev", "test", "all"])
    parser.add_argument("--outputs", default=str(ROOT / "outputs"), help="folder with the pipeline's CSVs")
    parser.add_argument("--truth", default=str(ROOT / "data" / "truth"))
    parser.add_argument("--report-name", default="",
                        help="folder under reports/ (default: <split> for the frozen outputs, else <split>_after_fix)")
    args = parser.parse_args()

    # reports/dev and reports/test hold the official results of the frozen run: only the frozen outputs may
    # write there, so re-running the evaluation on newer code can never overwrite them.
    frozen = Path(args.outputs).resolve() == (ROOT / "reports" / "test" / "frozen_outputs").resolve()
    out_dir = ROOT / "reports" / (args.report_name or (args.split if frozen else f"{args.split}_after_fix"))
    if out_dir.name in ("dev", "test") and not frozen:
        sys.exit("reports/dev and reports/test hold the official frozen results. Score the frozen run with "
                 "--outputs reports/test/frozen_outputs, or choose another --report-name.")
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)
    truth_rows = read_csv(Path(args.truth) / "fields.csv")
    truth_items = read_csv(Path(args.truth) / "line_items.csv")
    truth_anoms = read_csv(Path(args.truth) / "anomalies.csv")
    preds = {r["source_file"]: r for r in read_csv(Path(args.outputs) / "invoices.csv")}
    pred_items = read_csv(Path(args.outputs) / "line_items.csv")
    pred_flags = read_csv(Path(args.outputs) / "flags.csv")

    in_split = (lambda f: True) if args.split == "all" else (lambda f: f.startswith(args.split + "/"))
    truths = {t["file"]: t for t in truth_rows if in_split(t["file"])}
    missing_preds = [f for f in truths if f not in preds]
    if missing_preds:
        sys.exit(f"{len(missing_preds)} invoices have no pipeline output (e.g. {missing_preds[0]}). "
                 f"Run: python run_pipeline.py --input data/invoices --out outputs")

    # ------------------------------------------------ 1. field accuracy
    counts = defaultdict(lambda: [0, 0])          # (group, field) -> [correct, total]
    errors = []
    for file, truth in truths.items():
        pred = preds[file]
        status = parse_status(pred["field_status"])
        for field in FIELDS:
            ok, why = field_correct(field, truth, pred, status.get(field, "missing"))
            for group in (group_of(truth["source_type"]), truth["source_type"],
                          "unseen layout" if truth["seen_layout"] == "no" else "seen layout", "all"):
                counts[(group, field)][0] += ok
                counts[(group, field)][1] += 1
            if not ok:
                errors.append({"file": file, "source_type": truth["source_type"], "layout": truth["layout"],
                               "field": field, "problem": why})
        for field in EXTRA_FIELDS:
            ok = dec(pred[field]) == dec(truth[field])
            for group in (group_of(truth["source_type"]), "all"):
                counts[("extra", group, field)][0] += ok
                counts[("extra", group, field)][1] += 1
            if not ok:
                errors.append({"file": file, "source_type": truth["source_type"], "layout": truth["layout"],
                               "field": field, "problem": f"expected '{truth[field]}', got '{pred[field]}'"})
        # strict invoice-number accuracy (exact characters), reported as a side note
        exp, got = truth["invoice_number"], pred["invoice_number"]
        if exp:
            counts[("strict", "invoice_number")][0] += exp == got
            counts[("strict", "invoice_number")][1] += 1

    groups = ["text PDF", "scan", "text_pdf", "scanned_pdf", "image", "seen layout", "unseen layout", "all"]
    with open(out_dir / "extraction_accuracy.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group", "invoices"] + FIELDS + ["all fields"])
        for g in groups:
            n = counts[(g, "vendor")][1]
            if not n:
                continue
            correct = sum(counts[(g, fl)][0] for fl in FIELDS)
            total = sum(counts[(g, fl)][1] for fl in FIELDS)
            w.writerow([g, n] + [f"{counts[(g, fl)][0] / counts[(g, fl)][1]:.3f}" for fl in FIELDS]
                       + [f"{correct / total:.3f}"])

    # ------------------------------------------------ line items
    t_items, p_items = defaultdict(list), defaultdict(list)
    for r in truth_items:
        if r["file"] in truths:
            t_items[r["file"]].append(r)
    for r in pred_items:
        if r["source_file"] in truths:
            p_items[r["source_file"]].append(r)
    li = defaultdict(lambda: defaultdict(int))
    for file, items in t_items.items():
        g = group_of(truths[file]["source_type"])
        got = p_items.get(file, [])
        li[g]["invoices"] += 1
        li[g]["count_match"] += len(got) == len(items)
        li[g]["lines"] += len(items)
        for t, p in zip(items, got):
            numbers_ok = all(dec(t[c]) == dec(p[c]) for c in ("quantity", "unit_price", "amount"))
            desc_ok = SequenceMatcher(None, t["description"].lower(), p["description"].lower()).ratio() >= 0.9
            li[g]["numbers_match"] += numbers_ok
            li[g]["all_match"] += numbers_ok and desc_ok
    with open(out_dir / "line_items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group", "invoices", "line_count_matches", "lines", "numbers_match", "numbers_and_description_match"])
        for g, c in li.items():
            w.writerow([g, c["invoices"], f"{c['count_match'] / c['invoices']:.3f}", c["lines"],
                        f"{c['numbers_match'] / c['lines']:.3f}", f"{c['all_match'] / c['lines']:.3f}"])

    # ------------------------------------------------ 2. flags
    truth_flag_rows = [{"file": a["file"], "kind": a["anomaly_type"], "fields": a["fields"],
                        "related": a["related_file"]}
                       for a in truth_anoms if a["is_decoy"] == "0" and a["file"] in truths]
    pred_flag_rows = [{"file": r["source_file"], "kind": r["flag_type"], "fields": r["fields"],
                       "related": r["related_file"], "reason": r["reason"]}
                      for r in pred_flags if r["source_file"] in truths]
    metrics, failures = [], []
    for kind in FLAG_TYPES:
        if kind == "duplicate":
            # A duplicate is caught if the flag links the same two files (either one may be called the copy).
            t_pairs = {frozenset((r["file"], r["related"])) for r in truth_flag_rows if r["kind"] == kind}
            p_pairs = {frozenset((r["file"], r["related"])): r for r in pred_flag_rows if r["kind"] == kind}
            tp_set = t_pairs & set(p_pairs)
            fp_list = [p_pairs[k]["file"] for k in set(p_pairs) - t_pairs]
            fn_list = [sorted(k)[0] for k in t_pairs - set(p_pairs)]
        else:
            t_units, p_units = flag_units(truth_flag_rows, kind), flag_units(pred_flag_rows, kind)
            tp_set = t_units & p_units
            fp_list, fn_list = sorted(p_units - t_units, key=str), sorted(t_units - p_units, key=str)
        tp, fp, fn = len(tp_set), len(fp_list), len(fn_list)
        p, r, f1 = prf(tp, fp, fn)
        metrics.append({"anomaly_type": kind, "true_positives": tp, "false_positives": fp, "missed": fn,
                        "precision": fmt(p), "recall": fmt(r), "f1": fmt(f1)})
        for unit in fp_list:
            file = unit[0] if isinstance(unit, tuple) else unit
            field = unit[1] if isinstance(unit, tuple) else None     # the reason for THIS field
            reason = next((x["reason"] for x in pred_flag_rows if x["file"] == file and x["kind"] == kind
                           and (field is None or field in x["fields"].split("|"))), "")
            failures.append({"type": kind, "outcome": "false alarm", "file": file, "unit": str(unit),
                             "source_type": truths[file]["source_type"], "detail": reason})
        for unit in fn_list:
            file = unit[0] if isinstance(unit, tuple) else unit
            note = next((a["note"] for a in truth_anoms if a["file"] == file and a["anomaly_type"] == kind), "")
            failures.append({"type": kind, "outcome": "missed", "file": file, "unit": str(unit),
                             "source_type": truths[file]["source_type"],
                             "detail": note + " | pipeline: " + preds[file]["checks_not_run"]})

    # combined view: "the field needs a human" regardless of missing vs unreadable
    t_any = flag_units(truth_flag_rows, "missing_field") | flag_units(truth_flag_rows, "unreadable_field")
    p_any = flag_units(pred_flag_rows, "missing_field") | flag_units(pred_flag_rows, "unreadable_field")
    tp, fp, fn = len(t_any & p_any), len(p_any - t_any), len(t_any - p_any)
    p, r, f1 = prf(tp, fp, fn)
    metrics.append({"anomaly_type": "missing or unreadable (combined)", "true_positives": tp,
                    "false_positives": fp, "missed": fn, "precision": fmt(p), "recall": fmt(r),
                    "f1": fmt(f1)})
    with open(out_dir / "flag_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(metrics[0]))
        w.writeheader()
        w.writerows(metrics)

    # decoys: invoices built to look suspicious that must NOT be flagged
    decoys = []
    flagged_kinds = defaultdict(set)
    for r in pred_flag_rows:
        flagged_kinds[r["file"]].add(r["kind"])
    for a in truth_anoms:
        if a["is_decoy"] == "1" and a["file"] in truths:
            wrongly = a["anomaly_type"] in flagged_kinds[a["file"]]
            decoys.append({"file": a["file"], "looks_like": a["anomaly_type"], "note": a["note"],
                           "result": "WRONGLY FLAGGED" if wrongly else "correctly not flagged"})
    with open(out_dir / "decoys.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "looks_like", "note", "result"])
        w.writeheader()
        w.writerows(decoys)

    # other flag types (not in the answer key): unknown vendor, ambiguous date, unreadable file
    other = defaultdict(int)
    for r in pred_flag_rows:
        if r["kind"] not in FLAG_TYPES:
            other[r["kind"]] += 1

    # clean invoices (no planted problem) that still went to the review queue: the reviewer's cost
    # (both files of a planted duplicate pair count as involved: either one may be flagged as the copy)
    planted = {a["file"] for a in truth_anoms if a["is_decoy"] == "0"} | {a["related_file"] for a in truth_anoms
                                                                         if a["is_decoy"] == "0"}
    planted.discard("")
    priorities = defaultdict(set)
    for r in pred_flags:
        if r["source_file"] in truths:
            priorities[r["source_file"]].add(r["priority"])
    review = defaultdict(lambda: [0, 0, 0])      # group -> [clean invoices, any flag, high/medium flag]
    for file, truth in truths.items():
        if file in planted:
            continue
        for group in (group_of(truth["source_type"]), "all"):
            review[group][0] += 1
            review[group][1] += bool(priorities[file])
            review[group][2] += bool(priorities[file] & {"high", "medium"})

    # check coverage: on how many invoices each check could actually run
    coverage = defaultdict(lambda: defaultdict(int))
    for file, truth in truths.items():
        notes = preds[file]["checks_not_run"]
        for group in (group_of(truth["source_type"]), "all"):
            c = coverage[group]
            c["invoices"] += 1
            c["total and tax check"] += "total check not run" not in notes
            c["line checks"] += not ("line checks not run" in notes or "line-sum check not run" in notes)
            c["high-amount check"] += "high-amount check not run" not in notes

    # ------------------------------------------------ write the human-readable pages
    write_failures(out_dir / "failure_cases.md", args.split, errors, failures, preds, truths)
    write_summary(out_dir / "summary.md", args.split, truths, out_dir, metrics, decoys, other, counts,
                  review, coverage)
    make_chart(out_dir / "figures" / "accuracy_by_field.png", counts, args.split)
    print((out_dir / "summary.md").read_text(encoding="utf-8"))


def write_failures(path, split, errors, failures, preds, truths):
    lines = [f"# Failure cases ({split} split)", "",
             "Every extraction error, false alarm and missed anomaly, so the causes can be reviewed.", ""]
    lines += ["## Extraction errors", "", "| file | type | layout | field | problem |", "|---|---|---|---|---|"]
    lines += [f"| {e['file']} | {e['source_type']} | {e['layout']} | {e['field']} | {e['problem']} |" for e in errors]
    lines += ["", "## Flag errors", "", "| anomaly type | outcome | file | type | detail |", "|---|---|---|---|---|"]
    lines += [f"| {x['type']} | {x['outcome']} | {x['file']} | {x['source_type']} | "
              f"{x['detail'].replace('|', '/')[:400]} |" for x in failures]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_summary(path, split, truths, out_dir, metrics, decoys, other, counts, review, coverage):
    by_type = defaultdict(int)
    for t in truths.values():
        by_type[t["source_type"]] += 1
    acc = read_csv(out_dir / "extraction_accuracy.csv")
    lines = [f"# Evaluation summary ({split} split)", "",
             f"{len(truths)} invoices: " + ", ".join(f"{n} {k}" for k, n in sorted(by_type.items())), "",
             "## Field accuracy (share of invoices with the right value)", "",
             "| group | n | " + " | ".join(FIELDS) + " | all fields |",
             "|---|---|" + "---|" * (len(FIELDS) + 1)]
    for row in acc:
        lines.append(f"| {row['group']} | {row['invoices']} | "
                     + " | ".join(f"{float(row[f]):.0%}" for f in FIELDS) + f" | {float(row['all fields']):.0%} |")
    lines += ["", "Other money fields (empty when not printed; the pipeline must then leave them empty too):", "",
              "| group | " + " | ".join(EXTRA_FIELDS) + " |", "|---|" + "---|" * len(EXTRA_FIELDS)]
    for g in ("text PDF", "scan", "all"):
        if counts[("extra", g, EXTRA_FIELDS[0])][1]:
            lines.append(f"| {g} | " + " | ".join(
                f"{counts[('extra', g, f)][0] / counts[('extra', g, f)][1]:.0%}" for f in EXTRA_FIELDS) + " |")
    strict = counts[("strict", "invoice_number")]
    if strict[1]:
        lines += ["", f"Invoice number, exact characters (not just the matching key): "
                      f"{strict[0]}/{strict[1]} = {strict[0] / strict[1]:.0%}."]
    li = read_csv(out_dir / "line_items.csv")
    lines += ["", "## Line items", "", "| group | invoices | line count right | lines | numbers right | numbers + description right |",
              "|---|---|---|---|---|---|"]
    lines += [f"| {r['group']} | {r['invoices']} | {float(r['line_count_matches']):.0%} | {r['lines']} | "
              f"{float(r['numbers_match']):.0%} | {float(r['numbers_and_description_match']):.0%} |" for r in li]
    lines += ["", "## Anomaly flags", "", "| type | caught | false alarms | missed | precision | recall | F1 |",
              "|---|---|---|---|---|---|---|"]
    lines += [f"| {m['anomaly_type']} | {m['true_positives']} | {m['false_positives']} | {m['missed']} | "
              f"{pct(m['precision'])} | {pct(m['recall'])} | {pct(m['f1'])} |" for m in metrics]
    ok = sum(d["result"].startswith("correctly") for d in decoys)
    lines += ["", f"## Decoys: {ok}/{len(decoys)} correctly not flagged", ""]
    lines += [f"- {d['file']} (looks like {d['looks_like']}): {d['result']}. {d['note']}" for d in decoys]
    if other:
        lines += ["", "Other flags raised (not scored): " + ", ".join(f"{k} x{v}" for k, v in other.items())]
    lines += ["", "## Clean invoices sent to review", "",
              "Invoices with no planted problem that still went to the review queue (the reviewer's wasted time).", "",
              "| group | clean invoices | sent to review (any flag) | with a high/medium flag |", "|---|---|---|---|"]
    for g in ("text PDF", "scan", "all"):
        n, anyf, hm = review[g]
        if n:
            lines.append(f"| {g} | {n} | {anyf} ({anyf / n:.0%}) | {hm} ({hm / n:.0%}) |")
    lines += ["", "## Check coverage", "", "On how many invoices each check could run (the rest are listed in "
              "`checks_not_run` in invoices.csv, with the reason).", "",
              "| group | invoices | total and tax check | line checks | high-amount check |", "|---|---|---|---|---|"]
    for g in ("text PDF", "scan", "all"):
        c = coverage[g]
        if c["invoices"]:
            lines.append(f"| {g} | {c['invoices']} | " + " | ".join(
                f"{c[k]} ({c[k] / c['invoices']:.0%})" for k in ("total and tax check", "line checks", "high-amount check")) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_chart(path, counts, split):
    """Grouped bars: field accuracy for text PDFs vs scans (a static PNG for the PDF report).

    Follows the dataviz method: bars from a zero baseline, thin (<= 24 px at print size) with a 4 px
    rounded data end and a square base, a 2 px gap between the pair, the first two slots of the
    validated categorical palette, a legend, recessive grid, text in text ink, and direct labels only
    on the bars below 100% (the full numbers are in the table printed next to the chart).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MplPath

    ink, ink_2, grid = "#191919", "#666666", "#e6e6e6"
    series = [("text PDF", "#257de0"), ("scan", "#f47230")]          # categorical slots 1 and 2
    labels = ["vendor", "invoice no.", "date", "currency", "subtotal", "tax", "total"]

    dpi, fig_w, fig_h = 200, 8.0, 3.4
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)
    ax = fig.add_axes([0.08, 0.16, 0.9, 0.66])                    # fixed box, so pixel sizes are known
    ax.set_xlim(-0.6, len(FIELDS) - 0.4)
    ax.set_ylim(0, 105)

    # Sizes are given in pixels at print size (the PNG is shown about 0.5x in the A4 report).
    print_scale = 2.0
    px_per_x = 0.9 * fig_w * dpi / (len(FIELDS) - 0.4 + 0.6)
    px_per_y = 0.66 * fig_h * dpi / 105
    bar_w = min(24 * print_scale / px_per_x, 0.36)
    gap = 2 * print_scale / px_per_x
    rx, ry = 4 * print_scale / px_per_x, 4 * print_scale / px_per_y

    def bar_path(x0, x1, h):
        r_y = min(ry, h)
        r_x = rx * (r_y / ry) if ry else 0
        verts = [(x0, 0), (x0, h - r_y), (x0, h), (x0 + r_x, h), (x1 - r_x, h), (x1, h), (x1, h - r_y),
                 (x1, 0), (x0, 0)]
        codes = [MplPath.MOVETO, MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3, MplPath.LINETO,
                 MplPath.CURVE3, MplPath.CURVE3, MplPath.LINETO, MplPath.CLOSEPOLY]
        return MplPath(verts, codes)

    for i, (group, colour) in enumerate(series):
        for j, field in enumerate(FIELDS):
            right, total = counts[(group, field)]
            value = right / total * 100 if total else 0
            x0 = j - gap / 2 - bar_w if i == 0 else j + gap / 2
            if value > 0:
                ax.add_patch(PathPatch(bar_path(x0, x0 + bar_w, value), facecolor=colour, edgecolor="none"))
            if total and value < 99.5:                               # selective labels: only the misses
                ax.text(x0 + bar_w / 2, value + 1.5, f"{value:.0f}%", ha="center", va="bottom",
                        fontsize=7, color=ink)
        ax.bar([0], [0], color=colour, label=group)                  # legend handle only

    ax.set_xticks(range(len(FIELDS)), labels, fontsize=8, color=ink)
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=7, color=ink_2)
    ax.tick_params(length=0)
    ax.yaxis.grid(True, color=grid, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#999999")
    fig.text(0.08, 0.93, f"Share of invoices with the field read correctly ({split} set)",
             fontsize=10, color=ink, ha="left", va="center")
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2,
              labelcolor=ink, handlelength=1.0, borderaxespad=0.2)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
