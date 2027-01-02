"""
PDF lab report and receipt.

Two kinds of paper (Admin > Lab settings > Paper in the printer):
  * "letterhead": the lab's own paper, which already has the bands, logo, name, address, faded logo and
    "For ... / Laboratory Technologist" printed on it. Only the patient details and results are printed,
    inside the empty part of the sheet.
  * "plain": plain A4. The whole letterhead is drawn on every page.

The results follow the lab's printed forms: one section per department, columns
Investigation Done | Result | Unit | Normal, abnormal values in bold. The letters are made as big as
the page allows, so a short report fills the sheet instead of leaving it half empty.
"""
import os
import sys
from io import BytesIO
from math import isfinite
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.doctemplate import LayoutError

from .ranges import range_text

NAVY = colors.HexColor("#262a7d")
RED = colors.HexColor("#c8283a")
GRID = colors.HexColor("#9aa0c8")
LIGHT = colors.HexColor("#eef0fa")

_HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_LOGO = os.path.join(_HERE, "balaji", "static", "sb_logo.png")
WATERMARK = os.path.join(_HERE, "balaji", "static", "sb_watermark.png")

ss = getSampleStyleSheet()

# Letter size compared with the basic size (9 pt), and space between the rows (1 = normal), best choice first.
# A short report gets big letters and wide rows. A long one gets closer rows before it gets smaller letters.
# The last size is the basic one: bigger letters are only used when they need no more sheets than that.
SIZES = ([(1.5, spread) for spread in (1.8, 1.6, 1.4, 1.2)]
         + [(scale, spread) for scale in (1.5, 1.45, 1.4, 1.35, 1.3, 1.25, 1.2, 1.15, 1.1, 1.05)
            for spread in (1.0, 0.6)] + [(1.0, 1.0)])


class Look:
    """All text styles of a page at one letter size."""

    def __init__(self, scale=1.0, spread=1.0):
        self.scale, self.spread = scale, spread

        def st(name, parent=None, size=9, leading=11, **kw):
            return ParagraphStyle(name, parent=parent or ss["Normal"], fontSize=size * scale,
                                  leading=leading * scale, **{"fontName": "Helvetica", **kw})
        bold = {"fontName": "Helvetica-Bold"}
        self.cell = st("cell")
        self.cell_b = st("cellb", **bold)
        self.test = st("test", textColor=NAVY, **bold)
        self.ind = st("ind", leftIndent=8)
        self.head = st("head", size=8.5, textColor=NAVY, **bold)
        self.norm = st("norm", size=8.5, leading=10)
        self.small = st("small", size=7.5, leading=9.5)
        self.small_b = st("smallb", size=7.5, leading=9.5, **bold)
        self.cap = st("cap", size=7.5, leading=9.5, textColor=NAVY, spaceBefore=3, **bold)
        self.section = st("sec", size=10.5, leading=12, textColor=colors.white, alignment=TA_CENTER, **bold)
        self.title = st("title", size=11, leading=13, alignment=TA_CENTER, textColor=NAVY, spaceBefore=6 * spread,
                        spaceAfter=4 * spread, **bold)
        self.right = st("right", alignment=TA_RIGHT)

    def pad(self, pts):
        """Space above / below a row."""
        return pts * self.scale * self.spread


BASE = Look()

PAGE_W, PAGE_H = A4
MARGIN_X = 1.4 * cm
CONTENT_W = PAGE_W - 2 * MARGIN_X
# Blank space for the lab's printed paper, measured on it: the phone line ends about 3.1 cm from the top,
# "For SRI BALAJI ..." starts about 4.9 cm from the bottom. Both can be changed in Lab settings.
PAPER_TOP, PAPER_BOTTOM = 3.5, 5.4


def P(text, style=BASE.cell):
    return Paragraph(escape(str(text if text is not None else "")).replace("\n", "<br/>"), style)


# --------------------------------------------------------------------------- letterhead
def _letterhead(settings, logo_path, page_line, footer_label="LABORATORY TECHNOLOGIST"):
    logo = ImageReader(logo_path if logo_path and os.path.exists(logo_path) else DEFAULT_LOGO)
    wm = ImageReader(WATERMARK) if os.path.exists(WATERMARK) else None
    name = settings.get("lab_name", "").upper()

    def draw(c, doc):
        w, h = PAGE_W, PAGE_H
        c.saveState()
        # faded logo in the middle of the page (drawn first, under everything)
        if wm:
            iw, ih = wm.getSize()
            ww = 11 * cm   # (faded image pre-made at ~7% strength)
            c.drawImage(wm, (w - ww) / 2, (h - ww * ih / iw) / 2 - 1 * cm, width=ww, height=ww * ih / iw,
                        mask="auto")

        # top bands: blue, then red with a step down on the right
        c.setFillColor(NAVY)
        c.rect(0, h - 0.55 * cm, w, 0.55 * cm, stroke=0, fill=1)
        c.setFillColor(RED)
        p = c.beginPath()
        p.moveTo(0, h - 0.55 * cm)
        p.lineTo(w, h - 0.55 * cm)
        p.lineTo(w, h - 1.25 * cm)
        p.lineTo(w * 0.80, h - 1.25 * cm)
        p.lineTo(w * 0.78, h - 1.0 * cm)
        p.lineTo(0, h - 1.0 * cm)
        p.close()
        c.drawPath(p, stroke=0, fill=1)

        # logo + name + address + phones
        iw, ih = logo.getSize()
        lw = 2.3 * cm
        lh = lw * ih / iw
        c.drawImage(logo, MARGIN_X - 0.3 * cm, h - 1.45 * cm - lh, width=lw, height=lh, mask="auto")
        cx = (MARGIN_X + lw + w - MARGIN_X) / 2
        size = 19
        while c.stringWidth(name, "Times-Bold", size) > w - 2 * MARGIN_X - lw - 0.4 * cm and size > 11:
            size -= 0.5
        c.setFillColor(NAVY)
        c.setFont("Times-Bold", size)
        c.drawCentredString(cx, h - 2.15 * cm, name)
        c.setFont("Times-Bold", 11)
        c.drawCentredString(cx, h - 2.75 * cm, settings.get("lab_address", "").upper())
        c.setFont("Helvetica-Bold", 10)
        if settings.get("lab_mobile"):
            c.drawString(MARGIN_X + lw + 0.2 * cm, h - 3.25 * cm, "Mobile: " + settings["lab_mobile"])
        if settings.get("lab_phone"):
            c.drawRightString(w - MARGIN_X, h - 3.25 * cm, "Phone: " + settings["lab_phone"])

        # bottom bands: red with a step up on the left, then blue
        c.setFillColor(NAVY)
        c.rect(0, 0, w, 0.55 * cm, stroke=0, fill=1)
        c.setFillColor(RED)
        p = c.beginPath()
        p.moveTo(0, 0.55 * cm)
        p.lineTo(w, 0.55 * cm)
        p.lineTo(w, 1.0 * cm)
        p.lineTo(w * 0.22, 1.0 * cm)
        p.lineTo(w * 0.20, 1.25 * cm)
        p.lineTo(0, 1.25 * cm)
        p.close()
        c.drawPath(p, stroke=0, fill=1)

        # signature block (the technologist signs by hand above the label)
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawRightString(w - MARGIN_X, 3.35 * cm, "For " + name)
        c.drawRightString(w - MARGIN_X, 1.65 * cm, footer_label)
        c.setFont("Helvetica-Bold", 10)
        if settings.get("report_footer"):
            c.drawString(MARGIN_X, 1.65 * cm, settings["report_footer"])
        c.setFont("Helvetica", 7)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawCentredString(w / 2, 1.35 * cm, page_line(doc.page))
        c.restoreState()
    return draw


def _preprinted(settings, page_line, pages):
    """For the lab's own letterhead paper: only the small lines at the bottom left, where the paper is empty."""
    def draw(c, doc):
        c.saveState()
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 10)
        if settings.get("report_footer"):
            c.drawString(MARGIN_X, 2.7 * cm, settings["report_footer"])
        if pages > 1:                       # loose sheets: say whose report it is and which page
            c.setFont("Helvetica", 9)
            c.drawString(MARGIN_X, 3.3 * cm, page_line(doc.page))
        c.restoreState()
    return draw


def _space(settings, key, default):
    """Blank space (cm) kept for the letterhead; a wrong entry never makes the report unprintable."""
    try:
        value = float(str(settings.get(key) or default).replace(",", "."))
    except ValueError:
        value = default
    if not isfinite(value):
        value = default
    return min(max(value, 1.0), 9.0) * cm


def _render(settings, title, parts, looks, preprinted, logo_path, patient_name, visit_no, footer_label):
    """
    parts: functions look -> flowables. Each part starts on a new page, in the first look (best first) that needs
    no more pages for it than the last, basic one.
    """
    who = patient_name                      # shortened so it never reaches the signature block on the right
    while who and stringWidth(who, "Helvetica", 9) > 4.5 * cm:
        who = who[:-1]
    who = (who.strip() + "..." if who != patient_name else who) + "  -  "
    if preprinted:
        top, bottom = _space(settings, "paper_top_cm", PAPER_TOP), _space(settings, "paper_bottom_cm", PAPER_BOTTOM)
    else:
        top, bottom = 3.75 * cm, 3.9 * cm

    def build(story, pages=None):
        """-> (number of pages, PDF). pages=None: only to count (nothing is drawn around the text: much faster)."""
        def page_line(n):
            return f"{who}{visit_no}  -  Page {n} of {pages}" if pages > 1 else f"Page {n}"
        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=MARGIN_X, rightMargin=MARGIN_X, topMargin=top,
                                bottomMargin=bottom, title=title, author=settings.get("lab_name", ""))
        if pages is None:
            doc.build(story)
        else:
            draw = (_preprinted(settings, page_line, pages) if preprinted
                    else _letterhead(settings, logo_path, page_line, footer_label))
            doc.build(story, onFirstPage=draw, onLaterPages=draw)
        return doc.page, buf.getvalue()

    def best_look(part):
        allowed, _ = build(part(looks[-1]))
        for look in looks[:-1]:
            try:
                n, _ = build(part(look))
            except LayoutError:             # something too big for the page at this size: try smaller letters
                continue
            if n <= allowed:
                return look, n
        return looks[-1], allowed

    chosen = [(part, *best_look(part)) for part in parts]

    def story():
        out = []
        for part, look, _ in chosen:
            out += ([PageBreak()] if out else []) + part(look)
        return out
    return build(story(), sum(n for _, _, n in chosen))[1]


def _fmt_date(ts):
    if not ts:
        return "-"
    d = str(ts)[:10].split("-")
    return f"{d[2]}-{d[1]}-{d[0]}" if len(d) == 3 else str(ts)


def _patient_box(look, visit, patient, referred_by, date_label, date_value):
    if patient["age"] is not None:
        unit = "Yrs" if (patient["age_unit"] or "Years") == "Years" else patient["age_unit"]
        age = f"{patient['age']} {unit}"
    else:
        age = "-"
    rows = [
        [P("NAME", look.head), P(patient["name"], look.cell_b), P("AGE / SEX", look.head),
         P(f"{age} / {patient['gender'] or '-'}", look.cell)],
        [P("REF. BY", look.head), P(referred_by, look.cell), P("S.No.", look.head), P(visit["visit_no"], look.cell)],
        [P("PATIENT ID", look.head), P(patient["patient_no"], look.cell), P(date_label, look.head), P(date_value, look.cell)],
    ]
    pad = 3 * look.scale * min(look.spread, 1)
    k = 0.35 + 0.65 * look.scale            # label columns grow with the letters
    label1, label2, right = 2.3 * cm * k, 2.2 * cm * k, 4.2 * cm * k
    t = Table(rows, colWidths=[label1, CONTENT_W - label1 - label2 - right, label2, right])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, NAVY),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return t


# --------------------------------------------------------------------------- notes / reference tables
def _note_flowables(look, note):
    """Text with ' | ' lines -> small tables; other lines -> captions / notes."""
    out = []
    for block in [b for b in note.replace("\r", "").split("\n\n") if b.strip()]:
        rows, after = [], []
        for line in block.split("\n"):
            if " | " in line:
                rows.append([c.strip() for c in line.split(" | ")])
            elif rows:
                after.append(line)
            elif line.strip():
                out.append(Paragraph(escape(line), look.cap))
        if rows:
            n = max(len(r) for r in rows)
            rows = [r + [""] * (n - len(r)) for r in rows]
            data = [[Paragraph(escape(c), look.small_b if i == 0 else look.small) for c in r]
                    for i, r in enumerate(rows)]
            width = min(CONTENT_W - 12, max(9 * cm, 3.4 * cm * n) * look.scale)
            t = Table(data, colWidths=[width / n] * n, hAlign="LEFT")
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.3, GRID),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]))
            out.append(t)
        for line in after:
            out.append(Paragraph(escape(line), look.small))
        out.append(Spacer(1, 3))
    return out


# --------------------------------------------------------------------------- report
def _section_heading(look, title):
    t = Table([[Paragraph(escape(title.upper()), look.section)]], colWidths=[6.5 * cm * look.scale])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _columns(look, printed):
    """Widths of Investigation | Result | Unit | Normal: each as wide as its longest text, within limits."""
    rows = [r for s in printed for r in s["rows"] if str(r["value"] or "").strip()]

    def widest(texts, style, head, least, most):
        lines = [ln for t in texts for ln in str(t or "").split("\n")]
        need = max([stringWidth(ln, "Helvetica-Bold", style.fontSize) for ln in lines]
                   + [stringWidth(head, "Helvetica-Bold", look.head.fontSize)])
        return min(max(need + 13, least * cm), most * cm)

    result = widest([r["value"] for r in rows], look.cell, "RESULT", 2.6, 4.6)
    unit = widest([r["unit"] for r in rows], look.norm, "UNIT", 2.2, 3.8)
    normal = widest([range_text(r["low"], r["high"], r["ref_text"], r["normal_value"]) for r in rows],
                    look.norm, "NORMAL", 3.6, 6.0)
    spare = CONTENT_W - 6.4 * cm - result - unit - normal       # the test name keeps at least 6.4 cm
    if spare < 0:
        normal += spare
    else:
        result, unit, normal = result + spare * 0.3, unit + spare * 0.2, normal + spare * 0.25
    return [CONTENT_W - result - unit - normal, result, unit, normal]


def _results_table(look, items, header, cols):
    data, styles = [], [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, GRID),
        ("TOPPADDING", (0, 0), (-1, -1), look.pad(2.5)), ("BOTTOMPADDING", (0, 0), (-1, -1), look.pad(2.5)),
    ]
    if header:
        data.append([P("INVESTIGATION DONE", look.head), P("RESULT", look.head), P("UNIT", look.head), P("NORMAL", look.head)])
        styles += [("LINEABOVE", (0, 0), (-1, 0), 0.8, NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY)]
    for kind, r in items:
        if kind == "test":
            data.append([P(r, look.test), "", "", ""])
            styles.append(("SPAN", (0, len(data) - 1), (-1, len(data) - 1)))
            continue
        flag = r["flag"]
        val = escape(str(r["value"]))
        val_p = Paragraph(f"<b>{val}</b>" if flag else val, look.cell)   # abnormal: bold, no H / L letters
        data.append([P(r["name"], look.ind if r.get("indent") else look.cell), val_p, P(r["unit"], look.norm),
                     P(range_text(r["low"], r["high"], r["ref_text"], r["normal_value"]), look.norm)])
    t = Table(data, colWidths=cols, repeatRows=1 if header else 0)
    t.setStyle(TableStyle(styles))
    return t


def _category_story(look, visit, patient, referred_by, category, tests, last):
    """One category (Haematology, Biochemistry, ...). It has its own sheets, so the patient details are repeated."""
    story = [_patient_box(look, visit, patient, referred_by, "DATE",
                          _fmt_date(visit["reported_at"] or visit["visit_date"])),
             Paragraph("LABORATORY REPORT", look.title)]
    cols = _columns(look, tests)
    for i, s in enumerate(tests):
        rows = [r for r in s["rows"] if str(r["value"] or "").strip()]
        items = []
        if len(rows) > 1:
            items.append(("test", s["name"]))
            rows = [dict(r, indent=True) for r in rows]
        items += [("row", r) for r in rows]
        block = [_results_table(look, items, i == 0, cols)]
        if s.get("note"):
            block += _note_flowables(look, s["note"])
        if i == 0:                         # keep the category heading with its first test
            block = [_section_heading(look, category), Spacer(1, 3 * look.spread)] + block
        story.append(KeepTogether(block))

    if last:
        story.append(Spacer(1, 8))
        if visit["remarks"]:
            story += [Paragraph(f"<b>Remarks:</b> {escape(visit['remarks'])}", look.cell), Spacer(1, 4)]
        story.append(Paragraph("<para alignment='center'>*** End of Report ***</para>", look.small))
    return story


def build_report(settings, visit, patient, referred_by, sections, logo_path=None, preprinted=False, **_ignored):
    """
    sections: list of dicts {name, category, note, rows:[{name, value, unit, low, high,
                                                         ref_text, normal_value, flag}]},
              already in report-section order. Every category starts on a new page.
    preprinted: True = for the lab's printed letterhead paper, False = draw the letterhead too.
    Returns PDF bytes.
    """
    printed = [s for s in sections if any(str(r["value"] or "").strip() for r in s["rows"])]
    groups = {}
    for s in printed:
        groups.setdefault(s.get("category") or "Other", []).append(s)
    groups = list(groups.items()) or [("", [])]

    def part(i):
        return lambda look: _category_story(look, visit, patient, referred_by, *groups[i], last=i == len(groups) - 1)
    parts = [part(i) for i in range(len(groups))]
    return _render(settings, f"Lab Report {visit['visit_no']}", parts,
                   [Look(*size) for size in SIZES], preprinted, logo_path, patient["name"], visit["visit_no"],
                   "LABORATORY TECHNOLOGIST")


def build_receipt(settings, visit, patient, referred_by, lines, logo_path=None, preprinted=False):
    """Payment receipt. lines: list of (description, amount)."""
    return _render(settings, f"Receipt {visit['visit_no']}",
                   [lambda look: _receipt_story(look, settings, visit, patient, referred_by, lines)],
                   [BASE], preprinted, logo_path, patient["name"], visit["visit_no"], "AUTHORISED SIGNATORY")


def _receipt_story(look, settings, visit, patient, referred_by, lines):
    cur = settings.get("currency", "Rs.")
    story = [_patient_box(look, visit, patient, referred_by, "DATE", _fmt_date(visit["visit_date"])),
             Paragraph("PAYMENT RECEIPT", look.title)]
    data = [[P("#", look.head), P("DESCRIPTION", look.head), P(f"AMOUNT ({cur})", look.head)]]
    for i, (desc, amt) in enumerate(lines, 1):
        data.append([P(i), P(desc), P(f"{amt:,.2f}", look.right)])
    totals = [("Gross Total", visit["gross_amount"]), ("Discount", -visit["discount"] if visit["discount"] else 0),
              ("Net Payable", visit["net_amount"]),
              (f"Paid ({visit['payment_mode'] or '-'})", visit["paid_amount"]),
              ("Balance Due", visit["net_amount"] - visit["paid_amount"])]
    for label, amt in totals:
        data.append(["", P(label, look.cell_b), P(f"{amt:,.2f}", look.right)])
    tbl = Table(data, colWidths=[1.2 * cm, CONTENT_W - 5.7 * cm, 4.5 * cm])
    tbl.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, GRID),
        ("LINEABOVE", (1, len(lines) + 1), (-1, len(lines) + 1), 0.8, NAVY),
    ]))
    story.append(tbl)
    return story
