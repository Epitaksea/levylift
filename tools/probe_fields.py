"""Parcel number formats and city sources for Ohio counties. Output: probe/fields.txt"""
import itertools, json, os, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.abspath("levylift"))
os.makedirs("probe", exist_ok=True)
out = open("probe/fields.txt", "w")
import counties_ohio as co
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())
for name, url, where in (("delaware", co.DELAWARE, "CLASS IN ('510','511')"),
                         ("fairfield", co.FAIRFIELD, "LUC IN ('510','511')")):
    meta = get(url + "?f=json")
    out.write(f"\n== {name} fields: {[f['name'] for f in meta.get('fields', [])]}\n")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "resultRecordCount": 4, "f": "json",
                                "returnGeometry": "false"})
    for ft in get(url + "/query?" + q).get("features", []):
        out.write(json.dumps(ft["attributes"])[:1500] + "\n")
try:
    urls = co.summit_urls()
    out.write(f"\n== summit urls {urls}\n")
    for k in ("nxmp", "pardat"):
        if k in urls:
            p = co.fetch(f"summit-{k}", urls[k])
            for r in itertools.islice(co.zip_csv_rows(p), 4):
                out.write(f"{k}: {json.dumps(r)[:1200]}\n")
except Exception as e:
    out.write(f"summit error {e!r}\n")
for name, url in (("cuyahoga", co.CUYAHOGA),):
    q = urllib.parse.urlencode({"where": "1=1", "outFields": "parcel_id,parcel_city", "resultRecordCount": 3, "f": "json",
                                "returnGeometry": "false"})
    out.write(f"\n== {name}: {json.dumps(get(url + '/query?' + q).get('features'))[:600]}\n")
out.close()
print(open("probe/fields.txt").read())
