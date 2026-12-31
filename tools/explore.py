"""Look inside candidate states' free property data: columns, sample rows, row counts, newest sale dates.
Runs on the GitHub runner (the dev container can't reach these hosts). Output: probe/explore.txt"""
import json, os, urllib.request, urllib.parse, traceback

os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")


def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(limit)


def section(title, fn):
    out.write(f"\n===== {title}\n")
    try:
        fn()
    except Exception:
        out.write(traceback.format_exc()[-1500:] + "\n")
    out.flush()


def md():
    meta = json.loads(get("https://opendata.maryland.gov/api/views/ed4q-f8tm.json"))
    out.write(f"name={meta.get('name')} rowsUpdatedAt={meta.get('rowsUpdatedAt')} viewLastModified={meta.get('viewLastModified')}\n")
    cols = [(c.get("fieldName"), c.get("name")) for c in meta.get("columns", [])]
    out.write(f"{len(cols)} columns\n")
    for f, n in cols:
        out.write(f"  {f} | {n}\n")
    rows = json.loads(get("https://opendata.maryland.gov/resource/ed4q-f8tm.json?$limit=2"))
    out.write(json.dumps(rows, indent=1)[:12000] + "\n")
    return cols


def md_counts():
    q = "https://opendata.maryland.gov/resource/ed4q-f8tm.json?$select=count(*)"
    out.write(get(q).decode()[:500] + "\n")


def fairfax():
    base = "https://services1.arcgis.com/ioennV6PpG5Xodq0/ArcGIS/rest/services/OpenData_A5/FeatureServer"
    layers = json.loads(get(base + "/layers?f=json"))
    for t in layers.get("tables", []) + layers.get("layers", []):
        name = t.get("name", "")
        if "Tax Administration" not in name:
            continue
        lid = t["id"]
        out.write(f"\n--- {lid} {name}\n")
        out.write("  fields: " + ", ".join(f["name"] for f in t.get("fields", [])) + "\n")
        cnt = json.loads(get(f"{base}/{lid}/query?where=1%3D1&returnCountOnly=true&f=json"))
        out.write(f"  count: {cnt}\n")
        s = json.loads(get(f"{base}/{lid}/query?where=1%3D1&outFields=*&resultRecordCount=2&f=json"))
        out.write("  sample: " + json.dumps([x.get('attributes') for x in s.get('features', [])])[:3000] + "\n")
        if "Sales" in name:
            st = json.loads(get(f"{base}/{lid}/query?where=1%3D1&outStatistics=" + urllib.parse.quote(json.dumps(
                [{"statisticType": "max", "onStatisticField": "SALEDT", "outStatisticFieldName": "mx"}])) + "&f=json"))
            out.write(f"  max sale: {st}\n")
        if "Assessed" in name:
            st = json.loads(get(f"{base}/{lid}/query?where=1%3D1&outFields=TAXYR&returnDistinctValues=true&f=json"))
            out.write(f"  tax years: {st}\n")


section("Maryland statewide assessments (Socrata ed4q-f8tm)", md)
section("Maryland row count", md_counts)
section("Fairfax County DTA tables", fairfax)
out.close()
