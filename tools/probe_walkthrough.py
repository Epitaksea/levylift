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
from PIL import Image as _I
_b = BytesIO(); _I.new("RGB", (1200, 900), (110, 95, 80)).save(_b, "JPEG"); _b.seek(0)
kit = cl.post(f"/packet/{tok}/kit", data={"name": "Jane Sample", "address": "6501 Windward Ave, Cincinnati, OH 45227",
              "contact": "(513) 555-0100, jane@example.com", "q10": "no", "q12": "no", "q13": "no",
              "i_roof": "1", "n_roof": "Original roof, leaks over back bedroom", "c_roof": "14500",
              "photos": [(_b, "roof.jpg")], "caption": "Curled and missing shingles on the back slope."},
              content_type="multipart/form-data")
open(P("wt-kit.pdf"), "wb").write(kit.data)
open(P("wt-guide.pdf"), "wb").write(cl.get(f"/packet/{tok}/guide").data)
print("kit", kit.status_code, len(kit.data))
for f in ("wt-kit", "wt-guide"):
    subprocess.run(["pdftoppm", "-r", "70", "-png", P(f + ".pdf"), P(f)], check=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, scale in (("desktop", {"width": 1280, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 2)):
        pg = b.new_page(viewport=vp, device_scale_factor=scale)
        for step, url in (("3-download", f"/success?session_id={sid}"),):
            pg.goto("http://127.0.0.1:5079" + url)
            pg.screenshot(path=P(f"wt-{step}-{name}.png"), full_page=True)
            pg.click("summary")
            pg.screenshot(path=P(f"wt-{step}-{name}-open.png"), full_page=True)
print(sorted(os.listdir(os.path.join(root, "probe"))))

