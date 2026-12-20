"""Generate the synthetic invoice dataset described in docs/DATASET_SPEC.md.

Run from the project folder:
    python scripts/01_generate_invoices.py            # seed 2026
    python scripts/01_generate_invoices.py --seed 7

It deletes and rebuilds data/invoices/, data/truth/ and samples/, prints a summary and runs a
self-check (exits non-zero if the dataset breaks the spec's minimums or money rules).
All companies are fictional. Same seed -> identical answer keys.
"""

import argparse
import copy
import csv
import datetime as dt
import hashlib
import importlib
import io
import json
import math
import random
import re
import shutil
import sys
import time
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal as D
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter

pymupdf.TOOLS.mupdf_display_errors(False)  # Fira Mono prints harmless charstring warnings on rasterising
ROOT = Path(__file__).resolve().parents[1]
INV_DIR, TRUTH_DIR, SAMPLE_DIR = ROOT / "data" / "invoices", ROOT / "data" / "truth", ROOT / "samples"
W, H = 595, 842  # A4 in points
GRAY, BLACK, WHITE = (0.38, 0.38, 0.38), (0, 0, 0), (1, 1, 1)
BUYER = ["Nilgiri Fresh Foods Pvt Ltd", "41 Race Course Road", "Coimbatore 641018"]


def q2(x):
    return D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def q0(x):
    return D(x).quantize(D("1"), rounding=ROUND_HALF_UP)


# --------------------------------------------------------------------------- vendors
def cat(*items):
    return [(d, D(str(p)), k) for d, p, k in items]


COMMON = dict(rnd=False, disc=(0, ()), fees=[], tot_code=False, cod=None, neg="minus", dec=False)
VENDORS = {
    "V01": dict(COMMON, layout="A", fmt="in", sym="₹", pos="pre", code="INR", datef="dmy/", title="TAX INVOICE",
        addr=["Plot 14, SIDCO Industrial Estate", "Coimbatore 641021, Tamil Nadu"], taxid="GSTIN 33AABCS1234F1Z5",
        l_num="Invoice No.", l_date="Invoice Date", l_bill="Bill To", l_sub="Subtotal", l_tot="Total",
        hdr=["S.No", "Description", "Qty", "Rate", "Amount"], taxes=[("GST @ {}%", D("0.18"))],
        disc=(0.3, (5, 10)), cod="suffix", typical=55000, n=(4, 9), count=15, numfmt="SE/2026/{n:04d}", start=18,
        foot="Subject to Coimbatore jurisdiction. This is a computer generated invoice. E.&O.E.",
        catalog=cat(("MCB 32A Double Pole", 450, "i"), ("LED Panel Light 18W", 620, "i"), ("Copper Wire 2.5mm 90m coil", 2850, "i"),
                    ("Distribution Board 8-Way", 3400, "i"), ("Ceiling Fan 1200mm", 2650, "i"), ("Modular Switch Plate", 180, "i"),
                    ("Industrial Socket 63A", 1250, "i"), ("Contactor 25A", 1900, "i"), ("Servo Stabilizer 5kVA", 14500, "i"),
                    ("Cable Tray 2m", 780, "i"), ("Earthing Kit", 2200, "i"))),
    "V02": dict(COMMON, layout="B", fmt="in", sym="Rs.", pos="pre_sp", code="INR", datef="dmy-", title="INVOICE",
        addr=["Survey 88/2, Kurichi Road", "Coimbatore 641021"], taxid="GSTIN 33AAACD5678K1Z2",
        l_num="Bill No.", l_date="Date", l_bill="Billed To", l_sub="Sub Total", l_tot="Grand Total",
        hdr=["Sl.", "Particulars", "Qty", "Rate", "Amount"], taxes=[("CGST @ {}%", D("0.09")), ("SGST @ {}%", D("0.09"))],
        rnd=True, neg="brackets", typical=120000, n=(3, 8), count=15, numfmt="{n}", start=1010,
        fees=[(0.4, "Freight Charges", "pct", (0.008, 0.02))],
        foot="Goods once sold will not be taken back. Payment due within 30 days of bill date.",
        catalog=cat(("Corrugated Box 5-ply 18x12x10", 38, "i"), ("BOPP Tape 48mm", 52, "i"), ("Stretch Film 500mm", 320, "i"),
                    ("Bubble Wrap Roll 100m", 780, "i"), ("HDPE Bag 12x16", 6.5, "i"), ("Pallet Wrap 20 micron", 410, "i"),
                    ("Carton Sealing Strap", 95, "i"), ("Laminated Pouch 250g", 4.75, "i"), ("Edge Protector 1m", 14, "i"))),
    "V03": dict(COMMON, layout="C", fmt="us", sym="", pos="pre", code="INR", datef="dMy", title="INVOICE",
        addr=["12 Avinashi Road", "Coimbatore 641018"], taxid="GSTIN 33AAECG4321L1ZP",
        l_num="Invoice #", l_date="Date", l_bill="Bill To", l_sub="Subtotal", l_tot="Total",
        hdr=["#", "Item", "Qty", "Unit Price", "Amount (INR)"], taxes=[("GST {}%", D("0.18"))],
        disc=(0.3, (5, 10)), fees=[(1.0, "Shipping Charges", "flat", (150, 450))], typical=18000, n=(4, 9), count=15,
        numfmt="GL-{n:05d}", start=31, foot="Thank you for choosing Greenleaf. Queries: accounts@greenleaf.example",
        catalog=cat(("A4 Copier Paper 75gsm ream", 245, "i"), ("Ballpoint Pens Box of 50", 310, "i"), ("Stapler Heavy Duty", 520, "i"),
                    ("File Folders pack of 25", 275, "i"), ("Whiteboard Markers set", 190, "i"), ("Printer Toner Cartridge", 3400, "i"),
                    ("Desk Organiser", 640, "i"), ("Sticky Notes 3x3", 85, "i"), ("Wall Clock", 720, "i"))),
    "V04": dict(COMMON, layout="D", fmt="in", sym="₹", pos="pre", code="INR", datef="iso", title="INVOICE",
        addr=["Gate 3, Transport Nagar", "Coimbatore 641035"], taxid="GSTIN 33AAGCC9876M1ZQ",
        l_num="Invoice Ref.", l_date="Invoice Date", l_bill="Consignee", l_sub="Taxable Value", l_tot="Invoice Total",
        hdr=["No.", "Service", "Qty", "Rate", "Amount"], taxes=[("IGST {}%", D("0.18"))],
        fees=[(1.0, "Fuel Surcharge", "pct", (0.04, 0.09))], typical=85000, n=(3, 6), count=14,
        numfmt="CFL/26-27/{n:04d}", start=25, foot="Carrier liability limited as per Carriage by Road Act.",
        catalog=cat(("FTL CBE-Chennai 10T", 24500, "i"), ("FTL CBE-Bengaluru 9T", 28900, "i"), ("LTL Cargo CBE-Kochi kg", 11.5, "i"),
                    ("Loading & Unloading", 3800, "i"), ("Warehouse Storage day", 650, "i"), ("Cold Chain CBE-Madurai", 18500, "i"),
                    ("Pallet Handling each", 95, "i"), ("Docket Charges", 450, "i"))),
    "V05": dict(COMMON, layout="E", fmt="us", sym="$", pos="pre", code="USD", datef="mdy/", title="INVOICE",
        addr=["800 Market Street, Suite 400", "Portland, OR 97205, USA"], taxid="EIN 84-1234567",
        l_num="Invoice #", l_date="Invoice Date", l_bill="Bill To", l_sub="Subtotal", l_tot="Total",
        hdr=["#", "Description", "Qty", "Unit Price", "Amount"], taxes=[("Sales Tax ({}%)", D("0.08875"))],
        disc=(0.3, (5, 10)), tot_code=True, neg="brackets", typical=6500, n=(3, 10), count=15, numfmt="QS-2026-{n:03d}", start=17,
        foot="Net 30. Late payments accrue 1.5% interest per month.",
        catalog=cat(("API Calls per 1,000", 12.5, "i"), ("Platform Seat Pro month", 49, "i"), ("Support Hours", 120, "i"),
                    ("Storage 100GB Block", 22, "i"), ("Sandbox Environment", 75, "i"), ("SSO Add-on", 15, "i"),
                    ("Audit Log Retention", 9, "i"), ("Data Export Job", 35, "i"), ("Training Session hr", 150, "i"),
                    ("Premium Connector", 60, "i"))),
    "V06": dict(COMMON, layout="A", fmt="us", sym="$", pos="pre", code="USD", datef="Mdy", title="INVOICE",
        addr=["2210 Harbor Point Drive", "Baltimore, MD 21224, USA"], taxid="EIN 47-7654321",
        l_num="Invoice Number", l_date="Date", l_bill="Sold To", l_sub="Subtotal", l_tot="Total Due",
        hdr=["Line", "Item Description", "Quantity", "Unit Price", "Total"], taxes=[("Sales Tax {}%", D("0.07"))],
        fees=[(1.0, "Shipping & Handling", "flat", (25, 95))], typical=2400, n=(4, 9), count=15, numfmt="{n}", start=3120,
        foot="Terms: Net 30. Returns accepted within 14 days with receipt.",
        catalog=cat(("Hex Bolts M10 box of 100", 18.4, "i"), ("Cordless Drill 18V", 129, "i"), ("Claw Hammer 16oz", 14.5, "i"),
                    ("Torque Wrench 1/2in", 62, "i"), ("Safety Gloves pair", 4.2, "i"), ("PVC Pipe 2in x 10ft", 11.8, "i"),
                    ("Paint Roller Kit", 9.9, "i"), ("Work Light LED", 38, "i"), ("Anchor Bolts box of 50", 24, "i"),
                    ("Wood Screws #8 box", 7.5, "i"), ("Tape Measure 25ft", 12.3, "i"))),
    "V07": dict(COMMON, layout="B", fmt="eu", sym="€", pos="suf_sp", code="EUR", datef="dmy.", title="RECHNUNG / INVOICE",
        addr=["Industriestrasse 21", "22767 Hamburg, Germany"], taxid="USt-IdNr. DE123456789",
        l_num="Invoice No.", l_date="Invoice Date", l_bill="Customer", l_sub="Net Amount", l_tot="Total",
        hdr=["Pos.", "Description", "Qty", "Unit Price", "Amount"], taxes=[("VAT {}%", D("0.19"))],
        tot_code=True, neg="brackets", dec=True, fees=[(0.4, "Freight", "flat", (45, 180))], typical=3800, n=(3, 8), count=15,
        numfmt="RE-2026-{n:04d}", start=22, foot="Bank: Hanseatische Bank, IBAN DE89 3704 0044 0532 0130 00. Zahlbar innerhalb 30 Tagen.",
        catalog=cat(("Ball Bearing 6205-2RS", 6.8, "i"), ("Steel Shaft D30 per m", 38.5, "d"), ("Hydraulic Hose DN16 per m", 21.4, "d"),
                    ("Timing Belt HTD 5M", 17.9, "i"), ("Linear Guide Rail 600mm", 124, "i"), ("Gear Motor 0.75kW", 286, "i"),
                    ("Aluminium Profile 40x40 per m", 14.2, "d"), ("Coupling Jaw 28/38", 31.5, "i"), ("Sealing Ring Set", 8.4, "i"))),
    "V08": dict(COMMON, layout="F", fmt="us", sym="£", pos="pre", code="GBP", datef="dmy/", title="INVOICE",
        addr=["Unit 7, Millbrook Trading Estate", "Exeter EX2 8LP, UK"], taxid="VAT Reg. GB 123 4567 89",
        l_num="Invoice Number", l_date="Invoice Date", l_bill="Customer", l_sub="Subtotal", l_tot="TOTAL",
        hdr=["Item", "Description", "Qty", "Unit Price", "Line Total"], taxes=[("VAT {}%", D("0.20"))],
        fees=[(0.5, "Delivery", "flat", (8, 28))], typical=1900, n=(3, 6), count=14, numfmt="WPC{n:04d}", start=25,
        foot="Payment terms 30 days. Registered in England No. 01234567.",
        catalog=cat(("A5 Flyers 150gsm x500", 48, "i"), ("Business Cards x250", 24, "i"), ("Roll-up Banner 85x200", 62, "i"),
                    ("Brochures A4 8pp x100", 95, "i"), ("Vinyl Stickers 50mm x200", 31, "i"), ("Posters A2 x10", 54, "i"),
                    ("Letterheads x500", 58, "i"), ("Foil Embossing Setup", 85, "i"))),
    "V09": dict(COMMON, layout="C", fmt="in", sym="₹", pos="pre", code="INR", datef="dmy/", title="INVOICE",
        addr=["8 Gandhipuram Cross Cut Road", "Coimbatore 641012"], taxid="FSSAI Lic. 12345678901234",
        l_num="Invoice No.", l_date="Invoice Date", l_bill="Billed To", l_sub="Sub Total", l_tot="Net Payable",
        hdr=["No", "Item", "Qty", "Price", "Amount"], taxes=[("GST {}%", D("0.05"))], typical=9000, n=(3, 6), count=3,
        numfmt="LC-{n:03d}", start=12, foot="Thank you for your order. Food prepared in hygienic kitchen.",
        catalog=cat(("Lunch Buffet per head", 250, "i"), ("Tea & Snacks per head", 60, "i"), ("Evening Snack Box", 95, "i"),
                    ("Packaged Water 1L", 20, "i"), ("Sweet Box 500g", 320, "i"), ("Service Staff per day", 900, "i"),
                    ("Biryani Tray serves 10", 1450, "i"))),
}
with open(ROOT / "data" / "vendors.csv", encoding="utf-8") as _f:  # names come from the vendor master
    for _row in csv.DictReader(_f):
        VENDORS[_row["vendor_id"]]["name"] = _row["name"]
# V06 billed in INR (decoy): same layout and label words, rupee amounts
V06_INR = dict(VENDORS["V06"], fmt="in", sym="₹", pos="pre", code="INR", cod="suffix", typical=205000,
               catalog=[(d, q0(p * 83), k) for d, p, k in VENDORS["V06"]["catalog"]], fees=[(1.0, "Shipping & Handling", "flat", (2000, 7500))])
DATE_FMT = {"dmy/": "%d/%m/%Y", "dmy-": "%d-%m-%Y", "dMy": "%d %b %Y", "iso": "%Y-%m-%d", "mdy/": "%m/%d/%Y", "dmy.": "%d.%m.%Y"}
TAGS = ["Atlas", "Orion", "Nimbus", "Helix", "Vega", "Pulse", "Quark", "Delta", "Sigma", "Zephyr", "Ember", "Kite", "Lumen"]


def fmt_date(d, key):
    if key == "Mdy":
        return f"{d.strftime('%b')} {d.day:02d}, {d.year}"
    return d.strftime(DATE_FMT[key])


def fnum(x, style):
    x = D(x)
    if style == "in":
        ip, dp = f"{abs(x):.2f}".split(".")
        head, tail, parts = ip[:-3], ip[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return ("-" if x < 0 else "") + ",".join(parts + [tail]) + "." + dp
    s = f"{x:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") if style == "eu" else s


def fqty(q, style):
    if q == q.to_integral_value():
        return fnum(q, style)[:-3]
    return f"{q:.1f}".replace(".", ",") if style == "eu" else f"{q:.1f}"


def qty_csv(q):
    return str(int(q)) if q == q.to_integral_value() else f"{q:.1f}"


# --------------------------------------------------------------------------- invoice model
class Inv:
    """One invoice: everything as it is PRINTED (anomalies are baked into these numbers)."""


def compute_money(inv, sub=None):
    V = inv.V
    inv.sub = q2(sum(l[3] for l in inv.lines)) if sub is None else sub
    inv.discount = q2(inv.sub * D(inv.disc_pct) / 100) if inv.disc_pct else None
    inv.fees = [(lab, q2(val if kind == "flat" else q0(inv.sub * val))) for lab, kind, val in inv.fee_specs]
    base = inv.sub - (inv.discount or 0) + sum(a for _, a in inv.fees)
    inv.taxes = [(lab, rate, q2(base * rate)) for lab, rate in V["taxes"]]
    inv.tax = sum(t[2] for t in inv.taxes)
    x = base + inv.tax
    inv.round_off = q2(q0(x) - x) if V["rnd"] else None
    inv.total = x + (inv.round_off or 0)


def make_lines(rng, V, n, target_sub, tags=False):
    cat_ = V["catalog"]
    items = rng.sample(cat_, n) if n <= len(cat_) else [rng.choice(cat_) for _ in range(n)]
    w = [rng.random() + 0.3 for _ in range(n)]
    lines, seen = [], set()
    for (desc, price, kind), wi in zip(items, w):
        price = q2(price * D(str(round(rng.uniform(0.92, 1.08), 3))))
        raw = float(D(target_sub) * D(str(wi / sum(w))) / price)
        if V["dec"] and kind == "d":
            qty = max(D("0.5"), D(str(round(raw * 2) / 2)))
        else:
            qty = D(max(1, int(round(raw))))
        if tags:
            while True:
                d2 = f"{desc} - {rng.choice(TAGS)}"
                if d2 not in seen:
                    seen.add(d2)
                    desc = d2
                    break
        lines.append((desc, qty, price, q2(qty * price)))
    return lines


def new_invoice(rng, vid, V, date, number, mult=None, multipage=False, bounds=None):
    """Generate a normal invoice; mult = (lo, hi) accepted total/typical range (default 0.6-1.7)."""
    lo, hi = bounds or mult or (0.6, 1.7)
    for _ in range(2000):
        inv = Inv()
        inv.vid, inv.V, inv.date, inv.number = vid, V, date, number
        inv.disc_pct = rng.choice(V["disc"][1]) if rng.random() < V["disc"][0] else None
        inv.fee_specs = []
        for prob, lab, kind, (a, b) in V["fees"]:
            if rng.random() < prob:
                v = round(rng.uniform(a, b), 4)
                inv.fee_specs.append((lab, kind, D(str(v)) if kind == "pct" else q0(D(str(v)))))
        n = rng.randint(28, 35) if multipage else rng.randint(*V["n"])
        if mult:
            target = V["typical"] * rng.uniform(*mult)
        else:
            target = V["typical"] * min(1.6, max(0.65, math.exp(rng.gauss(0, 0.25))))
        rate = sum(r for _, r in V["taxes"])
        est = D(str(target)) / ((1 - D(inv.disc_pct or 0) / 100) * (1 + rate))
        inv.lines = make_lines(rng, V, n, est, tags=multipage)
        compute_money(inv)
        ratio = float(inv.total) / V["typical"]
        if lo <= ratio <= hi:
            break
    else:
        raise RuntimeError(f"cannot generate invoice for {vid} in range {lo}-{hi}")
    inv.po = f"PO-{rng.randint(1000, 9999)}"
    inv.absent, inv.unreadable, inv.hidden, inv.show_cur = set(), set(), {}, True
    inv.show_number = inv.show_date = inv.show_tax = True
    inv.multipage = multipage
    return inv


def reissue(number):
    s = number.replace("/", "-") if "/" in number else number
    return re.sub(r"(?<![0-9])0+(?=[0-9])", "", s)


# --- printed strings -------------------------------------------------------------------
def money_str(inv, x, sym=True):
    V = inv.V
    s = fnum(x, V["fmt"])
    if not sym or not inv.show_cur or not V["sym"]:
        return s
    return {"pre": V["sym"] + s, "pre_sp": V["sym"] + " " + s, "suf_sp": s + " " + V["sym"]}[V["pos"]]


def neg_str(inv, x):
    s = money_str(inv, x)
    return "-" + s if inv.V["neg"] == "minus" else f"({s})"


def rate_s(rate):
    return f"{(rate * 100).normalize():f}"


def hdrs(inv):
    h = list(inv.V["hdr"])
    if not inv.show_cur:
        h = [re.sub(r"\s*\((INR|USD|EUR|GBP)\)", "", x) for x in h]
    return h


def row_strs(inv, lines, start=0):
    st = inv.V["fmt"]
    return [dict(no=str(start + i + 1), desc=d, qty=fqty(q, st), unit=money_str(inv, p), amt=money_str(inv, a))
            for i, (d, q, p, a) in enumerate(lines)]


def totals(inv):
    V = inv.V
    r = [("sub", V["l_sub"], money_str(inv, inv.sub))]
    if inv.discount is not None:
        r.append(("disc", f"Discount ({inv.disc_pct}%)", neg_str(inv, inv.discount)))
    r += [("fee", lab, money_str(inv, a)) for lab, a in inv.fees]
    if inv.show_tax:
        r += [("tax", lab.format(rate_s(rt)), money_str(inv, a)) for lab, rt, a in inv.taxes]
    if inv.round_off is not None:
        ro = fnum(abs(inv.round_off), V["fmt"])
        r.append(("ro", "Round Off", f"({ro})" if inv.round_off < 0 else ro))
    lab = V["l_tot"] + (f" ({V['code']})" if V["tot_code"] and inv.show_cur else "")
    r.append(("total", lab, money_str(inv, inv.total)))
    return r


# --------------------------------------------------------------------------- drawing
_FAM = {"noto": ("NotoSans_Regular", "NotoSans_Bold"), "ubuntu": ("Ubuntu_Regular", "Ubuntu_Bold"),
        "fira": ("FiraGO_Regular", "FiraGO_Bold"), "mono": ("FiraMono_Regular", "FiraMono_Bold")}
_FONTS = {}


def font(fam, bold):
    key = (fam, bold)
    if key not in _FONTS:
        buf = importlib.import_module("pymupdf_fonts." + _FAM[fam][bold]).fontbuffer
        _FONTS[key] = (f"{fam[0]}{'b' if bold else 'r'}", buf, pymupdf.Font(fontbuffer=buf))
    return _FONTS[key]


class Cv:
    """Thin drawing helper over a PyMuPDF document; y values are text baselines."""

    def __init__(self, fam):
        self.doc, self.fam, self.marks, self.page, self._reg = pymupdf.open(), fam, [], None, set()

    def new_page(self):
        self.page, self._reg = self.doc.new_page(width=W, height=H), set()
        return self.page

    def text(self, x, y, s, b=False, size=9.5, al="l", color=BLACK):
        name, buf, f = font(self.fam, b)
        if name not in self._reg:
            self.page.insert_font(fontname=name, fontbuffer=buf)
            self._reg.add(name)
        w = f.text_length(s, size)
        x = x - w if al == "r" else x - w / 2 if al == "c" else x
        self.page.insert_text((x, y), s, fontname=name, fontsize=size, color=color)
        return pymupdf.Rect(x, y - size * 0.95, x + w, y + size * 0.27)

    def val(self, key, s, x, y, **kw):
        r = self.text(x, y, s, **kw)
        if key:
            self.marks.append((key, len(self.doc) - 1, s, r))
        return r

    def rect(self, x0, y0, x1, y1, fill=None, stroke=None, width=0.6):
        self.page.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=stroke, fill=fill, width=width)

    def line(self, x0, y0, x1, y1, width=0.6, color=BLACK, dash=None):
        self.page.draw_line((x0, y0), (x1, y1), color=color, width=width, dashes=dash)

    def kv(self, key, label, value, xl, xv, y, size=9.5, bold=True, color=GRAY):
        if value is None:
            return
        self.text(xl, y, label, size=size, color=color)
        self.val(key, value, xv, y, b=bold, size=size)

    def stack(self, key, label, value, x, y, gap=17, size=10.5, lcolor=GRAY, vcolor=BLACK):
        if value is None:
            return
        self.text(x, y, label, size=7.5, color=lcolor)
        self.val(key, value, x, y + gap, b=True, size=size, color=vcolor)


def table(c, inv, x0, y, cols, style, rows, accent, light, rh=20, size=9.5, zebra=(0.95, 0.95, 0.95)):
    """Draw a header + rows; style: grid | under | zebra | hlines | dash. Returns the y below the table."""
    h = dict(zip(["no", "desc", "qty", "unit", "amt"], hdrs(inv)))
    tw = sum(w for _, w, _ in cols)
    xs, x = [], x0
    for _, w, _ in cols:
        xs.append(x)
        x += w
    hh = rh + 2

    def put(i, s, ty, b=False, color=BLACK):
        key, w, al = cols[i]
        if al == "l":
            c.text(xs[i] + 6, ty, s, b=b, size=size, color=color)
        elif al == "r":
            c.text(xs[i] + w - 6, ty, s, b=b, size=size, al="r", color=color)
        else:
            c.text(xs[i] + w / 2, ty, s, b=b, size=size, al="c", color=color)

    hty = y + hh / 2 + size * 0.34
    if style == "grid":
        c.rect(x0, y, x0 + tw, y + hh, fill=light, stroke=BLACK)
    elif style == "zebra":
        c.rect(x0, y, x0 + tw, y + hh, fill=accent)
    elif style == "under":
        c.line(x0, y, x0 + tw, y, 1.4, accent)
    elif style == "dash":
        c.line(x0, y, x0 + tw, y, 0.7, dash="[3 3] 0")
    elif style == "hlines":
        c.rect(x0, y, x0 + tw, y + hh, fill=light)
    for i, (key, _, _) in enumerate(cols):
        put(i, h[key], hty, b=True, color=WHITE if style == "zebra" else BLACK)
    y += hh
    if style in ("under", "hlines"):
        c.line(x0, y, x0 + tw, y, 1.0, accent)
    if style == "dash":
        c.line(x0, y, x0 + tw, y, 0.7, dash="[3 3] 0")
    top = y
    for k, row in enumerate(rows):
        ty = y + rh / 2 + size * 0.34
        if style == "zebra" and k % 2 == 1:
            c.rect(x0, y, x0 + tw, y + rh, fill=zebra)
        for i, (key, _, _) in enumerate(cols):
            put(i, row[key], ty)
        y += rh
        if style == "grid":
            c.line(x0, y, x0 + tw, y, 0.5)
        elif style == "hlines":
            c.line(x0, y, x0 + tw, y, 0.4, (0.75, 0.75, 0.75))
    if style == "grid":
        c.rect(x0, top - hh, x0 + tw, y, stroke=BLACK, width=0.9)
        for xv in xs[1:]:
            c.line(xv, top - hh, xv, y, 0.5)
    elif style == "under":
        c.line(x0, y, x0 + tw, y, 0.6)
    elif style == "dash":
        c.line(x0, y, x0 + tw, y, 0.7, dash="[3 3] 0")
    return y


def total_row_text(c, inv, kind, label, val, xl, xr, ty, size, color=BLACK, bold=None):
    """Draw one totals row: label at xl (left), value right-aligned to xr; marks the total value."""
    b = kind == "total" if bold is None else bold
    c.text(xl, ty, label, b=b, size=size, color=color)
    if kind == "total" and inv.V["cod"] == "suffix" and inv.show_cur:
        c.text(xr, ty, inv.V["code"], b=True, size=size - 1, al="r", color=color)
        xr -= 34
    c.val("total" if kind == "total" else None, val, xr, ty, b=b, size=size, al="r", color=color)


def totals_grid(c, inv, x, y, w, light, rh=20, size=9.5):
    for kind, label, val in totals(inv):
        c.rect(x, y, x + w, y + rh, fill=light if kind == "total" else None, stroke=BLACK)
        total_row_text(c, inv, kind, label, val, x + 8, x + w - 8, y + rh / 2 + size * 0.34, size)
        y += rh
    return y


def totals_plain(c, inv, xl, xr, y, accent, rh=18, size=9.5):
    for kind, label, val in totals(inv):
        if kind == "total":
            c.line(xl - 60, y - 3, xr, y - 3, 1.0, accent)
            y += 4
        c.text(xl, y + 10, label, b=kind == "total", size=size + (2 if kind == "total" else 0), al="r")
        c.val("total" if kind == "total" else None, val, xr, y + 10, b=kind == "total", size=size + (2 if kind == "total" else 0), al="r")
        y += rh
    return y


def totals_band(c, inv, x, y, w, accent, rh=19, size=9.5, light=(0.96, 0.95, 0.9)):
    rows = totals(inv)
    c.rect(x, y, x + w, y + rh * len(rows) + 4, fill=light)
    y += 2
    for kind, label, val in rows:
        if kind == "total":
            c.rect(x, y, x + w, y + rh, fill=accent)
        total_row_text(c, inv, kind, label, val, x + 10, x + w - 10, y + rh / 2 + size * 0.34, size, WHITE if kind == "total" else BLACK)
        y += rh
    return y


def footer(c, inv, pg=1, pages=1):
    c.line(40, 795, 555, 795, 0.4, (0.7, 0.7, 0.7))
    c.text(40, 810, inv.V["foot"], size=7.5, color=GRAY)
    c.text(555, 824, f"Page {pg} of {pages}", size=7.5, al="r", color=GRAY)


def party(c, x, y, title, lines, size=9.5, tcolor=GRAY, color=BLACK):
    c.text(x, y, title, b=True, size=size, color=tcolor)
    for i, l in enumerate(lines):
        c.text(x, y + 14 + i * 13, l, b=i == 0, size=size, color=color)


def meta(inv):
    V = inv.V
    num = inv.number if inv.show_number else None
    dat = fmt_date(inv.date, V["datef"]) if inv.show_date else None
    due = fmt_date(inv.date + dt.timedelta(days=30), V["datef"])
    return num, dat, due


def layout_A(c, inv):
    V, navy = inv.V, (0.1, 0.2, 0.45)
    num, dat, due = meta(inv)
    c.new_page()
    c.text(40, 62, V["name"], b=True, size=20, color=navy)
    for i, l in enumerate(V["addr"] + [V["taxid"]]):
        c.text(40, 80 + i * 12, l, size=9, color=GRAY)
    c.text(555, 62, V["title"], b=True, size=16, al="r", color=navy)
    c.line(40, 122, 555, 122, 1.4, navy)
    c.kv("invoice_number", V["l_num"], num, 345, 445, 148)
    c.kv("invoice_date", V["l_date"], dat, 345, 445, 165)
    c.kv(None, "Due Date", due, 345, 445, 182)
    c.kv(None, "PO No.", inv.po, 345, 445, 199)
    party(c, 40, 148, V["l_bill"], BUYER)
    cols = [("no", 30, "c"), ("desc", 230, "l"), ("qty", 50, "r"), ("unit", 100, "r"), ("amt", 105, "r")]
    y = table(c, inv, 40, 230, cols, "grid", row_strs(inv, inv.lines), navy, (0.88, 0.92, 0.97))
    totals_grid(c, inv, 330, y + 14, 225, (0.88, 0.92, 0.97))
    c.text(40, 740, "Authorised Signatory", size=8.5, color=GRAY)
    c.line(40, 730, 170, 730, 0.5)
    footer(c, inv)


def layout_B(c, inv):
    V, teal = inv.V, (0.05, 0.35, 0.38)
    num, dat, due = meta(inv)
    c.new_page()
    c.rect(0, 0, W, 78, fill=teal)
    c.text(W / 2, 47, V["name"], b=True, size=22, al="c", color=WHITE)
    c.text(W / 2, 98, " | ".join(V["addr"]), size=8.5, al="c", color=GRAY)
    c.text(W / 2, 111, V["taxid"], size=8.5, al="c", color=GRAY)
    c.text(40, 150, V["title"], b=True, size=13, color=teal)
    c.kv("invoice_number", V["l_num"], num, 40, 130, 172)
    c.kv("invoice_date", V["l_date"], dat, 40, 130, 189)
    c.kv(None, "Payment Terms", "Net 30", 40, 130, 206)
    c.kv(None, "Order Ref.", inv.po, 40, 130, 223)
    party(c, 350, 172, V["l_bill"], BUYER)
    cols = [("no", 32, "l"), ("desc", 233, "l"), ("qty", 55, "r"), ("unit", 95, "r"), ("amt", 100, "r")]
    y = table(c, inv, 40, 250, cols, "under", row_strs(inv, inv.lines), teal, None)
    totals_plain(c, inv, 450, 549, y + 12, teal)
    c.text(40, 760, "Received in good condition by:", size=8.5, color=GRAY)
    c.line(40, 786, 200, 786, 0.5)
    footer(c, inv)


def layout_C(c, inv):
    V, org = inv.V, (0.7, 0.28, 0.12)
    num, dat, due = meta(inv)
    c.new_page()
    c.rect(40, 40, 47, 114, fill=org)
    c.text(60, 64, V["name"], b=True, size=18, color=org)
    for i, l in enumerate(V["addr"] + [V["taxid"]]):
        c.text(60, 80 + i * 12, l, size=8.5, color=GRAY)
    c.rect(345, 40, 555, 114, stroke=GRAY)
    c.line(450, 40, 450, 114, 0.5, GRAY)
    c.line(345, 77, 555, 77, 0.5, GRAY)
    c.stack("invoice_number", V["l_num"], num, 353, 53, gap=17, size=10)
    c.stack("invoice_date", V["l_date"], dat, 458, 53, gap=17, size=10)
    c.stack(None, "PO Ref.", inv.po, 353, 90, gap=17, size=10)
    c.stack(None, "Terms", "Net 30", 458, 90, gap=17, size=10)
    party(c, 40, 150, V["l_bill"], BUYER)
    cols = [("desc", 255, "l"), ("qty", 55, "r"), ("unit", 100, "r"), ("amt", 105, "r")]
    y = table(c, inv, 40, 225, cols, "zebra", row_strs(inv, inv.lines), org, None)
    totals_band(c, inv, 335, y + 14, 220, org)
    footer(c, inv)


def layout_D(c, inv):
    V, dark = inv.V, (0.13, 0.14, 0.18)
    num, dat, due = meta(inv)
    c.new_page()
    c.rect(425, 0, W, H, fill=dark)
    c.text(40, 64, V["name"], b=True, size=18, color=dark)
    for i, l in enumerate(V["addr"] + [V["taxid"]]):
        c.text(40, 82 + i * 12, l, size=9, color=GRAY)
    c.text(442, 62, V["title"], b=True, size=22, color=WHITE)
    lc = (0.75, 0.75, 0.8)
    c.stack("invoice_number", V["l_num"], num, 442, 104, size=10.5, lcolor=lc, vcolor=WHITE)
    c.stack("invoice_date", V["l_date"], dat, 442, 152, size=10.5, lcolor=lc, vcolor=WHITE)
    c.stack(None, "Due Date", due, 442, 200, size=10.5, lcolor=lc, vcolor=WHITE)
    c.stack(None, "Customer PO", inv.po, 442, 248, size=10.5, lcolor=lc, vcolor=WHITE)
    c.text(442, 320, V["l_bill"], b=True, size=9, color=lc)
    for i, l in enumerate(BUYER):
        c.text(442, 335 + i * 13, l, size=8.5, color=WHITE)
    cols = [("desc", 135, "l"), ("qty", 45, "r"), ("unit", 90, "r"), ("amt", 95, "r")]
    y = table(c, inv, 40, 160, cols, "grid", row_strs(inv, inv.lines), dark, (0.85, 0.85, 0.88), rh=22, size=9)
    totals_grid(c, inv, 190, y + 14, 225, (0.85, 0.85, 0.88), size=9)
    c.text(40, 770, "Declared value as per consignment note.", size=8, color=GRAY)
    c.line(40, 795, 410, 795, 0.4, (0.7, 0.7, 0.7))
    c.text(40, 810, V["foot"], size=7.5, color=GRAY)


def layout_E(c, inv):
    V, pur = inv.V, (0.3, 0.2, 0.5)
    num, dat, due = meta(inv)
    chunks = [inv.lines] if len(inv.lines) <= 12 else [inv.lines[:20], inv.lines[20:]]
    done = 0
    for pg, chunk in enumerate(chunks, 1):
        c.new_page()
        if pg == 1:
            c.page.draw_circle((58, 62), 20, color=pur, fill=pur)
            c.text(58, 70, V["name"][0], b=True, size=20, al="c", color=WHITE)
            c.text(90, 58, V["name"], b=True, size=18, color=pur)
            for i, l in enumerate(V["addr"] + [V["taxid"]]):
                c.text(90, 74 + i * 12, l, size=8.5, color=GRAY)
            c.text(555, 70, V["title"], b=True, size=28, al="r", color=(0.78, 0.74, 0.88))
            c.rect(0, 128, W, 178, fill=(0.94, 0.93, 0.97))
            c.stack("invoice_number", V["l_num"], num, 50, 145, size=10.5)
            c.stack("invoice_date", V["l_date"], dat, 215, 145, size=10.5)
            c.stack(None, "PO Number", inv.po, 345, 145, size=10.5)
            c.stack(None, "Payment Terms", "Net 30", 460, 145, size=10.5)
            party(c, 40, 205, V["l_bill"], BUYER)
            y0 = 270
        else:
            c.text(40, 50, V["name"], b=True, size=12, color=pur)
            c.text(555, 50, "Invoice continued", size=10, al="r", color=GRAY)
            y0 = 80
        cols = [("desc", 275, "l"), ("qty", 50, "r"), ("unit", 90, "r"), ("amt", 100, "r")]
        y = table(c, inv, 40, y0, cols, "hlines", row_strs(inv, chunk, done), pur, (0.94, 0.93, 0.97), rh=19)
        done += len(chunk)
        if pg == len(chunks):
            totals_plain(c, inv, 450, 549, y + 14, pur)
        footer(c, inv, pg, len(chunks))


def layout_F(c, inv):
    V = inv.V
    num, dat, due = meta(inv)
    c.new_page()
    f = dict(size=8.5)
    c.text(40, 58, V["name"], b=True, size=15)
    for i, l in enumerate(V["addr"] + [V["taxid"]]):
        c.text(40, 74 + i * 12, l, size=8, color=GRAY)
    c.text(555, 58, V["title"], b=True, size=15, al="r")
    c.line(40, 118, 555, 118, 0.7, dash="[3 3] 0")
    c.kv("invoice_number", V["l_num"], num, 40, 160, 140, **f)
    c.kv("invoice_date", V["l_date"], dat, 40, 160, 157, **f)
    c.kv(None, "Due Date", due, 40, 160, 174, **f)
    c.kv(None, "Customer Ref.", inv.po, 40, 160, 191, **f)
    party(c, 340, 140, V["l_bill"], BUYER, size=8.5)
    cols = [("desc", 235, "l"), ("qty", 45, "r"), ("unit", 115, "r"), ("amt", 120, "r")]
    table(c, inv, 40, 222, cols, "dash", row_strs(inv, inv.lines), BLACK, None, rh=17, size=8.5)
    rows = totals(inv)
    cw = 515 / len(rows)
    c.rect(40, 690, 555, 765, stroke=BLACK, width=0.9)
    for i, (kind, label, val) in enumerate(rows):
        x = 40 + i * cw
        if kind == "total":
            c.rect(x, 690, x + cw, 765, fill=(0.88, 0.88, 0.88), stroke=BLACK, width=0.9)
        elif i:
            c.line(x, 690, x, 765, 0.5)
        c.text(x + 8, 712, label, size=7.5, color=GRAY)
        c.val("total" if kind == "total" else None, val, x + 8, 742, b=True, size=10)
    footer(c, inv)


LAYOUTS = {"A": (layout_A, "noto"), "B": (layout_B, "ubuntu"), "C": (layout_C, "fira"),
           "D": (layout_D, "noto"), "E": (layout_E, "ubuntu"), "F": (layout_F, "mono")}


def render_clean(inv):
    """Return (document with a real text layer, value marks)."""
    fn, fam = LAYOUTS[inv.V["layout"]]
    c = Cv(fam)
    fn(c, inv)
    c.doc.set_metadata({"producer": "synthetic-invoice-generator", "creator": "", "title": "", "author": "",
                        "creationDate": "D:20260101000000Z", "modDate": "D:20260101000000Z"})
    return c.doc, c.marks


# --------------------------------------------------------------------------- scan degradation
def stain(img, rects, scale, rng):
    """Opaque irregular brown blob over each value rectangle (pt coords on the clean page)."""
    dr = ImageDraw.Draw(img)
    for r in rects:
        cx, cy = (r.x0 + r.x1) / 2 * scale, (r.y0 + r.y1) / 2 * scale
        a, b = ((r.x1 - r.x0) / 2 + 4) * scale, ((r.y1 - r.y0) / 2 + 1.5) * scale
        ph = [rng.uniform(0, 6.28) for _ in range(3)]
        for grow, col in ((1.6 * scale / 2, (74, 46, 24)), (0, (112, 72, 38))):
            pts = []
            for k in range(72):
                t = 2 * math.pi * k / 72
                rad = 1.08 + 0.03 * math.sin(3 * t + ph[0]) + 0.03 * math.sin(5 * t + ph[1]) + 0.02 * math.sin(7 * t + ph[2])
                ct, st = math.cos(t), math.sin(t)
                pts.append((cx + (a * rad + grow) * math.copysign(abs(ct) ** 0.5, ct), cy + (b * rad + grow) * math.copysign(abs(st) ** 0.5, st)))
            dr.polygon(pts, fill=col)
        for _ in range(5):  # darker spots inside the blob
            sx, sy = cx + rng.uniform(-a, a) * 0.7, cy + rng.uniform(-b, b) * 0.6
            sr = rng.uniform(1.5, 3.5) * scale / 2
            dr.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(88, 56, 28))


def degrade(img, rng, nrng):
    img = img.rotate(rng.uniform(-1.5, 1.5), resample=Image.BICUBIC, fillcolor=(255, 255, 255))
    tone = rng.randint(235, 250)
    tint = np.array([tone, tone - rng.randint(0, 4), tone - rng.randint(2, 9)], dtype=np.float32) / 255
    img = Image.fromarray(np.clip(np.asarray(img, dtype=np.float32) * tint, 0, 255).astype(np.uint8))
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
    arr = np.asarray(img, dtype=np.float32) + nrng.normal(0, rng.uniform(4, 12), img.size[::-1])[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def fix_pdf_id(path):
    """MuPDF writes a random trailer /ID; replace it with a hash of the content so reruns are byte-identical.
    The trailer comes after the xref table, so changing its length does not move any object offset."""
    data = Path(path).read_bytes()
    one = rb"(?:<[0-9A-Fa-f]*>|\((?:\\.|[^\\)])*\))"  # a PDF string: hex <..> or literal (..)
    pat = re.compile(rb"/ID\[" + one + one + rb"\]", re.S)
    assert len(pat.findall(data)) == 1, path
    digest = hashlib.md5(pat.sub(b"", data)).hexdigest().upper().encode()
    Path(path).write_bytes(pat.sub(b"/ID[<" + digest + b"><" + digest + b">]", data))


def write_rec(rec, path, seed):
    rng = random.Random(f"{seed}-{rec.idx}")
    nrng = np.random.default_rng([seed, rec.idx])
    doc, marks = render_clean(rec.inv)
    if rec.source == "text_pdf":
        doc.subset_fonts()
        doc.save(path, garbage=4, deflate=True)
        fix_pdf_id(path)
        return
    dpi = rng.randint(150, 200)
    scale = dpi / 72
    stained = bool(rec.inv.unreadable)
    gray = not stained and rng.random() < 0.7
    quality = rng.randint(40, 75)
    imgs = []
    for pno, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        rects = []
        for key, mp, text, r in marks:
            if mp == pno and key in rec.inv.unreadable:
                hits = [h for h in page.search_for(text) if h.intersects(r)]
                rects.append(hits[0] if hits else r)
        if rects:
            stain(img, rects, scale, rng)
        img = degrade(img, rng, nrng)
        imgs.append(img.convert("L") if gray else img)
    if rec.source == "image":
        if rec.ext == "png":
            imgs[0].save(path)
        else:
            imgs[0].save(path, "JPEG", quality=quality)
    else:
        out = pymupdf.open()
        for img in imgs:
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=quality)
            out.new_page(width=W, height=H).insert_image(pymupdf.Rect(0, 0, W, H), stream=buf.getvalue())
        out.set_metadata({"producer": "synthetic-invoice-generator", "creationDate": "D:20260101000000Z", "modDate": "D:20260101000000Z"})
        out.save(path, garbage=4, deflate=True)
        fix_pdf_id(path)


# --------------------------------------------------------------------------- dataset plan
class Rec:
    """One output file."""

    def __init__(self, inv, vid):
        self.inv, self.vid = inv, vid
        self.split = self.source = self.ext = self.name = self.copy_of = None
        self.kind = None          # duplicate kind for copies
        self.anoms = []           # dicts: type, fields, related(Rec|None), decoy, note
        self.tag = None           # free | planted | decoy | dupsrc | collision | multipage
        self.pages = 2 if inv.multipage else 1

    @property
    def rel(self):
        return f"{self.split}/{self.name}"


def pick(rng, free, pred, what):
    cands = [r for r in free if pred(r)]
    if not cands:
        raise RuntimeError(f"no candidate for {what}")
    r = rng.choice(cands)
    free.remove(r)
    return r


def choose_ext(rng, source):
    return "pdf" if source != "image" else rng.choice(["jpg", "jpg", "jpg", "png"])


def build_dataset(seed):
    rng = random.Random(seed)
    recs = []
    d0, d1 = dt.date(2026, 1, 5), dt.date(2026, 12, 12)
    span = (d1 - d0).days
    for vid, V in VENDORS.items():
        n = V["count"] + (1 if vid == "V06" else 0)
        dates = sorted(d0 + dt.timedelta(days=rng.randint(0, span)) for _ in range(n))
        inr_idx = rng.randrange(n) if vid == "V06" else None
        v09_idx = rng.randrange(n) if vid == "V09" else None
        multis = set(rng.sample(range(n), 2)) if vid == "V05" else set()
        counter = V["start"]
        for i, date in enumerate(dates):
            counter += rng.randint(1, 5)
            number = V["numfmt"].format(n=counter)
            if i == inr_idx:
                inv = new_invoice(rng, vid, V06_INR, date, number, bounds=(190000 / 205000, 220000 / 205000))
            elif i == v09_idx:
                inv = new_invoice(rng, vid, V, date, number, mult=(4.7, 5.3), bounds=(4.4, 5.6))
            else:
                inv = new_invoice(rng, vid, V, date, number, multipage=i in multis)
            r = Rec(inv, vid)
            r.tag = "decoy" if i in (inr_idx, v09_idx) else "multipage" if i in multis else "free"
            if i == inr_idx:
                r.anoms.append(dict(type="high_amount", fields="total", related=None, decoy=1,
                                    note="decoy: V06 invoice billed in INR; large number but different currency, no INR history"))
            if i == v09_idx:
                r.anoms.append(dict(type="high_amount", fields="total", related=None, decoy=1,
                                    note="decoy: V09 invoice about 5x its other invoices; too little history to judge"))
            recs.append(r)

    # formats (single-page invoices only for images), then split stratified by format
    singles = [r for r in recs if r.pages == 1]
    nS = len(singles)
    fmts = ["text_pdf"] * round(0.55 * nS) + ["scanned_pdf"] * round(0.20 * nS)
    fmts += ["image"] * (nS - len(fmts))
    rng.shuffle(fmts)
    multis = [r for r in recs if r.pages == 2]
    multi_f = ["text_pdf", "scanned_pdf"]
    for r in multis:
        r.source = multi_f.pop()
    for r, f in zip(singles, fmts):
        r.source = f
    for r in recs:
        r.ext = choose_ext(rng, r.source)
    for r in recs:
        r.split = "test" if r.vid in ("V04", "V08") or (r.vid == "V06" and r.tag == "decoy") else "dev" if r.vid == "V09" else None
    pool = [r for r in recs if r.split is None]
    for s in ("text_pdf", "scanned_pdf", "image"):
        grp = [r for r in pool if r.source == s]
        test = set(rng.sample(range(len(grp)), round(0.3 * len(grp))))
        for i, r in enumerate(grp):
            r.split = "test" if i in test else "dev"

    free = [r for r in recs if r.tag == "free" and r.vid not in ("V06", "V09")]
    v06 = [r for r in recs if r.tag == "free" and r.vid == "V06"]
    v02 = [r for r in recs if r.vid == "V02" and r.tag == "free"]

    # number-collision decoys (V02 plain number == V06 plain number): one pair in dev, one in test
    collisions = {}
    for sp in ("dev", "test"):
        a = pick(rng, v06, lambda r: r.split == sp, f"V06 collision {sp}")
        b = pick(rng, v02, lambda r: r.split == sp, f"V02 collision {sp}")
        b.inv.number = a.inv.number
        a.tag = b.tag = "collision"
        b.anoms.append(dict(type="duplicate", fields="invoice_number", related=a, decoy=1,
                            note="decoy: same invoice number at two different vendors (V02 and V06)"))
        collisions[sp] = (a, b)
        free = [r for r in free if r is not b]
    free = [r for r in free if r.tag == "free"]

    scans = ("scanned_pdf", "image")
    # unreadable fields (scans only): 2 dev, 2 test
    for sp, field in (("dev", "total"), ("dev", "invoice_date"), ("test", "total"), ("test", "invoice_number")):
        r = pick(rng, free, lambda r: r.split == sp and r.source in scans, f"unreadable {sp}")
        r.tag = "planted"
        inv = r.inv
        inv.unreadable.add(field)
        inv.hidden[field] = str(inv.total) if field == "total" else inv.date.isoformat() if field == "invoice_date" else inv.number
        r.anoms.append(dict(type="unreadable_field", fields=field, related=None, decoy=0, note=f"coffee stain over the {field} value"))

    # duplicates: (kind, split, vendor filter, source needed)
    dup_plan = [("exact", "test", None, None), ("exact", "test", None, None), ("fmt", "test", None, "text_pdf"),
                ("reissue", "test", "V01", None), ("exact", "dev", None, None), ("exact", "dev", None, None),
                ("exact", "dev", None, None), ("fmt", "dev", None, "text_pdf"), ("fmt", "dev", None, "text_pdf"),
                ("fmt", "dev", None, "scan"), ("reissue", "dev", "V03", None), ("revised", "dev", None, None)]
    copies = []
    for kind, sp, vf, srcneed in dup_plan:
        o = pick(rng, free, lambda r: r.split == sp and (vf is None or r.vid == vf) and
                 (srcneed is None or (r.source == "text_pdf" if srcneed == "text_pdf" else r.source in scans)), f"dup {kind} {sp}")
        o.tag = "dupsrc"
        inv = copy.deepcopy(o.inv)
        cp = Rec(inv, o.vid)
        cp.tag, cp.split, cp.kind, cp.copy_of = "dupcopy", sp, kind, o
        if kind == "exact":
            cp.source, cp.ext = o.source, o.ext
            note, fields = "exact re-send: byte copy of the original under a new name", "invoice_number|total"
        elif kind == "fmt":
            cp.source = "text_pdf" if o.source != "text_pdf" else rng.choice(["scanned_pdf", "image"])
            cp.ext = choose_ext(rng, cp.source)
            note, fields = f"same invoice in a different format ({o.source} -> {cp.source})", "invoice_number|total"
        elif kind == "reissue":
            inv.number = reissue(o.inv.number)
            assert inv.number != o.inv.number
            cp.source = rng.choice(["text_pdf", "scanned_pdf", "image"])
            cp.ext = choose_ext(rng, cp.source)
            note, fields = f"re-issued with the invoice number written differently ({o.inv.number} -> {inv.number})", "invoice_number"
        else:
            k = rng.randrange(len(inv.lines))
            d, qty, p, a = inv.lines[k]
            qty = qty + D(rng.randint(1, 4))
            inv.lines[k] = (d, qty, p, q2(qty * p))
            if len(inv.lines) > 3 and rng.random() < 0.5:
                inv.lines.pop((k + 1) % len(inv.lines))
            compute_money(inv)
            cp.source = rng.choice(["text_pdf", "scanned_pdf"])
            cp.ext = choose_ext(rng, cp.source)
            note, fields = "revised copy: same vendor and number, different but internally consistent amounts", "total"
        cp.anoms.append(dict(type="duplicate", fields=fields, related=o, decoy=0, note=note))
        copies.append(cp)

    # high amount: dev V06 (needed for samples), V03, V05; test V04, V08, V02
    for vid, sp in (("V06", "dev"), ("V03", "dev"), ("V05", "dev"), ("V04", "test"), ("V08", "test"), ("V02", "test")):
        src = v06 if vid == "V06" else free
        r = pick(rng, src, lambda r: r.vid == vid and r.split == sp, f"high {vid}")
        r.tag = "planted"
        mult = rng.uniform(4.3, 9.4)
        r.inv = new_invoice(rng, vid, r.inv.V, r.inv.date, r.inv.number, mult=(mult, mult + 0.3), bounds=(4.05, 9.95))
        r.anoms.append(dict(type="high_amount", fields="total", related=None, decoy=0,
                            note=f"total about {float(r.inv.total) / r.inv.V['typical']:.1f}x the vendor's typical invoice"))

    # arithmetic: 4 total, 3 line, 3 subtotal (test gets 2 total + 1 line + 1 subtotal)
    for kind, sp in (("total", "test"), ("total", "test"), ("line", "test"), ("subtotal", "test"), ("total", "dev"), ("total", "dev"),
                     ("line", "dev"), ("line", "dev"), ("subtotal", "dev"), ("subtotal", "dev")):
        r = pick(rng, free, lambda r: r.split == sp, f"arithmetic {kind}")
        r.tag = "planted"
        inv = r.inv
        if kind == "total":
            delta = q2(inv.total * D(str(rng.uniform(0.02, 0.1)))) * rng.choice([-1, 1])
            inv.total += delta
            note = f"total_mismatch: printed total differs from subtotal-discount+fees+tax(+round off) by {delta}"
            fields = "total"
        elif kind == "line":
            k = rng.randrange(len(inv.lines))
            d, qty, p, a = inv.lines[k]
            delta = q2(a * D(str(rng.uniform(0.05, 0.2)))) * rng.choice([-1, 1])
            inv.lines[k] = (d, qty, p, a + delta)
            compute_money(inv)
            note = f"line_amount_mismatch: line {k + 1} amount differs from qty x unit_price by {delta}"
            fields = "line_items"
        else:
            delta = q2(inv.sub * D(str(rng.uniform(0.02, 0.1)))) * rng.choice([-1, 1])
            compute_money(inv, sub=inv.sub + delta)
            note = f"subtotal_mismatch: printed subtotal differs from the sum of the line amounts by {delta}"
            fields = "subtotal"
        assert delta != 0
        r.anoms.append(dict(type="arithmetic", fields=fields, related=None, decoy=0, note=note))

    # missing fields: test 1 each; dev 2 number, 2 date, 1 tax, 1 currency
    for kind, sp in (("invoice_number", "test"), ("invoice_date", "test"), ("tax", "test"), ("currency", "test"),
                     ("invoice_number", "dev"), ("invoice_number", "dev"), ("invoice_date", "dev"), ("invoice_date", "dev"),
                     ("tax", "dev"), ("currency", "dev")):
        r = pick(rng, free, lambda r: r.split == sp, f"missing {kind}")
        r.tag = "planted"
        inv = r.inv
        inv.absent.add(kind)
        if kind == "invoice_number":
            inv.show_number, inv.hidden[kind] = False, inv.number
        elif kind == "invoice_date":
            inv.show_date, inv.hidden[kind] = False, inv.date.isoformat()
        elif kind == "tax":
            inv.show_tax, inv.hidden[kind] = False, str(inv.tax)
        else:
            inv.show_cur, inv.hidden[kind] = False, inv.V["code"]
        r.anoms.append(dict(type="missing_field", fields=kind, related=None, decoy=0, note=f"{kind} not printed on the invoice"))

    allrecs = recs + copies
    rng.shuffle(allrecs)
    for i, r in enumerate(allrecs, 1):
        r.idx = i
        r.name = f"inv_{i:04d}.{r.ext}"
    return allrecs, collisions


# --------------------------------------------------------------------------- truth + samples
FIELDS_COLS = ["file", "split", "source_type", "pages", "vendor_id", "vendor_name", "layout", "seen_layout", "invoice_number",
               "invoice_date", "date_printed", "currency", "subtotal", "discount", "fees", "tax", "round_off", "total",
               "tax_rates", "line_item_count", "absent_fields", "unreadable_fields", "hidden_values"]
LINE_COLS = ["file", "line_no", "description", "quantity", "unit_price", "amount"]
ANOM_COLS = ["file", "anomaly_type", "fields", "related_file", "is_decoy", "note"]


def amt(x):
    return "" if x is None else f"{x:.2f}"


def fields_row(r):
    inv, V = r.inv, r.inv.V
    hidden_total = "total" in inv.unreadable
    gone = inv.absent | inv.unreadable
    tax_rates = "" if "tax" in inv.absent else "+".join(rate_s(rt) for _, rt, _ in inv.taxes)
    return {
        "file": r.rel, "split": r.split, "source_type": r.source, "pages": r.pages, "vendor_id": r.vid, "vendor_name": V["name"],
        "layout": V["layout"], "seen_layout": "no" if V["layout"] in "DF" else "yes",
        "invoice_number": "" if "invoice_number" in gone else inv.number,
        "invoice_date": "" if "invoice_date" in gone else inv.date.isoformat(),
        "date_printed": "" if "invoice_date" in gone else fmt_date(inv.date, V["datef"]),
        "currency": "" if "currency" in gone else V["code"],
        "subtotal": amt(inv.sub), "discount": amt(inv.discount), "fees": amt(sum(a for _, a in inv.fees) if inv.fees else None),
        "tax": "" if "tax" in inv.absent else amt(inv.tax), "round_off": amt(inv.round_off),
        "total": "" if hidden_total else amt(inv.total), "tax_rates": tax_rates, "line_item_count": len(inv.lines),
        "absent_fields": "|".join(sorted(inv.absent)), "unreadable_fields": "|".join(sorted(inv.unreadable)),
        "hidden_values": json.dumps(inv.hidden, sort_keys=True, ensure_ascii=False) if inv.hidden else "",
    }


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def write_truth(recs):
    TRUTH_DIR.mkdir(parents=True, exist_ok=True)
    recs = sorted(recs, key=lambda r: r.rel)
    write_csv(TRUTH_DIR / "fields.csv", FIELDS_COLS, [fields_row(r) for r in recs])
    items = []
    for r in recs:
        for i, (d, q, p, a) in enumerate(r.inv.lines, 1):
            items.append({"file": r.rel, "line_no": i, "description": d, "quantity": qty_csv(q), "unit_price": amt(p), "amount": amt(a)})
    write_csv(TRUTH_DIR / "line_items.csv", LINE_COLS, items)
    rows = []
    for r in recs:
        for a in r.anoms:
            rows.append({"file": r.rel, "anomaly_type": a["type"], "fields": a["fields"], "related_file": a["related"].rel if a["related"] else "",
                         "is_decoy": a["decoy"], "note": a["note"]})
    write_csv(TRUTH_DIR / "anomalies.csv", ANOM_COLS, rows)
    summ = Counter()
    for r in recs:
        summ[f"files|{r.split}|{r.source}"] += 1
        for a in r.anoms:
            summ[f"{'decoys' if a['decoy'] else 'anomalies'}|{r.split}|{r.source}|{a['type']}"] += 1
    (TRUTH_DIR / "summary.json").write_text(json.dumps(dict(sorted(summ.items())), indent=2) + "\n", encoding="utf-8")
    return rows


def make_samples(recs, collisions):
    dev = [r for r in recs if r.split == "dev"]
    chosen, notes = [], {}

    def add(r, flags, note):
        assert r not in chosen, r.name
        chosen.append(r)
        notes[r] = (flags, note)

    normal06 = [r for r in dev if r.vid == "V06" and not r.anoms and r.tag in ("free", "collision")]
    c06, c02 = collisions["dev"]
    rest = [r for r in normal06 if r is not c06]
    sel = [c06] + rest[:5]
    assert len(sel) == 6, "not enough normal V06 invoices in dev"
    for r in sel:
        add(r, "none", "normal V06 invoice (builds the V06 amount history)")
    high = [r for r in dev if r.vid == "V06" and any(a["type"] == "high_amount" and not a["decoy"] for a in r.anoms)]
    add(high[0], "high_amount", "V06 total far above the vendor's usual size")
    cp = next(r for r in dev if r.kind == "exact")
    add(cp.copy_of, "none", "original of the duplicate pair")
    add(cp, "duplicate", "exact re-send of the previous file under a new name")
    add(next(r for r in dev if any(a["type"] == "arithmetic" for a in r.anoms) and r.source == "text_pdf"), "arithmetic", "printed numbers do not add up")
    add(next(r for r in dev if any(a["type"] == "missing_field" and a["fields"] in ("invoice_number", "invoice_date") for a in r.anoms) and r.vid != "V06"),
        "missing_field", "a key field is not printed on the invoice")
    add(next(r for r in dev if any(a["type"] == "unreadable_field" for a in r.anoms)), "unreadable_field", "coffee stain hides a value in the scan")
    clean = lambda r: not r.anoms and r.tag == "free" and r.vid != "V06" and r not in chosen
    add(next(r for r in dev if clean(r) and r.source == "scanned_pdf"), "none", "clean scanned PDF (needs OCR)")
    add(next(r for r in dev if clean(r) and r.source == "image"), "none", "clean image scan (needs OCR)")
    add(c02, "none", f"V02 invoice number equals a V06 sample number ({c02.inv.number}) but different vendor: must NOT be flagged")
    assert len(chosen) == 15
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in sorted(chosen, key=lambda r: r.name):
        shutil.copy2(INV_DIR / r.rel, SAMPLE_DIR / r.name)
        rows.append({"file": r.name, "expected_flags": notes[r][0], "note": notes[r][1]})
    write_csv(SAMPLE_DIR / "expected.csv", ["file", "expected_flags", "note"], rows)
    return chosen


# --------------------------------------------------------------------------- self-check
def self_check(recs, collisions, sample_recs):
    errs = []

    def need(cond, msg):
        if not cond:
            errs.append(msg)

    real = lambda r, t, sp: sum(1 for r2 in recs if r2.split == sp for a in r2.anoms if a["type"] == t and not a["decoy"])
    for t, n in (("duplicate", 3), ("arithmetic", 3), ("high_amount", 2), ("missing_field", 3), ("unreadable_field", 2)):
        need(real(recs, t, "test") >= n, f"test split has {real(recs, t, 'test')} {t}, needs {n}")
    need(sum(1 for r in recs if r.split == "test" for a in r.anoms if a["decoy"] and a["type"] == "duplicate") >= 1, "no collision decoy in test")
    need(any(r.split == "dev" and r.vid == "V06" and any(a["type"] == "high_amount" and not a["decoy"] for a in r.anoms) for r in recs), "no dev V06 high_amount")
    for r in recs:
        if r.vid in ("V04", "V08"):
            need(r.split == "test", f"{r.name}: {r.vid} outside test")
        if r.copy_of is not None:
            need(r.split == r.copy_of.split, f"{r.name}: duplicate in a different split")
            need(not r.copy_of.anoms, f"{r.name}: duplicate original is not clean")
        inv = r.inv
        broken = any(a["type"] == "arithmetic" for a in r.anoms)
        if not broken and not (inv.absent | inv.unreadable) & {"tax", "total"}:
            need(sum(l[3] for l in inv.lines) == inv.sub, f"{r.name}: lines != subtotal")
            need(all(q2(l[1] * l[2]) == l[3] for l in inv.lines), f"{r.name}: line amount != qty*price")
            need(inv.sub - (inv.discount or 0) + sum(a for _, a in inv.fees) + inv.tax + (inv.round_off or 0) == inv.total, f"{r.name}: total mismatch")
        need(not inv.multipage or r.source in ("text_pdf", "scanned_pdf"), f"{r.name}: multipage image")
    need(sum(1 for r in recs if r.pages == 2) == 2, "expected exactly 2 two-page invoices")
    for sp, (a, b) in collisions.items():
        need(a.inv.number == b.inv.number and a.vid == "V06" and b.vid == "V02" and a.split == b.split == sp, f"collision pair {sp} broken")
    need(len(sample_recs) == 15, "samples != 15")
    size = sum(f.stat().st_size for f in INV_DIR.rglob("*") if f.is_file())
    need(size < 40_000_000, f"data/invoices is {size / 1e6:.1f} MB (limit ~40 MB)")
    return errs, size


def wipe(path):
    """Delete a folder; OneDrive or a virus scanner can hold files briefly, so retry before giving up."""
    for _ in range(15):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(1)
    sys.exit(f"cannot delete {path} (a file in it is open in another program?)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=2026)
    seed = ap.parse_args().seed
    for p in (INV_DIR, TRUTH_DIR, SAMPLE_DIR):
        wipe(p)
    for sp in ("dev", "test"):
        (INV_DIR / sp).mkdir(parents=True)
    recs, collisions = build_dataset(seed)
    originals = [r for r in recs if not (r.copy_of and r.kind == "exact")]
    for r in originals:
        write_rec(r, INV_DIR / r.rel, seed)
    for r in recs:
        if r.copy_of and r.kind == "exact":
            shutil.copyfile(INV_DIR / r.copy_of.rel, INV_DIR / r.rel)
    write_truth(recs)
    sample_recs = make_samples(recs, collisions)

    print(f"seed {seed}: {len(recs)} files")
    print("\nfiles by split x source_type")
    cnt = Counter((r.split, r.source) for r in recs)
    sources = ["text_pdf", "scanned_pdf", "image"]
    print(f"  {'split':6}" + "".join(f"{s:>13}" for s in sources) + f"{'total':>8}")
    for sp in ("dev", "test"):
        print(f"  {sp:6}" + "".join(f"{cnt[(sp, s)]:>13}" for s in sources) + f"{sum(cnt[(sp, s)] for s in sources):>8}")
    print("\nanomalies by type (decoys in brackets)")
    types = ["duplicate", "arithmetic", "high_amount", "missing_field", "unreadable_field"]
    print(f"  {'type':18}{'dev':>8}{'test':>8}")
    for t in types:
        cell = lambda sp: f"{sum(1 for r in recs if r.split == sp for a in r.anoms if a['type'] == t and not a['decoy'])}" + \
            (f" [{sum(1 for r in recs if r.split == sp for a in r.anoms if a['type'] == t and a['decoy'])}]" if t in ("duplicate", "high_amount") else "")
        print(f"  {t:18}{cell('dev'):>8}{cell('test'):>8}")
    errs, size = self_check(recs, collisions, sample_recs)
    print(f"\ndata/invoices size: {size / 1e6:.1f} MB; samples: {len(sample_recs)} files")
    if errs:
        print("\nSELF-CHECK FAILED:")
        for e in errs:
            print("  -", e)
        sys.exit(1)
    print("self-check passed")


if __name__ == "__main__":
    main()
