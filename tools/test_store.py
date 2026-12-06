"""End-to-end check of orders, packets and signups, against SQLite or Postgres (set DATABASE_URL).
Builds a small fake database, buys a packet in demo mode, then changes the home's data and checks the
customer still downloads the exact same PDF. Exits non-zero on any failure."""
import os, re, sys, tempfile
from io import BytesIO

work = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(work, "test.db")
os.environ["DEMO_MODE"] = "1"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["META_PIXEL_ID"] = "123"
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_test"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "levylift"))
import config  # noqa: E402
import data  # noqa: E402

config.STATES["TX"]["open"] = True  # the sample homes are Texas, whose packets are off until April
data.sample()
data.write_cities()
import engine, store  # noqa: E402
from app import app  # noqa: E402

print("storage backend:", store.counts()["backend"])
cl = app.test_client()
c = data.connect()
pid = next(r["id"] for r in c.execute("select id from homes limit 3000") if engine.analyze(r["id"])["status"] == "flag")


def expect(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


r = cl.post(f"/checkout/{pid}")
expect(r.status_code == 302 and "/success" in r.headers["Location"], "demo checkout redirects to success")
sid = re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1)
order = store.get_order(sid)
expect(order and order["pid"] == pid, "order saved")
expect(order.get("packet") and order["packet"][:4] == b"%PDF", "packet PDF saved with the order")

h = cl.get(f"/success?session_id={sid}").data.decode()
expect("'Purchase'" in h, "first success view counts the sale for ads")
expect("'Purchase'" not in cl.get(f"/success?session_id={sid}").data.decode(), "a revisit doesn't count it again")
expect("gtag('event', 'purchase'" in h, "Google tag counts the purchase")
expect("googletagmanager.com" in h and f"eventID: '{sid}'" not in h and f"transaction_id: '{sid}'" not in h, "ads never get the session id")
expect("history.replaceState" in h, "the success page drops the session id from the address")
rc = cl.get("/success")
expect(rc.status_code == 200 and "/packet/" in rc.data.decode(), "a refresh without the session id still opens the order (cookie)")
expect("googletagmanager.com" not in cl.get("/admin?token=test-admin-token").data.decode(), "no Google tag on admin")
tok = re.search(r'/packet/([^"]+)"', h).group(1)
first = cl.get(f"/packet/{tok}")
expect(first.status_code == 200 and first.data == order["packet"], "download serves the saved packet")

# A data rebuild changes the home so much it would no longer qualify; the paid packet must not change.
c.execute("update homes set value = value * 0.5 where id=?", (pid,))
c.commit()
expect(engine.analyze(pid)["status"] != "flag", "home no longer flags after the data change")
again = cl.get(f"/packet/{tok}")
expect(again.status_code == 200 and again.data == first.data, "customer still gets the same packet")

# The home disappears from the data entirely: the paid customer's pages must still work.
c.execute("delete from homes where id=?", (pid,))
c.commit()
r = cl.get(f"/success?session_id={sid}")
expect(r.status_code == 200 and "/packet/" in r.data.decode(), "success page works after the home leaves the data")
expect(cl.get(f"/packet/{tok}").data == first.data, "packet still downloads after the home leaves the data")

store.add_order(sid, pid, "x@y.com", 4900)  # repeat delivery of the same Stripe event
expect(store.counts()["orders"] == 1, "a repeated order is stored once")

r = cl.post("/remind", data={"email": "test@example.com", "kind": "waitlist", "area": "Clark County OH", "next": "/ohio"})
expect(r.status_code == 302 and store.counts()["leads"] == 1, "email signup saved")
r = cl.get("/healthz")
expect(r.status_code == 200 and r.json["storage"] == store.counts()["backend"], "health check reports the backend")
expect(r.json["demo"] is True and r.json["ok"] is False and r.json["stripe_configured"] is False,
       "health check flags demo mode and missing Stripe as not ready")
expect(cl.get("/admin").status_code == 404 and cl.get("/admin?token=wrong").status_code == 404,
       "order lookup is hidden without the admin token")
email = order["email"] or ""
r = cl.get("/admin?token=test-admin-token&email=" + email)
links = re.findall(r'href="[^"]*(/packet/[^"]+)"', r.data.decode())
expect(r.status_code == 200 and links, "order lookup finds the order and makes a packet link")
expect("fbq" not in r.data.decode(), "no ad pixel on the order lookup page")
expect(cl.get(links[0].replace("&amp;", "&")).data == first.data, "the resend link downloads the same packet")
from app import app as _a, order_view  # noqa: E402
with _a.app_context():
    v = order_view({"pid": "hamilton-oh-0123456789", "session_id": "x", "label": "1 Main St"})
expect(v["state"]["code"] == "OH" and v["county"]["name"].startswith("Hamilton"), "a missing Ohio home keeps Ohio steps")
h = cl.get("/check", query_string={"q": "99999 Nowhere Ln, Plano, TX 75024"}).data.decode()
expect("find that address" in h and "don.t cover" not in h, "a miss in a covered city isn't called uncovered")
h = cl.get("/check", query_string={"q": "99999 Nowhere Ln, Plano, OH 45506"}).data.decode()
expect("don't cover" in h, "a same-named city elsewhere (by ZIP) is still called uncovered")
try:  # Stripe's own objects (not plain dicts in stripe-python 13+) must parse
    import stripe
    from app import session_order
    so = stripe.StripeObject.construct_from({"id": "cs_test_1", "client_reference_id": pid, "amount_total": 4900,
                                             "payment_status": "paid", "metadata": {"fix": ""},
                                             "customer_details": {"email": "a@b.co"}}, "k")
    expect(session_order(so) == ("cs_test_1", pid, "a@b.co", 4900, "", "paid"), "reads a Stripe checkout session")
    import hashlib, hmac, json, time
    body = json.dumps({"id": "evt_1", "object": "event", "type": "checkout.session.completed", "data": {"object": {
        "id": "cs_test_hook", "object": "checkout.session", "client_reference_id": pid, "amount_total": 4900,
        "payment_status": "paid", "metadata": {"fix": ""}, "customer_details": {"email": "hook@b.co"}}}})
    t = str(int(time.time()))
    sig = hmac.new(b"whsec_test", f"{t}.{body}".encode(), hashlib.sha256).hexdigest()
    r = cl.post("/stripe/webhook", data=body, headers={"Stripe-Signature": f"t={t},v1={sig}",
                                                       "Content-Type": "application/json"})
    o = store.get_order("cs_test_hook")
    expect(r.status_code == 200 and o and o["email"] == "hook@b.co", "signed webhook records the order")
    expect(cl.post("/stripe/webhook", data=body, headers={"Stripe-Signature": "t=1,v1=bad"}).status_code == 400,
           "unsigned webhook is refused")
except ImportError:
    print("skip: stripe not installed")
import dte1  # noqa: E402
from pypdf import PdfReader  # noqa: E402
oh = {"subject": {"acct": "037-0002-0504-00", "value": 240000, "psf": 150, "sqft": 1600, "year": 1950},
      "comps": [{}] * 8, "label": "1 Test St, Cincinnati", "county": config.COUNTIES["hamilton-oh"],
      "basis": "sales", "median_psf": 122, "target": 195200}
got = PdfReader(BytesIO(dte1.fill(dte1.fields_for(oh), "Pat Owner", "1 Test St, Cincinnati, OH 45227"))).get_fields()
expect(got["ColumnARow1"].get("/V") == "$195,200" and got["ColumnCRow1"].get("/V") == "-$44,800"
       and got["NameRow1"].get("/V") == "Pat Owner" and got["Complaint"].get("/V") == "/Original",
       "DTE 1 fills in values, change, owner and original complaint")
expect(cl.post(f"/packet/{tok}/dte1").status_code == 404, "no DTE 1 for a Texas order")
expect(cl.post("/packet/bad-token/dte1").status_code == 404, "DTE 1 needs a valid packet link")
import json  # noqa: E402
from app import signer  # noqa: E402
store.add_order("cs_test_oh", "hamilton-oh-0370002050400", "oh@b.co", 4900)
import condition as _cond  # noqa: E402
store.save_packet("cs_test_oh", _cond.build("1 Test St", "", [("roof", "Roof", "", 0)], []), "1 Test St, Cincinnati",
                  json.dumps(dte1.fields_for(oh)))
otok = signer.dumps({"sid": "cs_test_oh"})
h = cl.get("/success?session_id=cs_test_oh").data.decode()
expect("Download what you file" in h and "step-by-step guide" in h, "Ohio order page offers the kit and the guide")
r = cl.post(f"/packet/{otok}/dte1", data={"name": "Pat Owner", "contact": "pat@example.com"})
expect(r.status_code == 200 and r.data[:4] == b"%PDF"
       and PdfReader(BytesIO(r.data)).get_fields()["NameRow1"].get("/V") == "Pat Owner",
       "Ohio order downloads its filled DTE 1 with the owner's name")
from PIL import Image  # noqa: E402
img = BytesIO()
Image.new("RGB", (1200, 900), (150, 120, 90)).save(img, "JPEG")
img.seek(0)
r = cl.post(f"/packet/{otok}/condition", data={"i_roof": "1", "n_roof": "Original 1998 roof, leaks", "c_roof": "14,500",
                                             "photos": [(img, "roof.jpg")], "caption": "Curled shingles",
                                             "summary": "Old roof.", "ai_used": "1"},
            content_type="multipart/form-data")
expect(r.status_code == 200 and r.data[:4] == b"%PDF", "condition page builds from checklist and a photo")
r = cl.post(f"/packet/{otok}/condition", data={"photos": [(BytesIO(b"not an image"), "x.heic")]},
            content_type="multipart/form-data")
expect(r.status_code == 400 and b"read 1 of your photos" in r.data, "unreadable photos are reported, not ignored")
img = BytesIO()
Image.new("RGB", (800, 600), (90, 90, 90)).save(img, "JPEG")
img.seek(0)
r = cl.post(f"/packet/{otok}/condition/draft", data={"photos": [(img, "a.jpg")]}, content_type="multipart/form-data")
expect(r.status_code == 200 and r.json.get("unreadable") == 0, "AI draft endpoint answers (no key: no captions)")
expect(cl.post(f"/packet/{otok}/condition", data={}).status_code == 400, "empty condition form asks for something")
from engine import parcel_number  # noqa: E402
expect(parcel_number({"acct": "0370002050400", "county": "hamilton-oh"}) == "037-0002-0504-00"
       and parcel_number({"acct": "0390A06034000", "county": "hamilton-oh"}) == "039-0A06-0340-00"
       and parcel_number({"acct": "13812015", "county": "cuyahoga-oh"}) == "138-12-015"
       and parcel_number({"acct": "x-y-z", "county": "delaware-oh"}) == "", "parcel numbers in county format")
from pypdf import PdfReader as _R  # noqa: E402
img = BytesIO(); Image.new("RGB", (900, 700), (100, 80, 60)).save(img, "JPEG"); img.seek(0)
r = cl.post(f"/packet/{otok}/kit", data={"name": "Pat Owner", "address": "1 Test St, Cincinnati, OH 45227",
                                       "q10": "no", "q12": "no", "q13": "no", "i_roof": "1", "n_roof": "Original 1998 roof, leaks",
                                       "photos": [(img, "r.jpg")]}, content_type="multipart/form-data")
kit = _R(BytesIO(r.data)) if r.status_code == 200 else None
expect(kit and len(kit.pages) >= 4 and kit.get_fields()["NameRow1"].get("/V") == "Pat Owner"
       and kit.get_fields()["10 Was property sold within the last three years"].get("/V") == "/No",
       "kit = filled form + evidence + condition page, with the owner's answers")
cl2 = app.test_client()
flagged = next(r["id"] for r in c.execute("select id from homes limit 3000") if engine.analyze(r["id"])["status"] == "flag")
h = cl2.get(f"/home/{flagged}").data.decode()
fa = engine.analyze(flagged)
expect(f"${fa['low']:,.0f}" in h and "Get my packet" in h and "Show my savings" not in h,
       "free check shows the full result right away: no email wall")
expect(("Email me my report" in h and "Remind me before the" in h) if fa["state"]["code"] == "OH" else "Keep me posted" in h,
       "the email box offers the report and a deadline reminder (Ohio) or value alerts")
if fa["basis"] == "sales":
    expect("Two quick questions" in h, "flagged sales cases ask the two condition questions")
    hu = cl2.get(f"/home/{flagged}?cond=updated&probs=0").data.decode()
    hd = cl2.get(f"/home/{flagged}?cond=dated&probs=1").data.decode()
    expect("Be careful with this one" in hu and "That helps your case" in hd, "condition answers change the advice")
r = cl2.post(f"/save/{flagged}", data={"email": "nope", "next": f"/home/{flagged}"})
expect(r.status_code == 302 and "bad=1" in r.headers["Location"], "a bad email is sent back with a message")
r = cl2.post(f"/save/{flagged}", data={"email": "save@example.com", "report": "1", "deadline": "1",
                                       "next": f"/home/{flagged}"})
expect(r.status_code == 302 and "saved=1" in r.headers["Location"], "email saves")
h = cl2.get(f"/home/{flagged}?saved=1").data.decode()
expect("'Lead'" in h and "generate_lead" not in h or "'Lead'" in h, "after saving: the ad Lead event")
kinds = {l["kind"] for l in store.recent_leads(50) if l["email"] == "save@example.com"}
expect(kinds == {"report", "deadline"}, f"each choice is saved as its own lead kind ({kinds})")
oh_flag = next((r["id"] for r in c.execute("select id from homes where county like '%-oh' limit 3000")
                if engine.analyze(r["id"])["status"] == "flag"), None)
if oh_flag:
    h = cl2.get(f"/home/{oh_flag}").data.decode()
    expect("Email me my report" in h and "Remind me before the" in h, "Ohio: report copy and deadline reminder offered")
r = cl2.post(f"/unlock/{flagged}", data={"email": "old@example.com", "next": f"/home/{flagged}"})
expect(r.status_code == 302 and "saved=1" in r.headers["Location"], "an old email-wall form still works")
import guides
for g in guides.GUIDES:
    r = cl.get(f"/guides/{g['slug']}")
    expect(r.status_code == 200 and g["title"].split(":")[0] in r.data.decode() and "application/ld+json" in r.data.decode(),
           f"guide renders: {g['slug']}")
expect(cl.get("/guides").status_code == 200 and cl.get("/guides/nope").status_code == 404, "guides index, unknown guide 404")
sm = cl.get("/sitemap.xml").data.decode()
expect("/guides/how-to-fill-out-dte-1" in sm and "/guides<" in sm, "sitemap lists the guides")
expect('rel="canonical"' in cl.get("/").data.decode(), "pages carry a canonical link")
expect(cl.get("/favicon.ico").status_code == 200 and cl.get("/apple-touch-icon.png").status_code == 200
       and "favicon-96.png" in cl.get("/").data.decode(), "site icon served as .ico and PNG for Google and phones")

# A county whose data is a year behind: show last year's value, ask for this year's, no buy box until then.
import config as _C  # noqa: E402
_C.COUNTIES["franklin-oh"]["bulk_year"] = 2025

# Condition packets: Ohio homes the sales call fair or borderline, whose owners report big problems.
psfs = [195, 197, 198, 199, 200, 200, 201, 202, 203, 205]
rows = [data.home_row(f"C{i}", f"{100 + i} Comp St", "Columbus", "TEST01", 1500, 1990, 280000, cls="RANCH",
                      sale_price=p * 1500, sale_date=f"2025-0{1 + i % 9}-15", sale_adj=p * 1500)
        for i, p in enumerate(psfs)]
rows += [data.home_row("OKAY", "1 Okay St", "Columbus", "TEST01", 1500, 1990, 280000, cls="RANCH"),
         data.home_row("FAR", "2 Far St", "Columbus", "TEST01", 1500, 1990, 220000, cls="RANCH"),
         data.home_row("BORDER", "3 Border St", "Columbus", "TEST01", 1500, 1990, 320000, cls="RANCH"),
         data.home_row("FLAG", "4 Flag St", "Columbus", "TEST01", 1500, 1990, 345000, cls="RANCH")]
data.save_homes("franklin-oh", rows)
ok_id, far_id, bd_id, fl_id = "franklin-oh-OKAY", "franklin-oh-FAR", "franklin-oh-BORDER", "franklin-oh-FLAG"
h = app.test_client().get(f"/home/{fl_id}").data.decode()
expect("Enter your 2026 value" in h and "2025 market value" in h and "Get my" not in h,
       f"stale county: asks for the 2026 value, no buy box ({'Enter your 2026 value' in h}, {'2025 market value' in h}, {'Get my' in h})")
h = app.test_client().get(f"/home/{fl_id}?value=345000").data.decode()
expect("Enter your 2026 value" not in h and "Get my packet" in h, "stale county: buy box once the 2026 value is entered")
expect(app.test_client().post(f"/checkout/{fl_id}").status_code == 404, "stale county: no checkout on last year's value")
_C.COUNTIES["franklin-oh"]["bulk_year"] = 2026  # the rest of these tests use current values
st_ = {k: engine.analyze(k)["status"] for k in (ok_id, far_id, bd_id, fl_id)}
expect(st_ == {ok_id: "ok", far_id: "ok", bd_id: "borderline", fl_id: "flag"}, f"Ohio test homes ({st_})")
o = engine.condition_offer(engine.analyze(ok_id))
expect(o and o["base"] == 300000 and o["need"] == 29000 and o["ok"], f"break-even repairs worked out ({o})")
expect(not engine.raise_risk(engine.analyze(far_id)), "sales above the value alone no longer block a sale")
from app import tier  # noqa: E402
expect([tier(engine.analyze(k)) for k in (fl_id, bd_id, ok_id, far_id)] == ["strong", "possible", "longshot", "longshot"], "buy tiers")
expect(engine.condition_offer(engine.analyze(fl_id)) is None, "flagged homes keep the usual packet")
cl3 = app.test_client()
h = cl3.get(f"/home/{ok_id}?cond=dated&probs=1").data.decode()
expect("Get my condition packet" in h and "$29,000" in h and "Long shot" not in h, "big problems: condition packet offered with its break-even")
h = cl3.get(f"/home/{ok_id}").data.decode()
expect("Get my condition packet" in h, "everyone can buy: a fair home gets the long-shot packet without answering")
h = cl3.get(f"/home/{far_id}?cond=dated&probs=1").data.decode()
expect("Get my condition packet" in h and "more than your county value" in h, "sales well above: can buy, with the numbers shown")
h = cl3.get(f"/home/{bd_id}").data.decode()
expect("Possible case" not in h and "Get my packet" in h, "borderline: the sales packet, no label")
h = cl3.get(f"/home/{fl_id}").data.decode()
expect("Best odds" in h and "board doesn't lower your value" in h, "flagged: best odds, refund if denied")
expect(cl3.post(f"/checkout/{far_id}").status_code == 404, "no sales packet where the sales say fair")
expect(cl3.post(f"/checkout/{ok_id}").status_code == 404, "a fair home gets the condition packet, not the sales one")
expect(cl3.post(f"/checkout/{fl_id}", data={"mode": "condition", "probs": "1"}).status_code == 404, "flagged homes buy the usual packet")
r = cl3.post(f"/checkout/{ok_id}", data={"mode": "condition", "probs": "1", "cond": "dated"})
expect(r.status_code == 302 and "/success" in r.headers["Location"], "condition checkout goes through")
csid = re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1)
co = store.get_order(csid)
from app import order_mode  # noqa: E402
expect(order_mode(co) == "condition" and order_mode({"fix": "sqft=1500;value=270000"}) == "", "order remembers it's a condition packet")
cf = json.loads(co["form"])
expect(co["packet"][:4] == b"%PDF" and cf["_mode"] == "condition" and "ColumnARow1" not in cf and not co.get("guide"),
       "condition order: sales evidence saved, requested value left for the repairs")
h = cl3.get(f"/success?session_id={csid}").data.decode()
expect("Your home's problems" in h and "This is your case" in h and "condition_packet" in h, "condition order page asks for the problems")
ctok = re.search(r'/packet/([^"/]+)/kit', h).group(1)
base_form = {"name": "Pat Owner", "q10": "no", "q12": "no", "q13": "no"}
r = cl3.post(f"/packet/{ctok}/kit", data=dict(base_form, i_roof="1", n_roof="old and leaking"), content_type="multipart/form-data")
expect(r.status_code == 400 and b"costs to fix" in r.data, "condition kit needs at least one repair cost")
r = cl3.post(f"/packet/{ctok}/kit", data=dict(base_form, i_roof="1", n_roof="22 years old, leaking", c_roof="10,000"), content_type="multipart/form-data")
expect(r.status_code == 200 and b"skip filing" in r.data and b"refund" in r.data, "small repairs: we say skip it, with the refund")
img = BytesIO(); Image.new("RGB", (900, 700), (100, 80, 60)).save(img, "JPEG"); img.seek(0)
r = cl3.post(f"/packet/{ctok}/kit", data=dict(base_form, i_roof="1", n_roof="22 years old, leaking", c_roof="14,000", i_water="1", n_water="water in basement", c_water="46000",
                                             photos=[(img, "w.jpg")]), content_type="multipart/form-data")
kit = _R(BytesIO(r.data)) if r.status_code == 200 else None
kf = kit.get_fields() if kit else {}
expect(kit and kf["ColumnARow1"].get("/V") == "$240,000" and kf["ColumnCRow1"].get("/V") == "-$40,000"
       and "reduction, $40,000" in kf[dte1.BOX9].get("/V", ""), "condition kit: requested value = sales value less repairs")
text = " ".join(p.extract_text() for p in kit.pages)
expect("I request that the" in text and "$240,000" in text and "Comparable sales" not in text and "$300,000" not in text,
       "sales above the county value: the filing argues the repairs alone, without the sales")
g = cl3.get(f"/packet/{ctok}/guide")
gtext = " ".join(p.extract_text() for p in _R(BytesIO(g.data)).pages)
expect(g.status_code == 200 and "$240,000" in gtext and "condition rating" in gtext and "full cost of the repairs" in gtext,
       "guide quotes the requested value and prepares the owner for the sales question")
r = cl3.post(f"/packet/{ctok}/kit", data=dict(base_form, i_structure="1", n_structure="foundation failing", c_structure="400000"), content_type="multipart/form-data")
expect(r.status_code == 200 and _R(BytesIO(r.data)).get_fields()["ColumnARow1"].get("/V") == "$168,000",
       "a huge repair bill is held to 40% off the county value")
r = cl3.post(f"/checkout/{bd_id}")
expect(r.status_code == 302, "borderline buys the sales packet")
bo = store.get_order(re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1))
expect(order_mode(bo) == "" and json.loads(bo["form"]).get("ColumnARow1") == "$300,000", "borderline: sales packet asks for the sales value")
try:
    import hashlib as _h, hmac as _hm, time as _t
    body = json.dumps({"id": "evt_c", "object": "event", "type": "checkout.session.completed", "data": {"object": {
        "id": "cs_test_cond", "object": "checkout.session", "client_reference_id": ok_id, "amount_total": 4900,
        "payment_status": "paid", "metadata": {"fix": "mode=condition"}, "customer_details": {"email": "c@b.co"}}}})
    ts = str(int(_t.time()))
    sig = _hm.new(b"whsec_test", f"{ts}.{body}".encode(), _h.sha256).hexdigest()
    cl3.post("/stripe/webhook", data=body, headers={"Stripe-Signature": f"t={ts},v1={sig}", "Content-Type": "application/json"})
    wo = store.get_order("cs_test_cond")
    expect(wo and order_mode(wo) == "condition" and json.loads(wo["form"])["_mode"] == "condition",
           "a condition order through Stripe's webhook keeps its mode")
except ImportError:
    print("skip: stripe not installed")
r = cl3.post(f"/checkout/{fl_id}")
expect(r.status_code == 302, "flagged Ohio home still buys the usual packet")
fo = store.get_order(re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1))
expect(order_mode(fo) == "" and json.loads(fo["form"]).get("ColumnARow1") and fo.get("guide"), "usual packet unchanged")

# Unknown cases can buy; only a likely raise (the owner paid more than the value) can't.
data.save_homes("fairfield-oh", [
    data.home_row("LONE", "9 Lonely Rd", "Lancaster", "NOSALES", 1500, 1990, 200000, cls="RANCH"),
    data.home_row("PAID", "8 Paid More Ln", "Lancaster", "NOSALES", 1500, 1990, 200000, cls="RANCH",
                  sale_price=260000, sale_date="2025-06-01", sale_adj=260000)])
lone, paid = engine.analyze("fairfield-oh-LONE"), engine.analyze("fairfield-oh-PAID")
expect(lone["status"] == "few" and tier(lone) == "longshot" and engine.condition_offer(lone)["base"] == 200000,
       f"too few sales: can buy, starting from the county value ({lone['status']}, {tier(lone)})")
expect(engine.raise_risk(paid) and tier(paid) is None, f"owner paid more: don't file ({paid.get('risk')}, {tier(paid)})")
h = cl3.get("/home/fairfield-oh-LONE").data.decode()
expect("Get my condition packet" in h and "worked out from the repairs" in h, "few-sales page shows the condition packet")
expect(cl3.post("/checkout/fairfield-oh-PAID", data={"mode": "condition"}).status_code == 404, "server refuses where the owner paid more")
r = cl3.post("/checkout/fairfield-oh-LONE", data={"mode": "condition"})
ltok = re.search(r'/packet/([^"/]+)/kit', cl3.get(r.headers["Location"]).data.decode()).group(1)
r = cl3.post(f"/packet/{ltok}/kit", data=dict(base_form, i_roof="1", n_roof="old and leaking", c_roof="25000"), content_type="multipart/form-data")
expect(r.status_code == 200 and _R(BytesIO(r.data)).get_fields()["ColumnARow1"].get("/V") == "$175,000",
       "few-sales kit: county value less repairs")
expect(cl3.get(f"/packet/{ltok}/guide").status_code == 200, "few-sales guide builds")

# Searches we can't match are saved (with where the visitor came from) and emailed to the owner.
import mailer as _mailer  # noqa: E402
sent = []
_mailer.enabled, _mailer.send = (lambda: True), (lambda to, subj, html, text: sent.append((to, subj, text)))
cl4 = app.test_client()
cl4.get("/?utm_source=google&utm_campaign=ohio&gclid=abc123")
r = cl4.get("/check?q=" + "123 Nowhere Rd, Springfield, OH 45501")
import time as _time; _time.sleep(0.3)
m = store.recent_misses(5)
expect(r.status_code == 404 and m and m[0]["query"] == "123 Nowhere Rd, Springfield, OH 45501" and "utm_source=google" in m[0]["source"]
       and "abc123" not in m[0]["source"], f"missed search saved with its ad source ({m[:1]})")
expect(sent and "Nowhere Rd" in sent[-1][1] and "utm_campaign=ohio" in sent[-1][2], "owner emailed about the miss")
n = len(sent); cl4.get("/check?q=abc"); _time.sleep(0.2)
expect(len(sent) == n, "very short searches aren't alerts")
expect(b"123 Nowhere Rd" in cl4.get("/admin?token=test-admin-token").data, "admin page lists missed searches")

# Ad landing pages: address first, one per target city, kept out of search engines.
cl5 = app.test_client()
h = cl5.get("/start/garfield-heights").data.decode()
expect("Garfield Heights homeowners" in h and 'id="q"' in h and "autofocus" in h and 'content="noindex"' in h,
       "city landing page: address box first, noindex")
r = cl5.get("/start/nowhere-town?utm_source=meta")
expect(r.status_code == 302 and "/start" in r.headers["Location"] and "utm_source=meta" in r.headers["Location"],
       "unknown city falls back to the plain landing page, keeping the ad tags")
expect(cl5.get("/start").status_code == 200, "plain landing page")

# Ohio city pages: built from per-city numbers written when the data loads.
data.write_cities(); data.write_city_stats(min_homes=5, min_sales=5)
import app as _appmod  # noqa: E402
_appmod._city_stats.clear(); _appmod._covered["at"] = 0
gslug = _C.COUNTIES["franklin-oh"]["guide"]
r = cl5.get(f"/{gslug}/columbus")
h = r.data.decode()
expect(r.status_code == 200 and "Columbus property tax appeal" in h and "single-family homes" in h and 'id="q"' in h,
       f"city page renders ({r.status_code})")
expect(f"/{gslug}/columbus" in cl5.get("/sitemap.xml").data.decode(), "city page in the sitemap")
expect(f"/{gslug}/columbus" in cl5.get(f"/{gslug}").data.decode(), "county guide links to its cities")
expect(cl5.get(f"/{gslug}/atlantis").status_code == 404, "unknown city: 404")

# A checked problem needs a description, for both packet kinds.
r = cl3.post(f"/packet/{ctok}/kit", data=dict(base_form, i_roof="1", c_roof="60000"), content_type="multipart/form-data")
expect(r.status_code == 400 and b"Describe each problem" in r.data, "condition kit: checked box with no description is refused")


# New Jersey: Chapter 123 against a fake town (Belleville, average ratio 50%, range 42.5%-57.5%).
import random as _r  # noqa: E402
import nj, nj_packet  # noqa: E402
_r.seed(3)
c.execute("insert or replace into districts values('0701','essex-nj','Belleville',50,42.5,57.5,0.04,0,0)")
c.execute("insert or replace into districts values('0714','essex-nj','Newark',35.83,30.46,41.2,0.035,0,0)")
ins = f"insert or replace into homes values({','.join('?' * (len(data.HOME_COLS) + 2))})"
def njhome(acct, value, price=None, sqft=0, d="0701", n=1):
    h = data.home_row(acct, f"{n} Test Ave", "Belleville" if d == "0701" else "Newark", d, sqft, 1950, value, "1fam", 0,
                      5000, value, 0, "", d, price, "2026-05-01" if price else None, price, 0.04, value * 0.3,
                      f"{n}|7||50X100|2SF")
    c.execute(ins, (f"essex-nj-{acct}", "essex-nj") + tuple(h[k] for k in data.HOME_COLS))
    return f"essex-nj-{acct}"
for i in range(12):   # homes assessed ~200k that sold ~480k: ratio ~42%, mid-range
    njhome(f"mid{i}", 200000 + i * 2000, 480000 + _r.randint(-20000, 20000), 1500, n=100 + i)
for i in range(12):   # homes assessed ~400k that sold ~560k: ratio ~71%, over the upper limit
    njhome(f"hi{i}", 400000 + i * 3000, 560000 + _r.randint(-15000, 15000), 1700, n=200 + i)
for i in range(12):   # homes assessed ~100k that sold ~400k: ratio 25%, far under the lower limit
    njhome(f"lo{i}", 100000 + i * 1000, 400000 + _r.randint(-10000, 10000), 1300, n=300 + i)
flag_pid, mid_pid, low_pid = njhome("subj1", 410000, n=1), njhome("subj2", 205000, n=2), njhome("subj3", 104000, n=3)
reval_pid = njhome("subj4", 150000, d="0714", n=4)
c.commit()
a = engine.analyze(flag_pid)
expect(a["status"] == "flag" and a["case"] == "assess" and a["file"], "NJ: homes assessed like this one sold for far less: green check")
expect(abs(a["target"] - round(a["market"] * 0.5, -2)) <= 100, "NJ: requested assessment = market value x the town's average ratio")
expect(a["high"] == round((410000 - a["target"]) * 0.04, -1), "NJ: savings use the town's tax rate on the assessment")
m = engine.analyze(mid_pid)
expect(m["status"] == "ok" and not m["file"] and not m["raise"], "NJ: inside the common level range: no green check, packet says don't file")
lo = engine.analyze(low_pid)
expect(lo["raise"] and engine.raise_risk(lo), "NJ: far under the lower limit: raise risk")
from app import tier as _tier  # noqa: E402
expect(_tier(a) == "strong" and _tier(m) == "possible" and _tier(lo) is None, "NJ tiers: strong / possible (can buy) / blocked")
rv = engine.analyze(reval_pid)
expect(rv["stale"] and _tier(rv) is None, "NJ: 2027 revaluation town waits for the new assessment")
rv2 = engine.analyze(reval_pid, {"value": 300000})
expect(rv2["reval"] and rv2["avg"] == 100 and not rv2["stale"], "NJ: with the new assessment, revaluation towns use market value (no ratio)")
h = cl.get(f"/home/{flag_pid}").data.decode()
expect("Best odds" in h and "Form A-1" in h and "can also raise an assessment" in h, "NJ result page: green check, A-1 in the box, raise small print")
h = cl.get(f"/home/{mid_pid}").data.decode()
expect("Appealing could lower your property taxes" in h and "Best odds" not in h and "borderline" not in h.lower(), "NJ result page: data, no verdict, can buy")
h = cl.get(f"/home/{low_pid}").data.decode()
expect("Don't file on this one" in h and "/checkout/" not in h, "NJ result page: raise risk blocks the packet")
nosq = njhome('nosq', 410000, n=9)
c.commit()
h = cl.get(f"/home/{nosq}").data.decode()
expect("Add your living area" in h, "NJ: homes without living area are asked for it")
r = cl.post(f"/checkout/{flag_pid}")
expect(r.status_code == 302, "NJ demo checkout works")
nsid = re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1)
h = cl.get(f"/success?session_id={nsid}").data.decode()
expect("Form A-1" in h and "summary hearing" in h, "NJ success page: A-1 details and hearing choice")
ntok = re.search(r'/packet/([^"/]+)/guide', h).group(1)
k = cl.post(f"/packet/{ntok}/nj-kit", data={"name": "Doe, Jane", "address": "1 Test Ave, Belleville, NJ 07109",
                                             "phone": "973-555-0100", "hearing": "summary"})
from pypdf import PdfReader  # noqa: E402
kp = PdfReader(BytesIO(k.data))
txt = kp.pages[1].extract_text()
expect(k.status_code == 200 and len(kp.pages) >= 2 and "Chapter 123" in "".join(p.extract_text() for p in kp.pages), "NJ kit: filled A-1 plus evidence")
vals = {kk: v.get("/V") for kk, v in (kp.get_fields() or {}).items()}
expect(vals.get("NAME OF PETITIONER") == "Doe, Jane" and vals.get("BLOCK") == "1" and vals.get("undefined_8") == f"${a['target']:,.0f}", "NJ A-1: name, block and requested total filled")
g = cl.get(f"/packet/{ntok}/guide")
expect(g.status_code == 200 and g.data[:4] == b"%PDF", "NJ guide downloads")
r = cl.post(f"/checkout/{mid_pid}")
msid = re.search(r"session_id=([\w]+)", r.headers["Location"]).group(1)
h = cl.get(f"/success?session_id={msid}").data.decode()
expect("don't file" in h.lower() and "refund" in h, "NJ: a packet whose numbers don't support filing says so, with the refund")
expect(cl.post(f"/checkout/{low_pid}").status_code == 404, "NJ: raise-risk homes can't check out")

print("ALL PASSED on", store.counts()["backend"])
