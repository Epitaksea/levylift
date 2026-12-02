"""End-to-end check of orders, packets and signups, against SQLite or Postgres (set DATABASE_URL).
Builds a small fake database, buys a packet in demo mode, then changes the home's data and checks the
customer still downloads the exact same PDF. Exits non-zero on any failure."""
import os, re, sys, tempfile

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
print("ALL PASSED on", store.counts()["backend"])
