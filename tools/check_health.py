"""Probe: which tax year each Ohio county's bulk values are, and which fields the ArcGIS layers have.
Output: probe/health.txt"""
import collections, json, os, statistics, sys, urllib.parse, urllib.request, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "levylift"))
os.makedirs("probe", exist_ok=True)
os.environ.setdefault("LEVYLIFT_WORK", "/tmp")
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


def query(url, **params):
    params.setdefault("f", "json")
    params.setdefault("returnGeometry", "false")
    return getjson(f"{url}/query?{urllib.parse.urlencode(params)}")


for name, url, where in [("delaware", O.DELAWARE, "CLASS IN ('510','511')"),
                         ("fairfield", O.FAIRFIELD, "LUC IN ('510','511')"),
                         ("cuyahoga", O.CUYAHOGA, "tax_luc IN ('5100','5110')")]:
    try:
        meta = getjson(url + "?f=json")
        fields = [f["name"] for f in meta.get("fields", [])]
        say(f"== {name}: {len(fields)} fields")
        say("  fields:", ", ".join(fields))
        say("  editingInfo:", meta.get("editingInfo"))
        say("  description:", (meta.get("description") or "").replace("\n", " ")[:400])
        yearish = [f for f in fields if any(k in f.upper() for k in ("YR", "YEAR", "DATE", "TAX", "VAL", "MKT", "MARKET", "APPR", "ZIP", "CITY", "ADDR", "PADR", "SITUS"))]
        js = query(url, where=where, outFields=",".join(yearish), resultRecordCount=4)
        for f in js.get("features", [])[:4]:
            say("  sample:", json.dumps(f["attributes"])[:900])
        for f in yearish:
            if any(k in f.upper() for k in ("YR", "YEAR")) and "BUILT" not in f.upper() and f.upper() not in ("YRBLT", "YRBUILT"):
                st = query(url, where=where, groupByFieldsForStatistics=f,
                           outStatistics=json.dumps([{"statisticType": "count", "onStatisticField": f, "outStatisticFieldName": "n"}]))
                say(f"  counts by {f}:", [(x["attributes"].get(f), x["attributes"].get("n")) for x in st.get("features", [])][:20])
    except Exception as e:
        say(f"  {name} failed: {e}")

# Franklin: which tax years the value table has, and which one the parcel table's APRTOT matches
try:
    say("== franklin")
    appr, tax = O.franklin_urls()
    say("  files:", appr, tax)
    az = zipfile.ZipFile(O.fetch("franklin-appraisal", appr))
    tz = zipfile.ZipFile(O.fetch("franklin-tax", tax))
    apr = {}
    for r in O.tab_rows(az, "Parcel.txt"):
        if r.get("LUC") in O.SINGLE_FAMILY and r.get("PROPERTYCLASS") == "R":
            apr[r["PARCEL ID"]] = O.data.num(r.get("APRTOT"))
    years = collections.Counter()
    by = collections.defaultdict(lambda: collections.Counter())
    for r in O.tab_rows(tz, "Value.txt"):
        y = r.get("TaxYear")
        years[(y, r.get("ValueType"))] += 1
        pid = r.get("Parcel Id")
        if pid in apr and r.get("ValueType") in ("BASE", "TIF"):
            by[y][pid] += O.data.num(r.get("MarketLand")) + O.data.num(r.get("MarketImpr"))
    say("  Value.txt rows by (TaxYear, ValueType):", sorted(years.items())[:30])
    for y, vals in sorted(by.items()):
        rs = [apr[p] / v for p, v in vals.items() if v and apr.get(p)]
        if rs:
            say(f"  APRTOT / TaxYear {y} market: median {statistics.median(rs):.3f}, share equal {sum(abs(x - 1) < .005 for x in rs) / len(rs):.0%}, n={len(rs)}")
    say("  Parcel.txt columns:", ", ".join(next(iter([list(r.keys()) for r in O.tab_rows(az, "Parcel.txt")]))[:80]))
except Exception as e:
    say(f"  franklin failed: {e}")

# Summit: tax years in the value file
try:
    say("== summit")
    urls = O.summit_urls()
    say("  files:", urls)
    p = O.fetch("summit-aprval", urls["aprval"])
    ys = collections.Counter()
    head = None
    for r in O.zip_csv_rows(p):
        head = head or list(r.keys())
        ys[(r.get("TAXYR"), r.get("SEQ"))] += 1
    say("  aprval columns:", head)
    say("  rows by (TAXYR, SEQ):", sorted(ys.items())[:20])
    p2 = O.fetch("summit-pardat", urls["pardat"])
    for r in O.zip_csv_rows(p2):
        say("  pardat columns:", list(r.keys()))
        say("  pardat TAXYR sample:", r.get("TAXYR"))
        break
except Exception as e:
    say(f"  summit failed: {e}")
