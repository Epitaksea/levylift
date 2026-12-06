"""Backtest the New Jersey check on the built database: for homes with a usable sale in the window, hide the sale,
run the real analysis, and score it against what the home sold for. Output: probe/nj_engine.txt"""
import collections, os, random, sys
sys.path.insert(0, "levylift")
import config as C
import data
import nj
from engine import analyze
os.makedirs("probe", exist_ok=True)
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
c = data.connect()
c.execute("pragma synchronous=off")
log("homes per county:", dict(c.execute("select county, count(*) from homes group by county").fetchall()))
log("with living area:", dict(c.execute("select county, sum(sqft>0) from homes group by county").fetchall()))
log("districts:", c.execute("select count(*) from districts").fetchone()[0])
random.seed(7)
res = collections.defaultdict(collections.Counter)
margins = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25]
rb = collections.defaultdict(collections.Counter)
for county in [k for k in C.COUNTIES if k.endswith("-nj")]:
    ids = [r[0] for r in c.execute("select id from homes where county=? and sale_adj > 0 and cls != 'condo'", (county,))]
    random.shuffle(ids)
    for pid in ids[:2500]:
        s = dict(c.execute("select * from homes where id=?", (pid,)).fetchone())
        price = s["sale_price"]
        if s["nbhd"] in C.NJ_REVAL_2027:
            res[county]["reval_skip"] += 1
            continue
        # hide the home's own sale
        c.execute("update homes set sale_price=null, sale_adj=null where id=?", (pid,))
        c.commit()
        try:
            a = analyze(pid)
        finally:
            c.execute("update homes set sale_price=?, sale_adj=? where id=?", (price, price, pid))
            c.commit()
        if not a or a["status"] == "unavailable":
            continue
        ratio = s["value"] / price * 100
        win, rais = ratio > a["hi"], ratio < a["lo"]
        r = res[county]
        r["n"] += 1; r["win"] += win; r["raise_true"] += rais
        if a["status"] == "few":
            r["few"] += 1; continue
        if a["status"] == "flag":
            r["flag"] += 1; r["flag_ok"] += win; r["flag_raise"] += rais
            r["strong"] += a.get("strength") == "strong"; r["strong_ok"] += a.get("strength") == "strong" and win
        if a.get("raise"):
            r["block"] += 1; r["block_ok"] += rais; r["block_win"] += win
        if a.get("file"):
            r["file"] += 1; r["file_ok"] += win; r["file_raise"] += rais
        have = [e for e in a["est"].values() if e and e["kind"] != "own"]
        for m in margins:
            if have and all(e["ratio_mid"] < a["lo"] * (1 - m) for e in have):
                rb[m]["n"] += 1; rb[m]["ok"] += rais; rb[m]["win"] += win
        rb["all"]["n"] += 1
log("\nper county: n = sold homes scored (own sale hidden); win = sold below assessment/upper limit; raise = below lower limit")
tot = collections.Counter()
for county, r in sorted(res.items()):
    tot.update(r); n = r["n"] or 1
    p = lambda k: f"{r[k]/n:5.1%}"
    log(f"{county:14s} n {r['n']:5,} win {p('win')} raise {p('raise_true')} few {p('few')} | GREEN {p('flag')} right {r['flag_ok']/max(r['flag'],1):4.0%} (raised {r['flag_raise']/max(r['flag'],1):3.0%}) strong {r['strong']} right {r['strong_ok']/max(r['strong'],1):4.0%} | FILE {p('file')} right {r['file_ok']/max(r['file'],1):4.0%} raised {r['file_raise']/max(r['file'],1):3.0%} | BLOCK {p('block')} right {r['block_ok']/max(r['block'],1):4.0%} would-win {r['block_win']/max(r['block'],1):3.0%}")
n = tot["n"] or 1
log(f"ALL            n {tot['n']:,} win {tot['win']/n:5.1%} raise {tot['raise_true']/n:5.1%} few {tot['few']/n:5.1%} | GREEN {tot['flag']/n:5.1%} right {tot['flag_ok']/max(tot['flag'],1):4.0%} | FILE {tot['file']/n:5.1%} right {tot['file_ok']/max(tot['file'],1):4.0%} raised {tot['file_raise']/max(tot['file'],1):4.0%} | BLOCK {tot['block']/n:5.1%} right {tot['block_ok']/max(tot['block'],1):4.0%}")
log(f"reval towns skipped: {tot['reval_skip']:,}")
log("\nraise block at each margin (share of scored homes blocked, share of those truly below the lower limit, share that would have won):")
for m in margins:
    b = rb[m]; log(f"  margin {m:.2f}: blocks {b['n']/max(rb['all']['n'],1):5.1%} right {b['ok']/max(b['n'],1):4.0%} would-win {b['win']/max(b['n'],1):4.0%}")
open("probe/nj_engine.txt", "w").write("\n".join(out) + "\n")
