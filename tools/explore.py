"""NYC class 1: compare DOF market values with the past year's sale prices, and count sold homes whose own price
would have cut the bill (6% of price below the capped taxable value). Output: probe/explore.txt"""
import json, os, statistics as st, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
def q(ds, params):
    u = f"https://data.cityofnewyork.us/resource/{ds}.json?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600) as r:
        return json.loads(r.read())
def p(*a):
    print(*a, file=out, flush=True)
HOMES = "('A0','A1','A2','A3','A4','A5','A6','A7','A8','A9','B1','B2','B3','B9','S0','S1','S2','S3','S9')"
sales = []
off = 0
while True:
    rows = q("usep-8jbt", {"$select": "borough,block,lot,sale_price,sale_date,building_class_at_time_of,neighborhood",
                           "$where": f"tax_class_at_time_of_sale = '1' AND sale_price > 50000 AND building_class_at_time_of in {HOMES}",
                           "$limit": 50000, "$offset": off})
    sales += rows; off += 50000
    if len(rows) < 50000: break
p("sales:", len(sales))
val = {}
for boro in "12345":
    off = 0
    while True:
        rows = q("8y4t-faws", {"$select": "parid,curmkttot,curacttot,curtrntot,pymkttot,bldg_class",
                               "$where": f"year = '2027' AND period = '3' AND curtaxclass = '1' AND boro = '{boro}'",
                               "$limit": 50000, "$offset": off})
        for r in rows:
            val[r["parid"]] = r
        off += 50000
        if len(rows) < 50000: break
p("class 1 values:", len(val))
ratios, save, savep, n = [], 0, [], 0
by = {}
for s in sales:
    bbl = f"{s['borough']}{int(s['block']):05d}{int(s['lot']):04d}"
    v = val.get(bbl)
    if not v: continue
    price, mv, cap = float(s["sale_price"]), float(v["curmkttot"]), float(v["curtrntot"])
    if mv <= 0 or cap <= 0: continue
    r = mv / price
    if r > 2.5 or r < 0.4:  # not arm's length (family transfers, partial interests)
        continue
    n += 1; ratios.append(r)
    b = by.setdefault(s["borough"], [0, 0])
    b[0] += 1
    if 0.06 * price < cap:
        save += 1; b[1] += 1
        savep.append((cap - 0.06 * price) * 0.20309)
ratios.sort()
p("matched arm's-length sales:", n)
p("DOF value / sale price: median %.3f, p25 %.3f, p75 %.3f" % (st.median(ratios), ratios[len(ratios)//4], ratios[3*len(ratios)//4]))
p("share where DOF value above the price:", f"{sum(1 for r in ratios if r > 1)/n:.1%}", " >10% above:", f"{sum(1 for r in ratios if r > 1.1)/n:.1%}")
p("sold homes whose own price would cut the bill (6% x price < capped AV):", save, f"({save/n:.1%})")
if savep:
    savep.sort(); p("  their yearly savings: median $%.0f, p25 $%.0f, p75 $%.0f" % (st.median(savep), savep[len(savep)//4], savep[3*len(savep)//4]))
    p("  savings over $300:", sum(1 for x in savep if x > 300))
for b in sorted(by):
    p(f"  borough {b}: {by[b][0]} sales, {by[b][1]} would save ({by[b][1]/by[b][0]:.1%})")
out.close()
