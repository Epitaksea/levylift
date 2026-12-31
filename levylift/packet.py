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
from engine import parcel_number, sales_math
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
    "h3": ParagraphStyle("h3", parent=BASE, fontName="Helvetica-Bold", fontSize=11.5, leading=15),
    "stepnum": ParagraphStyle("stepnum", parent=BASE, fontName="Helvetica-Bold", fontSize=13, leading=15,
                              textColor=colors.white, alignment=1),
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


def il_match_text(a):
    wide = {"strict": "same assessment neighborhood, within 20% of the living area, within 15 years of the age "
                      "and the same class",
            "relaxed": "same assessment neighborhood, within 25% of the living area and within 25 years of the age",
            "wide": "same township area, within 25% of the living area and within 25 years of the age"}
    import counties_illinois as IL
    return (f"Matched on: {wide.get(a.get('matched'), wide['relaxed'])}. Single-family homes only. Sales are "
            f"single-parcel sales of $20,000 or more since {nice_date(IL.SALES_FROM)} that the Assessor's data does "
            f"not flag as non-market (multi-parcel sales, non-market deed types, repeat sales within a year). Each "
            f"sale price is adjusted to the January 1, {VALUE_YEAR} value date using the county-wide monthly change "
            f"in sale prices.")


def md_match_text(a):
    wide = {"strict": "same subdivision or immediate neighborhood, within 20% of the living area, within 15 years "
                      "of the age and the same type (detached or town house)",
            "relaxed": "same subdivision or immediate neighborhood, within 25% of the living area and within 25 "
                       "years of the age",
            "wide": "within about a mile, within 25% of the living area, within 25 years of the age and the "
                    "same type"}
    st = a["state"]
    if a.get("wider"):
        wide["wide"] = ("same election district, within 25% of the living area, within 25 years of the age and the "
                        "same type")
    return (f"Matched on: {wide.get(a.get('matched'), wide['relaxed'])}. Single-family homes and town houses only. "
            f"Sales are those SDAT's records list as arm's-length transfers of improved property, $30,000 or more, "
            f"from {nice_date(st['sales_from'])} to {nice_date(st['sales_to'])}. Each sale price is adjusted to the "
            f"January 1, {st['year']} value date using the monthly change in sale prices.")


def ohio_match_text(a):
    if a["state"]["code"] == "IL":
        return il_match_text(a)
    if a["state"]["code"] == "MD":
        return md_match_text(a)
    wide = {"strict": "same appraisal neighborhood, within 20% of the living area, within 15 years of the age "
                      "and the same style",
            "relaxed": "same appraisal neighborhood, within 25% of the living area and within 25 years of the age",
            "wide": "same wider appraisal area, within 25% of the living area and within 25 years of the age"}
    which = ("Only sales the county auditor marked valid, single-parcel and arm's-length are used."
             if not a["county"].get("sales_note") else
             "The county's public data doesn't mark which sales were arm's-length, so transfers between people "
             "with the same last name and prices far from the county's value are left out.")
    return (f"Matched on: {wide.get(a.get('matched'), wide['relaxed'])}. {which} Sales are from "
            f"{nice_date(C.OH_SALES_FROM)} to {nice_date(C.OH_SALES_TO)}. Each sale price is adjusted to the "
            f"January 1, {VALUE_YEAR} value date "
            f"using the county-wide monthly change in sale prices.")


def size_sentence(a):
    s = a["subject"]
    if a.get("size_fix") != "smaller":
        return ""
    return (f"{'SDAT' if a['state']['code'] == 'MD' else 'The county'}'s record lists {s['record']['sqft']:,.0f} square feet of living area, but the home has "
            f"{s['sqft']:,.0f} square feet, as the attached floor plan, appraisal, listing or measurements show. ")


def ohio_statement(a):
    return size_sentence(a) + _ohio_statement(a)


def _ohio_statement(a):
    s, county = a["subject"], a["county"]
    if a["state"]["code"] == "MD":
        yr = a["state"]["year"]
        head = (f"I am appealing the market value as of January 1, {yr} on my Notice of Assessment for "
                f"{esc(a['label'])}, SDAT account {esc(parcel_number(s) or '(see notice)')}. SDAT's notice sets "
                f"the property's new market value at {money(s['value'])}. ")
        if a["basis"] == "own_sale":
            own = a["own_sale"]
            body = (f"The property was bought in an arm's-length sale on {nice_date(own['date'])} for "
                    f"{money(own['price'])}, close to the January 1, {yr} value date. The settlement statement is "
                    f"attached. A recent arm's-length sale of the property itself is the best evidence of its value. ")
            if a.get("median_psf") and not a.get("comps_against"):
                body += (f"Recent sales of comparable homes nearby, listed in this packet, sold for a median of "
                         f"${a['median_psf']:,.0f} per square foot, which supports this value. ")
        else:
            body = f"That is ${s['psf']:,.0f} per square foot of living area. In this packet, " + sales_math(a) + " "
        return head + body + f"I request that the market value as of January 1, {yr} be set at {money(a['target'])}."
    if a["state"]["code"] == "IL":
        body = (f"That is ${s['psf']:,.0f} per square foot of living area. In this packet, " + sales_math(a) + " ")
        return (f"I am appealing the {VALUE_YEAR} assessment of {esc(a['label'])}, PIN "
                f"{esc(parcel_number(s) or '(see tax bill)')}, on the grounds of overvaluation. The "
                f"{esc(county['district'])} estimates its market value at {money(s['value'])} (an assessed value of "
                f"{money(s['value'] * 0.1)} at the 10% level for class 2 homes). " + body
                + f"I request that the market value be set at {money(a['target'])}, an assessed value of "
                f"{money(a['target'] * 0.1)}.")
    head = (f"I am filing a complaint against the tax year {VALUE_YEAR} market value of {esc(a['label'])}, "
            f"parcel {esc(parcel_number(s) or '(see tax bill)')}. The {esc(county['district'])} values the property at "
            f"{money(s['value'])}. ")
    if a["basis"] == "own_sale":
        own = a["own_sale"]
        body = (f"The property was bought in an arm's-length sale on {nice_date(own['date'])} for "
                f"{money(own['price'])}, close to the January 1, {VALUE_YEAR} value date. The closing statement "
                f"is attached. A recent arm's-length sale of the property itself is the best evidence of its "
                f"value. ")
        if a.get("median_psf") and not a.get("comps_against"):
            body += (f"Recent sales of comparable homes nearby, listed in this packet, sold for a median of "
                     f"${a['median_psf']:,.0f} per square foot, which supports this value. ")
    else:
        body = (f"That is ${s['psf']:,.0f} per square foot of living area. In this packet, " + sales_math(a) + " ")
    return head + body + (f"I request that the market value as of January 1, {VALUE_YEAR} be set at "
                          f"{money(a['target'])}.")


def condition_ask_text(a):
    """The requested value for a condition order, or words for it before the owner has entered repairs."""
    ask = a.get("ask") or {}
    return money(ask["requested"]) if ask.get("requested") else "the value on my complaint form"


def files_sales(a):
    """Whether a condition complaint files the sales. Only when they sit below the county's value (borderline):
    when similar homes sold for more than the county's value, filing them would hand the board a reason to raise
    it, so the request is worked out from them but argued on the repairs alone."""
    return a.get("file_sales", bool(a.get("target") and a.get("median_psf")) and a["target"] < a["subject"]["value"])


def condition_script(a):
    """The hearing script for a condition complaint. Borderline homes: the sales show the typical-condition value
    and the repairs come off it. Other homes: the repairs alone, with an answer ready if the sales come up."""
    s, ask = a["subject"], a.get("ask") or {}
    parcel = parcel_number(s)
    repairs = f"about {money(ask['repairs'])} of repairs" if ask.get("repairs") else "repairs"
    head = (f"\"Good morning. I own {esc(a['label'])}" + (f", parcel {esc(parcel)}" if parcel else "")
            + f". The county values my home at {money(s['value'])}. ")
    steps = ["Start with the most serious problem: hold up its photo and its repair estimate, and say in a sentence "
             "what's wrong and what it costs to fix.",
             "Go through the others the same way, briefly."]
    if files_sales(a):
        open_ = head + (f"Recent sales of similar homes in my neighborhood support about {money(a['target'])} for a "
                        f"home like mine in typical condition. Mine isn't in typical condition: it needs {repairs}, "
                        f"documented with photos and repair estimates in my packet. Taking those repairs off the "
                        f"sales-based value, I'm asking the board to set its January 1, {VALUE_YEAR} value at "
                        f"{condition_ask_text(a)}. Thank you.\"")
        walk = steps + [f"Then the sales: {len(a['comps'])} similar homes, from the auditor's own records, sold for a "
                        f"median of ${a['median_psf']:,.0f} per square foot. Taken together, they show what a typical "
                        f"home in the neighborhood sells for; yours needs the repairs you just showed."]
    else:
        cut = (f", {money(s['value'] - ask['requested'])} less, which is well under the cost of the repairs"
               if ask.get("requested") else ", a reduction well under the cost of the repairs")
        open_ = head + (f"That value assumes a home in typical condition for its age. Mine isn't: it needs {repairs}, "
                        f"documented with photos and repair estimates in my packet. I'm asking the board to set its "
                        f"January 1, {VALUE_YEAR} value at {condition_ask_text(a)}{cut}. Thank you.\"")
        walk = steps
    qa = [
        ("Doesn't the county's value already account for your home's condition?",
         "Before the hearing, look up your parcel on the auditor's website and find the condition rating on your "
         "property record card. If it already says fair or poor, the board may say the value allows for some of "
         "this. Then focus on what goes beyond normal wear for the home's age, with its repair estimate. If the "
         "card says average or good, say so: \"The county's record treats my home as average, and it isn't.\""),
        ("Where do these repair figures come from?",
         "Written quotes from contractors or an inspection report are the strongest support. If a figure is your "
         "own estimate, say so and explain how you got it. Don't round up: one inflated number makes the board "
         "doubt the rest."),
        ("Would a buyer really take that much off?",
         "\"A buyer would have to pay for these repairs, so they'd pay less for the house. The sales I'm comparing "
         "with show what a typical home here sells for, and mine needs this work on top of that.\" Boards often allow part of a repair cost rather than all of it, "
         "so don't be thrown if they say so."),
        ("Have you made any improvements?",
         "Answer honestly. If you've remodeled or added anything, say so: the board can find out, and hiding it "
         "hurts your credibility."),
    ]
    if not files_sales(a) and a.get("target") and a.get("median_psf") and a["target"] > s["value"]:
        qa.append(("Why aren't you asking for the full cost of the repairs?",
                   f"Answer honestly: \"Similar homes nearby sold for about {money(a['target'])} in typical condition, "
                   f"more than the county's value. My request takes the repairs off what those homes sold for, so it "
                   f"already allows for that.\" The same answer works if the county's appraiser brings up sales: you "
                   f"accounted for them. Don't claim the repairs are worth more than your estimates show."))
    qa += [
        ("Have you had an appraisal? Is the home listed for sale?",
         "Answer truthfully. A recent appraisal as of January 1 is strong evidence if you have one. If the home is "
         "listed, the asking price may come up."),
        ("Someone from the school district asks you a question.",
         "That's normal: school districts can take part in hearings. Stay calm, stick to your home's problems and "
         "your estimates, and it's fine to say \"I don't know\" rather than guess."),
    ]
    return open_, walk, qa


def hearing_script(a):
    """What to say at the Board of Revision hearing, and answers to the questions boards usually ask,
    filled in with this home's numbers."""
    if a.get("mode") == "condition":
        return condition_script(a)
    s = a["subject"]
    comps = a.get("comps") or []
    own = a["basis"] == "own_sale"
    open_ = (f"\"Good morning. I own {esc(a['label'])}" + (f", parcel {esc(parcel_number(s))}" if parcel_number(s) else "")
             + f". The county values my home "
             f"at {money(s['value'])}. I'm asking the board to set its January 1, {VALUE_YEAR} value at "
             f"{money(a['target'])}. ")
    if own:
        o = a["own_sale"]
        open_ += (f"I bought the home on {nice_date(o['date'])} for {money(o['price'])} in an arm's-length sale on the "
                  f"open market. The closing statement is in my packet. That sale, close to the January 1 value "
                  f"date, is the best evidence of what the home was worth.")
    else:
        open_ += (f"My home is valued at ${s['psf']:,.0f} per square foot, higher than {a['lower_count']} of "
                  f"{len(comps)} recent sales of similar homes in my neighborhood, all from the auditor's own "
                  f"records. Those " + sales_math(a, first_person=True))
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
         f"\"They're in my appraisal neighborhood, similar in size and age, and "
         + ("the auditor marked every one as a valid, arm's-length sale" if not a["county"].get("sales_note") else
            "they're recorded sales from the county's own records, with family transfers and unusual prices left out")
         + f". They sold between {nice_date(C.OH_SALES_FROM)} and {nice_date(C.OH_SALES_TO)}, "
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
    cond = a.get("mode") == "condition"
    if walk:
        story += [KeepTogether([P(f"{next(n)}. " + ("Walk them through your evidence" if cond
                                                    else "Walk them through your closest sales"), S["h2"]),
                                P(("Point to the condition pages first, then the sales table:" if files_sales(a)
                                   else "Point to your condition pages:") if cond
                                  else "Point to the comparable sales table and start with these:", S["body"]),
                                Spacer(1, 4)] + [P(f"&bull;&nbsp;&nbsp;{w}", S["step"]) for w in walk])]
    story += [P(f"{next(n)}. Questions the board may ask, and how to answer", S["h2"])]
    for q, ans in qa:
        story += [KeepTogether([P(f"<b>{esc(q)}</b>", S["body"]), P(ans, S["step"]), Spacer(1, 4)])]
    story += [KeepTogether([P(f"{next(n)}. Close", S["h2"]),
                            P(f"\"Based on this evidence, I ask the board to set the value at "
                              f"{condition_ask_text(a) if cond else money(a['target'])}. "
                              f"Thank you.\" Then stop talking. The decision comes by mail.", S["body"])])]
    return story


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=letter, title=title, author=BRAND, leftMargin=0.75 * inch,
                             rightMargin=0.75 * inch, topMargin=0.7 * inch, bottomMargin=0.8 * inch)


def build_ohio(a, order_ref="", part="evidence"):
    """part="evidence": what the owner files with the board (attached to the DTE 1).
    part="guide": the owner's own step-by-step guide and hearing script (not filed)."""
    if part == "guide":
        return build_ohio_guide(a, order_ref)
    s, county, buf = a["subject"], a["county"], BytesIO()
    doc = _doc(buf, f"Evidence of market value: {a['label']}")
    P = Paragraph
    own = a["basis"] == "own_sale"
    cond = a.get("mode") == "condition"
    il = a["state"]["code"] == "IL"
    md = a["state"]["code"] == "MD"
    yr = a.get("year") or VALUE_YEAR
    filed_with = (f"For the owner's overvaluation appeal to the {esc(county['district'])}, or to the "
                  f"{esc(county['board'])}." if il else
                  f"For the owner's appeal of the Notice of Assessment to the {esc(county['district'])}." if md else
                  f"Attached to the owner's complaint (DTE 1) to the {esc(county['board'])}.")
    story = [
        P("Evidence of market value", S["title"]), Spacer(1, 4),
        P(f"{filed_with} {esc(a['label'])}. "
          f"Prepared {date.today():%B %-d, %Y}." + (" The owner's condition evidence follows these pages."
                                                    if cond else ""), S["sub"]),
        Spacer(1, 14),
    ]
    facts = [
        ["Property", a["label"]],
        ["PIN" if il else "SDAT account" if md else "Parcel", parcel_number(s) or "On your tax bill (add it here)"],
        ["Assessor" if il else "Assessment office" if md else "Board",
         county["district"] if il or md else county["board"]],
        [f"{VALUE_YEAR} market value" if il else f"New market value (January 1, {yr})" if md
         else f"Tax year {VALUE_YEAR} market value",
         f"{money(s['value'])}  (${s['psf']:,.0f} per sq ft)"
         + (f"; assessed value {money(s['value'] * 0.1)} x 10" if il else "")],
        ["Living area / year built", f"{s['sqft']:,.0f} sq ft / {s['year']:.0f}"],
    ]
    if own:
        facts.append(["Your purchase", f"{money(a['own_sale']['price'])} on {nice_date(a['own_sale']['date'])}"])
    if a.get("median_psf") and not a.get("comps_against"):
        facts.append(["Median of recent sales", f"${a['median_psf']:,.0f} per sq ft ({len(a['comps'])} sales)"])
    if a.get("target_basis") == "conservative" and a["basis"] == "sales":
        facts.append(["Typical-condition value at" if cond else "Requested at",
                      f"${a['target_psf']:,.0f} per sq ft (conservative: sales vary, "
                                      f"{a['above_target']} of {len(a['comps'])} higher)"])
    if a.get("size_fix") == "smaller":
        facts.append(["Living area", f"{s['sqft']:,.0f} sq ft ({'SDAT' if md else 'county'} record {s['record']['sqft']:,.0f}). Attach "
                                     f"proof: floor plan, appraisal, past listing or measurements"])
    if s.get("record") and md:
        fixed = a.get("fix") or {}
        facts.append(["Source", ("New value from the owner's Notice of Assessment" if fixed.get("value") else
                                 "SDAT's record") + (f"; living area corrected by the owner (SDAT record "
                                                     f"{s['record']['sqft']:,.0f} sq ft)" if fixed.get("sqft") else "")])
    elif s.get("record"):
        facts.append(["Source", f"Owner's correction (county record {money(s['record']['value'])}, "
                                f"{s['record']['sqft']:,.0f} sq ft)"])
    if cond and a.get("target") and a.get("median_psf"):
        facts.append(["Value in typical condition", f"{money(a['target'])}, from the sales below"])
        facts.append(["Requested value", f"{money(a['target'])} less documented repairs (condition pages)"])
    elif cond:
        facts.append(["Requested value", "The county value less documented repairs (condition pages)"])
    else:
        facts.append(["Requested value", money(a["target"])])
    t = Table(facts, colWidths=[2.0 * inch, 5.0 * inch])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9.5), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("BACKGROUND", (0, -1), (-1, -1), YOU_BG), ("FONT", (1, -1), (1, -1), "Helvetica-Bold", 10.5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [t]

    if cond and a["comps"] and a.get("median_psf"):
        story += [P("How the requested value is figured", S["h2"]),
                  P(f"Taken together, the comparable sales below show what a home in typical condition for its age "
                    f"sells for in this neighborhood. "
                    + sales_math(a).replace("the median gives", "they give").replace(
                        "the requested value uses", "this uses")
                    + " That is what this home would sell for if it were in typical condition. It isn't: the "
                    "repairs it needs, documented on the condition pages with photos and estimates, come off that "
                    "value to give the requested value.", S["body"])]
    show_sales = a["comps"] and a.get("median_psf") and not a.get("comps_against")
    if show_sales and not cond:
        story += [P("Where this home sits", S["h2"]),
                  P(f"Each dot is a recent sale of a comparable home, placed by its sale price per square foot "
                    f"(adjusted to January 1, {yr}). {'SDAT' if md else 'The county'}'s value for this property is higher than "
                    f"{a['lower_count']} of the {len(a['comps'])} sales.", S["body"]),
                  Spacer(1, 6), chart(a, med_label="Median sale", you_label="SDAT value" if md else "County value")]

    if show_sales:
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
                  P(ohio_match_text(a) + " Closest matches first. The subject row shows "
                    + ("SDAT's new value" if md else "the county's value") + ", not a sale.", S["small"]),
                  Spacer(1, 6), ct]

    if not cond:  # a condition complaint's summary is on its condition page, with the repair total
        box = Table([[P(ohio_statement(a), S["statement"])]], colWidths=[7.0 * inch])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                                 ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
        story += [KeepTogether([P("Summary", S["h2"]), Spacer(1, 4), box])]

    if not cond:  # (a condition packet's sales page says this in its matching note, and stays on one page)
        source = ("the Cook County Assessor's open data" if il else "SDAT's public real property data on Maryland's open "
                  "data portal" if md else "the county auditor's public records")
        story += [Spacer(1, 10), P(f"Sales and values are from {source}. Sale prices "
                                   "are adjusted to January 1 for market changes over time only.", S["small"])]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf


def build_ohio_guide(a, order_ref=""):
    """The owner's guide: three steps to file, what happens next, and the hearing script."""
    s, county, buf = a["subject"], a["county"], BytesIO()
    doc = _doc(buf, f"Your appeal, step by step: {a['label']}")
    P = Paragraph
    how = county.get("file_how") or {}
    deadline = a["state"]["deadline"]
    cond = a.get("mode") == "condition"
    if cond:
        ask = a.get("ask") or {}
        intro = ("<b>Filing takes about 10 minutes.</b> Everything the board needs is in the other PDF, "
                 "<b>\"what you file\"</b>: your filled-in complaint form (DTE 1), "
                 + ("the sales evidence and " if files_sales(a) else "") + "your condition pages. " + (
                     f"You're asking the board to lower your value from {money(s['value'])} to "
                     f"{money(ask['requested'])}, after {money(ask['repairs'])} of repairs." if ask.get("requested")
                     else f"You're asking the board to lower your value from {money(s['value'])}, taking off the "
                          f"repairs you documented. The exact figure is on your form."))
    else:
        intro = (f"<b>Filing takes about 10 minutes.</b> Everything the board needs is in the other PDF, "
                 f"<b>\"what you file\"</b>: your filled-in complaint form (DTE 1), your evidence, and your "
                 f"condition page if you made one. You're asking the board to lower your value from "
                 f"{money(s['value'])} to {money(a['target'])}.")

    def step(n, title, body):
        num = Table([[P(f"<b>{n}</b>", S["stepnum"])]], colWidths=[0.42 * inch], rowHeights=[0.42 * inch])
        num.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIFT), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("ROUNDEDCORNERS", [10, 10, 10, 10])]))
        t = Table([[num, [P(f"<b>{title}</b>", S["h3"]), Spacer(1, 2)] + [P(b, S["body"]) for b in body]]],
                  colWidths=[0.6 * inch, 6.4 * inch])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
        return t

    story = [
        P(BRAND, S["brand"]), Spacer(1, 10),
        P("Your appeal, step by step", S["title"]), Spacer(1, 4),
        P(f"{esc(a['label'])}. Keep this guide: it's for you, not the board.", S["sub"]), Spacer(1, 12),
        P(intro, S["body"]), Spacer(1, 14),
        step(1, "Check the form (2 minutes)",
             ["Open \"what you file\" and read page 1 of the form. Make sure your name, mailing address and the "
              "answers to questions 10, 12 and 13 are right. If anything is wrong, fix it by hand: neat corrections "
              "are fine."]),
        step(2, "Sign it (1 minute)",
             ["Sign and date the form where it says <b>Complainant or agent</b>, and print your name under it."
              + (" Cuyahoga County only: a mailed form must be signed in front of a notary, so file online "
                 "instead (step 3)." if county["slug"] == "cuyahoga-oh" else
                 " Lorain County requires the form to be signed in front of a notary: banks and UPS stores usually "
                 "have one, often free." if county["slug"] == "lorain-oh" else "")]),
        step(3, f"Send it by {esc(deadline)} (5 minutes)",
             [esc(how.get("send") or county.get("filing", "")),
              ("Send all pages: the form and the condition pages. " if cond and not files_sales(a) else
               "Send all pages: the form, the evidence and the condition pages. ") + "Mailed forms must be postmarked by "
              "the deadline; mailing it a week early, with tracking, takes the worry out of it. Keep a copy."]),
        Spacer(1, 6),
        P("What happens next", S["h2"]),
        P(f"<b>In a few weeks to a few months</b> the {esc(county['board'])} mails you a hearing date. Your school "
          "district may also be notified and can take part. That's routine.", S["body"]), Spacer(1, 4),
        P("<b>The hearing</b> is short, usually 10 to 15 minutes, in front of a small panel (some counties offer "
          "phone or video). The next pages tell you exactly what to say.", S["body"]), Spacer(1, 4),
        P("<b>The decision</b> comes by mail. If the board lowers your value, the county adjusts your tax bill; "
          "ask the auditor's office how the change will show up on yours.", S["body"]), Spacer(1, 4),
        P(f"<b>Questions?</b> Call the board at {esc(how.get('phone', ''))}, or email "
          f"{esc(C.CONTACT_EMAIL)}.", S["body"]),
    ]
    story += hearing_story(a, P)
    if cond:
        story += [Spacer(1, 10), P("Good to know", S["h2"]),
                  P("Bring the original photos and any written quotes or inspection reports to the hearing. "
                    "Boards often allow part of a repair cost rather than all of it, so a smaller reduction than "
                    "you asked for is a common outcome. If you fix something before the hearing, say so, and "
                    "bring the invoice. The board can raise a value as well as lower it, and Ohio generally allows "
                    "one complaint per property in each three-year cycle, unless something changes, like a sale or "
                    "damage.", S["small"]), Spacer(1, 6)]
    else:
        story += [Spacer(1, 10), P("Good to know", S["h2"]),
              P((esc(county["sales_note"]) + " " if county.get("sales_note") else "") +
                "Look over the sales in your evidence. If a home is clearly different from yours, for example newly "
                "remodeled or on a much larger lot, cross it out before you file. The board can raise a value as "
                "well as lower it. Ohio generally allows one complaint per property in each three-year cycle, unless "
                "something changes, like a sale or damage. Sales are matched by neighborhood, size, age and style and "
                "adjusted for timing only, not for condition, updates, lot or garage.", S["small"]), Spacer(1, 6)]
    story += [P(f"This guide and your evidence are estimates built from public county auditor data. They are not an "
                f"appraisal, legal advice or tax advice, and a reduction is not guaranteed. You file your own "
                f"complaint. {BRAND} is not affiliated with any county auditor or Board of Revision."
                + (f" Order {esc(order_ref)}." if order_ref else ""), S["small"])]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf
