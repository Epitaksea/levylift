"""Condition evidence: the owner's checklist of problems and their photos, laid out as a PDF to attach to
the complaint. County values assume average condition; a board can lower a value for real, documented
problems (an old roof, water in the basement, an original kitchen).

Photos are processed in memory and never stored. When ANTHROPIC_API_KEY is set, Claude drafts a short,
factual caption for each photo and a summary; the owner reviews them before filing.
"""
import base64
import json
import os
import urllib.request
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape as esc

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config as C
from config import BRAND, VALUE_YEAR
from packet import INK, PAPER, RULE, S, _footer, money

ISSUES = [
    ("roof", "Roof is old, leaking or needs replacing"),
    ("water", "Water in the basement, foundation cracks or settling"),
    ("kitchen", "Kitchen is original or badly dated"),
    ("baths", "Bathrooms are original or badly dated"),
    ("systems", "Furnace, A/C, water heater, electrical or plumbing is old or failing"),
    ("windows", "Windows, siding or exterior need replacing"),
    ("structure", "Structural problems: sagging floors, walls or porch"),
    ("other", "Something else that lowers the value"),
]
MAX_PHOTOS = 12
API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL = os.getenv("CONDITION_MODEL", "claude-sonnet-5-5")


def _jpeg(raw, size=1600):
    """A phone photo, upright and shrunk, as JPEG bytes (or None if it isn't an image we can read)."""
    try:
        im = Image.open(BytesIO(raw))
        im.draft("RGB", (size, size))  # JPEGs decode straight at reduced size: far less memory
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGB")
        im.thumbnail((size, size))
        buf = BytesIO()
        im.save(buf, "JPEG", quality=82)
        return buf.getvalue(), im.size
    except Exception:
        return None


def ai_captions(photos, issues, label):
    """Claude's captions for each photo plus a summary, or None (no key, or the call failed)."""
    if not API_KEY or not photos:
        return None
    checked = "; ".join(t for k, t, note, cost in issues) or "none checked"
    content = []
    for i, (jpg, _, cap) in enumerate(photos, 1):
        small = _jpeg(jpg, 1000)[0]
        content += [{"type": "text", "text": f"Photo {i}. Owner's caption: {cap or '(none)'}"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.b64encode(small).decode()}}]
    content.append({"type": "text", "text": (
        f"These are a homeowner's photos of {label}, for a property tax valuation appeal. Problems they "
        f"checked: {checked}.\n\nFor each photo, write one factual sentence describing the condition issue that "
        "is visible and could lower market value (for example: dated cabinets and laminate counters; water "
        "staining on the basement wall; missing and curled shingles). Describe only what is visible. Don't guess "
        "at causes, costs, ages or values. If a photo shows no visible problem, say so plainly. Then write a "
        "2-3 sentence neutral summary of the visible condition issues for a property tax review board. Reply with JSON "
        'only: {"captions": ["...", ...], "summary": "..."}')})
    body = json.dumps({"model": MODEL, "max_tokens": 1200, "messages": [{"role": "user", "content": content}]})
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body.encode(), method="POST",
                                 headers={"x-api-key": API_KEY, "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            text = "".join(b.get("text", "") for b in json.loads(r.read())["content"])
        out = json.loads(text[text.index("{"):text.rindex("}") + 1])
        caps = [str(c) for c in out.get("captions", [])][:len(photos)]
        return {"captions": caps + [""] * (len(photos) - len(caps)), "summary": str(out.get("summary", ""))}
    except Exception:
        return None


def statement(label, parcel, ask):
    """The summary for a condition complaint: the sales-based value in typical condition, less the repairs."""
    if ask.get("state") == "IL":
        s = (f"I am appealing the {VALUE_YEAR} market value of {esc(label)}, PIN "
             f"{esc(str(parcel or '(see tax bill)'))}. The {esc(ask['district'])} values the property at "
             f"{money(ask['value'])}. ")
    else:
        s = (f"I am filing a complaint against the tax year {VALUE_YEAR} market value of {esc(label)}, parcel "
             f"{esc(str(parcel or '(see tax bill)'))}. The {esc(ask['district'])} values the property at "
             f"{money(ask['value'])}. ")
    if not ask.get("file_sales"):
        return s + (f"That value assumes a home in typical condition for its age. This home is not in typical "
                    f"condition: it needs {money(ask['repairs'])} of repairs, documented on this page with photos and "
                    f"estimates. I request that the market value as of January 1, {VALUE_YEAR} be set at "
                    f"{money(ask['requested'])}, a reduction of {money(ask['value'] - ask['requested'])}, well under the "
                    f"cost of those repairs.")
    s += ("Recent sales of comparable homes, listed in this packet, support "
         f"{money(ask['base'])} for a home like this in typical condition. This home is not in typical condition: it "
         f"needs {money(ask['repairs'])} of repairs, documented on this page with photos and estimates. ")
    if ask.get("capped"):
        s += (f"I request that the market value as of January 1, {VALUE_YEAR} be set at {money(ask['requested'])}, "
              f"a reduction held to {round(C.OH_CONDITION_MAX_CUT * 100)}% of the county's value.")
    else:
        s += (f"{money(ask['base'])} less {money(ask['repairs'])} is {money(ask['requested'])}, and I request that the "
              f"market value as of January 1, {VALUE_YEAR} be set at that amount.")
    return s


def build(label, parcel, issues, photos, ai=None, ask=None):
    """issues: [(key, text, note, cost)]; photos: [(jpeg_bytes, (w, h), caption)]; ai: {"summary", "ai"};
    ask: for a condition complaint, {"district", "value", "base", "repairs", "requested", "capped"}."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"Condition evidence: {label}", author=BRAND,
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.7 * inch,
                            bottomMargin=0.8 * inch)
    P = Paragraph
    story = [P("Evidence of property condition", S["title"]),
             P(f"{esc(label)}. {'PIN' if (ask or {}).get('state') == 'IL' or str(parcel).count('-') == 4 else 'Parcel'} {esc(str(parcel))}. Prepared {date.today():%B %-d, %Y}.", S["sub"]),
             Spacer(1, 10),
             P("The county's value assumes a home in typical condition for its age. The problems below, documented "
               "by the owner, are not reflected in that value and would lower what a buyer would pay.", S["body"])]
    if issues:
        rows = [["Condition problem", "Owner's notes", "Repair estimate"]]
        total = 0
        for _, text, note, cost in issues:
            rows.append([P(esc(text), S["body"]), P(esc(note or ""), S["body"]), money(cost) if cost else "Not estimated yet"])
            total += cost or 0
        if total:
            rows.append([P("<b>Total estimated repairs</b>", S["body"]), "", money(total)])
        t = Table(rows, colWidths=[2.6 * inch, 3.2 * inch, 1.2 * inch], repeatRows=1)
        t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                               ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("ALIGN", (2, 0), (2, -1), "RIGHT"), ("FONT", (2, 1), (2, -1), "Helvetica", 10),
                               ("BACKGROUND", (0, 0), (-1, 0), PAPER), ("TOPPADDING", (0, 0), (-1, -1), 5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [P("Problems the owner reports", S["h2"]), t]
        if total:
            story.append(P("Written contractor estimates or inspection reports are the strongest support for "
                           "these figures; attach them if you have them.", S["small"]))
    if ask:
        box = Table([[P(statement(label, parcel, ask), S["statement"])]], colWidths=[7.0 * inch])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                                 ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
        story += [KeepTogether([P("Summary", S["h2"]), Spacer(1, 4), box])]
    if ai and ai.get("summary"):
        story += [P("Summary of the photos", S["h2"]), P(esc(ai["summary"]), S["statement"])]
    if ai and ai.get("ai"):
        story.append(P("Photo descriptions were drafted with AI from the owner's photos, then checked and edited "
                       "by the owner.", S["small"]))
    if photos:
        cells = []
        for i, (jpg, (w, h), cap) in enumerate(photos):
            bw = 3.35 * inch
            bh = min(bw * h / w, 3.0 * inch)
            img = RLImage(BytesIO(jpg), width=bh * w / h, height=bh)
            text = cap or ""
            cells.append([img, Spacer(1, 3), P(f"<b>Photo {i + 1}.</b> {esc(text)}", S["small"])])
        grid = [cells[i:i + 2] + [""] * (2 - len(cells[i:i + 2])) for i in range(0, len(cells), 2)]

        def rows(r):
            g = Table(r, colWidths=[3.5 * inch, 3.5 * inch])
            g.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
            return g
        sign = [Spacer(1, 12), P("I took these photos and they show the property as of the date above. "
                                 "Signature: ______________________________", S["body"])]
        if len(grid) == 1:  # the heading, the photos and the signature line stay together
            story.append(KeepTogether([P("Photos", S["h2"]), rows(grid)] + sign))
        else:
            story.append(KeepTogether([P("Photos", S["h2"]), rows(grid[:1])]))
            if len(grid) > 2:
                story.append(rows(grid[1:-1]))
            story.append(KeepTogether([rows(grid[-1:])] + sign))
    else:
        story += [Spacer(1, 12), P("I took these photos and they show the property as of the date above. "
                                   "Signature: ______________________________", S["body"])]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _issues(form):
    issues = []
    for key, text in ISSUES:
        if form.get(f"i_{key}"):
            note = (form.get(f"n_{key}") or "").strip()[:300]
            try:
                cost = int(float((form.get(f"c_{key}") or "0").replace(",", "").replace("$", "") or 0))
            except ValueError:
                cost = 0
            issues.append((key, text, note, max(0, min(cost, 2_000_000))))
    return issues


def _photos(files, captions=()):
    """(photos, unreadable count). Files are read and shrunk one at a time to keep memory low."""
    photos, bad = [], 0
    caps = list(captions) + [""] * MAX_PHOTOS
    for i, f in enumerate(files.getlist("photos")[:MAX_PHOTOS]):
        raw = f.read(15 * 1024 * 1024)
        if not raw:
            continue
        got = _jpeg(raw)
        del raw
        if got:
            photos.append((got[0], got[1], caps[i].strip()[:300]))
        else:
            bad += 1
    return photos, bad


BAD_PHOTOS = ("We couldn't read {n} of your photos. Use JPEG or PNG photos (on a Mac, open HEIC photos in "
              "Preview and choose File > Export as JPEG).")


def draft(form, files, label):
    """AI drafts of the photo descriptions, for the owner to edit before making the PDF."""
    photos, bad = _photos(files)
    out = ai_captions(photos, _issues(form), label) or {}
    out["unreadable"] = bad
    return out


def repair_total(form):
    """The repair estimates the owner entered for the problems they checked."""
    return sum(cost for _, _, _, cost in _issues(form))


def from_request(form, files, label, parcel, ask=None):
    """Build the PDF from the order page's form, using the descriptions exactly as the owner left them.
    Returns (pdf_bytes, error_message)."""
    issues = _issues(form)
    blank = [text for _, text, note, _ in issues if len(note) < 5]
    if blank:  # a checked box with nothing written is no evidence: the board needs to know what's wrong
        return None, ("Describe each problem you checked, like how old it is and what's wrong: "
                      + "; ".join(t.split(",")[0].split(" or ")[0].lower() for t in blank) + ".")
    photos, bad = _photos(files, form.getlist("caption"))
    if not issues and not photos:
        return None, BAD_PHOTOS.format(n=bad) if bad else "Check at least one problem or add a photo."
    summary = (form.get("summary") or "").strip()[:1500]
    notes = {"summary": summary, "ai": bool(form.get("ai_used"))} if summary or form.get("ai_used") else None
    return build(label, parcel, issues, photos, notes, ask), None
