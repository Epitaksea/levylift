"""Probe 2: Franklin and Delaware value years. Output: probe/health.txt"""
import collections, json, os, re, statistics, sys, urllib.parse, urllib.request, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "levylift"))
os.makedirs("probe", exist_ok=True)
import counties_ohio as O  # noqa: E402

out = []


def say(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")


UA = {"User-Agent": "Mozilla/5.0 (LevyLift)"}


def getjson(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def key(p):
    return re.sub(r"\D", "", p or "")


try:
    say("== franklin")
    appr, tax = O.franklin_urls()
    az = zipfile.ZipFile(O.fetch("franklin-appraisal", appr))
    tz = zipfile.ZipFile(O.fetch("franklin-tax", tax))
    say("  appraisal zip:", az.namelist())
    say("  tax zip:", tz.namelist())
    apr, ids = {}, []
    for r in O.tab_rows(az, "Parcel.txt"):
        if r.get("LUC") in O.SINGLE_FAMILY and r.get("PROPERTYCLASS") == "R":
            apr[key(r["PARCEL ID"])] = O.data.num(r.get("APRTOT"))
            if len(ids) < 3:
                ids.append(r["PARCEL ID"])
    say("  Parcel.txt ids look like:", ids)
    by = collections.defaultdict(collections.Counter)
    vid = []
    for r in O.tab_rows(tz, "Value.txt"):
        if len(vid) < 3:
            vid.append(r.get("Parcel Id"))
        k = key(r.get("Parcel Id"))
        if k in apr and r.get("ValueType") in ("BASE", "TIF"):
            by[r.get("TaxYear")][k] += O.data.num(r.get("MarketLand")) + O.data.num(r.get("MarketImpr"))
    say("  Value.txt ids look like:", vid)
    for y, vals in sorted(by.items()):
        rs = [apr[p] / v for p, v in vals.items() if v and apr.get(p)]
        if rs:
            q = statistics.quantiles(rs, n=10)
            say(f"  APRTOT / TaxYear {y}: n={len(rs)} median {statistics.median(rs):.3f} p10 {q[0]:.3f} p90 {q[-1]:.3f} "
                f"equal {sum(abs(x - 1) < .005 for x in rs) / len(rs):.0%}")
    both = [p for p in by.get("2026", {}) if p in by.get("2025", {})]
    rs = [by["2026"][p] / by["2025"][p] for p in both if by["2025"][p]]
    if rs:
        say(f"  TY2026 / TY2025 for the {len(rs)} parcels with both: median {statistics.median(rs):.3f}")
    for name in az.namelist():
        if name.lower().endswith(".txt"):
            with az.open(name) as f:
                head = f.readline().decode("utf-8-sig", "replace").strip()
            say(f"  {name} columns: {head[:400]}")
except Exception as e:
    say(f"  franklin failed: {e}")

try:
    say("== delaware services")
    js = getjson("https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services?f=json")
    names = [s.get("name") for s in js.get("services", [])]
    say("  services:", names[:200])
    rows = list(O.arcgis_rows(O.DELAWARE, "CLASS IN ('510','511')", ["OBJECTID", "MARKET_TOT", "SALE_DATE", "SALE_AMNT"], oid="OBJECTID"))
    vals = [r["MARKET_TOT"] for r in rows if r.get("MARKET_TOT")]
    say(f"  single-family MARKET_TOT: n={len(vals)} median {statistics.median(vals):,.0f}")
    rs = [r["SALE_AMNT"] / r["MARKET_TOT"] for r in rows if r.get("SALE_AMNT") and r.get("MARKET_TOT")
          and r.get("SALE_DATE") and r["SALE_DATE"] >= 1735689600000 and r["SALE_AMNT"] > 50000]
    say(f"  2025-26 sales / MARKET_TOT: n={len(rs)} median {statistics.median(rs):.3f}")
except Exception as e:
    say(f"  delaware failed: {e}")
