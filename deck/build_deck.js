// Builds deck/Invoice_Anomaly_Detection.pptx: 15 slides with speaker notes.
// Run from the project folder:  node deck/build_deck.js   (needs `npm install pptxgenjs`)
// Optional: APPLY_THEME=<path to apply_theme.js> writes the deck's colours into its theme; without it the
// script writes plain hex colours, so the deck looks the same either way.
// Every number comes from reports/test/summary.md (official, frozen rules), reports/test_after_fix/summary.md
// (post-freeze, reported separately) or outputs/*.csv. Change it there first, then here.

const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(__dirname, "Invoice_Anomaly_Detection.pptx");
const FIG = (f) => path.join(ROOT, "reports", "figures", f);
const ASSET = (f) => path.join(__dirname, "assets", f);
const REPO = "https://github.com/Vkun2508/invoice-anomaly-detection";
const FOOT = "Automated Invoice Processing and Anomaly Detection  ·  Vinochan R";

const THEME = {
  name: "Invoice Review",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2328", lt1: "FFFFFF", dk2: "5B6168", lt2: "F4F0EA",
    accent1: "B3261E", accent2: "2F5D62", accent3: "C9C4BB", accent4: "FBE9E7",
    accent5: "D9A441", accent6: "8A8F98", hlink: "B3261E", folHlink: "5B6168",
  },
};
const H = THEME.colors;
const USE_SCHEME = Boolean(process.env.APPLY_THEME);

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Automated Invoice Processing and Anomaly Detection";
pres.author = "Vinochan R";

// Scheme colours when the theme is applied afterwards; the same colours as hex otherwise.
const S = pres.SchemeColor;
const C = USE_SCHEME
  ? { ink: S.text1, muted: S.text2, white: S.background1, card: S.background2, red: S.accent1, teal: S.accent2,
      grey: S.accent3, pink: S.accent4 }
  : { ink: H.dk1, muted: H.dk2, white: H.lt1, card: H.lt2, red: H.accent1, teal: H.accent2, grey: H.accent3,
      pink: H.accent4 };
const HEAD = "+mj-lt"; // the theme's heading font (Cambria)
const MONO = "Courier New";

// ---------- layouts ----------
pres.defineSlideMaster({ title: "DARK", background: { color: H.dk1 }, objects: [] });
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: H.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.42, w: 12.13, h: 0.8, fontSize: 30,
        bold: true, color: C.ink, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 9, color: C.muted, margin: 0 } } },
  ],
  slideNumber: { x: 12.33, y: 7.0, w: 0.4, h: 0.3, fontSize: 9, color: C.muted, align: "right", margin: 0 },
});

// ---------- helpers ----------
function content(title, section) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}
function text(s, t, o) {
  s.addText(t, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: C.ink, valign: "top" }, o));
}
function card(s, x, y, w, h, fill, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.card },
    line: { color: fill || C.card, width: 0 }, objectName: name || "card" });
}
function circle(s, x, y, d, label, fill) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill || C.ink }, line: { color: fill || C.ink },
    objectName: `circle ${label}` });
  text(s, label, { x, y, w: d, h: d, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.white });
}
function chip(s, x, y, label, o = {}) {
  const w = o.w || 0.3 + label.length * 0.085;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.38, rectRadius: 0.19,
    fill: o.fill ? { color: o.fill } : { type: "none" },
    line: { color: o.line || C.white, width: 1, dashType: o.dash ? "dash" : "solid" }, objectName: `chip ${label}` });
  text(s, label, { x, y, w, h: 0.38, align: "center", valign: "middle", fontSize: o.size || 12,
    color: o.color || C.white, bold: Boolean(o.bold) });
  return w;
}

// ---------- 1. cover ----------
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Introduction" });
text(s, "PERSEVEX AI INTERNSHIP  ·  PROJECT 2", { x: 0.6, y: 1.25, w: 7, h: 0.3, fontSize: 11, bold: true,
  color: C.grey, charSpacing: 2 });
text(s, "Automated Invoice Processing and Anomaly Detection", { x: 0.6, y: 1.65, w: 7.3, h: 1.9, fontSize: 40,
  fontFace: HEAD, bold: true, color: C.white, valign: "middle" });
text(s, "The pipeline reads every invoice. A person checks only the ones it flags.", { x: 0.6, y: 3.75, w: 7.2,
  h: 0.4, fontSize: 16, color: C.grey });
{
  let x = 0.6;
  for (const c of ["Duplicate", "Doesn't add up", "Unusually high"]) x += chip(s, x, 4.5, c) + 0.15;
  chip(s, x, 4.5, "Needs review", { fill: C.pink, line: C.pink, color: C.red, bold: true });
}
s.addImage({ path: ASSET("stained_scan.png"), x: 8.35, y: 1.55, w: 4.4, h: 2.14, rotate: 2,
  altText: "Top of a scanned invoice with a coffee stain over the invoice number", objectName: "scan crop",
  shadow: { type: "outer", blur: 8, offset: 3, angle: 90, color: "000000", opacity: 0.35 } });
text(s, "Vinochan R", { x: 0.6, y: 6.35, w: 5, h: 0.3, fontSize: 13, bold: true, color: C.white });
text(s, "December 2026", { x: 0.6, y: 6.65, w: 5, h: 0.3, fontSize: 11, color: C.grey });
s.addNotes("This is my second internship project: a Python prototype for an accounts-payable team. It reads " +
  "invoices that arrive as text PDFs, scanned PDFs or photos, turns each one into a clean record, and flags the " +
  "ones a person should check before paying: duplicates, numbers that don't add up, unusually high amounts and " +
  "missing or unreadable fields. Every flag carries a plain-English reason.");

// ---------- 2. problem ----------
s = content("Accounts payable re-reads every invoice before paying", "Introduction");
[
  ["The same bill, paid twice", "A vendor emails a PDF, then posts a scan of the same invoice. Paying both loses money."],
  ["Numbers that don't add up", "Line items, discount, fees and tax don't match the printed total, by mistake or on purpose."],
  ["A bill far bigger than usual", "A vendor that usually bills about ₹20,000 sends an invoice for ₹1,25,000."],
].forEach(([h, d], i) => {
  const y = 1.75 + i * 1.5;
  circle(s, 0.6, y, 0.55, String(i + 1));
  text(s, h, { x: 1.45, y: y - 0.02, w: 6.2, h: 0.4, fontSize: 19, bold: true, fontFace: HEAD });
  text(s, d, { x: 1.45, y: y + 0.45, w: 6.2, h: 0.7, color: C.muted });
});
card(s, 8.2, 1.6, 4.53, 3.85);
text(s, "WHAT THE REVIEWER GETS", { x: 8.55, y: 1.9, w: 3.9, h: 0.3, fontSize: 11, bold: true, color: C.red,
  charSpacing: 1 });
chip(s, 8.55, 2.35, "high  ·  high_amount", { line: C.ink, color: C.ink, size: 11 });
text(s, "“Total ₹1,25,425.66 is 6.3x this vendor's typical INR invoice (median ₹19,898.02 over 17 other " +
  "invoices; the highest of those is ₹25,928.65).”", { x: 8.55, y: 2.95, w: 3.85, h: 1.9, fontSize: 16,
  italic: true });
text(s, "Every flag states what is wrong, with the numbers, so a person can decide in a minute.",
  { x: 8.55, y: 4.45, w: 3.85, h: 0.8, color: C.muted });
s.addNotes("Accounts payable pays suppliers from their invoices, so every invoice is read and checked by hand. " +
  "Three things go wrong most often: the same bill arrives twice in different formats, the numbers on it don't " +
  "add up, or it is far bigger than that vendor usually charges. The quote on the right is a real flag from the " +
  "pipeline's output. That's the goal: not just a yes/no, but a reason a reviewer can act on.");

// ---------- 3. pipeline ----------
pres.addSection({ title: "Approach" });
s = content("One command turns invoice files into a review queue", "Approach");
[
  ["Read", "Text layer from PDFs; Tesseract OCR for scans and photos"],
  ["Extract", "Find labels such as “Total” and take the value beside or below"],
  ["Normalise", "Dates to ISO, amounts to exact decimals, currency codes"],
  ["Check", "Missing fields, duplicates, arithmetic, high amounts"],
  ["Export", "Records, line items and a review queue as CSV"],
  ["Evaluate", "Score against held-out invoices with known answers"],
].forEach(([h, d], i) => {
  const x = 0.6 + i * 2.05;
  circle(s, x, 1.6, 0.55, String(i + 1), i === 5 ? C.red : C.ink);
  text(s, h, { x, y: 2.3, w: 1.9, h: 0.4, fontSize: 17, bold: true, fontFace: HEAD });
  text(s, d, { x, y: 2.75, w: 1.85, h: 1.2, fontSize: 13, color: C.muted });
});
card(s, 0.6, 4.2, 12.13, 2.2);
text(s, "review_queue.csv  (3 of 53 rows)", { x: 0.9, y: 4.4, w: 6, h: 0.3, fontSize: 12, bold: true,
  fontFace: MONO });
{
  const hdr = { bold: true, color: C.muted, fontSize: 11 };
  const rows = [
    ["priority", "file", "flag", "reason"].map((t) => ({ text: t, options: hdr })),
    ["high", "dev/inv_0086.pdf", "duplicate", "Same vendor (Quillstone Software LLC) and invoice number " +
      "QS-2026-048 as dev/inv_0061.pdf. Totals match ($6,140.68), so this looks like a re-submission."],
    ["high", "dev/inv_0070.pdf", "arithmetic", "Subtotal $7,377.53 + tax $654.76 = $8,032.29, but the invoice " +
      "total says $7,518.61 ($513.68 less)."],
    ["medium", "dev/inv_0129.jpg", "unreadable", "The invoice date label is there but its value can't be read."],
  ];
  s.addTable(rows, { x: 0.9, y: 4.8, w: 11.55, colW: [0.95, 1.85, 1.2, 7.55], fontSize: 12, color: C.ink,
    fontFace: "Calibri", valign: "top", margin: [0.03, 0.08, 0.03, 0], border: { type: "none" },
    objectName: "review queue sample" });
}
s.addNotes("The whole pipeline is one command: python run_pipeline.py. It reads each file, finds the fields, " +
  "normalises them, runs four checks and writes CSV files. The box shows three real rows of the review queue: " +
  "one row per flagged invoice, sorted by priority, with the reason in plain English. The sixth step, evaluation, " +
  "is a separate script that scores the output against invoices whose true values are known.");

// ---------- 4. data ----------
s = content("134 synthetic invoices, with every true value known", "Approach");
[
  ["134", "invoices from 9 made-up vendors in 6 layouts"],
  ["4", "currencies: INR, USD, EUR and GBP"],
  ["47%", "are scans: scanned PDFs or photos"],
  ["2", "layouts appear only in the test set"],
].forEach(([n, l], i) => {
  const x = 0.6 + i * 3.1;
  text(s, n, { x, y: 1.45, w: 2.9, h: 0.8, fontSize: 40, bold: true, fontFace: HEAD });
  text(s, l, { x, y: 2.25, w: 2.7, h: 0.5, fontSize: 13, color: C.muted });
});
{
  const devW = 12.13 * 73 / 134;
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 3.15, w: devW - 0.02, h: 0.42, fill: { color: C.ink },
    line: { color: C.ink }, objectName: "dev bar" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6 + devW + 0.02, y: 3.15, w: 12.13 - devW - 0.02, h: 0.42,
    fill: { color: C.red }, line: { color: C.red }, objectName: "test bar" });
  text(s, [{ text: "Dev  ·  73", options: { bold: true } }, { text: "   rules tuned here only" }],
    { x: 0.6, y: 3.68, w: 6, h: 0.3, fontSize: 13 });
  text(s, [{ text: "Test  ·  61", options: { bold: true } }, { text: "   held out, scored once" }],
    { x: 0.6 + devW + 0.02, y: 3.68, w: 5.4, h: 0.3, fontSize: 13 });
}
s.addChart(pres.charts.BAR, [{ name: "Planted", labels: ["Duplicates", "Altered amounts", "Missing fields",
  "Unusually high", "Stained values", "Decoys (must not flag)"], values: [12, 10, 10, 6, 4, 4] }], {
  x: 0.5, y: 4.2, w: 7.2, h: 2.6, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [H.accent2],
  showTitle: true, title: "Planted problems, dev + test", titleFontSize: 12, titleColor: H.dk1,
  titleFontFace: "+mn-lt", showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11,
  dataLabelColor: H.dk1, dataLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11, catAxisLabelColor: H.dk2,
  catAxisLabelFontFace: "+mn-lt", valAxisHidden: true, valGridLine: { style: "none" },
  catGridLine: { style: "none" }, catAxisLineShow: false, showLegend: false, barGapWidthPct: 45,
  objectName: "planted problems chart" });
card(s, 8.1, 4.3, 4.63, 2.45);
text(s, "Why synthetic?", { x: 8.4, y: 4.5, w: 4, h: 0.4, fontSize: 17, bold: true, fontFace: HEAD });
text(s, "Real invoices hold private company data and have no answer key. Generated ones let every field and " +
  "every planted problem be scored exactly. The trade-off: they are tidier than real mail.",
  { x: 8.4, y: 4.95, w: 4.05, h: 1.7, fontSize: 14, color: C.muted });
s.addNotes("I generated the invoices myself with a fixed seed: 9 fictional vendors, 6 page designs, 4 currencies, " +
  "Indian, US and European number formats and several tax styles. Problems were planted on purpose, and so were " +
  "decoys that look suspicious but are fine. The invoices were split before any tuning: 73 to develop the rules, 61 " +
  "held out for one final test. Two vendors' layouts appear only in the test set, to see how the rules cope with " +
  "designs they have never seen.");

// ---------- 5. scans ----------
s = content("Nearly half the invoices are scans, messy on purpose", "Approach");
for (const [i, f, alt] of [[0, "clean_text_pdf.png", "Top of a clean text-PDF invoice"],
  [1, "stained_scan.png", "Top of a scanned invoice with a coffee stain over the invoice number"]]) {
  const x = 0.6 + i * 6.28;
  s.addShape(pres.shapes.RECTANGLE, { x: x - 0.02, y: 1.53, w: 5.89, h: 2.89, fill: { type: "none" },
    line: { color: H.accent3, width: 0.75 }, objectName: "image frame" });
  s.addImage({ path: ASSET(f), x, y: 1.55, w: 5.85, h: 2.85, altText: alt, objectName: f });
}
text(s, "TEXT PDF", { x: 0.6, y: 4.65, w: 5.8, h: 0.3, fontSize: 11, bold: true, color: C.teal, charSpacing: 1 });
text(s, "The words are stored in the file, so they are read exactly, with their positions.",
  { x: 0.6, y: 5.0, w: 5.8, h: 0.7 });
text(s, "SCAN OR PHOTO", { x: 6.88, y: 4.65, w: 5.8, h: 0.3, fontSize: 11, bold: true, color: C.red,
  charSpacing: 1 });
text(s, "Only pixels: tilted up to 1.5°, blurred, noisy and JPEG-compressed. Here a coffee stain covers the " +
  "invoice number.", { x: 6.88, y: 5.0, w: 5.85, h: 0.7 });
text(s, "71 text PDFs  ·  33 scanned PDFs  ·  30 photos (JPG / PNG)", { x: 0.6, y: 6.2, w: 12, h: 0.35,
  fontSize: 14, bold: true, color: C.muted });
s.addNotes("A text PDF stores the words, so reading it is exact. A scan or photo is only pixels, and Tesseract OCR " +
  "has to guess the characters. To make the test fair, the scans were degraded on purpose: rotated slightly, " +
  "blurred, given noise and JPEG artefacts, and a few got coffee stains over a value. The right-hand image is a " +
  "real test scan where the stain hides the invoice number, so the correct answer is 'unreadable'.");

// ---------- 6. extraction ----------
s = content("Find the label, then take the value beside or below it", "Approach");
[["Subtotal", "£1,243.25"], ["VAT 20%", "£248.65"], ["Total", "£1,491.90"]].forEach(([l, v], i) => {
  const y = 1.75 + i * 0.7;
  chip(s, 0.6, y, l, { w: 1.9, line: H.accent6, color: C.muted, dash: true, size: 13 });
  s.addShape(pres.shapes.RIGHT_ARROW, { x: 2.75, y: y + 0.1, w: 0.55, h: 0.2, fill: { color: C.grey },
    line: { color: C.grey }, objectName: "arrow" });
  chip(s, 3.55, y, v, { w: 1.9, line: C.ink, color: C.ink, bold: true, size: 13 });
});
text(s, [
  { text: "The value is the next phrase to the right on the same line, or just below in the same column.",
    options: { bullet: true, breakLine: true } },
  { text: "The longest label wins, so “Subtotal” is never read as “Total”.", options: { bullet: true,
    breakLine: true } },
  { text: "The vendor is matched against a vendor list, even with small spelling differences.",
    options: { bullet: true } },
], { x: 0.6, y: 4.0, w: 5.7, h: 2.4, paraSpaceAfter: 8, color: C.muted });
{
  const mono = { fontFace: MONO, fontSize: 13 };
  const head = { bold: true, color: C.white, fill: { color: C.ink }, fontSize: 13 };
  const rows = [
    [{ text: "As printed", options: head }, { text: "Stored as", options: head }],
    ...[
      ["1,23,456.78  (Indian)", "123456.78"],
      ["1.234,56 €  (European)", "1234.56 EUR"],
      ["Rs. 1,30,062.22", "130062.22 INR"],
      ["03/09/2026  (UK vendor)", "2026-09-03"],
      ["01/09/2026  (US vendor)", "2026-01-09"],
      ["INV 42  and  INV-0042", "same key: INV42"],
    ].map(([a, b]) => [{ text: a, options: mono }, { text: b, options: { bold: true, fontSize: 14 } }]),
  ];
  s.addTable(rows, { x: 6.9, y: 1.7, w: 5.83, colW: [3.35, 2.48], color: C.ink, fontFace: "Calibri",
    valign: "middle", rowH: 0.5, margin: [0, 0.12, 0, 0.12],
    border: { type: "solid", pt: 0.75, color: H.accent3 }, objectName: "normalisation examples" });
}
text(s, "Amounts stay exact decimals, and the vendor's date order settles 03/09 versus 09/03.",
  { x: 6.9, y: 5.4, w: 5.83, h: 0.6, fontSize: 13, color: C.muted });
s.addNotes("Every field is found the same way: look for one of its label words, then take the value next to it " +
  "or just below it. Text PDFs and scans go through the same code, because both give words with positions. Then " +
  "everything is normalised: Indian, European and US number formats become exact decimals, dates become ISO, and " +
  "invoice numbers get a matching key so 'INV 42' and 'INV-0042' count as the same number for the duplicate check.");

// ---------- 7. scan safeguards ----------
s = content("On scans, a number is trusted only when it checks out", "Approach");
[
  ["01", "Two OCR readings", "Tesseract reads each scan twice: one mode suits header fields, another suits " +
    "tables. A field missing from one reading is taken from the other.", C.card],
  ["02", "Re-read the box", "If a label is found but its value isn't, the small area right of or below the label " +
    "is read again on its own.", C.card],
  ["03", "₹ read as a digit", "OCR often reads ₹ as a 2, 3 or 7. That digit is removed only if the invoice then " +
    "adds up.", C.pink],
].forEach(([n, h, d, fill], i) => {
  const x = 0.6 + i * 4.14;
  card(s, x, 1.6, 3.85, 2.65, fill);
  text(s, n, { x: x + 0.3, y: 1.85, w: 1, h: 0.3, fontSize: 12, bold: true, color: C.red });
  text(s, h, { x: x + 0.3, y: 2.25, w: 3.3, h: 0.45, fontSize: 19, bold: true, fontFace: HEAD });
  text(s, d, { x: x + 0.3, y: 2.85, w: 3.25, h: 1.9, color: C.muted });
});
text(s, [
  { text: "dev/inv_0057.pdf    total read as ", options: { fontFace: MONO } },
  { text: "₹7,69,702.74", options: { fontFace: MONO, bold: true, color: C.red } },
  { text: "  →  corrected to ", options: { fontFace: MONO } },
  { text: "₹69,702.74", options: { fontFace: MONO, bold: true, color: C.teal } },
], { x: 0.6, y: 4.65, w: 12.1, h: 0.4, fontSize: 14 });
text(s, "Every repair is logged and sent to the review queue at low priority: “The corrected values make the " +
  "invoice add up; please confirm against the original.” Text PDFs are never repaired.",
  { x: 0.6, y: 5.2, w: 12.1, h: 0.8, color: C.muted });
s.addNotes("Scans need extra care, because OCR makes mistakes that look like real numbers. Three safeguards: two " +
  "OCR readings, a re-read of the small box next to a label, and a repair for the rupee sign, which Tesseract " +
  "often reads as a 2, 3 or 7, so ₹69,702 becomes 7,69,702. The repair only happens if the invoice then adds " +
  "up, and it is always logged and shown to the reviewer, because a real alteration could look the same.");

// ---------- 8. checks ----------
s = content("Four checks, each with a reason a reviewer can act on", "Approach");
[
  ["Missing or unreadable", "A required field isn't found, or its label is there but the value can't be read.",
    "The total can't be read: no readable total line on this scan (there is a subtotal or tax line). Please check " +
    "the original."],
  ["Duplicate", "Same vendor and same invoice-number key, so “INV 42” matches “INV-0042”. Another vendor never " +
    "matches.", "Same vendor (Quillstone Software LLC) and invoice number QS-2026-048 as dev/inv_0061.pdf. Totals " +
    "match ($6,140.68), so this looks like a re-submission."],
  ["Arithmetic", "qty × price, lines vs subtotal, and subtotal − discount + fees + tax ± round-off vs total, " +
    "within rounding tolerances.", "Line 6 (Corrugated Box 5-ply 18x12x10): 261 x ₹36.52 = ₹9,531.72, but the " +
    "invoice says ₹9,049.66."],
  ["High amount", "Over 2× the vendor's median in the same currency and a robust z-score above 3.5; needs at " +
    "least 5 past invoices.", "Total $34,848.95 is 5.4x this vendor's typical USD invoice (median $6,403.18 over " +
    "16 other invoices; the highest of those is $10,394.85)."],
].forEach(([h, rule, quote], i) => {
  const x = 0.6 + (i % 2) * 6.21, y = 1.5 + Math.floor(i / 2) * 2.68;
  card(s, x, y, 5.92, 2.5);
  text(s, h, { x: x + 0.3, y: y + 0.2, w: 5.3, h: 0.4, fontSize: 18, bold: true, fontFace: HEAD });
  text(s, rule, { x: x + 0.3, y: y + 0.65, w: 5.35, h: 0.65, fontSize: 13, color: C.muted });
  text(s, `“${quote}”`, { x: x + 0.3, y: y + 1.35, w: 5.35, h: 1.0, fontSize: 13, italic: true });
});
s.addNotes("These are the four checks from the brief. Each one only runs when its inputs are there; otherwise " +
  "the record says which check couldn't run and why. The quotes are real reasons from the output. The duplicate " +
  "check needs the same vendor and the same invoice number, because two vendors can use the same number. The " +
  "high-amount check compares only within one vendor and one currency, and only with enough history.");

// ---------- 9. process ----------
pres.addSection({ title: "Results" });
s = content("Tuned on dev, locked, then tested once", "Results");
s.addShape(pres.shapes.LINE, { x: 0.88, y: 1.88, w: 4 * 2.5, h: 0, line: { color: H.accent3, width: 1.5 },
  objectName: "timeline" });
[
  ["Tune on dev", "73 invoices; dev ends at 100% of fields and flags"],
  ["Blind code review", "2 blockers and 10 smaller issues; both blockers fixed"],
  ["Lock the rules", "git tag rules-frozen, before the test set is scored"],
  ["Test once", "61 held-out invoices, 2 layouts never seen"],
  ["Fix, but report apart", "2 general fixes, scored separately as “after fix”"],
].forEach(([h, d], i) => {
  const x = 0.6 + i * 2.5;
  circle(s, x, 1.6, 0.55, String(i + 1), i === 3 ? C.red : C.ink);
  text(s, h, { x, y: 2.3, w: 2.3, h: 0.4, fontSize: 16, bold: true, fontFace: HEAD });
  text(s, d, { x, y: 2.75, w: 2.25, h: 1.0, fontSize: 13, color: C.muted });
});
card(s, 0.6, 4.25, 12.13, 2.5);
text(s, "54 of 61", { x: 0.9, y: 4.5, w: 3.8, h: 0.8, fontSize: 40, bold: true, fontFace: HEAD, color: C.red });
text(s, "test invoices had their answer key checked against the invoice itself",
  { x: 0.9, y: 5.35, w: 3.7, h: 0.9, color: C.muted });
{
  const b = { bold: true };
  s.addTable([
    [{ text: "32 text PDFs", options: b }, "by script, against the PDF's own text", "160 values"],
    [{ text: "12 scans", options: b }, "by eye (AI assistant)", "72 values"],
    [{ text: "10 scans", options: b }, "by hand, by me", "60 values"],
    [{ text: "All agree", options: { bold: true, color: C.teal } }, "", { text: "292 values", options: b }],
  ], { x: 5.0, y: 4.55, w: 7.4, colW: [1.7, 4.3, 1.4], fontSize: 14, color: C.ink, fontFace: "Calibri",
    rowH: 0.45, margin: [0, 0.05, 0, 0], border: { type: "none" }, objectName: "answer key checks" });
}
s.addNotes("The order of work matters more than any single number. I tuned the rules on the dev invoices only. " +
  "A separate blind code review found two blockers, which I fixed. Then I locked the rules with a git tag and ran " +
  "the test set exactly once. The two fixes I made after seeing the test results are reported separately, never " +
  "mixed into the official numbers. The answer key itself was checked against the documents for 54 of the 61 " +
  "test invoices.");

// ---------- 10. extraction results ----------
s = content("Near-perfect on known layouts, weaker on new ones", "Results");
s.addChart(pres.charts.BAR, [
  { name: "Text PDF", labels: ["Layouts seen in tuning", "Layouts never seen", "All test invoices"], values: [100, 71, 84] },
  { name: "Scan", labels: ["Layouts seen in tuning", "Layouts never seen", "All test invoices"], values: [98, 61, 82] },
], {
  x: 0.5, y: 1.45, w: 7.8, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [H.dk1, H.accent2],
  showTitle: true, title: "Share of fields read correctly, test set (frozen rules)", titleFontSize: 12,
  titleColor: H.dk1, titleFontFace: "+mn-lt", showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: '0"%"', dataLabelFontSize: 12, dataLabelColor: H.dk1, dataLabelFontFace: "+mn-lt",
  valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 25, valAxisLabelFormatCode: '0"%"',
  valAxisLabelFontSize: 11, valAxisLabelColor: H.dk2, valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, catAxisLabelColor: H.dk1, catAxisLabelFontFace: "+mn-lt",
  valGridLine: { color: "E6E1D9", size: 0.75 }, catGridLine: { style: "none" }, showLegend: true,
  legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: H.dk1, barGapWidthPct: 70,
  barOverlapPct: -6, objectName: "accuracy chart",
});
card(s, 8.6, 1.5, 4.13, 5.25);
text(s, "84%", { x: 8.9, y: 1.75, w: 3.5, h: 0.8, fontSize: 44, bold: true, fontFace: HEAD });
text(s, "of fields right on text PDFs", { x: 8.9, y: 2.55, w: 3.5, h: 0.35, fontSize: 14, color: C.muted });
text(s, "82%", { x: 8.9, y: 3.1, w: 3.5, h: 0.8, fontSize: 44, bold: true, fontFace: HEAD, color: C.teal });
text(s, "on scans (official test run)", { x: 8.9, y: 3.9, w: 3.5, h: 0.35, fontSize: 14, color: C.muted });
text(s, "By field: vendor and currency 100%, invoice number 90%, date 70%, amounts 74–75%. On dev, where the " +
  "rules were tuned: 100%.", { x: 8.9, y: 4.6, w: 3.55, h: 1.9, fontSize: 14 });
s.addNotes("These are the official numbers from the single test run with the locked rules. On the four layouts " +
  "the rules were tuned on, extraction is close to perfect, for scans as well as text PDFs. On the two layouts " +
  "the rules had never seen, accuracy drops to 71% and 61%. That is the honest picture of a rule-based system: " +
  "it is excellent on known formats and needs new label rules for new ones.");

// ---------- 11. flag results ----------
s = content("Planted problems are caught; new layouts cause false alarms", "Results");
{
  const head = { bold: true, color: C.white, fill: { color: C.ink }, fontSize: 13 };
  const rows = [
    ["Flag type", "Caught", "False alarms", "Missed", "Precision", "Recall"].map((t) => ({ text: t, options: head })),
    ["Duplicate", "3", "0", "1", "100%", "75%"],
    ["Arithmetic", "2", "0", "2", "100%", "50%"],
    ["High amount", "2", "1", "1", "67%", "67%"],
    ["Missing field", "4", "18", "0", "18%", "100%"],
    ["Unreadable field", "1", "51", "1", "2%", "50%"],
    ["Missing or unreadable", "6", "68", "0", "8%", "100%"].map((t) => ({ text: t, options: { bold: true } })),
  ];
  s.addTable(rows, { x: 0.6, y: 1.6, w: 7.9, colW: [2.4, 1.0, 1.3, 1.0, 1.1, 1.1], fontSize: 14, color: C.ink,
    fontFace: "Calibri", rowH: 0.52, align: "left", valign: "middle", margin: [0, 0.1, 0, 0.1],
    border: { type: "solid", pt: 0.75, color: H.accent3 }, objectName: "flag results" });
}
text(s, "Test set, frozen rules. Every false alarm and miss is listed with its cause in the report.",
  { x: 0.6, y: 5.45, w: 7.9, h: 0.5, fontSize: 12, color: C.muted });
[
  ["7 of 11", "planted duplicates, arithmetic errors and high amounts caught", C.red],
  ["2 of 2", "decoys left alone: the same number at another vendor, a big total in another currency", C.ink],
  ["42%", "of clean test invoices still went to review, all on the two unseen layouts", C.ink],
].forEach(([n, l, col], i) => {
  const y = 1.55 + i * 1.75;
  text(s, n, { x: 8.95, y, w: 3.8, h: 0.7, fontSize: 36, bold: true, fontFace: HEAD, color: col });
  text(s, l, { x: 8.95, y: y + 0.72, w: 3.75, h: 0.85, fontSize: 14, color: C.muted });
});
s.addNotes("For the flags, precision asks how many raised flags were real, and recall asks how many real problems " +
  "were caught. Duplicates, arithmetic and high amounts are mostly caught with almost no false alarms. The " +
  "missing and unreadable flags have low precision because on the two new layouts the pipeline couldn't find " +
  "fields and said so, instead of guessing. For accounts payable that is the safer failure: a false alarm costs " +
  "a minute, a missed problem costs money.");

// ---------- 12. failures ----------
s = content("Almost every error comes from two layouts the rules never saw", "Results");
[
  ["fail_totals_band.png", 1086, 148, "Layout F, text PDF: totals in a band",
    "Values sit 29 pt below their labels; the rules looked 27 pt down, so subtotal, tax and total were unreadable."],
  ["fail_sidebar.png", 1102, 349, "Layout D, text PDF: details beside the table",
    "The date shares a line with the table's headings and was skipped along with the table."],
  ["fail_inverted_sidebar.png", 867, 586, "Layout D, scan: white text on black",
    "OCR expects dark text on light paper: 1 of 7 dates read correctly, and one ₹ was read as a 7."],
  ["fail_monospace_labels.png", 715, 180, "Layout F, scan: spaced-out monospaced font",
    "“Invoice Number” splits into two words, so the label was never matched on any of the 5 scans."],
].forEach(([f, pw, ph, h, d], i) => {
  const x = 0.6 + (i % 2) * 6.21, y = 1.45 + Math.floor(i / 2) * 2.62;
  const boxW = 5.92, boxH = 1.6;
  let w = boxW, hh = boxW * ph / pw;
  if (hh > boxH) { hh = boxH; w = boxH * pw / ph; }
  s.addImage({ path: FIG(f), x, y, w, h: hh, altText: h, objectName: f });
  text(s, h, { x, y: y + boxH + 0.1, w: boxW, h: 0.3, fontSize: 13, bold: true });
  text(s, d, { x, y: y + boxH + 0.42, w: boxW, h: 0.5, fontSize: 12, color: C.muted });
});
text(s, "3 values were read wrongly with no warning (2 dates took the due date, 1 ₹ read as 7); all 3 invoices still " +
  "reached the review queue.", { x: 0.6, y: 6.6, w: 12.1, h: 0.3, fontSize: 12, color: C.red });
s.addNotes("Every error traces back to the two layouts the rules never saw. On text PDFs, one layout prints the " +
  "totals as a band with the values a little further below the labels than the rules looked, and the other puts " +
  "the invoice details in a sidebar next to the table. On scans, white text on a black panel and a spaced-out " +
  "monospaced font defeat the OCR. Three values were read wrongly without a warning; I call those out because " +
  "silent errors are the ones that matter most.");

// ---------- 13. after fix + next steps ----------
pres.addSection({ title: "Wrap-up" });
s = content("Two general fixes lift the test score from 83% to 94%", "Wrap-up");
{
  const head = { bold: true, color: C.white, fill: { color: C.ink }, fontSize: 13 };
  const after = { bold: true, color: C.teal };
  const rows = [
    ["", "Official (frozen)", "After 2 fixes"].map((t) => ({ text: t, options: head })),
    ...[
      ["Text PDFs, all fields", "84%", "100%"],
      ["Scans, all fields", "82%", "87%"],
      ["Layouts never seen", "66%", "88%"],
      ["Arithmetic recall", "50%", "100%"],
      ["Clean invoices sent to review", "42%", "18%"],
    ].map(([a, b, c]) => [a, b, { text: c, options: after }]),
  ];
  s.addTable(rows, { x: 0.6, y: 1.6, w: 7.2, colW: [3.4, 1.9, 1.9], fontSize: 14, color: C.ink, fontFace: "Calibri",
    rowH: 0.52, valign: "middle", margin: [0, 0.1, 0, 0.1], border: { type: "solid", pt: 0.75, color: H.accent3 },
    objectName: "after fix comparison" });
}
text(s, "The fixes: look a little further below a label, and keep sidebar text that sits next to a table. They were " +
  "made after seeing the test set, so they are reported separately: the official result stays 84% and 82%.",
  { x: 0.6, y: 4.95, w: 7.2, h: 1.2, fontSize: 13, color: C.muted });
card(s, 8.2, 1.6, 4.53, 3.6);
text(s, "Next steps", { x: 8.5, y: 1.85, w: 3.9, h: 0.45, fontSize: 19, bold: true, fontFace: HEAD });
text(s, [
  "Invert dark panels before OCR",
  "Match labels split across neighbouring words",
  "Learn each vendor's label positions from past invoices",
  "A layout-aware model for tables on scans",
  "Test on real, anonymised invoices",
].map((t, i, a) => ({ text: t, options: { bullet: { type: "number" }, breakLine: i < a.length - 1 } })),
{ x: 8.5, y: 2.45, w: 3.95, h: 2.6, fontSize: 14, paraSpaceAfter: 10 });
s.addNotes("After the official run I made two general fixes for the two text-PDF failures. They raise the test " +
  "score from 83% to 94% and text PDFs to 100%. Because I made them after seeing the test set, they are reported " +
  "separately and the official numbers don't change. The next steps target the remaining scan failures: invert " +
  "dark panels before OCR, match labels split across words, and test on real invoices.");

// ---------- 14. deliverables ----------
s = content("Every deliverable in the brief is in place", "Wrap-up");
[
  ["Runnable pipeline, setup and samples", "One command; README tested from a fresh clone; 15 sample invoices; 80 automatic tests"],
  ["Records CSV and review queue", "invoices.csv and line_items.csv; review_queue.csv with priority, file, fields and reasons"],
  ["Field accuracy, text PDFs vs scans", "Held-out test set; answer key checked on 54 of 61 invoices"],
  ["Flag precision and recall, errors by type", "Every false alarm and miss listed with its cause"],
  ["Short evaluation report", "Evaluation_Report.pdf: method, results, five failure examples, limitations"],
].forEach(([h, d], i) => {
  const y = 1.6 + i * 1.0;
  s.addShape(pres.shapes.OVAL, { x: 0.6, y, w: 0.45, h: 0.45, fill: { color: C.ink }, line: { color: C.ink },
    objectName: "check" });
  text(s, "✓", { x: 0.6, y, w: 0.45, h: 0.45, align: "center", valign: "middle", fontSize: 15, bold: true,
    color: C.white, fontFace: "Segoe UI Symbol" });
  text(s, h, { x: 1.35, y: y + 0.05, w: 5.2, h: 0.4, fontSize: 16, bold: true });
  text(s, d, { x: 6.8, y: y + 0.07, w: 5.93, h: 0.7, fontSize: 13, color: C.muted });
});
s.addNotes("To close the loop with the brief: the pipeline runs with one command and the README was tested from a " +
  "fresh clone; the CSV exports include the review queue; accuracy is reported separately for text PDFs and " +
  "scans on a held-out, verified set; flags have precision and recall with every error reviewed; and the " +
  "evaluation report is included.");

// ---------- 15. thank you ----------
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Wrap-up" });
text(s, "Thank you", { x: 0.6, y: 2.2, w: 8, h: 1.0, fontSize: 44, bold: true, fontFace: HEAD, color: C.white });
text(s, "Questions?", { x: 0.6, y: 3.3, w: 8, h: 0.5, fontSize: 18, color: C.grey });
text(s, [
  { text: "Code     ", options: { color: C.grey } }, { text: REPO, options: { breakLine: true } },
  { text: "Report   ", options: { color: C.grey } }, { text: "Evaluation_Report.pdf (in this submission)" },
], { x: 0.6, y: 4.5, w: 11.5, h: 0.8, fontSize: 14, fontFace: MONO, color: C.white });
text(s, "Vinochan R  ·  Persevex AI Internship", { x: 0.6, y: 6.5, w: 8, h: 0.3, fontSize: 11, color: C.grey });
s.addNotes("Thank you. The code, data and full evaluation are on GitHub, and the evaluation report is in the " +
  "submission folder. Happy to take questions.");

// ---------- write ----------
(async () => {
  await pres.writeFile({ fileName: OUT });
  if (USE_SCHEME) {
    const { applyTheme } = require(process.env.APPLY_THEME);
    await applyTheme(OUT, THEME);
  }
  console.log("Wrote " + OUT);
})();
