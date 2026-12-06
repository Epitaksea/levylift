"""New Jersey paid packet: the evidence (filed with Form A-1), the filled Form A-1, and the owner's guide."""
import os
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape as esc

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

import config as C
from config import BRAND
from nj import filing_fee
from packet import INK, LIFT, MUTED, PAPER, RULE, S, YOU_BG, _doc, _footer, money, nice_date

TEMPLATE = os.path.join(os.path.dirname(__file__), "forms", "nj_a1.pdf")
FILED = 5  # Form A-1 takes at most five comparable sales


def pct(x):
    return f"{x:.1f}%"


def filed_comps(a):
    return (a.get("comps") or [])[:FILED]


def _bl(r):
    parts = ((r.get("info") or "").split("|") + ["", "", ""])[:3]
    return f"{parts[0]}/{parts[1]}" + (f"/{parts[2]}" if parts[2] else "")


def market_line(a):
    """How the market value was worked out, in a sentence the board can follow."""
    n = len(filed_comps(a))
    if a["case"] == "own":
        return (f"The owner bought this home for {money(a['own_sale']['price'])} on {nice_date(a['own_sale']['date'])}, "
                f"within the year before the October 1, {C.NJ_VALUE_YEAR} valuation date.")
    if a["case"] == "sqft":
        return (f"{n} usable sales of similar homes in {a['town']}, closed between October 1, {C.NJ_VALUE_YEAR - 1} and "
                f"October 1, {C.NJ_VALUE_YEAR}, sold for a median of ${a['median_psf']:,.0f} per square foot"
                + (f"; because they vary, this uses a conservative ${a['target_psf']:,.0f}" if a.get("target_psf", 0)
                   > a["median_psf"] + 0.5 else "")
                + f". Applied to this home's {a['subject']['sqft']:,.0f} square feet, that is {money(a['market'])}.")
    prices = sorted(r["sale_adj"] for r in filed_comps(a))
    mid = prices[len(prices) // 2] if prices else 0
    return (f"{n} usable sales of comparable homes in {a['town']}, closed between October 1, {C.NJ_VALUE_YEAR - 1} "
            f"and October 1, {C.NJ_VALUE_YEAR}, sold for {money(prices[0])} to {money(prices[-1])}, with a middle "
            f"sale of {money(mid)}"
            + (f". Because they vary, this uses a conservative {money(a['market'])}, above the middle sale."
               if a["market"] > mid + 500 else f", indicating a market value of {money(a['market'])} for this home."))


def reason_text(a):
    if a["reval"]:
        return (f"Assessment exceeds market value as of 10/1/{C.NJ_VALUE_YEAR} (about {money(a['market'])}). "
                f"See attached sales.")
    return (f"Assessment is {a['ratio']:.0f}% of market value (about {money(a['market'])}), above the Ch. 123 "
            f"upper limit of {a['hi']:.0f}%. See attached sales.")


def a1_fields(a):
    """Form A-1 fields for this home, plus private _keys the kit and guide use."""
    s, info = a["subject"], a["info"]
    land = float(s.get("land") or 0)
    req_land = min(land, a["target"]) if land else 0
    f = {
        "Tax Year": str(C.NJ_TAX_YEAR),
        "County Enter": a["county"]["name"].replace(" County", ""),
        "PROPERTY CLASS": "2",
        "BLOCK": info["block"], "LOT": info["lot"], "QUALIFIER": info["qual"],
        "Lot Size": info["lot_desc"][:30],
        "Property Address": a["label"],
        "undefined": money(land) if land else "",                       # current land
        "undefined_3": money(float(s["value"]) - land) if land else "",  # current building
        "undefined_7": money(float(s["value"])),                         # current total
        "undefined_2": money(req_land) if land else "",                 # requested land
        "undefined_4": money(a["target"] - req_land) if land else "",
        "undefined_8": money(a["target"]),
        "undefined_9": "/On",                                            # Tax Court pending: NO
        "REASON FOR APPEAL": reason_text(a),
    }
    if a.get("own_sale"):
        f["Purchase Price"] = money(a["own_sale"]["price"])
        f["Date of Purchase"] = nice_date(a["own_sale"]["date"])
    blocks = ["1", "2", "3", "4", "5 1"]
    dates = ["SaleDeed Date", "1_2", "2_2", "3_2", "4_2"]
    for i, r in enumerate(filed_comps(a)):
        f[blocks[i]] = _bl(r)
        f[f"Property Street Address  Location {i + 1}"] = r["address"]
        f[f"undefined_{10 + i}"] = f"{r['sale_adj']:,.0f}"
        f[dates[i]] = nice_date(r["sale_date"])
    f.update(_municipality=a["town"], _fee=filing_fee(s["value"]), _deadline=a["deadline"], _target=a["target"],
             _value=s["value"], _file=a["file"])
    return f


def fill_a1(fields, name="", address="", phone="", email="", hearing=""):
    values = {k: v for k, v in fields.items() if not k.startswith("_")}
    if name:
        values["NAME OF PETITIONER"] = name
    if address:
        values["Mailing Address"] = address
        values["Name address and telephone number of person or attorney to be notified of hearing date and judgment 1"] = \
            f"{name}, {address}".strip(", ")
    if phone:
        values["Daytime Telephone No"] = phone
        values["Name address and telephone number of person or attorney to be notified of hearing date and judgment 2"] = phone
    if email:
        values["E-mail Address"] = email
    box = {"in_person": (45, 593, 61, 607), "virtual": (210, 593, 226, 607),
           "summary": (45, 575, 61, 589)}.get(hearing)
    w = PdfWriter(clone_from=PdfReader(TEMPLATE))
    page = w.pages[0]
    reason = values.pop("REASON FOR APPEAL", "")
    values.pop("undefined_9", None)
    w.update_page_form_field_values(page, values, auto_regenerate=False)
    w.set_need_appearances_writer(True)
    boxes = {"In-Person Hearing", "Virtual Appeal Hearing", "Summary Hearing", "NO", "undefined_9"}
    page[NameObject("/Annots")] = ArrayObject([x for x in page["/Annots"] if x.get_object().get("/T") not in boxes])
    # Written onto the page rather than into fields: the form has no municipality field, its reason field sits on
    # the printed line, and its check boxes depend on a font many PDF viewers lack.
    buf = BytesIO()
    cv = canvas.Canvas(buf, pagesize=letter)
    cv.setFont("Helvetica", 9.5)
    cv.drawString(192, 726, fields.get("_municipality", ""))
    cv.setFont("Helvetica", 8)
    cv.drawString(136, 380, reason)
    cv.setLineWidth(0.8)
    for x0, y0, x1, y1 in [(45, 593, 61, 607), (210, 593, 226, 607), (45, 575, 61, 589)]:
        cv.rect(x0 + 1, y0 + 0.5, x1 - x0 - 2, y1 - y0 - 1)
    cv.setFont("Helvetica-Bold", 11)
    for x0, y0, x1, y1 in [(471, 393, 484, 405)] + ([box] if box else []):  # Tax Court pending: NO
        cv.drawCentredString((x0 + x1) / 2, (y0 + y1) / 2 - 3.8, "X")
    cv.save()
    buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0])
    out = BytesIO()
    w.write(out)
    return out.getvalue()


def _facts(rows, highlight_last=True):
    t = Table(rows, colWidths=[2.3 * inch, 4.7 * inch])
    style = [("FONT", (0, 0), (-1, -1), "Helvetica", 9.5), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5),
             ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]
    if highlight_last:
        style += [("BACKGROUND", (0, -1), (-1, -1), YOU_BG), ("FONT", (1, -1), (1, -1), "Helvetica-Bold", 10.5)]
    t.setStyle(TableStyle(style))
    return t


def _box(text):
    box = Table([[Paragraph(text, S["statement"])]], colWidths=[7.0 * inch])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                             ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    return box


def statement(a):
    s = a["subject"]
    if a["reval"]:
        return (f"The {C.NJ_TAX_YEAR} assessment of this property is {money(s['value'])}. {market_line(a)} In a year "
                f"when a town-wide revaluation takes effect, the assessment should equal market value as of October 1, "
                f"{C.NJ_VALUE_YEAR}. I ask the board to set it at {money(a['target'])}.")
    return (f"The assessment of this property is {money(s['value'])}. {market_line(a)} {money(s['value'])} divided "
            f"by {money(a['market'])} is {pct(a['ratio'])}, above {a['town']}'s Chapter 123 upper limit of "
            f"{pct(a['hi'])} for tax year {C.NJ_TAX_YEAR}. Under N.J.S.A. 54:3-22, I ask the board to apply the "
            f"average ratio of {pct(a['avg'])} to the market value, for an assessment of {money(a['target'])}.")


def build_evidence(a, order_ref=""):
    """What the owner files with Form A-1. When the numbers don't support filing, a page that says so instead."""
    if not a["file"]:
        return build_no_file(a, order_ref)
    s, buf = a["subject"], BytesIO()
    doc = _doc(buf, f"Evidence of market value: {a['label']}")
    P = Paragraph
    story = [
        P("Evidence of market value", S["title"]), Spacer(1, 4),
        P(f"Attached to the owner's Petition of Appeal (Form A-1) to the {esc(a['county']['board'])}, tax year "
          f"{C.NJ_TAX_YEAR}. {esc(a['label'])}, {esc(a['parcel'])}. Prepared {date.today():%B %-d, %Y}.", S["sub"]),
        Spacer(1, 14),
    ]
    facts = [["Property", a["label"]], ["Block / lot", a["parcel"] or "On your tax bill"],
             [f"{a['value_year']} assessment", money(s["value"])]]
    if s.get("sqft"):
        facts.append(["Living area / year built", f"{s['sqft']:,.0f} sq ft / {s['year']:.0f}" if s.get("year")
                      else f"{s['sqft']:,.0f} sq ft"])
    facts.append([f"Market value, Oct 1, {C.NJ_VALUE_YEAR}", money(a["market"])])
    if not a["reval"]:
        facts += [["Assessment / market value", pct(a["ratio"])],
                  [f"{a['town']} average ratio ({C.NJ_TAX_YEAR})", f"{pct(a['avg'])}, common level range "
                                                                  f"{pct(a['lo'])} to {pct(a['hi'])}"]]
    facts.append(["Requested assessment", money(a["target"])])
    story += [_facts(facts)]

    story += [P("How the requested assessment is figured", S["h2"])]
    if a["reval"]:
        steps = [f"1. Market value as of October 1, {C.NJ_VALUE_YEAR}: {money(a['market'])} (sales below).",
                 f"2. {a['town']}'s town-wide revaluation takes effect in {C.NJ_TAX_YEAR}, so the assessment should "
                 f"equal market value.",
                 f"3. Requested assessment: {money(a['target'])}."]
    else:
        steps = [f"1. Market value as of October 1, {C.NJ_VALUE_YEAR}: {money(a['market'])} (sales below).",
                 f"2. Assessment divided by market value: {money(s['value'])} / {money(a['market'])} = "
                 f"{pct(a['ratio'])}.",
                 f"3. {a['town']}'s average ratio for {C.NJ_TAX_YEAR} appeals is {pct(a['avg'])}; the common level "
                 f"range is {pct(a['lo'])} to {pct(a['hi'])} (Director, Division of Taxation, certified October 1, "
                 f"{C.NJ_VALUE_YEAR}).",
                 f"4. {pct(a['ratio'])} is above the upper limit, so the assessment is set at market value times the "
                 f"average ratio: {money(a['market'])} x {pct(a['avg'])} = {money(a['target'])}."]
    story += [P(esc(x), S["step"]) for x in steps]

    comps = filed_comps(a)
    if comps:
        rows = [["", "Block/Lot", "Address", "Sq ft", "Built", "Sold", "Price"]]
        rows.append(["Subject", a["parcel"].replace("Block ", "").replace(", Lot ", "/").replace(", Qual. ", "/"),
                     s["address"], f"{s['sqft']:,.0f}" if s.get("sqft") else "", f"{s['year']:.0f}" if s.get("year") else "",
                     nice_date(a["own_sale"]["date"]) if a.get("own_sale") else "",
                     money(a["own_sale"]["price"]) if a.get("own_sale") else ""])
        for i, r in enumerate(comps, 1):
            rows.append([str(i), _bl(r), r["address"], f"{r['sqft']:,.0f}" if r.get("sqft") else "",
                         f"{r['year']:.0f}" if r.get("year") else "", nice_date(r["sale_date"]), money(r["sale_adj"])])
        ct = Table(rows, colWidths=[0.55 * inch, 0.9 * inch, 2.35 * inch, 0.55 * inch, 0.5 * inch, 1.15 * inch,
                                    0.9 * inch], repeatRows=1)
        ct.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), "Helvetica", 8), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
            ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
            ("LINEBELOW", (0, 0), (-1, 0), 1, INK), ("LINEBELOW", (0, 1), (-1, -1), 0.4, RULE),
            ("BACKGROUND", (0, 1), (-1, 1), YOU_BG), ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 8),
            ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [P("Comparable sales", S["h2"]),
                  P(esc(market_line(a)), S["body"]), Spacer(1, 4),
                  P(f"Sales the municipal assessor coded usable on the SR1A, in {esc(a['town'])}, of the same type of "
                    f"home (one-family, multi-family or condo). Living area and year built are from the SR1A and the "
                    f"assessment list; blank where the records don't show them. Prices are as recorded, not adjusted.",
                    S["small"]), Spacer(1, 6), ct]
    story += [KeepTogether([P("Summary", S["h2"]), Spacer(1, 4), _box(statement(a))])]
    story += [Spacer(1, 10), P("Sources: New Jersey Division of Taxation MOD IV assessment list and SR1A sales file; "
                               f"Chapter 123 average ratios certified for tax year {C.NJ_TAX_YEAR}.", S["small"])]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf


def build_no_file(a, order_ref=""):
    s, buf = a["subject"], BytesIO()
    doc = _doc(buf, f"Your appeal check: {a['label']}")
    P = Paragraph
    if a.get("raise"):
        why = (f"The sales put this home's market value around {money(a['market'])}. Your assessment of "
               f"{money(s['value'])} is {pct(a['ratio'])} of that, below {a['town']}'s lower limit of {pct(a['lo'])}. "
               f"New Jersey law requires the board to raise an assessment like that to the town's average ratio, so an "
               f"appeal would most likely raise your taxes.")
    else:
        why = (f"The sales put this home's market value around {money(a['market'])}. Your assessment of "
               f"{money(s['value'])} is {pct(a['ratio'])} of that"
               + (f", within {a['town']}'s Chapter 123 range of {pct(a['lo'])} to {pct(a['hi'])}. Inside that range the "
                  f"board doesn't change an assessment, even if it agrees with your market value."
                  if not a["reval"] else ", which isn't far enough above market value to be worth filing.")
               + " There's no case to file on these numbers.")
    story = [P(BRAND, S["brand"]), Spacer(1, 10), P("Our recommendation: don't file", S["title"]), Spacer(1, 6),
             P(f"{esc(a['label'])}. Prepared {date.today():%B %-d, %Y}.", S["sub"]), Spacer(1, 14),
             P(esc(why), S["body"]), Spacer(1, 10),
             P(f"<b>Your ${C.PRICE} back.</b> Email {esc(C.CONTACT_EMAIL)} with your receipt and we'll refund it.",
               S["body"]), Spacer(1, 10),
             P("If your home has problems the sales can't see, like a failing roof or foundation damage, a licensed "
               "appraiser's report as of October 1 is the way to show that in New Jersey.", S["small"])]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf


def build_guide(a, order_ref=""):
    s, county, buf = a["subject"], a["county"], BytesIO()
    doc = _doc(buf, f"Your appeal, step by step: {a['label']}")
    P = Paragraph
    fee = filing_fee(s["value"])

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
        P(BRAND, S["brand"]), Spacer(1, 10), P("Your appeal, step by step", S["title"]), Spacer(1, 4),
        P(f"{esc(a['label'])}. Keep this guide: it's for you, not the board.", S["sub"]), Spacer(1, 12),
        P(f"<b>Filing takes about 20 minutes.</b> Everything the board needs is in the other PDF, <b>\"what you "
          f"file\"</b>: your filled-in Petition of Appeal (Form A-1) and your evidence. You're asking the "
          f"{esc(county['board'])} to lower your assessment from {money(s['value'])} to {money(a['target'])}.",
          S["body"]), Spacer(1, 14),
        step(1, "Check your assessment (2 minutes)",
             [f"Find the assessment postcard your town mailed by February 1. If its total isn't {money(s['value'])}, "
              f"email {esc(C.CONTACT_EMAIL)} before you file and we'll redo your packet with the new number: the math "
              f"depends on it."
              + (" Your town's revaluation takes effect this year, so use the new assessment." if a["reval"] else "")]),
        step(2, "Pay your taxes through the first quarter",
             ["The board can dismiss an appeal if taxes and municipal charges aren't paid through the first quarter "
              "of the year. If you pay through a mortgage escrow, that's usually already done."]),
        step(3, "Sign the form, and write the check (2 minutes)",
             [f"Sign and date Form A-1 at the bottom of page 1. The filing fee for your assessment is <b>${fee}</b>: "
              "a check payable to the County Tax Administrator."]),
        step(4, f"File by {esc(a['deadline'])} (10 minutes)",
             [f"The <b>{esc(county['board'])}</b> must <b>receive</b> the original (a postmark isn't enough) with the "
              "fee, by the close of business on the deadline. Its address, and whether it takes appeals online, are "
              "on the board's website. Mailing a week early with tracking, or dropping it off, takes the worry out.",
              "Many boards ask for 5 copies of your comparable sales with the original; check the "
              f"{esc(county['board'])}'s instructions.",
              f"<b>Send one copy of everything to your town's tax assessor and one to the municipal clerk</b> of "
              f"{esc(a['town'])}, the same day. The form says you did: it's required, and skipping it can get an "
              "appeal dismissed. Keep a copy for yourself."]),
        Spacer(1, 6),
        P("What happens next", S["h2"]),
        P("<b>The town may call you first.</b> Assessors sometimes offer a settlement before the hearing. If they offer "
          f"close to {money(a['target'])}, taking it is usually wise.", S["body"]), Spacer(1, 4),
        P("<b>The hearing</b> is short, and comes a few weeks to a few months after the deadline. If you chose a summary hearing, "
          "the board decides on your paperwork alone. Your comparable sales must reach the board, the assessor and "
          "the clerk at least 7 days before the hearing; they're already attached to your appeal.", S["body"]),
        Spacer(1, 4),
        P("<b>The decision</b> comes by mail. If the board lowers your assessment, the town adjusts your tax bill. If "
          "you disagree, you can appeal to the Tax Court within 45 days.", S["body"]),
        Spacer(1, 10), P("At the hearing", S["h2"]),
        P("Say who you are and which property, then read the summary at the end of your evidence. Then walk the board "
          "through the sales: where each is, how it's like your home, what it sold for. Keep it short.", S["body"]),
        Spacer(1, 4),
        P("<b>If they ask about a sale:</b> say what you know about it. If a home was clearly different from yours "
          "(renovated, much bigger lot), say so; it's better than having the assessor point it out.", S["body"]),
        Spacer(1, 4),
        P("<b>If the assessor says your home is better than the sales:</b> ask what makes it worth more, and point to "
          "anything in your home that needs work.", S["body"]),
        Spacer(1, 10), P("Good to know", S["h2"]),
        P(("Chapter 123 doesn't apply in a revaluation year: the board sets your assessment to its view of market "
           "value. " if a["reval"] else
           f"Under Chapter 123 the board only changes an assessment when its ratio to market value is outside "
           f"{esc(a['town'])}'s common level range ({pct(a['lo'])} to {pct(a['hi'])}). If the board decides your market "
           f"value is higher than these sales show, it may leave your assessment alone; if it decides it's much higher, "
           f"it can raise it. ") +
          "The sales are matched by town, type of home and assessed or living area, not adjusted for condition, "
          "updates, lot or garage. Look them over, and cross out any that clearly aren't like your home before you "
          "file.", S["small"]), Spacer(1, 6),
        P(f"This guide and your evidence are estimates built from New Jersey Division of Taxation public data. They "
          f"are not an appraisal, legal advice or tax advice, and a reduction is not guaranteed. You file your own "
          f"appeal. {BRAND} is not affiliated with any county board of taxation or municipality."
          + (f" Order {esc(order_ref)}." if order_ref else ""), S["small"]),
    ]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buf.seek(0)
    return buf
