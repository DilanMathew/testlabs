"""
PDF lab report and receipt on the lab's letterhead.

The letterhead (blue/red bands, SB logo, name, address, phone numbers, faded logo in the middle,
"For ... / Laboratory Technologist" signature block) is drawn on every page, so reports are
printed on plain A4 paper. The results follow the lab's printed forms: one section per department,
columns Investigation Done | Result | Unit | Normal, abnormal values in bold with H / L.
"""
import os
import sys
from io import BytesIO
from itertools import groupby
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .ranges import range_text

NAVY = colors.HexColor("#262a7d")
RED = colors.HexColor("#c8283a")
GRID = colors.HexColor("#9aa0c8")
LIGHT = colors.HexColor("#eef0fa")

_HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_LOGO = os.path.join(_HERE, "bethesda", "static", "sb_logo.png")
WATERMARK = os.path.join(_HERE, "bethesda", "static", "sb_watermark.png")

ss = getSampleStyleSheet()
S_CELL = ParagraphStyle("cell", parent=ss["Normal"], fontName="Helvetica", fontSize=9, leading=11)
S_CELL_B = ParagraphStyle("cellb", parent=S_CELL, fontName="Helvetica-Bold")
S_TEST = ParagraphStyle("test", parent=S_CELL, fontName="Helvetica-Bold", textColor=NAVY)
S_IND = ParagraphStyle("ind", parent=S_CELL, leftIndent=8)
S_HEAD = ParagraphStyle("head", parent=S_CELL, fontName="Helvetica-Bold", fontSize=8.5, textColor=NAVY)
S_NORM = ParagraphStyle("norm", parent=S_CELL, fontSize=8.5, leading=10)
S_SMALL = ParagraphStyle("small", parent=S_CELL, fontSize=7.5, leading=9.5)
S_SMALL_B = ParagraphStyle("smallb", parent=S_SMALL, fontName="Helvetica-Bold")
S_CAP = ParagraphStyle("cap", parent=S_SMALL, fontName="Helvetica-Bold", textColor=NAVY, spaceBefore=3)
S_SECTION = ParagraphStyle("sec", parent=S_CELL, fontName="Helvetica-Bold", fontSize=10.5,
                           textColor=colors.white, alignment=TA_CENTER)
S_TITLE = ParagraphStyle("title", parent=S_CELL, fontName="Helvetica-Bold", fontSize=11, alignment=TA_CENTER,
                         textColor=NAVY, spaceBefore=6, spaceAfter=4)
S_RIGHT = ParagraphStyle("right", parent=S_CELL, alignment=TA_RIGHT)

PAGE_W, PAGE_H = A4
MARGIN_X = 1.4 * cm
CONTENT_W = PAGE_W - 2 * MARGIN_X
COLS = [7.0 * cm, 3.2 * cm, 2.8 * cm, CONTENT_W - 13.0 * cm]   # Investigation | Result | Unit | Normal


def P(text, style=S_CELL):
    return Paragraph(escape(str(text if text is not None else "")).replace("\n", "<br/>"), style)


# --------------------------------------------------------------------------- letterhead
def _letterhead(settings, logo_path, footer_label="LABORATORY TECHNOLOGIST"):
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
        c.drawCentredString(w / 2, 1.35 * cm, f"Page {doc.page}")
        c.restoreState()
    return draw


def _doc(buf, title, author):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=MARGIN_X, rightMargin=MARGIN_X,
                             topMargin=3.75 * cm, bottomMargin=3.9 * cm, title=title, author=author)


def _fmt_date(ts):
    if not ts:
        return "-"
    d = str(ts)[:10].split("-")
    return f"{d[2]}-{d[1]}-{d[0]}" if len(d) == 3 else str(ts)


def _patient_box(visit, patient, referred_by, date_label, date_value):
    if patient["age"] is not None:
        unit = "Yrs" if (patient["age_unit"] or "Years") == "Years" else patient["age_unit"]
        age = f"{patient['age']} {unit}"
    else:
        age = "-"
    rows = [
        [P("NAME", S_HEAD), P(patient["name"], S_CELL_B), P("AGE / SEX", S_HEAD),
         P(f"{age} / {patient['gender'] or '-'}")],
        [P("REF. BY", S_HEAD), P(referred_by), P("S.No.", S_HEAD), P(visit["visit_no"])],
        [P("PATIENT ID", S_HEAD), P(patient["patient_no"]), P(date_label, S_HEAD), P(date_value)],
    ]
    t = Table(rows, colWidths=[2.3 * cm, 7.6 * cm, 2.6 * cm, CONTENT_W - 12.5 * cm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, NAVY),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


# --------------------------------------------------------------------------- notes / reference tables
def _note_flowables(note):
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
                out.append(Paragraph(escape(line), S_CAP))
        if rows:
            n = max(len(r) for r in rows)
            rows = [r + [""] * (n - len(r)) for r in rows]
            data = [[Paragraph(escape(c), S_SMALL_B if i == 0 else S_SMALL) for c in r]
                    for i, r in enumerate(rows)]
            width = min(CONTENT_W, max(9 * cm, 3.4 * cm * n))
            t = Table(data, colWidths=[width / n] * n, hAlign="LEFT")
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.3, GRID),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]))
            out.append(t)
        for line in after:
            out.append(Paragraph(escape(line), S_SMALL))
        out.append(Spacer(1, 3))
    return out


# --------------------------------------------------------------------------- report
def _section_heading(title):
    t = Table([[Paragraph(escape(title.upper()), S_SECTION)]], colWidths=[6.5 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _results_table(items, header):
    data, styles = [], [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, GRID),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    if header:
        data.append([P("INVESTIGATION DONE", S_HEAD), P("RESULT", S_HEAD), P("UNIT", S_HEAD), P("NORMAL", S_HEAD)])
        styles += [("LINEABOVE", (0, 0), (-1, 0), 0.8, NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY)]
    for kind, r in items:
        if kind == "test":
            data.append([P(r, S_TEST), "", "", ""])
            styles.append(("SPAN", (0, len(data) - 1), (-1, len(data) - 1)))
            continue
        flag = r["flag"]
        val = escape(str(r["value"]))
        val_p = Paragraph(f"<b>{val}</b>&nbsp;&nbsp;<b>{flag}</b>" if flag else val, S_CELL)
        data.append([P(r["name"], S_IND if r.get("indent") else S_CELL), val_p, P(r["unit"], S_NORM),
                     P(range_text(r["low"], r["high"], r["ref_text"], r["normal_value"]), S_NORM)])
    t = Table(data, colWidths=COLS, repeatRows=1 if header else 0)
    t.setStyle(TableStyle(styles))
    return t


def build_report(settings, visit, patient, referred_by, sections, logo_path=None, **_ignored):
    """
    sections: list of dicts {name, category, note, rows:[{name, value, unit, low, high,
                                                         ref_text, normal_value, flag}]},
              already in report-section order.
    Returns PDF bytes.
    """
    buf = BytesIO()
    doc = _doc(buf, f"Lab Report {visit['visit_no']}", settings.get("lab_name", ""))
    story = [_patient_box(visit, patient, referred_by, "DATE",
                          _fmt_date(visit["reported_at"] or visit["visit_date"])),
             Paragraph("LABORATORY REPORT", S_TITLE)]

    printed = [s for s in sections if any(str(r["value"] or "").strip() for r in s["rows"])]
    for category, tests in groupby(printed, key=lambda s: s.get("category") or "Other"):
        heading = [_section_heading(category), Spacer(1, 3)]
        first = True
        for s in tests:
            rows = [r for r in s["rows"] if str(r["value"] or "").strip()]
            items = []
            if len(rows) > 1:
                items.append(("test", s["name"]))
                rows = [dict(r, indent=True) for r in rows]
            items += [("row", r) for r in rows]
            parts = [_results_table(items, header=first)]
            if s.get("note"):
                parts += _note_flowables(s["note"])
            if first:                      # keep the section heading with its first test
                parts = heading + parts
            story.append(KeepTogether(parts))
            first = False
        story.append(Spacer(1, 8))

    if visit["remarks"]:
        story += [Paragraph(f"<b>Remarks:</b> {escape(visit['remarks'])}", S_CELL), Spacer(1, 4)]
    story.append(Paragraph("<para alignment='center'>*** End of Report ***</para>", S_SMALL))

    lh = _letterhead(settings, logo_path)
    doc.build(story, onFirstPage=lh, onLaterPages=lh)
    return buf.getvalue()


def build_receipt(settings, visit, patient, referred_by, lines, logo_path=None):
    """Payment receipt. lines: list of (description, amount)."""
    buf = BytesIO()
    doc = _doc(buf, f"Receipt {visit['visit_no']}", settings.get("lab_name", ""))
    cur = settings.get("currency", "Rs.")
    story = [_patient_box(visit, patient, referred_by, "DATE", _fmt_date(visit["visit_date"])),
             Paragraph("PAYMENT RECEIPT", S_TITLE)]
    data = [[P("#", S_HEAD), P("DESCRIPTION", S_HEAD), P(f"AMOUNT ({cur})", S_HEAD)]]
    for i, (desc, amt) in enumerate(lines, 1):
        data.append([P(i), P(desc), P(f"{amt:,.2f}", S_RIGHT)])
    totals = [("Gross Total", visit["gross_amount"]), ("Discount", -visit["discount"] if visit["discount"] else 0),
              ("Net Payable", visit["net_amount"]),
              (f"Paid ({visit['payment_mode'] or '-'})", visit["paid_amount"]),
              ("Balance Due", visit["net_amount"] - visit["paid_amount"])]
    for label, amt in totals:
        data.append(["", P(label, S_CELL_B), P(f"{amt:,.2f}", S_RIGHT)])
    tbl = Table(data, colWidths=[1.2 * cm, CONTENT_W - 5.7 * cm, 4.5 * cm])
    tbl.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, GRID),
        ("LINEABOVE", (1, len(lines) + 1), (-1, len(lines) + 1), 0.8, NAVY),
    ]))
    story.append(tbl)
    lh = _letterhead(settings, logo_path, footer_label="AUTHORISED SIGNATORY")
    doc.build(story, onFirstPage=lh, onLaterPages=lh)
    return buf.getvalue()
