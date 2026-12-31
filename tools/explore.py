"""NYC class 1 precision test. For each sold home (Dec 2025-Nov 2026), estimate its value from OTHER sales nearby,
flag it when 6% of that estimate is below the capped taxable value by enough to save $300+, then check whether its
actual price clears the same line. Output: probe/explore.txt"""
import json, os, statistics as st, urllib.parse, urllib.request
from collections import defaultdict
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
RATE = 0.20309
def q(ds, params):
    u = f"https://data.cityofnewyork.us/resource/{ds}.json?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600) as r:
        return json.loads(r.read())
def pages(ds, sel, where):
    off, rows = 0, []
    while True:
        r = q(ds, {"$select": sel, "$where": where, "$limit": 50000, "$offset": off, "$order": ":id"})
        rows += r; off += 50000
        if len(r) < 50000: return rows
def p(*a):
    print(*a, file=out, flush=True)
HOMES = "('A0','A1','A2','A3','A4','A5','A6','A7','A8','A9','B1','B2','B3','B9','S0','S1','S2','S3','S9','C0')"
def fam(bc):
    return {"A": 1, "S": 1, "B": 2, "C": 3}.get(bc[0], 0)
val = {}
for boro in "12345":
    for r in pages("8y4t-faws", "parid,curmkttot,curtrntot,bldg_class,gross_sqft,yrbuilt",
                   f"year = '2027' AND period = '3' AND curtaxclass = '1' AND boro = '{boro}'"):
        try:
            val[r["parid"]] = (float(r["curmkttot"]), float(r["curtrntot"]), r["bldg_class"], float(r.get("gross_sqft") or 0), int(r.get("yrbuilt") or 0))
        except (ValueError, KeyError):
            pass
p("class 1 values:", len(val))
sel = "borough,block,lot,sale_price,sale_date,neighborhood,building_class_at_time_of"
where = f"tax_class_at_time_of_sale = '1' AND sale_price > 50000 AND building_class_at_time_of in {HOMES}"
recent = pages("usep-8jbt", sel, where)
older = pages("w2pb-icbu", sel, where + " AND sale_date >= '2025-01-01T00:00:00' AND sale_date < '2025-12-01T00:00:00'")
p("sales recent/older:", len(recent), len(older))
def norm(s):
    bbl = f"{s['borough']}{int(float(s['block'])):05d}{int(float(s['lot'])):04d}"
    v = val.get(bbl)
    if not v or v[3] < 400 or v[0] <= 0: return None
    price = float(s["sale_price"])
    r = v[0] / price
    return {"bbl": bbl, "price": price, "date": s["sale_date"][:10], "nb": (s["borough"], s.get("neighborhood", "")),
            "fam": fam(v[2]), "sqft": v[3], "yr": v[4], "mv": v[0], "cap": v[1], "r": r}
allsales = [x for x in (norm(s) for s in recent + older) if x]
p("matched:", len(allsales))
p("DOF/price buckets:", {b: sum(1 for x in allsales if lo <= x["r"] < hi) for b, lo, hi in
   [("<0.5", 0, .5), ("0.5-0.67", .5, .67), ("0.67-1", .67, 1), ("1-1.25", 1, 1.25), ("1.25-1.5", 1.25, 1.5), ("1.5-2", 1.5, 2), (">2", 2, 99)]})
good = [x for x in allsales if 0.67 <= x["r"] <= 1.5]   # drop likely non-arm's-length sales from comps and subjects
by = defaultdict(list)
for x in good:
    by[(x["nb"], x["fam"])].append(x)
def estimate(x):
    pool = [c for c in by[(x["nb"], x["fam"])] if c["bbl"] != x["bbl"] and 0.65 <= c["sqft"] / x["sqft"] <= 1.5
            and (not x["yr"] or not c["yr"] or abs(c["yr"] - x["yr"]) <= 30)]
    if len(pool) < 5: return None, len(pool)
    return st.median(c["price"] / c["sqft"] for c in pool) * x["sqft"], len(pool)
subj = [x for x in good if x["date"] >= "2025-12-01"]
res = []
for x in subj:
    est, n = estimate(x)
    if est: res.append((x, est, n))
p("subjects with 5+ comps:", len(res), "of", len(subj))
errs = sorted(abs(est / x["price"] - 1) for x, est, n in res)
p("estimate vs price median abs error: %.1f%%" % (100 * st.median(errs)))
for floor in (300, 600):
    for margin in (1.0, 0.9):
        flagged = [(x, est) for x, est, n in res if (x["cap"] - 0.06 * est) * RATE >= floor and est <= margin * x["mv"]]
        hit_any = sum(1 for x, est in flagged if 0.06 * x["price"] < x["cap"])
        hit_floor = sum(1 for x, est in flagged if (x["cap"] - 0.06 * x["price"]) * RATE >= floor / 2)
        p(f"floor ${floor}, estimate <= {margin:.0%} of DOF value: flagged {len(flagged)} ({len(flagged)/len(res):.1%}); "
          f"price also saves: {hit_any} ({hit_any/max(1,len(flagged)):.0%}); price saves >= half the floor: {hit_floor} ({hit_floor/max(1,len(flagged)):.0%})")
truth = sum(1 for x, est, n in res if (x["cap"] - 0.06 * x["price"]) * RATE >= 300)
p("subjects whose own price saves $300+:", truth, f"({truth/len(res):.1%})")
out.close()
