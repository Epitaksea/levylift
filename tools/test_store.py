"""End-to-end check of orders, packets and signups, against SQLite or Postgres (set DATABASE_URL).
Builds a small fake database, buys a packet in demo mode, then changes the home's data and checks the
customer still downloads the exact same PDF. Exits non-zero on any failure."""
import os, re, sys, tempfile

work = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(work, "test.db")
os.environ["DEMO_MODE"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "levylift"))
import config  # noqa: E402
import data  # noqa: E402

config.STATES["TX"]["open"] = True  # the sample homes are Texas, whose packets are off until April
data.sample()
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
tok = re.search(r'/packet/([^"]+)"', h).group(1)
first = cl.get(f"/packet/{tok}")
expect(first.status_code == 200 and first.data == order["packet"], "download serves the saved packet")

# A data rebuild changes the home so much it would no longer qualify; the paid packet must not change.
c.execute("update homes set value = value * 0.5 where id=?", (pid,))
c.commit()
expect(engine.analyze(pid)["status"] != "flag", "home no longer flags after the data change")
again = cl.get(f"/packet/{tok}")
expect(again.status_code == 200 and again.data == first.data, "customer still gets the same packet")

store.add_order(sid, pid, "x@y.com", 4900)  # repeat delivery of the same Stripe event
expect(store.counts()["orders"] == 1, "a repeated order is stored once")

r = cl.post("/remind", data={"email": "test@example.com", "kind": "waitlist", "area": "Clark County OH", "next": "/ohio"})
expect(r.status_code == 302 and store.counts()["leads"] == 1, "email signup saved")
r = cl.get("/healthz")
expect(r.status_code == 200 and r.json["storage"] == store.counts()["backend"], "health check reports the backend")
print("ALL PASSED on", store.counts()["backend"])
