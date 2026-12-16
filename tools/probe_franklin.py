"""Do Franklin County's newest files carry 2026 values? Writes probe/health.txt."""
import collections, io, os, statistics, sys, urllib.request, zipfile, csv
sys.path.insert(0, "levylift")
os.makedirs("probe", exist_ok=True)
out = open("probe/health.txt", "w")
def say(*a):
    print(*a); print(*a, file=out); out.flush()
from counties_ohio import franklin_urls, SINGLE_FAMILY
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (LevyLift data loader)"})
    return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=600).read()))
def rows(z, name):
    n = next(x for x in z.namelist() if x.lower().endswith(name.lower()))
    with z.open(n) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "latin-1"), delimiter="\t")
appr, tax = franklin_urls()
say("files:", appr, tax)
az = get(appr)
apr = {}
for r in rows(az, "Parcel.txt"):
    if r.get("LUC") in SINGLE_FAMILY and r.get("PROPERTYCLASS") == "R":
        try: apr[r["PARCEL ID"]] = float(r.get("APRTOT") or 0)
        except ValueError: pass
say("single-family parcels:", len(apr), "median APRTOT:", statistics.median(v for v in apr.values() if v))
say("Parcel.txt columns with YEAR/YR:", [k for k in r.keys() if "Y" in k.upper() and ("YEAR" in k.upper() or "YR" in k.upper())])
tz = get(tax)
by = collections.defaultdict(dict)
types = collections.Counter()
for r in rows(tz, "Value.txt"):
    pid = r.get("Parcel Id")
    if pid in apr and r.get("ValueType") in ("BASE", "TIF"):
        try: v = float(r.get("MarketLand") or 0) + float(r.get("MarketImpr") or 0)
        except ValueError: continue
        by[r.get("TaxYear")][pid] = by[r.get("TaxYear")].get(pid, 0) + v
        types[r.get("TaxYear")] += 1
say("Value.txt tax years:", dict(types))
for y, d in sorted(by.items()):
    common = [p for p in d if apr.get(p)]
    if not common: continue
    ratio = statistics.median(apr[p] / d[p] for p in common if d[p])
    say(f"TaxYear {y}: median market {statistics.median(d.values()):,.0f}; APRTOT / this year = {ratio:.3f} over {len(common):,} parcels")
