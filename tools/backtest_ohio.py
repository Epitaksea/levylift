"""Ohio backtest. Run from levylift/ with DB_PATH pointing at the county database:
    DB_PATH=/path/levylift.db python ../tools/backtest_ohio.py
Part 1: precision by county and strength. Part 2: precision by how far over the check said."""
import collections, random, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "levylift"))
import config as C, engine
from data import connect
c = connect()
random.seed(7)
res = collections.defaultdict(collections.Counter)
gaps = collections.defaultdict(list)
for slug in [k for k, v in C.COUNTIES.items() if v["state"] == "OH"]:
    rows = [dict(r) for r in c.execute(
        "select * from homes where county=? and sale_adj > 0 and sale_date between ? and ? and sqft > 0 and value > 0",
        (slug, C.OH_SALES_FROM, C.OH_SALES_TO))]
    random.shuffle(rows)
    for s in rows[:4000]:
        truth_ratio = s["value"] / s["sale_adj"]          # county value vs what it actually sold for (Jan 1 dollars)
        r = res[slug]; r["n"] += 1
        r["t5"] += truth_ratio >= 1.05; r["t10"] += truth_ratio >= 1.10
        h = dict(s); h["sale_price"] = h["sale_date"] = None
        h["psf"] = h["value"] / h["sqft"]; h["assessed"] = h["value"]
        a = engine.analyze_sales(c, h, s["id"], C.COUNTIES[slug])
        st = a["status"]; r[st] += 1
        if st == "flag":
            k = a.get("strength") or "good"
            r["f_" + k] += 1
            r["f_" + k + "_t5"] += truth_ratio >= 1.05
            r["f_" + k + "_t0"] += truth_ratio > 1.0
            r["f_t5"] += truth_ratio >= 1.05; r["f_t0"] += truth_ratio > 1.0; r["f_t10"] += truth_ratio >= 1.10
            # would the requested value hold? target vs the actual sale
            r["f_target_ok"] += a["target"] >= s["sale_adj"] * 0.95
            gaps[slug].append(truth_ratio)
        if st == "borderline":
            r["b_t5"] += truth_ratio >= 1.05
def pct(a, b): return f"{a / b:5.1%}" if b else "  -  "
print("county         n     truly>=5%  flagged  prec(>=5%)  prec(>0%)  strong: n prec  good: n prec  borderline prec")
tot = collections.Counter()
for slug, r in res.items():
    tot.update(r)
    print(f"{slug:13s} {r['n']:5}  {pct(r['t5'], r['n'])}    {pct(r['flag'], r['n'])}   {pct(r['f_t5'], r['flag'])}     {pct(r['f_t0'], r['flag'])}    "
          f"{r['f_strong']:4} {pct(r['f_strong_t5'], r['f_strong'])}   {r['f_good']:4} {pct(r['f_good_t5'], r['f_good'])}   {r['borderline']:4} {pct(r['b_t5'], r['borderline'])}")
r = tot
print(f"{'ALL':13s} {r['n']:5}  {pct(r['t5'], r['n'])}    {pct(r['flag'], r['n'])}   {pct(r['f_t5'], r['flag'])}     {pct(r['f_t0'], r['flag'])}    "
      f"{r['f_strong']:4} {pct(r['f_strong_t5'], r['f_strong'])}   {r['f_good']:4} {pct(r['f_good_t5'], r['f_good'])}   {r['borderline']:4} {pct(r['b_t5'], r['borderline'])}")
print("flagged where the requested value is at or above 95% of the real sale (target holds up):", pct(r["f_target_ok"], r["flag"]))
print("statuses:", {k: v for k, v in tot.items() if k in ("flag", "ok", "few", "borderline", "capped")})
