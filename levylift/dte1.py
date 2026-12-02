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

from config import VALUE_YEAR

TEMPLATE = os.path.join(os.path.dirname(__file__), "forms", "dte1.pdf")


def _money(x):
    return f"${x:,.0f}"


def fields_for(a):
    """The form's fields for an Ohio analysis, as a plain dict (saved with the order)."""
    s, county = a["subject"], a["county"]
    value, target = float(s["value"]), float(a["target"])
    f = {
        "Tax year": str(VALUE_YEAR),
        "County": county["name"].replace(" County", ""),
        "Complaint": "/Original",
        "6 Parcel numbers from tax billRow1": str(s["acct"]),
        "Address of propertyRow1": a["label"],
        "7. Principal use of property": "Residential: single-family home",
        "ParcelRow1": str(s["acct"]),
        "ColumnARow1": _money(target),
        "Column B Current Value Full Market ValueRow1": _money(value),
        "ColumnCRow1": "-" + _money(value - target),
    }
    if a["basis"] == "own_sale":
        own = a["own_sale"]
        f["9 The requested change in value is justified for the following reasons"] = (
            f"The property sold in an arm's-length sale on {_date(own['date'])} for {_money(own['price'])}, close to "
            f"the January 1, {VALUE_YEAR} tax lien date. Recent sales of comparable homes support this value. "
            f"See the attached closing statement and evidence.")
        f["10 Was property sold within the last three years"] = "/Yes"
        f["Unknown  If yes show date of sale"] = _date(own["date"])
        f["and sale price"] = f"{own['price']:,.0f}"
    else:
        f["9 The requested change in value is justified for the following reasons"] = (
            f"{len(a['comps'])} recent valid, arm's-length sales of comparable homes in the same appraisal area sold "
            f"for a median of ${a['median_psf']:,.0f} per square foot (adjusted to January 1, {VALUE_YEAR}). The "
            f"property is valued at ${s['psf']:,.0f} per square foot. Applied to its {s['sqft']:,.0f} square feet, "
            f"the sales show a market value of {_money(target)}. See attached evidence.")
    return f


def _date(d):
    try:
        return date.fromisoformat(str(d)[:10]).strftime("%m/%d/%Y")
    except ValueError:
        return str(d or "")


def fill(fields, owner_name="", owner_address="", contact=""):
    """The filled form as PDF bytes. Owner details are optional: blanks are left for handwriting."""
    values = dict(fields)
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
    for page in w.pages:
        if "/Annots" in page:
            w.update_page_form_field_values(page, values, auto_regenerate=False)
    w.set_need_appearances_writer(True)
    buf = BytesIO()
    w.write(buf)
    return buf.getvalue()
