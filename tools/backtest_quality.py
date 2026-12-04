"""Does matching on the auditor's grade and condition make the Ohio check accurate?
Runs in CI on a copy of the live database (data-latest); changes nothing live. Output: probe/quality_backtest.txt

Pass bar, set before looking: precision (flagged homes that sold below their county value) >= 40% with >= 100 flags,
measured on a held-out half of the sold homes."""
import collections, os, random, re, sqlite3, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "levylift"))
os.environ.setdefault("LEVYLIFT_WORK", "/tmp")
import config as C, data, engine
import counties_ohio as O
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
COND = {"Q": .6, "VP": .6, "P": .7, "PR": .7, "F": .85, "FR": .85, "A": 1.0, "AV": 1.0, "G": 1.1, "GD": 1.1,
        "V": 1.2, "VG": 1.2, "E": 1.3, "EX": 1.3, "U": .5, "UN": .5}
HAM = {"fair": .85, "average": 1.0, "good": 1.1, "very good": 1.2, "excellent": 1.3, "excellent+": 1.4, "outstanding": 1.5}
LETTER = {"A": 1.3, "B": 1.15, "C": 1.0, "D": .85, "E": .7}
def f(x):
    try: return float(str(x).strip())
    except ValueError: return None
def cond_of(x):
    x = str(x or "").strip().upper(); return COND.get(x.split(" ")[0]) if x else None
Q = {}  # home id -> (grade, cond, remod)
def put(county, acct, grade, cond, remod):
    Q[f"{county}-{acct}"] = (grade if grade and grade > 0 else None, cond, int(remod) if remod and remod > 1800 else None)
def franklin():
    appr, _ = O.franklin_urls(); z = O.zipfile.ZipFile(O.fetch("franklin-appraisal", appr))
    for r in O.tab_rows(z, "Dwelling.txt"):
        if r.get("CARD") == "1":
            put("franklin-oh", r["PARCEL ID"], f(r.get("GRDFACT")), cond_of(r.get("COND")), f(r.get("YRREMOD")))
def hamilton():
    for r in O.xlsx_rows(O.fetch("hamilton-sales", O.HAMILTON + "revalue/HistoricSalesExport.xlsx")):
        put("hamilton-oh", str(r.get("parcel_number", "")).strip().zfill(13), HAM.get(str(r.get("grade") or "").strip().lower()), None, None)
def summit():
    urls = O.summit_urls()
    for r in O.zip_csv_rows(O.fetch("summit-dwell", urls["dwell"])):
        if r.get("CARD") == "1":
            put("summit-oh", r["PARCEL"], None, cond_of(r.get("CDU")), f(r.get("YRREMOD")))
def delaware():
    for r in O.arcgis_rows(O.DELAWARE, "CLASS IN ('510','511')", ["OBJECTID", "MAPSHEET", "SUBPARCEL", "ADDR1", "GRADE", "GRADEADJS", "YRREMOD"], oid="OBJECTID"):
        acct = f"{r['MAPSHEET']}-{r['SUBPARCEL']}-{data.norm(r.get('ADDR1') or '').replace(' ', '')}"
        g = LETTER.get(str(r.get("GRADE") or "").strip())
        if g: g += {"+": .05, "-": -.05}.get(str(r.get("GRADEADJS") or "").strip(), 0)
        put("delaware-oh", acct, g, None, f(r.get("YRREMOD")))
def fairfield():
    for r in O.arcgis_rows(O.FAIRFIELD, "LUC IN ('510','511')", ["FID", "PARID", "GRDFACT", "CDU", "YRREMOD"], oid="FID"):
        put("fairfield-oh", r["PARID"], f(r.get("GRDFACT")), cond_of(r.get("CDU")), f(r.get("YRREMOD")))
for name, fn in [("franklin", franklin), ("hamilton", hamilton), ("summit", summit), ("delaware", delaware), ("fairfield", fairfield)]:
    try: fn()
    except Exception as e: log(f"{name}: quality load FAILED {e}")
c = data.connect()
log("Join check (homes in our data with quality fields):")
for slug in ["franklin-oh", "hamilton-oh", "summit-oh", "cuyahoga-oh", "delaware-oh", "fairfield-oh"]:
    ids = [r[0] for r in c.execute("select id from homes where county=?", (slug,))]
    hit = [Q[i] for i in ids if i in Q]
    log(f"  {slug:13s} homes {len(ids):7,}  joined {len(hit) / max(len(ids), 1):5.0%}  with grade {sum(1 for h in hit if h[0]) / max(len(ids), 1):5.0%}  with condition {sum(1 for h in hit if h[1]) / max(len(ids), 1):5.0%}")
# Leak check: are sold homes rated higher than unsold ones?
log("\nLeak check: average grade x condition, sold in window vs not sold:")
for slug in ["franklin-oh", "hamilton-oh", "summit-oh", "delaware-oh", "fairfield-oh"]:
    sold, uns = [], []
    for i, sd in c.execute("select id, sale_date from homes where county=?", (slug,)):
        q = Q.get(i)
        if not q: continue
        v = (q[0] or 1) * (q[1] or 1)
        (sold if sd and C.OH_SALES_FROM <= sd <= C.OH_SALES_TO else uns).append(v)
    if sold and uns:
        log(f"  {slug:13s} sold {st.mean(sold):.3f} (n {len(sold):,})  unsold {st.mean(uns):.3f} (n {len(uns):,})")

def qscore(h, sale_date=None):
    q = Q.get(h["id"])
    if not q: return None
    g, cnd, remod = q
    return (g or 1.0) * (cnd or 1.0) if (g or cnd) else None
orig = engine._sales_comps
MODE = {"m": "base"}
def patched(cc, s, pid, level):
    rows = orig(cc, s, pid, level)
    m = MODE["m"]
    if m == "base": return rows
    sq = qscore(s)
    if sq is None: return rows if m != "strict" else []
    keep = []
    for r in rows:
        rq = qscore(r)
        if rq is None:
            if m in ("adjust",): keep.append(r)
            continue
        if m in ("filter", "both", "strict") and abs(rq - sq) > (0.06 if m != "both" else 0.12):
            continue
        if m in ("adjust", "both"):
            r = dict(r); r["sale_adj"] = r["sale_adj"] * sq / rq
        keep.append(r)
    return keep
engine._sales_comps = patched

random.seed(11)
res = {m: collections.defaultdict(collections.Counter) for m in ("base", "filter", "adjust", "both")}
for slug in ["franklin-oh", "hamilton-oh", "summit-oh", "cuyahoga-oh", "delaware-oh", "fairfield-oh"]:
    rows = [dict(r) for r in c.execute("select * from homes where county=? and sale_adj > 0 and sale_date between ? and ? and sqft > 0 and value > 0",
                                       (slug, C.OH_SALES_FROM, C.OH_SALES_TO))]
    random.shuffle(rows)
    test = rows[: len(rows) // 2][:4000]  # held-out half
    for s in test:
        tr = s["value"] / s["sale_adj"]
        q = Q.get(s["id"])
        if q and q[2] and s["sale_date"] and q[2] > int(s["sale_date"][:4]):
            continue  # remodel recorded after the sale: skip (leak)
        h = dict(s); h["sale_price"] = h["sale_date"] = None; h["psf"] = h["value"] / h["sqft"]; h["assessed"] = h["value"]
        for m in res:
            MODE["m"] = m
            a = engine.analyze_sales(c, h, s["id"], C.COUNTIES[slug])
            r = res[m][slug]; r["n"] += 1; r["t0"] += tr > 1.0; r["t5"] += tr >= 1.05
            if a["status"] == "flag":
                r["flag"] += 1; r["f_t0"] += tr > 1.0; r["f_t5"] += tr >= 1.05
MODE["m"] = "base"
def pct(a, b): return f"{a / b:5.1%}" if b else "  -  "
log("\nHeld-out half. prec = flagged homes that sold below their county value (>0% / >=5%). recall = share of truly-over (>=5%) homes that got flagged.")
for m, by in res.items():
    log(f"\n-- matching: {m}")
    tot = collections.Counter()
    for slug, r in by.items():
        tot.update(r)
        log(f"  {slug:13s} n {r['n']:5}  flags {r['flag']:4} ({pct(r['flag'], r['n'])})  prec {pct(r['f_t0'], r['flag'])} / {pct(r['f_t5'], r['flag'])}  recall {pct(r['f_t5'], r['t5'])}")
    r = tot
    log(f"  {'ALL':13s} n {r['n']:5}  flags {r['flag']:4} ({pct(r['flag'], r['n'])})  prec {pct(r['f_t0'], r['flag'])} / {pct(r['f_t5'], r['flag'])}  recall {pct(r['f_t5'], r['t5'])}"
        f"   PASS BAR: {'YES' if r['flag'] >= 100 and r['f_t0'] / max(r['flag'], 1) >= 0.40 else 'no'}")
os.makedirs("probe", exist_ok=True)
open("probe/quality_backtest.txt", "w").write("\n".join(out) + "\n")
