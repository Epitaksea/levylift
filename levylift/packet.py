"""The paid evidence packet, as a PDF."""
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape as esc

from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config as C
from config import BRAND, DOMAIN, VALUE_YEAR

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


def chart(a, w=7.0 * inch, h=1.45 * inch, med_label="Median of similar homes", you_label="This property"):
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
    d.add(String(mx, 2, f"{med_label} ${med:,.0f}/sq ft", fontName="Helvetica-Bold",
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
    d.add(String(yx, h - 9, f"{you_label} ${you:,.0f}/sq ft", fontName="Helvetica-Bold", fontSize=8,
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
    if a.get("basis") in ("sales", "own_sale"):
        return build_ohio(a, order_ref)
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

    steps = [P(f"<b>Deadline.</b> {esc(a['state']['deadline'])}. Check the date on your appraisal notice.",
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


# Ohio: evidence of market value from recent sales (or the owner's own purchase)

def nice_date(d):
    try:
        return date.fromisoformat(str(d)[:10]).strftime("%b %-d, %Y")
    except ValueError:
        return str(d or "")


def ohio_match_text(a):
    wide = {"strict": "same appraisal neighborhood, within 20% of the living area, within 15 years of the age "
                      "and the same style",
            "relaxed": "same appraisal neighborhood, within 25% of the living area and within 25 years of the age",
            "wide": "same wider appraisal area, within 25% of the living area and within 25 years of the age"}
    return (f"Matched on: {wide.get(a.get('matched'), wide['relaxed'])}. Only sales the county auditor marked "
            f"valid, single-parcel and arm's-length are used, from {nice_date(C.OH_SALES_FROM)} to "
            f"{nice_date(C.OH_SALES_TO)}. Each sale price is adjusted to the January 1, {VALUE_YEAR} value date "
            f"using the county-wide monthly change in sale prices.")


def ohio_statement(a):
    s, county = a["subject"], a["county"]
    head = (f"I am filing a complaint against the tax year {VALUE_YEAR} market value of {esc(a['label'])}, "
            f"parcel {esc(str(s['acct']))}. The {esc(county['district'])} values the property at "
            f"{money(s['value'])}. ")
    if a["basis"] == "own_sale":
        own = a["own_sale"]
        body = (f"The property was bought in an arm's-length sale on {nice_date(own['date'])} for "
                f"{money(own['price'])}, close to the January 1, {VALUE_YEAR} value date. The closing statement "
                f"is attached. A recent arm's-length sale of the property itself is the best evidence of its "
                f"value. ")
        if a.get("median_psf"):
            body += (f"Recent sales of comparable homes nearby, listed in this packet, sold for a median of "
                     f"${a['median_psf']:,.0f} per square foot, which supports this value. ")
    else:
        body = (f"That is ${s['psf']:,.0f} per square foot of living area. The {len(a['comps'])} valid, arm's-length "
                f"sales of comparable homes listed in this packet sold for a median of ${a['median_psf']:,.0f} per "
                f"square foot, adjusted to January 1, {VALUE_YEAR}. Applying that to the property's "
                f"{s['sqft']:,.0f} square feet gives {money(a['target'])}. ")
    return head + body + (f"I request that the market value as of January 1, {VALUE_YEAR} be set at "
                          f"{money(a['target'])}.")


def hearing_script(a):
    """What to say at the Board of Revision hearing, and answers to the questions boards usually ask,
    filled in with this home's numbers."""
    s = a["subject"]
    comps = a.get("comps") or []
    own = a["basis"] == "own_sale"
    open_ = (f"\"Good morning. I own {esc(a['label'])}, parcel {esc(str(s['acct']))}. The county values my home "
             f"at {money(s['value'])}. I'm asking the board to set its January 1, {VALUE_YEAR} value at "
             f"{money(a['target'])}. ")
    if own:
        o = a["own_sale"]
        open_ += (f"I bought the home on {nice_date(o['date'])} for {money(o['price'])} in an arm's-length sale on the "
                  f"open market. The closing statement is in my packet. That sale, close to the January 1 value "
                  f"date, is the best evidence of what the home was worth.")
    else:
        open_ += (f"My evidence is {len(comps)} valid, arm's-length sales of similar homes in my neighborhood, all "
                  f"from the auditor's own sales records. Adjusted to January 1, they sold for a median of "
                  f"${a['median_psf']:,.0f} per square foot. My home is valued at ${s['psf']:,.0f} per square foot, "
                  f"higher than {a['lower_count']} of those {len(comps)} sales. At the median, my "
                  f"{s['sqft']:,.0f} square feet comes to {money(a['target'])}.")
    open_ += " Thank you.\""
    walk = [f"Sale {i}: {esc(r['address'])}, {r['sqft']:,.0f} sq ft, built {r['year']:.0f}, sold "
            f"{nice_date(r['sale_date'])} for {money(r['sale_price'])} (${r['psf']:,.0f} per sq ft after adjusting "
            f"to January 1)." for i, r in enumerate(comps[:3], 1)]
    qa = [
        ("Have you made any improvements, or is anything wrong with the house?",
         "Answer honestly. If something lowers the value, like an old roof, foundation cracks, a dated kitchen or "
         "water problems, say so and show photos or repair quotes. That helps your case. If you've remodeled, say so "
         "too: the board can find out, and hiding it hurts your credibility."),
        ("Why are these sales comparable to your home?",
         f"\"They're in my appraisal neighborhood, similar in size and age, and the auditor marked every one as a "
         f"valid, arm's-length sale. They sold between {nice_date(C.OH_SALES_FROM)} and {nice_date(C.OH_SALES_TO)}, "
         f"and each price is adjusted to January 1, {VALUE_YEAR}.\""),
        ("Some of these homes are smaller or bigger than yours.",
         "\"That's why I compare price per square foot, not total price. The median of the group is the fairest "
         "single measure.\" If one sale really is different from your home, agree, and point to the rest."),
        ("Have you had an appraisal? Is the home listed for sale?",
         "Answer truthfully. A recent appraisal as of January 1 is strong evidence if you have one. If the home is "
         "listed, the asking price may come up."),
        ("Someone from the school district asks you a question.",
         "That's normal: school districts can take part in hearings. Stay calm, stick to the sales and your home's "
         "condition, and it's fine to say \"I don't know\" rather than guess."),
    ]
    if own:
        qa.insert(0, ("Was your purchase an arm's-length sale?",
                      "\"Yes. The seller and I weren't related, the home was on the open market, and neither of us "
                      "was under pressure.\" If any of that isn't true, for example a family sale or a foreclosure, "
                      "tell the board."))
    return open_, walk, qa


def hearing_story(a, P):
    open_, walk, qa = hearing_script(a)
    box = Table([[P(open_, S["statement"])]], colWidths=[7.0 * inch])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                             ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    n = iter(range(1, 9))
    story = [PageBreak(), P("Your hearing: what to say", S["title"]), Spacer(1, 4),
             P("Hearings are short, usually 10 to 15 minutes, in front of a small panel. You'll be sworn in, give "
               "your evidence, then answer questions. You don't need a lawyer. Check your hearing notice for how many "
               "copies of your evidence to bring, and bring one more for yourself.", S["body"]),
             KeepTogether([P(f"{next(n)}. Your opening (about one minute)", S["h2"]),
                           P("Read it as written, or put it in your own words.", S["small"]), Spacer(1, 6), box])]
    if walk:
        story += [KeepTogether([P(f"{next(n)}. Walk them through your closest sales", S["h2"]),
                                P("Point to the comparable sales table and start with these:", S["body"]),
                                Spacer(1, 4)] + [P(f"&bull;&nbsp;&nbsp;{w}", S["step"]) for w in walk])]
    story += [P(f"{next(n)}. Questions the board may ask, and how to answer", S["h2"])]
    for q, ans in qa:
        story += [KeepTogether([P(f"<b>{esc(q)}</b>", S["body"]), P(ans, S["step"]), Spacer(1, 4)])]
    story += [KeepTogether([P(f"{next(n)}. Close", S["h2"]),
                            P(f"\"Based on this evidence, I ask the board to set the value at {money(a['target'])}. "
                              f"Thank you.\" Then stop talking. The decision comes by mail.", S["body"])])]
    return story


def build_ohio(a, order_ref=""):
    s, county, buf = a["subject"], a["county"], BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"Evidence packet: {a['label']}", author=BRAND,
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.8 * inch)
    P = Paragraph
    own = a["basis"] == "own_sale"
    story = [
        P(BRAND, S["brand"]), Spacer(1, 10),
        P("Evidence of market value for a Board of Revision complaint", S["title"]), Spacer(1, 4),
        P(f"{esc(a['label'])}. Prepared {date.today():%B %-d, %Y}"
          + (f". Order {esc(order_ref)}" if order_ref else "") + ".", S["sub"]),
        Spacer(1, 14),
    ]

    facts = [
        ["Property", a["label"]],
        ["Parcel", str(s["acct"])],
        ["Board", county["board"]],
        [f"Tax year {VALUE_YEAR} market value", f"{money(s['value'])}  (${s['psf']:,.0f} per sq ft)"],
        ["Living area / year built", f"{s['sqft']:,.0f} sq ft / {s['year']:.0f}"],
    ]
    if own:
        facts.append(["Your purchase", f"{money(a['own_sale']['price'])} on {nice_date(a['own_sale']['date'])}"])
    if a.get("median_psf"):
        facts.append(["Median of recent sales", f"${a['median_psf']:,.0f} per sq ft ({len(a['comps'])} sales)"])
    if s.get("record"):
        facts.append(["Source", f"Owner's notice (county record {money(s['record']['value'])}, "
                                f"{s['record']['sqft']:,.0f} sq ft)"])
    facts.append(["Requested value", money(a["target"])])
    t = Table(facts, colWidths=[2.0 * inch, 5.0 * inch])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9.5), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("BACKGROUND", (0, -1), (-1, -1), YOU_BG), ("FONT", (1, -1), (1, -1), "Helvetica-Bold", 10.5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [t]

    if a["comps"] and a.get("median_psf"):
        story += [P("Where this home sits", S["h2"]),
                  P(f"Each dot is a recent sale of a comparable home, placed by its sale price per square foot "
                    f"(adjusted to January 1, {VALUE_YEAR}). The county's value for this property is higher than "
                    f"{a['lower_count']} of the {len(a['comps'])} sales.", S["body"]),
                  Spacer(1, 6), chart(a, med_label="Median sale", you_label="County value")]

        rows = [["", "Address", "Sq ft", "Built", "Sold", "Price", "Adj. price", "Per sq ft"]]
        rows.append(["Subject", a["label"], f"{s['sqft']:,.0f}", f"{s['year']:.0f}", "", "",
                     money(s["value"]), f"${s['psf']:,.0f}"])
        for i, r in enumerate(a["comps"], 1):
            rows.append([str(i), r["address"], f"{r['sqft']:,.0f}", f"{r['year']:.0f}", nice_date(r["sale_date"]),
                         money(r["sale_price"]), money(r["sale_adj"]), f"${r['psf']:,.0f}"])
        rows.append(["", "Median of comparable sales", "", "", "", "", "", f"${a['median_psf']:,.0f}"])
        ct = Table(rows, colWidths=[0.5 * inch, 2.15 * inch, 0.55 * inch, 0.5 * inch, 0.95 * inch, 0.8 * inch,
                                    0.85 * inch, 0.7 * inch], repeatRows=1)
        ct.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), "Helvetica", 8), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
            ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
            ("LINEBELOW", (0, 0), (-1, 0), 1, INK), ("LINEBELOW", (0, 1), (-1, -2), 0.4, RULE),
            ("BACKGROUND", (0, 1), (-1, 1), YOU_BG), ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 8),
            ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8), ("TEXTCOLOR", (0, -1), (-1, -1), LIFT),
            ("LINEABOVE", (0, -1), (-1, -1), 1, INK), ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [P("Comparable sales", S["h2"]),
                  P(ohio_match_text(a) + " Closest matches first. The subject row shows the county's value, "
                    "not a sale.", S["small"]),
                  Spacer(1, 6), ct]

    box = Table([[P(ohio_statement(a), S["statement"])]], colWidths=[7.0 * inch])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                             ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    story += [KeepTogether([P("Statement for your complaint and hearing", S["h2"]),
                            P("Use it as the reason on form DTE 1 (\"see attached\" works too), and read it at your "
                              "hearing. Edit it to fit your words.", S["small"]),
                            Spacer(1, 6), box])]

    form = [P("<b>Your DTE 1 comes filled in.</b> Download it from your order page (the link you bought "
              "through): parcel, values, change and reasons are already on it. Check it, add anything missing, "
              "and sign.", S["body"]), Spacer(1, 4),
            P(f"<b>Opinion of value.</b> {money(a['target'])}, the property's total market value as of January 1, "
              f"{VALUE_YEAR}.", S["body"]), Spacer(1, 4),
            P("<b>Reason.</b> For example: \"Recent arm's-length sales of comparable homes show a lower market "
              "value. See attached evidence.\"", S["body"]), Spacer(1, 4),
            P("<b>Recent sale.</b> The form asks whether the property sold in the last three years. Answer "
              "accurately, and attach the closing statement if it did.", S["body"])]
    story += [KeepTogether([P("Filling out form DTE 1", S["h2"])] + form)]

    steps = [P(f"<b>Deadline.</b> {esc(a['state']['deadline'])}. Late complaints aren't accepted.", S["body"]),
             Spacer(1, 6)]
    steps += [P(f"{i}.&nbsp;&nbsp;{esc(x)}", S["step"]) for i, x in enumerate(county["steps"], 1)]
    story += [KeepTogether([P(f"How to file in {county['name']}", S["h2"])] + steps)]

    story += [P("Before you file", S["h2"]),
              P((esc(county["sales_note"]) + " " if county.get("sales_note") else "") +
                "Check each sale in this packet. If a home is clearly different from yours, for example newly "
                "remodeled, much larger lot or a different style, leave it out. The board can raise a value as well "
                "as lower it, and your school district may respond to your complaint. Ohio generally allows one "
                "complaint per property in each three-year cycle, unless something changes, like a sale or damage. "
                "Comparable sales are matched and adjusted for timing only: differences in condition, updates, lot "
                "and garage are not accounted for. A licensed appraiser's report as of January 1 is strong added "
                "evidence for bigger cases.", S["small"]), Spacer(1, 6),
              P(f"This packet is an estimate built from public county auditor data. It is not an appraisal, legal "
                f"advice or tax advice, and a reduction is not guaranteed. You file your own complaint. {BRAND} is "
                f"not affiliated with any county auditor or Board of Revision.", S["small"])]

    story += hearing_story(a, P)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf
