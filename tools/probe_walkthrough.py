"""Screenshots of the free check before and after the email, for real homes. Output: probe/gt-*.png"""
import os, sys, threading, time
root = os.path.abspath(".")
os.makedirs("probe", exist_ok=True)
sys.path.insert(0, os.path.join(root, "levylift"))
os.chdir("levylift")
import data
data.download()
import engine
from app import app
homes = {"windward": "6501 Windward Ave, Cincinnati", "cutter": "1031 Cutter St"}
pids = {k: engine.find(q)[0]["id"] for k, q in homes.items()}
threading.Thread(target=lambda: app.run(port=5079), daemon=True).start()
time.sleep(3)
P = lambda n: os.path.join(root, "probe", n)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, scale in (("desktop", {"width": 1280, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 2)):
        ctx = b.new_context(viewport=vp, device_scale_factor=scale)
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:5079/home/{pids['windward']}")
        pg.screenshot(path=P(f"gt-1-before-email-{name}.png"), full_page=True)
        pg.fill("#gate-email", "preview@example.com")
        pg.click("text=Show my result")
        pg.wait_for_load_state()
        pg.screenshot(path=P(f"gt-2-after-email-{name}.png"), full_page=True)
        pg.goto(f"http://127.0.0.1:5079/home/{pids['cutter']}")
        pg.locator(".verdict").screenshot(path=P(f"gt-3-bought-recently-{name}.png"))
print("done")
