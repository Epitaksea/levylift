"""The paid evidence packet, as a PDF."""
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape as esc

from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import BRAND, DEADLINE, DOMAIN, VALUE_YEAR

INK = colors.HexColor("#18303F")
MUTED = colors.HexColor("#55666F")
RULE = colors.HexColor("#D3DCDA")
LIFT = colors.HexColor("#1E7A5A")
YOU = colors.HexColor("#E3A21A")
YOU_BG = colors.HexColor("#FBF1D9")
PAPER = colors.HexColor("#F5F7F6")

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=10, leading=14.5, textColor=INK)
S = {
    "brand": ParagraphStyle("brand", parent=BASE, fontName="Helvetica-Bold", fontSize=12),
    "title": ParagraphStyle("title", parent=BASE, fontName="Helvetica-Bold", fontSize=21, leading=25),
    "sub": ParagraphStyle("sub", parent=BASE, textColor=MUTED),
    "h2": ParagraphStyle("h2", parent=BASE, fontName="Helvetica-Bold", fontSize=12.5, leading=16,
                         spaceBefore=14, spaceAfter=6),
    "body": BASE,
    "small": ParagraphStyle("small", parent=BASE, fontSize=8.5, leading=12, textColor=MUTED),
    "statement": ParagraphStyle("statement", parent=BASE, fontSize=10.5, leading=15.5),
    "step": ParagraphStyle("step", parent=BASE, leftIndent=16, firstLineIndent=-16, spaceAfter=4),
}


def money(x):
    return f"${x:,.0f}"


def chart(a, w=7.0 * inch, h=1.45 * inch):
    comps = [r["psf"] for r in a["comps"]]
    you, med = a["subject"]["psf"], a["median_psf"]
    vals = comps + [you]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or 5
    lo, hi = lo - pad, hi + pad
    left, right, cy = 14, w - 14, h / 2 + 2

    def X(v):
        return left + (v - lo) / (hi - lo) * (right - left)

    def anchor(x):
        return "start" if x < w * 0.25 else "end" if x > w * 0.75 else "middle"

    d = Drawing(w, h)
    d.add(Line(left, cy, right, cy, strokeColor=RULE, strokeWidth=1))
    mx = X(med)
    d.add(Line(mx, 14, mx, h - 18, strokeColor=LIFT, strokeWidth=1.5, strokeDashArray=[3, 3]))
    d.add(String(mx, 2, f"Median of similar homes ${med:,.0f}/sq ft", fontName="Helvetica-Bold",
                 fontSize=8, fillColor=LIFT, textAnchor=anchor(mx)))
    yx = X(you)
    placed = [(yx, cy, 7)]
    for x in sorted(X(v) for v in comps):
        for off in (0, 9, -9, 18, -18, 27, -27):
            y = cy + off
            if all((x - px) ** 2 + (y - py) ** 2 >= (4 + pr + 1) ** 2 for px, py, pr in placed):
                break
        placed.append((x, y, 4))
        d.add(Circle(x, y, 4, fillColor=colors.Color(0.094, 0.188, 0.247, alpha=0.45), strokeColor=None))
    d.add(Circle(yx, cy, 7, fillColor=YOU, strokeColor=INK, strokeWidth=1.2))
    d.add(String(yx, h - 9, f"This property ${you:,.0f}/sq ft", fontName="Helvetica-Bold", fontSize=8,
                 fillColor=INK, textAnchor=anchor(yx)))
    return d


def match_text(a):
    s, bits = a["subject"], ["same appraisal neighborhood", "within 20% of the living area",
                             "within 10 years of the age"]
    if s.get("cls"):
        bits.insert(1, f"same building class ({esc(s['cls'])})")
    if a.get("matched") == "strict":
        bits.append("same pool status")
        if s.get("lot"):
            bits.append("similar lot size")
    return "Matched on: " + ", ".join(bits) + "."


def statement(a):
    s = a["subject"]
    return (f"I am protesting the {VALUE_YEAR} appraised value of {esc(a['label'])}, account "
            f"{esc(str(s['acct']))}, because it is appraised unequally compared with similar homes. "
            f"The property is appraised at {money(s['value'])}, or ${s['psf']:,.0f} per square foot. "
            f"The {len(a['comps'])} comparable homes listed in this packet are in the same appraisal "
            f"neighborhood, within 20% of its living area and within 10 years of its age. Their median "
            f"appraised value is ${a['median_psf']:,.0f} per square foot. Applying that median to the "
            f"property's {s['sqft']:,.0f} square feet of living area gives {money(a['target'])}. "
            f"I request that the appraised value be lowered to {money(a['target'])}.")


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(0.75 * inch, 0.5 * inch, f"{BRAND} | {DOMAIN}")
    canvas.drawRightString(letter[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def build(a, order_ref=""):
    s, buf = a["subject"], BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"Evidence packet: {a['label']}", author=BRAND,
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.8 * inch)
    P = Paragraph
    story = [
        P(BRAND, S["brand"]), Spacer(1, 10),
        P("Evidence for an unequal appraisal protest", S["title"]), Spacer(1, 4),
        P(f"{esc(a['label'])}. Prepared {date.today():%B %-d, %Y}"
          + (f". Order {esc(order_ref)}" if order_ref else "") + ".", S["sub"]),
        Spacer(1, 14),
    ]

    facts = [
        ["Property", a["label"]],
        ["Account", str(s["acct"])],
        ["Appraisal district", a["county"]["district"]],
        [f"{VALUE_YEAR} appraised value", f"{money(s['value'])}  (${s['psf']:,.0f} per sq ft)"],
        ["Living area / year built", f"{s['sqft']:,.0f} sq ft / {s['year']:.0f}"],
        ["Median of similar homes", f"${a['median_psf']:,.0f} per sq ft ({len(a['comps'])} homes)"],
        ["Requested value", money(a["target"])],
    ]
    t = Table(facts, colWidths=[2.0 * inch, 5.0 * inch])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9.5), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("BACKGROUND", (0, -1), (-1, -1), YOU_BG), ("FONT", (1, -1), (1, -1), "Helvetica-Bold", 10.5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [t]

    story += [P("Where this home sits", S["h2"]),
              P(f"Each dot is a comparable home, placed by appraised value per square foot. This property "
                f"is appraised higher than {a['lower_count']} of the {len(a['comps'])} comparable homes.",
                S["body"]),
              Spacer(1, 6), chart(a)]

    rows = [["", "Address", "Sq ft", "Built", "Appraised", "Per sq ft"]]
    rows.append(["Subject", a["label"], f"{s['sqft']:,.0f}", f"{s['year']:.0f}", money(s["value"]),
                 f"${s['psf']:,.0f}"])
    for i, r in enumerate(a["comps"], 1):
        rows.append([str(i), r["address"], f"{r['sqft']:,.0f}", f"{r['year']:.0f}", money(r["value"]),
                     f"${r['psf']:,.0f}"])
    rows.append(["", "Median of comparables", "", "", "", f"${a['median_psf']:,.0f}"])
    ct = Table(rows, colWidths=[0.6 * inch, 2.9 * inch, 0.7 * inch, 0.6 * inch, 1.1 * inch, 0.9 * inch],
               repeatRows=1)
    ct.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("LINEBELOW", (0, 0), (-1, 0), 1, INK), ("LINEBELOW", (0, 1), (-1, -2), 0.4, RULE),
        ("BACKGROUND", (0, 1), (-1, 1), YOU_BG), ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 8.5),
        ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8.5), ("TEXTCOLOR", (0, -1), (-1, -1), LIFT),
        ("LINEABOVE", (0, -1), (-1, -1), 1, INK), ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [P("Comparable homes", S["h2"]),
              P(match_text(a) + " Closest matches first. Values are the appraisal district's own published "
                "figures.", S["small"]),
              Spacer(1, 6), ct]

    box = Table([[P(statement(a), S["statement"])]], colWidths=[7.0 * inch])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                             ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    story += [KeepTogether([P("Statement for your protest", S["h2"]),
                            P("Read this at your informal review or hearing, or paste it into the online "
                              "protest form. Edit it to fit your words.", S["small"]),
                            Spacer(1, 6), box])]

    steps = [P(f"<b>Deadline.</b> {esc(DEADLINE)}. Check the date on your appraisal notice.",
               S["body"]), Spacer(1, 6)]
    steps += [P(f"{i}.&nbsp;&nbsp;{esc(x)}", S["step"]) for i, x in enumerate(a["county"]["steps"], 1)]
    story += [KeepTogether([P(f"How to file in {a['county']['name']}", S["h2"])] + steps)]

    story += [P("Before you file", S["h2"]),
              P("Check every value in this packet against your appraisal notice and the district's website. "
                "If your home has a homestead exemption, Texas limits how much its taxable value can rise "
                "each year, so a lower appraised value may save less than the estimate, or nothing, in some "
                "years. Comparable homes are matched, not adjusted: differences in condition and updates are "
                "not accounted for.", S["small"]), Spacer(1, 6),
              P(f"This packet is an estimate built from public appraisal-district data. It is not an appraisal, "
                f"legal advice or tax advice, and a reduction is not guaranteed. You file your own protest. "
                f"{BRAND} is not affiliated with any appraisal district.", S["small"])]

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf
