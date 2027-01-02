"""Levy Lift web app."""
import hashlib
import json
import os
import re
import secrets
import threading
from datetime import datetime
from io import BytesIO
from urllib.parse import urlencode

from flask import (Flask, abort, flash, jsonify, make_response, redirect, render_template, request, send_file,
                   url_for, Response)
from markupsafe import escape
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

import chart
import condition
import guides
import start_areas
import mailer
import dte1
import config as C
import store
from data import connect, covered, norm
from engine import (analyze, condition_offer, condition_request, raise_risk, covered_city, find, fix_from_str, fix_str,
                    parse_fix, place_hint, suggest)
from packet import build, build_ohio_guide

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024  # condition photos

app.secret_key = C.SECRET_KEY
signer = URLSafeTimedSerializer(C.SECRET_KEY, salt="packet")
TOKEN_DAYS = 120
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app.jinja_env.filters["usd"] = lambda x: f"${x:,.0f}"


def niceday(d):
    """2025-06-14 -> June 14, 2025"""
    try:
        return datetime.strptime(str(d)[:10], "%Y-%m-%d").strftime("%B %-d, %Y")
    except ValueError:
        return d


app.jinja_env.filters["niceday"] = niceday


_covered = {"at": 0, "list": []}


def covered_counties():
    """Counties with data loaded. The data only changes with a deploy, so this is worked out once per
    process (it used to rescan every home's county index once a minute, per county, which froze the site)."""
    if not _covered["at"]:
        have = set(covered())
        _covered["list"] = [C.COUNTIES[k] for k in C.COUNTIES if k in have]
        _covered["at"] = 1
    return _covered["list"]


def by_state():
    """Covered counties grouped by state, open states first."""
    groups = {}
    for c in covered_counties():
        groups.setdefault(c["state"], []).append(c)
    order = sorted(groups, key=lambda k: (not C.STATES[k]["open"], C.STATES[k]["name"]))
    return [(C.STATES[k], groups[k]) for k in order]


@app.context_processor
def globals_():
    groups = by_state()
    # Ohio leads while its filing window is open; otherwise the first open state.
    focus = (C.STATES["OH"] if any(st["code"] == "OH" and st["open"] for st, _ in groups)
             else next((st for st, _ in groups if st["open"]), groups[0][0] if groups else C.STATES["TX"]))
    return {"C": C, "now": datetime.now(), "covered": covered_counties(), "by_state": groups, "focus": focus}


def stripe_client():
    if not (C.STRIPE_SECRET_KEY and C.STRIPE_PRICE_ID):
        abort(503)
    import stripe
    stripe.api_key = C.STRIPE_SECRET_KEY
    return stripe


def session_order(s):
    """The order fields from a Stripe Checkout Session. Newer stripe-python objects aren't dicts (no .get),
    so convert to a plain dict first."""
    d = s.to_dict() if hasattr(s, "to_dict") else dict(s)
    details = d.get("customer_details") or {}
    return (d.get("id"), d.get("client_reference_id"), details.get("email"), d.get("amount_total"),
            (d.get("metadata") or {}).get("fix", ""), d.get("payment_status"))


def record_order(sid, pid, email, amount, fix=""):
    store.add_order(sid, pid, email, amount, fix)
    order = store.get_order(sid)
    try:
        ensure_packet(order)
    except Exception:  # the order is saved; the packet can still be made at download time
        app.logger.exception("Order %s: packet build failed", sid)
    return order


def order_mode(order):
    """"condition" for a condition packet (the owner's documented repairs), "" for the usual sales packet. The mode
    rides along in the order's fix string, which goes through Stripe's metadata unchanged."""
    return "condition" if "mode=condition" in (order.get("fix") or "").split(";") else ""


def condition_fix(fix):
    return ";".join(x for x in (fix_str(fix), "mode=condition") if x)


def il_condition_fields(a, base):
    """A Cook County condition order's numbers at purchase (Illinois has no state form to fill in). The requested
    value waits for the repairs the owner enters on the success page."""
    from engine import parcel_number
    return {"_mode": "condition", "_value": float(a["subject"]["value"]), "_base": float(base),
            "_rate": float(a["rate"]), "_district": a["county"]["district"], "_state": "IL",
            "_file_sales": float(base) < float(a["subject"]["value"]), "ParcelRow1": parcel_number(a["subject"]) or ""}


def condition_fields(a, base):
    return il_condition_fields(a, base) if a["state"]["code"] == "IL" else dte1.fields_for_condition(a, base)


def order_view(order):
    """What the success page needs about a paid order, even if the home has since left the data."""
    try:
        a = analyze(order["pid"], fix_from_str(order.get("fix")))
    except Exception:
        app.logger.exception("Order %s: analysis failed", order["session_id"])
        a = None
    if a:
        if order_mode(order):
            a["mode"] = "condition"
            form = json.loads(order["form"]) if order.get("form") else {}
            if "_file_sales" in form:
                a["file_sales"] = form["_file_sales"]
            if form.get("_requested"):
                a["ask"] = {"requested": form["_requested"], "repairs": form["_repairs"]}
        return a
    slug = next((k for k in sorted(C.COUNTIES, key=len, reverse=True) if order["pid"].startswith(k + "-")), "collin")
    county = C.COUNTIES[slug]
    return {"label": order.get("label") or "Your home", "county": county, "state": C.STATES[county["state"]]}


def get_order(sid):
    return store.get_order(sid) if sid else None


def ensure_packet(order):
    """The PDF for a paid order. Made once, at purchase, and kept, so later data rebuilds can't change it."""
    if not order:
        return None
    if order.get("packet"):
        return order["packet"]
    a = analyze(order["pid"], fix_from_str(order.get("fix")))
    if not a or a["status"] == "unavailable" or (a["status"] == "few" and not order_mode(order) and not a.get("thin")):
        app.logger.error("Order %s: couldn't build a packet (status %s)", order["session_id"],
                         a["status"] if a else "missing home")
        return None
    ref = order["session_id"][-8:]
    form = guide = None
    if order_mode(order):
        offer = condition_offer(a)
        if not offer:
            app.logger.error("Order %s: no condition packet possible (status %s)", order["session_id"], a["status"])
            return None
        a["mode"] = "condition"
        pdf = build(a, order_ref=ref).getvalue()
        form = json.dumps(condition_fields(a, offer["base"]))
        # The guide quotes the requested value, which waits for the owner's repairs: it's made at download time.
    else:
        pdf = build(a, order_ref=ref).getvalue()
        if a["state"]["code"] == "OH":
            form = json.dumps(dte1.fields_for(a))
            guide = build_ohio_guide(a, order_ref=ref).getvalue()
    store.save_packet(order["session_id"], pdf, a["label"], form, guide)
    order.update(packet=pdf, label=a["label"], form=form, guide=guide)
    return pdf


def order_form(order):
    """The pre-filled DTE 1 fields for an Ohio order (saved at purchase; older orders: worked out now)."""
    if order.get("form"):
        return json.loads(order["form"])
    try:
        a = analyze(order["pid"], fix_from_str(order.get("fix")))
    except Exception:
        a = None
    if not a or a["status"] in ("few", "unavailable") or (a["state"]["code"] != "OH" and not order_mode(order)):
        return None
    if order_mode(order):
        offer = condition_offer(a)
        if not offer:
            return None
        form = json.dumps(condition_fields(a, offer["base"]))
    else:
        form = json.dumps(dte1.fields_for(a))
    store.save_form(order["session_id"], form)
    return json.loads(form)


_price_checked = False


def check_price(stripe):
    """Log loudly if the Stripe price doesn't match the price shown on the site."""
    global _price_checked
    if _price_checked:
        return
    _price_checked = True
    try:
        p = stripe.Price.retrieve(C.STRIPE_PRICE_ID)
        if p.unit_amount != C.PRICE * 100:
            app.logger.error("Stripe price %s is %s cents but the site shows $%s", C.STRIPE_PRICE_ID,
                             p.unit_amount, C.PRICE)
    except Exception as e:
        app.logger.error("Couldn't read the Stripe price: %s", e)


_sample = {}


def sample_packet():
    """The homepage sample's page counts and labels (static/sample/sample.json, from tools/make_samples.py)."""
    if "v" not in _sample:
        try:
            with open(os.path.join(app.static_folder, "sample", "sample.json")) as f:
                _sample["v"] = json.load(f)
        except (OSError, ValueError):
            _sample["v"] = None
    return _sample["v"]


# Pages

@app.get("/")
def home():
    groups = by_state()
    sales = any(st["open"] and st["method"] == "sales" for st, _ in groups)
    return render_template("index.html", example=chart.example(sales=sales), street=chart.street_svg(),
                           sample=sample_packet())


def city_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


app.jinja_env.filters["cslug"] = city_slug


@app.get("/start")
@app.get("/start/<slug>")
def start(slug=None):
    """The ad landing page: one thing to do, type your address. Not for search engines (see the template)."""
    city = None
    if slug:
        city = next((c for c in C.TARGET_CITIES if city_slug(c) == slug), None)
        if not city:
            return redirect(url_for("start", **request.args))
    area_key = request.args.get("area", "").lower()
    area = start_areas.AREAS.get(area_key)
    faq_items = None
    if area:
        faq_items = []
        for q, a in area["faq"]:
            if a is None:  # Cook's live township list
                now_open = cook_open_now()
                if not now_open:
                    continue
                a = " ".join(f"{', '.join(n)} {'township is' if len(n) == 1 else 'townships are'} open until "
                             f"{nice_date(c)}." for c, n in now_open) + " Other townships open later in the year."
            faq_items.append((q, a))
    ohio = not area or area["state"] == "OH"
    return render_template("start.html", city=city, sample=sample_packet() if ohio else None, area=area,
                           area_state=C.STATES[area["state"]] if area else None, faq_items=faq_items)


@app.get("/api/suggest")
def api_suggest():
    return jsonify(suggest(request.args.get("q", "")))


@app.get("/check")
def check():
    q = request.args.get("q", "").strip()
    matches = find(q)
    state, city = place_hint(q)
    # The street exists, but not in the city they typed: ask instead of guessing.
    elsewhere = bool(city and matches and all(norm(m.get("city") or "") != city for m in matches))
    if len(matches) == 1 and not elsewhere:
        return redirect(url_for("result", pid=matches[0]["id"]))
    z = re.search(r"\b(\d{5})(?:-\d{4})?\s*$", q)
    known = covered_city(state, city, z.group(1) if z else None) if not matches and state != "other" else None
    if not matches and len(q) >= 6:
        note_miss(q, state, city)
    return render_template("choose.html", q=q, matches=matches, hint_state=C.STATES.get(state),
                           hint_city=city.title() if city else None, elsewhere=elsewhere,
                           other_state=state == "other", known=known), (200 if matches else 404)


SOURCE_KEYS = ("utm_source", "utm_medium", "utm_campaign", "gclid", "fbclid")


@app.before_request
def remember_source():
    """Note where a visitor first came from (an ad click carries gclid/fbclid/utm tags), for the miss alerts."""
    if request.method == "GET" and any(k in request.args for k in SOURCE_KEYS) and not request.cookies.get("ll_src"):
        tags = {k: request.args[k][:60] for k in SOURCE_KEYS if k in request.args}
        if "gclid" in tags:
            tags["gclid"] = "yes"  # the click id itself isn't useful here
        if "fbclid" in tags:
            tags["fbclid"] = "yes"
        request.environ["ll_src"] = "&".join(f"{k}={v}" for k, v in tags.items())


@app.after_request
def keep_source(resp):
    src = request.environ.get("ll_src")
    if src:
        resp.set_cookie("ll_src", src, max_age=30 * 86400, httponly=True, samesite="Lax", secure=not app.debug)
    return resp


def visitor_source():
    src = request.cookies.get("ll_src") or request.environ.get("ll_src") or ""
    if not src:
        ref = request.referrer or ""
        src = "" if not ref or "levylift.com" in ref else "referrer=" + ref[:120]
    return src or "direct"


def note_miss(q, state, city):
    """Save a search we couldn't match, and email the owner (capped per day), without slowing the page."""
    src = visitor_source()
    try:
        store.save_miss(q, state, city, src)
        send = mailer.enabled() and C.ALERT_EMAIL and store.misses_today() <= C.MISS_ALERTS_PER_DAY
    except Exception:
        app.logger.exception("Couldn't save a missed search")
        return
    if not send:
        return
    where = ", ".join(x for x in ((city or "").title(), C.STATES.get(state, {}).get("name", "")) if x) or "unknown area"
    text = (f"Someone searched an address we don't have.\n\nThey typed: {q}\nArea: {where}\nCame from: {src}\n\n"
            f"All misses: {C.BASE_URL}/admin (with your token)")
    html = (f"<p>Someone searched an address we don't have.</p><p><b>They typed:</b> {escape(q)}<br>"
            f"<b>Area:</b> {escape(where)}<br><b>Came from:</b> {escape(src)}</p>"
            f"<p style='color:#55666F;font-size:13px'>Every miss is listed on your admin page.</p>")
    threading.Thread(target=mailer.send, args=(C.ALERT_EMAIL, f"Address not found: {q[:60]}", html, text),
                     daemon=True).start()


CONDITION = {"updated": "Updated or remodeled", "average": "About average", "dated": "Dated or needs work"}


def rough(cond, probs):
    """Whether the owner's answers qualify for a condition packet: big problems, or (if allowed) a dated home."""
    return probs == "1" or (C.OH_CONDITION_DATED_OK and cond == "dated")


def tier(a):
    """Which packet an Ohio home can buy, if any. Everyone can, unless filing would likely raise the value:
    strong (the sales back a lower value), possible (a bit above the sales), longshot (the sales say fair: the case
    has to come from the home's condition), or None (filing could raise it, or there's nothing to build on)."""
    if not a or a["state"]["method"] != "sales" or not a["state"]["open"] or raise_risk(a) or a.get("stale"):
        return None
    if (a.get("township") or {}).get("status") == "closed":  # Cook: this year's window has passed
        return None
    if a["status"] == "flag":
        return "strong"
    if a["status"] == "borderline" or (a["status"] == "few" and a.get("thin")):
        return "possible"  # the sales point lower, but not by enough (or not from close enough) to be sure
    if condition_offer(a):
        return "longshot"  # anything else we can't call: the case is built from the home's problems
    return None


def condition_view(a, cond, probs):
    """What to tell an Ohio owner whose sales say fair or borderline, once they've answered the condition questions:
    {"kind": buy / toofar / dated / fair / generic, "offer": condition_offer(a)}."""
    offer = condition_offer(a)
    if raise_risk(a):
        return {"kind": "toofar", "offer": offer}
    if rough(cond, probs):
        if not offer:
            return {"kind": "generic", "offer": None}
        return {"kind": "buy", "offer": offer}
    if cond == "dated":
        return {"kind": "dated", "offer": offer}
    return {"kind": "fair", "offer": offer}


def unlocked():
    """Whether this visitor has given their email (a signed cookie, kept a year)."""
    try:
        return bool(signer.loads(request.cookies.get("ll_email", ""), max_age=365 * 86400))
    except (BadSignature, SignatureExpired):
        return False


def repair_view(a, raw):
    """The owner's rough repair estimate, run through the same math the condition packet uses, so the result can
    say before checkout whether those repairs would make a case. None until they enter a number."""
    try:
        amount = int(float(str(raw or "").replace("$", "").replace(",", "").strip()))
    except ValueError:
        return None
    offer = condition_offer(a)
    if amount <= 0 or not offer or not offer["ok"]:
        return None
    amount = min(amount, 1_000_000)
    req, savings, capped = condition_request(offer["base"], a["subject"]["value"], a["rate"], amount)
    return {"amount": amount, "requested": req, "savings": savings, "capped": capped, "need": offer["need"]}


@app.get("/home/<pid>")
def result(pid):
    a = analyze(pid, parse_fix(request.args))
    if not a:
        abort(404)
    svg = chart.for_analysis(a) if a["comps"] else None
    cond = request.args.get("cond") if request.args.get("cond") in CONDITION else None
    probs = request.args.get("probs") in ("1", "0") and request.args.get("probs") == "1"
    answered = bool(cond) or request.args.get("probs") in ("1", "0")
    cv = condition_view(a, cond, request.args.get("probs")) if answered and a["status"] in ("ok", "borderline") else None
    if tier(a) == "longshot":
        cv = dict(cv or {"kind": "fair", "offer": condition_offer(a)}, buyable=True)
    repairs = repair_view(a, request.args.get("rep")) if probs and tier(a) == "longshot" else None
    return render_template("result.html", a=a, s=a["subject"], svg=svg, has_email=unlocked(), repairs=repairs,
                           just_saved=request.args.get("saved") == "1", cond=cond, probs=probs, answered=answered,
                           conditions=CONDITION, mailer_on=mailer.enabled(), cv=cv,
                           tier=tier(a), raise_risk=raise_risk(a), offer=condition_offer(a))


def _summary(a):
    """One line and a detail sentence for the report email."""
    if a["status"] == "flag":
        return (f"Recent sales suggest your value is high: you could save {a['low']:,.0f}-{a['high']:,.0f} dollars a year "
                f"if the board agrees.", f"Your county value is {a['pct'] * 100:.0f}% above what "
                f"{len(a['comps'])} similar homes sold for. Sales can't see your home's condition, so compare them with yours.")
    if a["status"] == "borderline":
        return ("Your value is a little above recent sales.", "Not by enough to be confident. Problems the county "
                "doesn't know about, like needed repairs, could make a complaint worth it.")
    if a["status"] == "ok":
        return ("Your value looks fair next to recent sales.", "A complaint based on these sales probably wouldn't help. "
                "If your home has problems the county doesn't know about, that can still be a case.")
    return ("Here's your Levy Lift check.", "See the full report for details.")


@app.post("/save/<pid>")
def save(pid):
    """The free check's email box, under the result: a copy of the report, a deadline reminder, value alerts."""
    email = request.form.get("email", "").strip()[:200]
    back = request.form.get("next", "")
    back = back if back.startswith("/home/") else url_for("result", pid=pid)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return redirect(back + ("&" if "?" in back else "?") + "bad=1#save")
    a = analyze(pid)
    area = a["county"]["name"] + ", " + a["state"]["code"] if a else ""
    wants = [k for k in ("report", "deadline", "alerts") if request.form.get(k)] or ["deadline"]
    for kind in wants:
        try:
            store.add_lead(email, pid, area, kind)
        except Exception:
            app.logger.exception("Couldn't save email for %s", pid)
    if "report" in wants and a and mailer.enabled():
        head, detail = _summary(a)
        link = C.BASE_URL + url_for("result", pid=pid)
        html = render_template("email_report.html", a=a, headline=head, detail=detail, link=link,
                               deadline="deadline" in wants)
        mailer.send(email, f"Your Levy Lift report: {a['label']}", html, f"{head}\n\n{detail}\n\nFull report: {link}")
    r = redirect(back + ("&" if "?" in back else "?") + "saved=1#save")
    r.set_cookie("ll_email", signer.dumps(email), max_age=365 * 86400, httponly=True, secure=not app.debug,
                 samesite="Lax")
    return r


@app.post("/unlock/<pid>")
def unlock(pid):  # the old email wall's form, in case a page from before is still open
    return save(pid)


@app.post("/checkout/<pid>")
def checkout(pid):
    fix = parse_fix(request.form)
    a = analyze(pid, fix)
    if not a or not a["state"]["open"]:
        abort(404)
    back = dict(fix)
    t = tier(a) if a["state"]["method"] == "sales" else ("strong" if a["status"] == "flag" else None)
    if request.form.get("mode") == "condition":
        # Checked again here: the sales call the value fair, and similar homes didn't sell far above it.
        if t != "longshot":
            abort(404)
        fix_s = condition_fix(fix)
        back.update({k: v for k, v in (("cond", request.form.get("cond", "")),
                                       ("probs", request.form.get("probs", ""))) if v})
    elif t in ("strong", "possible"):
        fix_s = fix_str(fix)
    else:
        abort(404)
    if C.DEMO_MODE:
        sid = "demo_" + secrets.token_hex(6)
        record_order(sid, pid, None, C.PRICE * 100, fix_s)
        return redirect(url_for("success", session_id=sid))
    stripe = stripe_client()
    check_price(stripe)
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{"price": C.STRIPE_PRICE_ID, "quantity": 1}],
            client_reference_id=pid,
            metadata={"pid": pid, "fix": fix_s},
            success_url=f"{C.BASE_URL}/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{C.BASE_URL}/home/{pid}" + (f"?{urlencode(back)}" if back else ""),
        )
    except Exception as e:  # a Stripe setup problem: show a clear page, and the reason in the logs
        reason = getattr(e, "user_message", None) or str(e)
        app.logger.error("Stripe checkout failed for %s: %s", pid, reason)
        return render_template("message.html", title="Checkout didn't open",
                               body="Nothing was charged. Please try again in a few minutes, or email "
                                    f"{C.CONTACT_EMAIL} and we'll sort it out."), 502
    return redirect(session.url, code=303)


@app.get("/success")
def success():
    # The session id opens the order, so it shouldn't sit in the address bar where ad tags read it: it's kept
    # in a cookie and the page drops it from the address (see success.html), so a refresh still works.
    sid = request.args.get("session_id", "") or request.cookies.get("ll_order", "")
    order = get_order(sid)
    if not order and sid.startswith("cs_") and C.STRIPE_SECRET_KEY:
        stripe = stripe_client()
        try:
            s = stripe.checkout.Session.retrieve(sid)
        except Exception:
            s = None
        if s is not None:
            _, pid, email, amount, fix, status = session_order(s)
            if status == "paid":
                order = record_order(sid, pid, email, amount, fix)
    if not order:
        return render_template("message.html", title="We couldn't confirm that payment",
                               body="If you were charged, reply to your Stripe receipt or email us and we'll "
                                    "send your packet."), 402
    token = signer.dumps({"sid": sid})
    view = order_view(order)
    form = (order_form(order) or {}) if view["state"]["code"] == "OH" or order_mode(order) else {}
    r = make_response(render_template("success.html", a=view, token=token, order=order, form=form,
                                      cmode=order_mode(order) == "condition",
                                      issues=condition.ISSUES, ai_photos=bool(condition.API_KEY),
                                      count_sale=store.first_view(sid),
                                      order_ref=hashlib.sha256(sid.encode()).hexdigest()[:20]))
    r.set_cookie("ll_order", sid, max_age=TOKEN_DAYS * 86400, httponly=True, secure=not app.debug,
                 samesite="Lax", path="/success")
    return r


@app.get("/packet/<token>")
def packet(token):
    try:
        data = signer.loads(token, max_age=TOKEN_DAYS * 86400)
    except (BadSignature, SignatureExpired):
        abort(404)
    order = get_order(data.get("sid", ""))
    pdf = ensure_packet(order)
    if not pdf:
        abort(404)
    name = re.sub(r"[^a-z0-9]+", "-", (order.get("label") or "packet").split(",")[0].lower()).strip("-")
    return send_file(BytesIO(pdf), mimetype="application/pdf", as_attachment=True,
                     download_name=f"levy-lift-{name}.pdf")


@app.route("/packet/<token>/dte1", methods=["GET", "POST"])
def dte1_form(token):
    """The official DTE 1, filled in. The owner's name, address and contact are optional (POSTed, never
    stored or put in a URL); without them those lines are left blank to fill in by hand."""
    try:
        data = signer.loads(token, max_age=TOKEN_DAYS * 86400)
    except (BadSignature, SignatureExpired):
        abort(404)
    order = get_order(data.get("sid", ""))
    fields = order_form(order) if order else None
    if not fields:
        abort(404)
    f = request.form
    pdf = dte1.fill(fields, f.get("name", "").strip()[:80], f.get("address", "").strip()[:120],
                    f.get("contact", "").strip()[:120])
    return send_file(BytesIO(pdf), mimetype="application/pdf", as_attachment=True,
                     download_name="DTE-1-complaint-filled.pdf")


def _paid_order(token):
    try:
        data = signer.loads(token, max_age=TOKEN_DAYS * 86400)
    except (BadSignature, SignatureExpired):
        abort(404)
    order = get_order(data.get("sid", ""))
    if not order:
        abort(404)
    return order


def condition_ask(order, fields, f):
    """The requested value for a condition order, from the repairs the owner entered:
    (fields, ask, None), or (None, None, a page saying what to fix or that it isn't worth filing)."""
    blank = [t for _, t, n, _ in condition._issues(f) if len(n) < 5]
    if blank:
        return None, None, (render_template("message.html", title="One thing to fix", back=True, private_page=True,
                                            body="Describe each problem you checked, like how old it is and what's "
                                                 "wrong. The board needs to know what each repair is for."), 400)
    repairs = condition.repair_total(f)
    if not repairs:
        return None, None, (render_template("message.html", title="One thing to fix", back=True, private_page=True,
                                            body="Check at least one problem and enter what it costs to fix. Your "
                                                 "requested value is worked out from those figures."), 400)
    req, savings, capped = condition_request(fields["_base"], fields["_value"], fields["_rate"], repairs)
    if not req:
        left = fields["_base"] - repairs
        start = (f"Similar homes sold for about ${fields['_base']:,.0f} in typical condition. Less "
                 if fields["_base"] != fields["_value"] else "Your county value less ")
        filing = "an appeal" if fields.get("_state") == "IL" else "a complaint"
        return None, None, render_template(
            "message.html", title="We'd skip filing this one", back=True, private_page=True,
            body=start + f"${repairs:,.0f} of repairs is about ${left:,.0f}, "
                 + ("still above" if left >= fields["_value"] else "only a little below")
                 + f" the county's value of ${fields['_value']:,.0f}, so {filing} would save little or nothing. "
                 f"We'd skip filing this year. Email {C.CONTACT_EMAIL} and we'll refund what you paid. If you "
                 f"left out a real repair, go back and add it.")
    if fields.get("_state") == "IL":
        fields = dict(fields, _requested=req, _repairs=repairs)
    else:
        fields = dte1.with_condition(fields, req, repairs, capped)
    ask = {"district": fields.get("_district") or "county auditor", "value": fields["_value"],
           "base": fields["_base"], "repairs": repairs, "requested": req, "capped": capped,
           "file_sales": fields.get("_file_sales", True), "state": fields.get("_state", "OH")}
    try:  # numbers only, for the guide; the owner's notes and photos are never kept
        store.update_form(order["session_id"], json.dumps(fields))
        order["form"] = json.dumps(fields)
    except Exception:
        app.logger.exception("Order %s: couldn't save the requested value", order["session_id"])
    return fields, ask, None


@app.post("/packet/<token>/kit")
def filing_kit(token):
    """Ohio: everything the owner files, as one PDF in order: the filled DTE 1, the evidence and (if they
    added one) the condition page. Owner details, answers and photos are used for this PDF only."""
    from pypdf import PdfReader, PdfWriter
    order = _paid_order(token)
    fields = order_form(order)
    evidence = ensure_packet(order)
    if not fields or not evidence:
        abort(404)
    f = request.form
    ask = None
    if fields.get("_mode") == "condition":
        # The requested value comes from the repairs the owner entered: work it out, or say it isn't worth filing.
        fields, ask, stop = condition_ask(order, fields, f)
        if stop:
            return stop
    answers = {k: f.get(k, "").strip() for k in ("q10", "q10_date", "q10_price", "q12_date", "q12_cost", "q13")}
    if f.get("q12") != "yes":
        answers["q12_date"] = answers["q12_cost"] = ""
    form_pdf = dte1.fill(fields, f.get("name", "").strip()[:80], f.get("address", "").strip()[:120],
                         f.get("contact", "").strip()[:120], answers)
    parts = [form_pdf, evidence] if not ask or ask["file_sales"] else [form_pdf]
    if ask or any(f.get(f"i_{k}") for k, _ in condition.ISSUES) or any(x.filename for x in request.files.getlist("photos")):
        cond, err = condition.from_request(f, request.files, order.get("label") or "Your home",
                                           fields.get("ParcelRow1", ""), ask)
        if err:
            return render_template("message.html", title="One thing to fix", body=err, back=True,
                                   private_page=True), 400
        parts.append(cond)
    w = PdfWriter()
    w.append(PdfReader(BytesIO(parts[0])), pages=(0, 2))  # the form; its third page is the state's instructions
    for p in parts[1:]:
        w.append(PdfReader(BytesIO(p)))
    w.set_need_appearances_writer(True)
    buf = BytesIO()
    w.write(buf)
    return send_file(BytesIO(buf.getvalue()), mimetype="application/pdf", as_attachment=True,
                     download_name="Levy-Lift-what-you-file.pdf")


@app.post("/packet/<token>/appeal")
def il_condition_kit(token):
    """Cook County condition orders: the condition page with the requested value, plus the sales evidence when it
    helps, as one PDF to upload with the appeal. Answers and photos are used for this PDF only."""
    from pypdf import PdfReader, PdfWriter
    order = _paid_order(token)
    fields = order_form(order)
    evidence = ensure_packet(order)
    if not fields or fields.get("_mode") != "condition" or not evidence:
        abort(404)
    fields, ask, stop = condition_ask(order, fields, request.form)
    if stop:
        return stop
    cond, err = condition.from_request(request.form, request.files, order.get("label") or "Your home",
                                       fields.get("ParcelRow1", ""), ask)
    if err:
        return render_template("message.html", title="One thing to fix", body=err, back=True,
                               private_page=True), 400
    w = PdfWriter()
    for p in ([evidence] if ask["file_sales"] else []) + [cond]:
        w.append(PdfReader(BytesIO(p)))
    buf = BytesIO()
    w.write(buf)
    return send_file(BytesIO(buf.getvalue()), mimetype="application/pdf", as_attachment=True,
                     download_name="Levy-Lift-your-appeal.pdf")


@app.get("/packet/<token>/guide")
def filing_guide(token):
    """Ohio: the owner's step-by-step guide and hearing script (kept, not filed)."""
    order = _paid_order(token)
    ensure_packet(order)
    if not order.get("guide"):  # older orders, and condition orders (their requested value comes later)
        a = order_view(order)
        if not a.get("subject"):
            abort(404)
        order["guide"] = build_ohio_guide(a, order_ref=order["session_id"][-8:]).getvalue()
    return send_file(BytesIO(order["guide"]), mimetype="application/pdf", as_attachment=True,
                     download_name="Levy-Lift-your-step-by-step-guide.pdf")


@app.post("/packet/<token>/condition/draft")
def condition_draft(token):
    """AI drafts of the photo descriptions (JSON), shown to the owner to edit. Nothing is stored."""
    try:
        data = signer.loads(token, max_age=TOKEN_DAYS * 86400)
    except (BadSignature, SignatureExpired):
        abort(404)
    order = get_order(data.get("sid", ""))
    if not order:
        abort(404)
    return jsonify(condition.draft(request.form, request.files, order.get("label") or "the home"))


@app.post("/packet/<token>/condition")
def condition_pdf(token):
    """Condition evidence (checklist + photos) as a PDF. Photos are processed in memory, never stored."""
    try:
        data = signer.loads(token, max_age=TOKEN_DAYS * 86400)
    except (BadSignature, SignatureExpired):
        abort(404)
    order = get_order(data.get("sid", ""))
    if not order:
        abort(404)
    if order.get("form"):  # Ohio orders keep their parcel number with the filled DTE 1
        parcel, label = json.loads(order["form"]).get("ParcelRow1", ""), order.get("label") or "Your home"
    else:
        from engine import parcel_number
        home = order_view(order)
        parcel = parcel_number(home["subject"]) if home.get("subject") else ""
        label = order.get("label") or home["label"]
    pdf, err = condition.from_request(request.form, request.files, label, parcel)
    if err:
        return render_template("message.html", title="Nothing to add yet", body=err, private_page=True), 400
    return send_file(BytesIO(pdf), mimetype="application/pdf", as_attachment=True,
                     download_name="condition-evidence.pdf")


@app.post("/stripe/webhook")
def stripe_webhook():
    if not C.STRIPE_WEBHOOK_SECRET:
        abort(404)
    import stripe
    try:
        event = stripe.Webhook.construct_event(request.data, request.headers.get("Stripe-Signature", ""),
                                               C.STRIPE_WEBHOOK_SECRET)
    except Exception:
        abort(400)
    if event["type"] == "checkout.session.completed":
        sid, pid, email, amount, fix, status = session_order(event["data"]["object"])
        if status == "paid":
            record_order(sid, pid, email, amount, fix)
    return "", 200


@app.post("/remind")
def remind():
    email = request.form.get("email", "").strip()
    back = request.form.get("next") or url_for("home")
    if not back.startswith("/"):
        back = url_for("home")
    if not EMAIL.match(email):
        flash("That email address doesn't look right. Check it and try again.", "error")
        return redirect(back)
    store.add_lead(email, request.form.get("pid"), request.form.get("area", "").strip()[:80],
                   request.form.get("kind", "reminder"))
    flash("You're on the list. We'll email you when new appraisal values come out.", "ok")
    return redirect(back + ("#signed-up" if "#" not in back else ""))


_price_ok = None


def price_matches():
    """Whether the Stripe price equals the site price (None when Stripe isn't set up). Checked once."""
    global _price_ok
    if _price_ok is None and C.STRIPE_SECRET_KEY and C.STRIPE_PRICE_ID:
        try:
            import stripe
            stripe.api_key = C.STRIPE_SECRET_KEY
            _price_ok = stripe.Price.retrieve(C.STRIPE_PRICE_ID).unit_amount == C.PRICE * 100
        except Exception as e:
            app.logger.error("Couldn't read the Stripe price: %s", e)
            return False
    return _price_ok


@app.get("/healthz")
def healthz():
    """The setup checklist, live: storage should be postgres, demo false, and Stripe set up with the right
    price. Shows no data or secrets."""
    info = {"storage": "postgres" if store.PG else ("misconfigured" if store.MISCONFIGURED else "sqlite"),
            "demo": C.DEMO_MODE, "stripe_configured": bool(C.STRIPE_SECRET_KEY and C.STRIPE_PRICE_ID),
            "webhook_configured": bool(C.STRIPE_WEBHOOK_SECRET), "price_matches": price_matches(),
            "ai_photos": bool(condition.API_KEY), "email_sending": mailer.enabled(),
            "stripe_mode": ("live" if "_live_" in C.STRIPE_SECRET_KEY[:8] else
                            "test" if "_test_" in C.STRIPE_SECRET_KEY[:8] else "none")}
    try:
        store.counts()
    except Exception as e:
        app.logger.error("Storage check failed: %s", e)
        info["storage"] = "error"
    info["ok"] = (info["storage"] == "postgres" and not info["demo"] and info["stripe_configured"]
                  and info["webhook_configured"] and info["price_matches"] is True)
    return jsonify(info), (200 if info["storage"] not in ("error", "misconfigured") else 500)


@app.get("/admin")
def admin():
    """The owner's lookup: find a buyer's order by email and copy a fresh packet link. Needs ADMIN_TOKEN."""
    if not C.ADMIN_TOKEN or not secrets.compare_digest(request.args.get("token", ""), C.ADMIN_TOKEN):
        abort(404)
    email = request.args.get("email", "").strip()
    orders = store.find_orders(email)
    for o in orders:
        o["link"] = C.BASE_URL + url_for("packet", token=signer.dumps({"sid": o["session_id"]}))
    return render_template("admin.html", orders=orders, email=email, token=request.args["token"],
                           counts=store.counts(), leads=store.recent_leads(50) if not email else [],
                           misses=store.recent_misses(100) if not email else [],
                           private_page=True)  # no ad pixel: the URL holds the token and buyer emails


@app.get("/illinois")
@app.get("/texas")
@app.get("/ohio")
@app.get("/illinois")
@app.get("/maryland")
def state_page():
    st = next(s for s in C.STATES.values() if s["slug"] == request.path.strip("/"))
    counties = [c for c in covered_counties() if c["state"] == st["code"]]
    return render_template("state.html", st=st, counties=counties)


def oh_counties():
    return [c for c in covered_counties() if c["state"] == "OH"]


def top_cities(slug, n=6):
    """The county's biggest cities in our data, for its guide page."""
    import data as datamod
    try:
        rows = [r for r in json.load(open(datamod.CITIES)) if r[0] == slug and r[1]]
    except (OSError, ValueError):
        return []
    return [r[1] for r in sorted(rows, key=lambda r: -r[2])[:n]]


def _nice_date(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d:%B} {d.day}, {d.year}"


@app.get("/favicon.ico")
def favicon():
    return app.send_static_file("favicon.ico")


@app.get("/apple-touch-icon.png")
def apple_touch_icon():
    return app.send_static_file("apple-touch-icon.png")


@app.get("/guides")
def guides_index():
    return render_template("guides_index.html", guides=guides.GUIDES, oh_counties=oh_counties(), oh=C.STATES["OH"])


@app.get("/guides/<slug>")
def guide_page(slug):
    g = guides.BY_SLUG.get(slug)
    if not g:
        abort(404)
    return render_template("guide_article.html", g=g, guides=guides.GUIDES, oh_counties=oh_counties(),
                           county_2026=guides.COUNTY_2026, updated=guides.UPDATED,
                           updated_nice=_nice_date(guides.UPDATED))


_city_stats = {}


def city_stats():
    """Per-city numbers for the Ohio city pages (written when the data loads; see data.write_city_stats)."""
    if "data" not in _city_stats:
        import data as datamod
        try:
            _city_stats["data"] = json.load(open(datamod.CITY_STATS))
        except (OSError, ValueError):
            _city_stats["data"] = {}
    return _city_stats["data"]


def city_pages():
    """(county config, city name, stats) for every Ohio city with a page."""
    out = []
    for county in oh_counties():
        for city, s in sorted(city_stats().get(county["slug"], {}).items(), key=lambda kv: -kv[1]["homes"]):
            out.append((county, city, s))
    return out


@app.get("/<slug>/why-did-my-value-go-up")
def value_up(slug):
    """County page for people whose value just went up: what happened, what it means, and whether it's right."""
    county = next((c for c in oh_counties() if c["guide"] == slug and c["slug"] in guides.VALUE_UP), None)
    if not county:
        abort(404)
    stats = city_stats().get(county["slug"], {})
    cities = sorted(((n, v) for n, v in stats.items() if v.get("sales", 0) >= 50),
                    key=lambda kv: -kv[1]["homes"])[:12]
    return render_template("value_up.html", county=county, st=C.STATES["OH"], v=guides.VALUE_UP[county["slug"]],
                           facts=guides.COUNTY_2026.get(county["slug"]), cities=cities)


@app.get("/<slug>/<city>")
def city_page(slug, city):
    county = next((c for c in oh_counties() if c["guide"] == slug), None)
    stats = city_stats().get(county["slug"], {}) if county else {}
    name = next((n for n in stats if city_slug(n) == city), None)
    if not name:
        abort(404)
    nearby = [n for n in sorted(stats, key=lambda n: -stats[n]["homes"]) if n != name][:8]
    sc = next((c for c in (story() or {}).get("cities", []) if c["county"] == county["slug"] and c["city"] == name), None)
    return render_template("city_oh.html", county=county, st=C.STATES["OH"], city=name, s=stats[name], sc=sc,
                           facts=guides.COUNTY_2026.get(county["slug"]), nearby=nearby)


_story = {}


def story():
    """The city ranking behind /reports (tools/make_story.py writes story.json)."""
    if "d" not in _story:
        try:
            _story["d"] = json.load(open(os.path.join(os.path.dirname(__file__), "story.json")))
        except Exception:
            _story["d"] = None
    return _story["d"]


@app.get("/reports/ohio-home-values-2026")
def report():
    d = story()
    if not d:
        abort(404)
    return render_template("report.html", d=d, st=C.STATES["OH"], counties=C.COUNTIES)


@app.template_filter("faq_item")
def faq_item(pair):
    q, ans = pair
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(ans))).strip()
    return {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": text}}


def cook_open_now(today=None):
    """Cook townships open at the Board of Review today, grouped by closing date: [(close_date, [names])]."""
    today = today or datetime.now().strftime("%Y-%m-%d")
    groups = {}
    for name, (opens, closes) in C.COOK_BOR_WINDOWS.items():
        if opens and opens <= today and (closes is None or today <= closes):
            groups.setdefault(closes, []).append(name)
    return sorted((k, sorted(v)) for k, v in groups.items() if k)


def nice_date(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.strftime('%B')} {d.day}, {d.year}"


@app.get("/about")
def about():
    return render_template("about.html")


@app.get("/<slug>")
def guide(slug):
    county = next((c for c in covered_counties() if c["guide"] == slug), None)
    if not county:
        abort(404)
    st = C.STATES[county["state"]]
    if st["code"] == "OH":
        return render_template("guide_oh.html", county=county, st=st, facts=guides.COUNTY_2026.get(county["slug"]),
                               cities=top_cities(county["slug"]), guides=guides.GUIDES, value_up=guides.VALUE_UP,
                               city_links=sorted(city_stats().get(county["slug"], {}),
                                                 key=lambda n: -city_stats()[county["slug"]][n]["homes"]))
    if st["code"] == "IL":
        return render_template("guide_il.html", county=county, st=st, open_now=cook_open_now(), nice_date=nice_date)
    if st["code"] == "MD":
        return render_template("guide_md.html", county=county, st=st)
    return render_template("guide.html", county=county, st=st)


@app.get("/terms")
def terms():
    return render_template("terms.html")


@app.get("/privacy")
def privacy():
    return render_template("privacy.html")


@app.get("/llms.txt")
def llms_txt():
    return app.send_static_file("llms.txt"), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.get("/robots.txt")
def robots():
    return Response(f"User-agent: *\nDisallow: /home/\nDisallow: /packet/\nDisallow: /success\nDisallow: /admin\n"
                    f"Sitemap: {C.BASE_URL}/sitemap.xml\n", mimetype="text/plain")


@app.get("/sitemap.xml")
def sitemap():
    urls = (["/", "/about", "/ohio", "/texas", "/guides", "/reports/ohio-home-values-2026"] + [f"/guides/{g['slug']}" for g in guides.GUIDES]
            + [f"/{st['slug']}" for st, _ in by_state() if st["slug"] not in ("ohio", "texas")]
            + [f"/{c['guide']}" for c in covered_counties()]
            + [f"/{c['guide']}/{city_slug(n)}" for c, n, _ in city_pages()]
            + [f"/{c['guide']}/why-did-my-value-go-up" for c in oh_counties() if c["slug"] in guides.VALUE_UP]
            + ["/terms", "/privacy"])
    body = "".join(f"<url><loc>{C.BASE_URL}{u}</loc><lastmod>{C.SITE_UPDATED}</lastmod></url>" for u in urls)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset '
                    f'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>',
                    mimetype="application/xml")


@app.errorhandler(404)
def not_found(_):
    return render_template("message.html", title="We couldn't find that page",
                           body="Check the link, or start over with your address."), 404


@app.errorhandler(503)
def unavailable(_):
    return render_template("message.html", title="Checkout isn't open yet",
                           body="Payments aren't set up on this site yet. Go back to your result and leave your "
                                "email, and we'll let you know when packets are available."), 503


if __name__ == "__main__":
    app.run(debug=True)
