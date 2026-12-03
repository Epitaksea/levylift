"""Full-page screenshots of the buyer's journey for one real home (demo mode, no charge), plus the packet,
DTE 1 and a condition page rendered to images. Output: probe/wt-*.png"""
import os, subprocess, sys, threading, time
from io import BytesIO
root = os.path.abspath(".")
os.makedirs("probe", exist_ok=True)
sys.path.insert(0, os.path.join(root, "levylift"))
os.chdir("levylift")
os.environ["DEMO_MODE"] = "1"
import data
data.download()
import engine, condition
from app import app, signer
pid = engine.find("6501 Windward Ave, Cincinnati")[0]["id"]
threading.Thread(target=lambda: app.run(port=5079), daemon=True).start()
time.sleep(3)
cl = app.test_client()
sid = cl.post(f"/checkout/{pid}").headers["Location"].split("session_id=")[1]
tok = signer.dumps({"sid": sid})
P = lambda n: os.path.join(root, "probe", n)
open(P("wt-packet.pdf"), "wb").write(cl.get(f"/packet/{tok}").data)
open(P("wt-dte1.pdf"), "wb").write(cl.post(f"/packet/{tok}/dte1").data)
from PIL import Image
ph = []
for i, c in enumerate([(110, 95, 80), (80, 90, 110)]):
    b = BytesIO(); Image.new("RGB", (1200, 900), c).save(b, "JPEG"); j = condition._jpeg(b.getvalue()); ph.append((j[0], j[1], ["Curled and missing shingles on the back slope.", "Water staining along the basement wall."][i]))
open(P("wt-condition.pdf"), "wb").write(condition.build("6501 Windward Ave, Cincinnati", "037-0002-0504-00",
    [("roof", "Roof is old, leaking or needs replacing", "Original roof, leaks over back bedroom", 14500)], ph,
    {"summary": "The photos show an aging roof and water staining in the basement.", "ai": True}))
for f in ("wt-packet", "wt-dte1", "wt-condition"):
    subprocess.run(["pdftoppm", "-r", "70", "-png", P(f + ".pdf"), P(f)], check=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, scale in (("desktop", {"width": 1280, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 2)):
        pg = b.new_page(viewport=vp, device_scale_factor=scale)
        for step, url in (("1-home", "/ohio"), ("2-result", f"/home/{pid}"), ("3-download", f"/success?session_id={sid}")):
            pg.goto("http://127.0.0.1:5079" + url)
            pg.screenshot(path=P(f"wt-{step}-{name}.png"), full_page=True)
print(sorted(os.listdir(os.path.join(root, "probe"))))
