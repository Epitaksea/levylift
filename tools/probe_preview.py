"""Preview real homes after the product changes: result pages, packets, DTE 1s, plus how flag rates and
case strength look across a sample. Output: probe/preview.txt and probe/pv-*.png/pdf"""
import collections, os, random, sys, threading, time
os.makedirs("probe", exist_ok=True)
root = os.path.abspath(".")
sys.path.insert(0, os.path.join(root, "levylift"))
os.chdir("levylift")
os.environ["DEMO_MODE"] = "1"
import data
data.download()
import engine
from app import app, signer
cl = app.test_client()
out = open(os.path.join(root, "probe/preview.txt"), "w")
c = data.connect()
# 1. Across a sample: flagged share, strong vs good, conservative asks
for county in ("hamilton-oh", "cuyahoga-oh", "franklin-oh", "summit-oh", "delaware-oh", "fairfield-oh"):
    ids = [r["id"] for r in c.execute("select id from homes where county=?", (county,))]
    random.seed(5)
    n, cnt = 0, collections.Counter()
    for pid in random.sample(ids, min(500 if county != "hamilton-oh" else 120, len(ids))):
        a = engine.analyze(pid)
        if not a:
            continue
        n += 1
        cnt[a["status"]] += 1
        if a["status"] == "flag":
            cnt["flag_" + (a.get("strength") or "?")] += 1
            cnt["flag_" + (a.get("target_basis") or a["basis"])] += 1
    cities = c.execute("select count(*) n, sum(city='' or city is null) blank from homes where county=?", (county,)).fetchone()
    out.write(f"{county}: n={n} {dict(cnt)} | homes {cities['n']:,}, blank city {cities['blank']:,}\n")
    out.flush()
# 2. Specific homes end to end
homes = ["6501 Windward Ave, Cincinnati", "3094 Victoria Ave", "2555 Buckhurst Dr", "832 Aberdeen St",
         "1031 Cutter St", "8568 Liberty Rd, Powell", "2525 Hamburg Rd"]
threading.Thread(target=lambda: app.run(port=5077), daemon=True).start()
time.sleep(3)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for i, q in enumerate(homes, 1):
        m = engine.find(q)
        if not m:
            out.write(f"\n{q}: not found\n"); continue
        pid = m[0]["id"]
        a = engine.analyze(pid)
        out.write(f"\n{q} -> {pid} ({a['label']}) status={a['status']} strength={a.get('strength')} "
                  f"basis={a.get('basis')}/{a.get('target_basis')} spread={a.get('spread') and round(a['spread'], 2)} "
                  f"value={a['subject']['value']:,.0f} target={a.get('target')} median_psf={a.get('median_psf') and round(a['median_psf'])} "
                  f"target_psf={a.get('target_psf') and round(a['target_psf'])} pct={a.get('pct') and round(a['pct'], 3)} "
                  f"savings={a.get('low')}-{a.get('high')} parcel={engine.parcel_number(a['subject'])!r}\n")
        pg = b.new_page(viewport={"width": 1200, "height": 900})
        pg.goto(f"http://127.0.0.1:5077/home/{pid}")
        pg.locator(".verdict").screenshot(path=os.path.join(root, f"probe/pv-{i}-result.png"))
        if a["status"] == "flag":
            r = cl.post(f"/checkout/{pid}")
            sid = r.headers["Location"].split("session_id=")[1]
            tok = signer.dumps({"sid": sid})
            open(os.path.join(root, f"probe/pv-{i}-packet.pdf"), "wb").write(cl.get(f"/packet/{tok}").data)
            open(os.path.join(root, f"probe/pv-{i}-dte1.pdf"), "wb").write(cl.post(f"/packet/{tok}/dte1").data)
            if i == 1:
                pg.goto(f"http://127.0.0.1:5077/success?session_id={sid}")
                pg.screenshot(path=os.path.join(root, "probe/pv-success.png"), full_page=True)
        out.flush()
out.close()
print(open(os.path.join(root, "probe/preview.txt")).read())
