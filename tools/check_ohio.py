"""Spot-check the Ohio results on real data: status mix and example flagged homes per county.
Runs against the published database; Hamilton values are read live (politely). Output: probe/ohio_check.txt"""
import collections, os, random, sys, time

sys.path.insert(0, "levylift")
os.environ.setdefault("DB_PATH", "levylift.db")
import data, engine  # noqa: E402

N = {"franklin-oh": 300, "hamilton-oh": 300}
random.seed(11)
c = data.connect()
os.makedirs("probe", exist_ok=True)
out = open("probe/ohio_check.txt", "w")
for county, n in N.items():
    lo, hi = c.execute("select min(rowid), max(rowid) from homes where county=?", (county,)).fetchone()
    sales = c.execute("select count(*) from homes where county=? and sale_adj > 0", (county,)).fetchone()[0]
    nb = c.execute("select count(distinct nbhd) from homes where county=?", (county,)).fetchone()[0]
    out.write(f"\n=== {county}: rows {lo}-{hi}, {sales:,} homes with a usable sale, {nb:,} neighborhoods\n")
    stats, basis, matched, flagged, pcts, t0 = collections.Counter(), collections.Counter(), collections.Counter(), [], [], time.time()
    for _ in range(n):
        r = c.execute("select id from homes where rowid=?", (random.randint(lo, hi),)).fetchone()
        if not r:
            continue
        a = engine.analyze(r[0])
        stats[(a["status"], a.get("matched"), a.get("risk") or a.get("thin") or "")] += 1
        basis[a.get("basis")] += 1
        matched[a.get("matched")] += 1
        if a.get("pct") is not None and a["status"] != "unavailable":
            pcts.append(a["pct"])
        if a["status"] == "flag":
            flagged.append(a)
        if county == "hamilton-oh":
            time.sleep(0.4)
    pcts.sort()
    out.write(f"status: {dict(stats)}\nbasis: {dict(basis)}\nmatched: {dict(matched)}\n")
    if pcts:
        out.write(f"value vs sales gap: p10 {pcts[len(pcts)//10]:.1%} median {pcts[len(pcts)//2]:.1%} "
                  f"p90 {pcts[len(pcts)*9//10]:.1%}\n")
    out.write(f"{time.time() - t0:.0f}s\n")
    for a in flagged[:5]:
        s = a["subject"]
        out.write(f"\n  FLAG {a['label']} ({s['acct']}) basis={a['basis']} value={s['value']:,.0f} sqft={s['sqft']:,.0f} "
                  f"yr={s['year']:.0f} style={s['cls']} nbhd={s['nbhd']} target={a['target']:,.0f} pct={a['pct']:.1%} "
                  f"save={a['low']}-{a['high']} rate={a['rate']:.4f} own={a.get('own_sale')} matched={a['matched']}\n")
        for k in a["comps"][:6]:
            out.write(f"     {k['address']:28} {k['sqft']:>6,.0f} {k['year']:.0f} {k['cls'][:12]:12} sold {k['sale_date']} "
                      f"{k['sale_price']:>9,.0f} adj {k['sale_adj']:>9,.0f} ${k['psf']:.0f}/sf  (county value {k['value']:,.0f})\n")
out.close()
print(open("probe/ohio_check.txt").read())
