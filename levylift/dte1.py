"""Ohio form DTE 1 (Complaint Against the Valuation of Real Property), filled in for a home.

The official fillable form from the Ohio Department of Taxation is in forms/dte1.pdf. We fill in what the
county record and the analysis tell us; the owner adds their name, mailing address and contact details
(on the site, or by hand) and signs it. Nothing personal is stored.
"""
import os
from datetime import date
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject
from reportlab.pdfgen import canvas

from config import VALUE_YEAR

TEMPLATE = os.path.join(os.path.dirname(__file__), "forms", "dte1.pdf")


def _money(x):
    return f"${x:,.0f}"


BOX9 = "9 The requested change in value is justified for the following reasons"


def _common(a):
    """The fields every Ohio complaint shares: the property, and the county's current value (column B)."""
    s, county = a["subject"], a["county"]
    from engine import parcel_number
    parcel = parcel_number(s)
    f = {
        "Tax year": str(VALUE_YEAR),
        "County": county["name"].replace(" County", ""),
        "Complaint": "/Original",
        "6 Parcel numbers from tax billRow1": parcel,
        "Address of propertyRow1": a["label"],
        "7. Principal use of property": "Residential: single-family home",
        "ParcelRow1": parcel,
        "Column B Current Value Full Market ValueRow1": _money(float(s["value"])),
    }
    if s.get("sale_date") and s.get("sale_price"):  # a valid sale the county recorded since mid-2024
        f["_q10"], f["_q10_date"], f["_q10_price"] = "yes", _date(s["sale_date"]), f"{float(s['sale_price']):,.0f}"
    return f


def fields_for_condition(a, base):
    """A condition complaint's fields at purchase. The requested value (column A), the change (column C) and the
    reason (box 9) depend on the repairs the owner enters, so they're filled in later by with_condition()."""
    f = _common(a)
    f.update(_mode="condition", _value=float(a["subject"]["value"]), _base=float(base), _rate=float(a["rate"]),
             _median_psf=float(a.get("median_psf") or 0), _n=len(a["comps"]), _district=a["county"]["district"],
             _file_sales=float(base) < float(a["subject"]["value"]))
    return f


def with_condition(fields, requested, repairs, capped=False):
    """The condition complaint's fields with the owner's repair total worked in."""
    f = dict(fields)
    value, base = f["_value"], f["_base"]
    f["ColumnARow1"] = _money(requested)
    f["ColumnCRow1"] = "-" + _money(value - requested)
    if f.get("_file_sales"):
        why = (f"Recent sales of comparable homes support {_money(base)} for a home in typical condition "
               f"(adjusted to 1/1/{VALUE_YEAR}). This home needs {_money(repairs)} of documented repairs that value "
               f"doesn't reflect")
        why += (f"; the requested value is held to {_money(requested)}." if capped
                else f": {_money(base)} - {_money(repairs)} = {_money(requested)}.")
        f[BOX9] = why + " See attached evidence, photos and repair estimates."
    else:  # the sales sit above the county's value: argued on the repairs alone (see packet.files_sales)
        f[BOX9] = (f"The county's value assumes typical condition. This home needs {_money(repairs)} of documented "
                   f"repairs it doesn't reflect. The requested reduction, {_money(value - requested)}, is well under "
                   f"that cost. See attached photos and repair estimates.")
    f["_requested"], f["_repairs"] = requested, repairs
    return f


def fields_for(a):
    """The form's fields for an Ohio analysis, as a plain dict (saved with the order)."""
    s = a["subject"]
    value, target = float(s["value"]), float(a["target"])
    f = _common(a)
    f["ColumnARow1"] = _money(target)
    f["ColumnCRow1"] = "-" + _money(value - target)
    if a["basis"] == "own_sale":
        own = a["own_sale"]
        f[BOX9] = (
            f"The property sold in an arm's-length sale on {_date(own['date'])} for {_money(own['price'])}, close to "
            f"the January 1, {VALUE_YEAR} tax lien date. Recent sales of comparable homes support this value. "
            f"See the attached closing statement and evidence.")
        f["10 Was property sold within the last three years"] = "/Yes"
        f["_q10"] = "yes"
        f["Unknown  If yes show date of sale"] = _date(own["date"])
        f["and sale price"] = f"{own['price']:,.0f}"
    else:
        n, med = len(a["comps"]), a["median_psf"]
        kind = "recorded" if a["county"].get("sales_note") else "valid, arm's-length"
        why = (f"{n} recent {kind} sales of comparable homes sold for a median of ${med:,.0f}/sq ft "
               f"(adjusted to 1/1/{VALUE_YEAR}). ")
        if a.get("target_basis") == "conservative":
            why += f"Requested value uses a conservative ${a['target_psf']:,.0f}/sq ft "
        else:
            why += f"At the median, ${med:,.0f}/sq ft "
        f[BOX9] = why + f"x {s['sqft']:,.0f} sq ft = {_money(target)}. See attached evidence."
    return f


def _date(d):
    try:
        return date.fromisoformat(str(d)[:10]).strftime("%m/%d/%Y")
    except ValueError:
        return str(d or "")


Q10 = "10 Was property sold within the last three years"
Q13 = "13 Do you intend to present the testimony or report of a professional appraiser"


def fill(fields, owner_name="", owner_address="", contact="", answers=None):
    """The filled form as PDF bytes. Owner details are optional: blanks are left for handwriting.
    answers: {"q10": yes/no/unknown, "q10_date", "q10_price", "q12_date", "q12_cost", "q13": yes/no/unknown}."""
    values = {k: v for k, v in fields.items() if not k.startswith("_")}
    ans = answers or {}
    if ans.get("q10") in ("yes", "no", "unknown"):
        values[Q10] = {"yes": "/Yes", "no": "/No", "unknown": "/undefined"}[ans["q10"]]
        if ans["q10"] == "yes":
            if ans.get("q10_date"):
                values["Unknown  If yes show date of sale"] = ans["q10_date"][:20]
            if ans.get("q10_price"):
                values["and sale price"] = ans["q10_price"][:20]
        else:
            values.pop("Unknown  If yes show date of sale", None)
            values.pop("and sale price", None)
    if ans.get("q12_date"):
        values["12 If any improvements were completed in the last three years show date"] = ans["q12_date"][:20]
        values["and total cost"] = (ans.get("q12_cost") or "")[:20]
    if ans.get("q13") in ("yes", "no", "unknown"):
        values[Q13] = {"yes": "/Yes_2", "no": "/No_2", "unknown": "/Unknown"}[ans["q13"]]
    if owner_name:
        values["NameRow1"] = owner_name
        values["Complainant or agent printed"] = owner_name
    if owner_address:
        values["Street address City State ZIP codeRow1"] = owner_address
    if contact:
        values["4 Telephone number and email address of contact person"] = contact
    w = PdfWriter(clone_from=PdfReader(TEMPLATE))
    for page in w.pages:  # drop the form's on-screen "Clear Form" button
        if "/Annots" in page:
            keep = [x for x in page["/Annots"] if x.get_object().get("/T") != "Reset"]
            page[NameObject("/Annots")] = ArrayObject(keep)
    ticks = []
    for page in w.pages:
        if "/Annots" in page:
            w.update_page_form_field_values(page, values, auto_regenerate=False)
            for x in page["/Annots"]:  # radio buttons: switch on the chosen box's appearance, others off
                x = x.get_object()
                parent = x.get("/Parent")
                name = parent.get_object().get("/T") if parent else x.get("/T")
                if name in values and str(values[name]).startswith("/") and "/AP" in x:
                    on = NameObject(values[name])
                    chosen = on in x["/AP"].get("/N", {})
                    x[NameObject("/AS")] = on if chosen else NameObject("/Off")
                    if chosen:
                        ticks.append((page, [float(v) for v in x["/Rect"]]))
    # Some viewers redraw check boxes from scratch and lose the choice, so also print the tick on the page.
    for page, (x0, y0, x1, y1) in ticks:
        mark = BytesIO()
        c = canvas.Canvas(mark, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
        size = min(x1 - x0, y1 - y0)
        c.setFont("ZapfDingbats", size * 0.95)
        c.drawString(x0 + size * 0.08, y0 + size * 0.15, "4")
        c.save()
        page.merge_page(PdfReader(BytesIO(mark.getvalue())).pages[0])
    w.set_need_appearances_writer(True)
    buf = BytesIO()
    w.write(buf)
    return buf.getvalue()
