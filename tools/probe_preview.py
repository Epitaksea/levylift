"""Preview what a buyer gets for one real home, without a purchase: the order page (screenshot), the
packet PDF and the filled DTE 1. Output: probe/preview-*.png, probe/preview-*.pdf, probe/preview.txt"""
import os, sys, threading, time
PID = os.getenv("PID", "hamilton-oh-0370002050400")
os.makedirs("probe", exist_ok=True)
root = os.path.abspath(".")
sys.path.insert(0, os.path.join(root, "levylift"))
os.chdir("levylift")
os.environ["DEMO_MODE"] = "1"
import data
data.download()
from app import app, signer
import store
import config, engine
cl = app.test_client()
out = open(os.path.join(root, "probe/preview.txt"), "w")
a = engine.analyze(PID)
out.write(f"{PID}: status={a and a['status']} demo={config.DEMO_MODE} pct={a and a.get('pct')}\n")
if not a or a["status"] != "flag":
    for row in data.connect().execute("select id from homes where county='hamilton-oh' and city='Cincinnati' "
                                      "order by random() limit 200"):
        b = engine.analyze(row["id"])
        if b and b["status"] == "flag" and b.get("basis") != "own_sale":
            out.write(f"using {row['id']} ({b['label']}) instead\n")
            PID = row["id"]
            break
r = cl.post(f"/checkout/{PID}")
out.write(f"checkout: {r.status_code} {r.headers.get('Location')}\n")
sid = r.headers["Location"].split("session_id=")[1]
tok = signer.dumps({"sid": sid})
pk = cl.get(f"/packet/{tok}")
open(os.path.join(root, "probe/preview-packet.pdf"), "wb").write(pk.data)
d = cl.post(f"/packet/{tok}/dte1", data={"name": "", "address": "", "contact": ""})
open(os.path.join(root, "probe/preview-dte1.pdf"), "wb").write(d.data)
out.write(f"packet {pk.status_code} {len(pk.data)} bytes; dte1 {d.status_code} {len(d.data)} bytes\n")
threading.Thread(target=lambda: app.run(port=5077), daemon=True).start()
time.sleep(3)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("desktop", {"width": 1200, "height": 900}), ("phone", {"width": 390, "height": 844})):
        pg = b.new_page(viewport=vp, device_scale_factor=2 if name == "desktop" else 3)
        pg.goto(f"http://127.0.0.1:5077/success?session_id={sid}")
        pg.screenshot(path=os.path.join(root, f"probe/preview-success-{name}.png"), full_page=True)
        pg.goto(f"http://127.0.0.1:5077/home/{PID}")
        pg.screenshot(path=os.path.join(root, f"probe/preview-result-{name}.png"), full_page=True)
out.close()
print(open(os.path.join(root, "probe/preview.txt")).read())
