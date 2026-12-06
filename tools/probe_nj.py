"""New Jersey backtest. For each home with a usable 2025-27 sale, hide that sale, estimate the home's value
from other sales nearby, apply the Chapter 123 test, and score against what the home actually sold for.
Output: probe/nj_backtest.txt"""
import collections, os, re, statistics as st, urllib.request, zipfile
from pypdf import PdfReader
os.makedirs("probe", exist_ok=True); os.makedirs("nj", exist_ok=True)
B = "https://www.nj.gov/treasury/taxation/"
FILES = {"ch123_2027.pdf": B + "pdf/lpt/chap123/2027CH123.pdf", "modiv2026.zip": B + "pdf/lpt/modiv-2026.zip",
         "ytd2027.zip": B + "lpt/statdata/YTDSR1A2027.zip"}
for y in range(2020, 2027):
    FILES[f"sales{y}.zip"] = B + f"lpt/statdata/Sales{y}.zip"
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
for name, url in FILES.items():
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=900) as r, open("nj/" + name, "wb") as f:
        while (b := r.read(1 << 20)):
            f.write(b)
REVAL = set()
for yr in (2027, 2026):
    for u in (f"{B}pdf/lpt/revaluation/{yr}RevalList.pdf", f"https://www.nj.gov/www.nj.gov/treasury/taxation/pdf/lpt/revaluation/{yr}RevalList.pdf"):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
            open(f"nj/reval{yr}.pdf", "wb").write(urllib.request.urlopen(req, timeout=120).read())
            txt = "\n".join((pg.extract_text() or "") for pg in PdfReader(f"nj/reval{yr}.pdf").pages)
            codes = {a + b for a, b in re.findall(r"\b(\d{2})-?(\d{2})\s+[A-Z]", txt)}
            log(f"reval list {yr}: {len(codes)} districts from {u}")
            if yr == 2027: REVAL |= codes
            break
        except Exception as e:
            log(f"reval list {yr} not at {u}: {e}")
clr = {}
for p in PdfReader("nj/ch123_2027.pdf").pages:
    for line in (p.extract_text() or "").splitlines():
        m = re.match(r"\s*(\d{4})\s+(.+?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", line)
        if m:
            a = min(float(m[3]), 100.0)  # ratios over 100% count as 100%
            clr[m[1]] = (a, round(a * 0.85, 2), round(a * 1.15, 2))
COUNTY = {"01": "Atlantic", "02": "Bergen", "03": "Burlington", "04": "Camden", "05": "Cape May", "06": "Cumberland",
          "07": "Essex", "08": "Gloucester", "09": "Hudson", "10": "Hunterdon", "11": "Mercer", "12": "Middlesex",
          "13": "Monmouth", "14": "Morris", "15": "Ocean", "16": "Passaic", "17": "Salem", "18": "Somerset",
          "19": "Sussex", "20": "Union", "21": "Warren"}
def num(s):
    s = s.strip(); return int(s) if s.isdigit() else 0
def bkey(b):  # "00171" / "171" / "171.02" -> "171" / "171.02"
    b = b.strip().upper()
    if "." in b:
        a, c = b.split(".", 1); return (a.lstrip("0") or "0") + "." + c.strip()
    return b.lstrip("0") or "0"
def key(d, block, bsuf, lot, lsuf):
    b = bkey(block) + ("." + bsuf.strip().lstrip(".") if bsuf.strip() else "")
    l = bkey(lot) + ("." + lsuf.strip().lstrip(".") if lsuf.strip() else "")
    return (d, b, l)
# MOD IV: 2026 assessment, census tract, condo or house, year built
mod = {}
samples = []
z = zipfile.ZipFile("nj/modiv2026.zip")
for info in z.infolist():
    with z.open(info) as f:
        for raw in f:
            l = raw.decode("latin-1").rstrip("\r\n")
            if len(l) < 691 or l[55:58].strip() != "2":
                continue
            k = key(l[0:4], l[4:13], "", l[13:22], "")
            desc = l[83:98].upper(); qual = l[22:33].strip().upper()
            cls = "condo" if "CONDO" in desc or qual.startswith("C") else "house"
            mod[k] = None if k in mod else (num(l[438:447]), l[550:555].strip(), cls, num(l[415:419]))
            if len(samples) < 8 and len(mod) % 300000 == 1:
                samples.append(k)
log("MOD IV homes:", len(mod), "ambiguous keys (condo buildings etc.):", sum(v is None for v in mod.values()))
# Sales
sqft_of = {}
sales = []
ssamp = []
for name in sorted(n for n in FILES if n.endswith(".zip") and n != "modiv2026.zip"):
    z = zipfile.ZipFile("nj/" + name)
    for info in z.infolist():
        with z.open(info) as f:
            for raw in f:
                l = raw.decode("latin-1").rstrip("\r\n")
                if len(l) < 663 or l[626:629].strip() != "2":
                    continue
                k = key(l[0:4], l[350:355], l[355:359], l[359:364], l[364:368])
                sqft, yr = num(l[656:663]), num(l[652:656])
                if sqft:
                    sqft_of[k] = sqft
                usable = l[33] == "U" and not l[34:37].strip() and not l[638:641].strip()
                price = num(l[46:55]) or num(l[37:46]); dd = l[338:344]
                if not usable or price < 50000 or not dd.isdigit():
                    continue
                d = f"20{dd[0:2]}-{dd[2:4]}-{dd[4:6]}"
                if "2025-10-01" <= d <= "2026-10-01" and l[0:4] in clr and l[624:626] == "26" and num(l[73:82]) > 0:
                    sales.append((k, price, d, sqft, yr, num(l[73:82])))
                    if len(ssamp) < 8 and len(sales) % 5000 == 1:
                        ssamp.append(k)
log("SR1A sample keys:", ssamp)
latest = {}
for s in sales:
    if s[0] not in latest or s[2] > latest[s[0]][2]:
        latest[s[0]] = s
matched = sum(k in mod for k in latest)
log(f"usable home sales 2025-10-01..2026-10-01: {len(latest):,}; matched to MOD IV: {matched:,} ({matched/max(len(latest),1):.0%})")
# Records: k, price, date, sqft, year, assessed, tract, cls
recs = []
skipped = collections.Counter()
for k, price, d, sqft, yr, av in latest.values():
    m = mod.get(k)
    if not m:  # unmatched or a shared lot (condo building): no tract, style or reliable unit match
        skipped["unmatched_or_shared"] += 1
        continue
    if m[2] == "condo":
        skipped["condo"] += 1
        continue
    if k[0] in REVAL:
        skipped["reval_2027"] += 1
        continue
    sq = sqft or sqft_of.get(k)
    if not sq or sq < 300:
        sq = 0
    recs.append({"k": k, "price": price, "d": d, "sqft": sq, "year": m[3] or yr, "av": av, "tract": m[1],
                 "cls": m[2], "dist": k[0]})
log("houses with a clean match and 2026 assessment:", len(recs), "with living space:", sum(1 for r in recs if r["sqft"]), dict(skipped))
# Monthly market index per county: median price / 2026 assessment, relative to Oct 2026
by = collections.defaultdict(lambda: collections.defaultdict(list))
for r in recs:
    by[r["dist"][:2]][r["d"][:7]].append(r["price"] / r["av"] / clr[r["dist"]][0] * 100)
index = {}
for c, months in by.items():
    med = {m: st.median(v) for m, v in months.items() if len(v) >= 20}
    near = [med[m] for m in med if "2026-08" <= m <= "2026-12"]
    if not near:
        continue
    base = st.median(near)
    index[c] = {m: base / st.median([med[k] for k in med if abs((int(k[:4]) - int(m[:4])) * 12 + int(k[5:7]) - int(m[5:7])) <= 1]) for m in med}
def adj(r):
    f = index.get(r["dist"][:2], {})
    if not f:
        return r["price"]
    m = r["d"][:7]
    if m not in f:
        m = min(f, key=lambda x: abs((int(x[:4]) - int(m[:4])) * 12 + int(x[5:7]) - int(m[5:7])))
    return r["price"] * f[m]
USE_INDEX = False  # second run: plain sale prices inside the July 2025 - October 1, 2026 window boards use
for r in recs:
    r["adj"] = adj(r) if USE_INDEX else r["price"]
groups = collections.defaultdict(list); dgroups = collections.defaultdict(list)
for r in recs:
    groups[(r["dist"], r["tract"], r["cls"])].append(r); dgroups[(r["dist"], r["cls"])].append(r)
def sq_comps(s, level):
    pool = groups[(s["dist"], s["tract"], s["cls"])] if level < 2 and s["tract"] else dgroups[(s["dist"], s["cls"])]
    lo, hi, yrs = (0.8, 1.2, 15) if level == 0 else (0.75, 1.25, 25)
    return [r for r in pool if r is not s and r["sqft"] and lo * s["sqft"] <= r["sqft"] <= hi * s["sqft"]
            and (not s["year"] or not r["year"] or abs(r["year"] - s["year"]) <= yrs)]
def av_comps(s, level):
    pool = groups[(s["dist"], s["tract"], s["cls"])] if level == 0 and s["tract"] else dgroups[(s["dist"], s["cls"])]
    band = 0.15 if level < 2 else 0.25
    return [r for r in pool if r is not s and abs(r["av"] / s["av"] - 1) <= band]
def sq_pred(s):
    for level in (0, 1, 2):
        cs = sq_comps(s, level)
        if len(cs) >= 5: break
    if len(cs) < 5 or level == 2: return None
    cs = sorted(cs, key=lambda r: abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs((r["year"] or 0) - (s["year"] or 0)) / 40)[:10]
    psf = sorted(r["adj"] / r["sqft"] for r in cs)
    med = st.median(psf); q1, _, q3 = st.quantiles(psf, n=4, method="inclusive")
    scattered = (q3 - q1) / med > 0.30
    tpsf = med + (q3 - med) / 2 if scattered else med
    return s["av"] / (tpsf * s["sqft"]) * 100, len(cs), scattered
def av_pred(s):
    for level in (0, 1, 2):
        cs = av_comps(s, level)
        if len(cs) >= 5: break
    if len(cs) < 5: return None
    cs = sorted(cs, key=lambda r: abs(r["av"] / s["av"] - 1))[:10]
    mult = sorted(r["adj"] / r["av"] for r in cs)  # sale price per $1 of assessment
    med = st.median(mult); q1, _, q3 = st.quantiles(mult, n=4, method="inclusive")
    scattered = (q3 - q1) / med > 0.30
    m = med + (q3 - med) / 2 if scattered else med  # conservative when spread
    return 100 / m, len(cs), scattered, level
JAN15 = {"03", "08", "13"}
def run(name, subjects, pred):
    res = collections.defaultdict(collections.Counter)
    for s in subjects:
        avg, lo, hi = clr[s["dist"]]
        c = s["dist"][:2]
        true_ratio = s["av"] / s["adj"] * 100
        truth = true_ratio > hi
        res[c]["n"] += 1; res[c]["truth"] += truth; res[c]["raise_truth"] += true_ratio < lo
        p = pred(s)
        if p is None:
            res[c]["few"] += 1; continue
        pr, n, scattered = p[0], p[1], p[2]
        if pr < lo * 0.95:
            res[c]["raise"] += 1; res[c]["raise_ok"] += true_ratio < lo; res[c]["raise_wrong"] += truth
        for mg, tag in ((0.0, "m0"), (0.05, "m5"), (0.10, "m10")):
            if pr > hi * (1 + mg):
                res[c][tag] += 1; res[c][tag + "_ok"] += truth
        if pr > hi * 1.05 and n >= 7 and not scattered:
            res[c]["strong"] += 1; res[c]["strong_ok"] += truth
    log(f"\n=== {name}: {len(subjects):,} homes. truth = sold below assessment / upper limit (a win under Ch.123).")
    tot = collections.Counter(); tot_apr = collections.Counter()
    for c in sorted(res):
        r = res[c]; tot.update(r)
        if c not in JAN15: tot_apr.update(r)
        n = r["n"] or 1
        f = lambda t: f"{r[t]/n:5.1%} prec {r[t+'_ok']/max(r[t],1):4.0%}"
        log(f"{COUNTY.get(c,c):11s} n {r['n']:5,} truth {r['truth']/n:5.1%} few {r['few']/n:4.0%} | m0 {f('m0')} | m5 {f('m5')} | m10 {f('m10')} | strong {f('strong')} | raise-warn {r['raise']/n:4.1%} right {r['raise_ok']/max(r['raise'],1):4.0%} wrong-way {r['raise_wrong']/max(r['raise'],1):4.0%}")
    for lab, t in (("ALL", tot), ("APRIL-1 CTYS", tot_apr)):
        n = t["n"] or 1
        f = lambda k: f"{t[k]/n:5.1%} prec {t[k+'_ok']/max(t[k],1):4.0%}"
        log(f"{lab:12s} n {t['n']:,} truth {t['truth']/n:5.1%} few {t['few']/n:4.0%} | m0 {f('m0')} | m5 {f('m5')} | m10 {f('m10')} | strong {f('strong')} | raise-warn {t['raise']/n:4.1%} right {t['raise_ok']/max(t['raise'],1):4.0%}")
    return res
withsq = [r for r in recs if r["sqft"]]
run("SQ FT method, homes with living space", withsq, sq_pred)
run("ASSESSMENT method, same homes", withsq, av_pred)
run("ASSESSMENT method, all clean homes", recs, av_pred)
# Coverage: how many MOD IV houses (all, not only sold) have 5+ assessment comps in their town
byd = collections.defaultdict(list)
for r in recs: byd[(r["dist"], r["cls"])].append(r["av"])
import bisect
for v in byd.values(): v.sort()
cov = collections.Counter()
for k, m in mod.items():
    if not m or m[2] != "house" or not m[0] or k[0] in REVAL or k[0] not in clr: continue
    v = byd.get((k[0], "house"), [])
    n = bisect.bisect_right(v, m[0] * 1.25) - bisect.bisect_left(v, m[0] * 0.75)
    cov["all"] += 1; cov["ok"] += n >= 5; cov["jan15"] += k[0][:2] in JAN15
log(f"\ncoverage: {cov['ok']/max(cov['all'],1):.0%} of {cov['all']:,} NJ houses (excl. 2027 reval towns) have 5+ sales in their town assessed within 25%")
open("probe/nj_backtest.txt", "w").write("\n".join(out) + "\n")
