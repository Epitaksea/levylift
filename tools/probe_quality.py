"""Which quality / condition fields does each Ohio county publish? Output: probe/quality.txt"""
import collections, json, os, sys, urllib.request, zipfile, io, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "levylift"))
os.environ.setdefault("LEVYLIFT_WORK", "/tmp")
import counties_ohio as O
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
KEYS = ("GRADE", "COND", "CDU", "QUAL", "STYLE", "EFF", "REMOD", "RENOV", "BATH", "BED", "ROOM", "BSMT", "BASEMENT", "GARAGE", "AC", "HEAT", "FIREPL", "DEPR", "PHYS")
def interesting(h):
    u = h.upper(); return any(k in u for k in KEYS)
def show_rows(name, rows, limit=200000):
    head = None; counts = collections.defaultdict(collections.Counter); n = 0
    for r in rows:
        if head is None:
            head = list(r.keys()); log(f"\n== {name}: {len(head)} columns"); log("  all:", head)
        for h in head:
            if interesting(h):
                counts[h][str(r.get(h))[:20]] += 1
        n += 1
        if n >= limit: break
    for h, c in counts.items():
        log(f"  {h}: {len(c)} values, top {c.most_common(8)}")
def safe(name, fn):
    try: fn()
    except Exception as e: log(f"\n== {name}: FAILED {e}")
def franklin():
    appr, tax = O.franklin_urls()
    z = zipfile.ZipFile(O.fetch("franklin-appraisal", appr))
    log("\n== franklin files:", z.namelist())
    for n in z.namelist():
        if n.lower().endswith((".txt", ".csv", ".tab")):
            show_rows(f"franklin {n}", O.tab_rows(z, n), 50000)
def hamilton():
    show_rows("hamilton HistoricSalesExport", O.xlsx_rows(O.fetch("hamilton-sales", O.HAMILTON + "revalue/HistoricSalesExport.xlsx")), 50000)
def summit():
    urls = O.summit_urls()
    log("\n== summit files:", urls)
    for k, u in urls.items():
        show_rows(f"summit {k}", O.zip_csv_rows(O.fetch(f"summit-{k}", u)), 50000)
def layer(name, url):
    js = json.loads(urllib.request.urlopen(urllib.request.Request(url + "?f=json", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    fields = [f["name"] for f in js.get("fields", [])]
    log(f"\n== {name} layer fields ({len(fields)}):", fields)
    pick = [f for f in fields if interesting(f)][:20]
    if pick:
        oid = next((f for f in fields if f.upper() == "OBJECTID"), fields[0])
        rows = O.arcgis_rows(url, "1=1", [oid] + pick, oid=oid)
        show_rows(f"{name} sample", rows, 20000)
safe("franklin", franklin); safe("hamilton", hamilton); safe("summit", summit)
safe("cuyahoga", lambda: layer("cuyahoga", O.CUYAHOGA))
safe("delaware", lambda: layer("delaware", O.DELAWARE))
safe("fairfield", lambda: layer("fairfield", O.FAIRFIELD))
os.makedirs("probe", exist_ok=True)
open("probe/quality.txt", "w").write("\n".join(out) + "\n")
