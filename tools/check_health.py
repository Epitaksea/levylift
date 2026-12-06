"""Probe 3: Clermont open data catalog; Ohio statewide parcels (OGRIP); Lake/Warren/Licking/Mahoning layers. Output: probe/health.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = []
def say(*a):
    line = " ".join(str(x) for x in a); print(line, flush=True); out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return json.loads(r.read().decode("utf-8", "replace"))
def tryit(name, f):
    try: f()
    except Exception as e: say(f"  {name} failed: {e}")
def layer(url, where="1=1", n=1):
    meta = get(url + "?f=json")
    say(f"   {meta.get('name')} fields: {', '.join(f['name'] for f in meta.get('fields') or [])[:2500]}")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "resultRecordCount": n, "returnGeometry": "false", "f": "json"})
    for f in get(f"{url}/query?{q}").get("features", []):
        say("   sample:", json.dumps(f["attributes"])[:2000])
def clermont():
    j = get("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": "opendata.clermontauditor.org", "limit": 400}))
    say("== clermont catalog:", j.get("resultSetSize"))
    for r in j.get("results", []):
        res = r["resource"]
        cols = res.get("columns_field_name", [])
        if any(k in " ".join(cols).lower() for k in ("sqft", "sq_ft", "living", "finished", "year_built", "yrblt", "sale")):
            say(f"  {res['id']} | {res['name']} | {res.get('type')} | cols: {', '.join(cols)[:1200]}")
tryit("clermont", clermont)
def ogrip():
    j = get("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": "Ohio Statewide Parcels", "f": "json", "num": 20}))
    for it in j.get("results", []):
        say(f"  item {it['id']} | {it['title']} | {it['type']} | {it.get('url')} | owner {it.get('owner')}")
    for it in j.get("results", []):
        if it.get("url") and "Feature" in (it.get("type") or ""):
            u = it["url"].rstrip("/")
            if not u.split("/")[-1].isdigit():
                u += "/0"
            say(f"== {it['title']}"); tryit("ogrip layer", lambda: layer(u, n=2)); break
tryit("ogrip", ogrip)
for name, url in (("lake assessment parcels", "https://gis.lakecountyohio.gov/arcgis/rest/services/Auditor/Auditor_AssessmentParcels/MapServer"),
                  ("lake parcels", "https://gis.lakecountyohio.gov/arcgis/rest/services/GIS/GIS_Parcels_WGS84/FeatureServer/0")):
    def go(url=url, name=name):
        m = get(url + "?f=json")
        say(f"== {name}:", [(l["id"], l["name"]) for l in m.get("layers", [])] or m.get("name"))
        if m.get("layers"):
            layer(f"{url}/{m['layers'][0]['id']}")
        else:
            layer(url)
    tryit(name, go)
