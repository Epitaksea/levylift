"""Probe: fields and samples of candidate Ohio county data sources. Output: probe/health.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = []


def say(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")


UA = {"User-Agent": "Mozilla/5.0 (LevyLift)"}


def get(url, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        b = r.read()
    return b if raw else json.loads(b.decode("utf-8", "replace"))


SOURCES = {
    "stark parcels": "https://scgisa.starkcountyohio.gov/arcgis/rest/services/Auditor/ParcelData/FeatureServer",
    "stark sales": "https://scgisa.starkcountyohio.gov/arcgis/rest/services/Auditor/StarkCountySales/FeatureServer/0",
}
for name, url in SOURCES.items():
    try:
        meta = get(url + "?f=json")
        layers = meta.get("layers") or []
        if layers:
            say(f"== {name}: layers", [(l["id"], l["name"]) for l in layers])
            url = f"{url}/{layers[0]['id']}"
            meta = get(url + "?f=json")
        fields = [f["name"] for f in meta.get("fields", [])]
        say(f"== {name}: {len(fields)} fields:", ", ".join(fields))
        q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "resultRecordCount": 3, "returnGeometry": "false", "f": "json"})
        for f in get(f"{url}/query?{q}").get("features", []):
            say("  sample:", json.dumps(f["attributes"])[:1500])
        q = urllib.parse.urlencode({"where": "1=1", "returnCountOnly": "true", "f": "json"})
        say("  count:", get(f"{url}/query?{q}").get("count"))
    except Exception as e:
        say(f"  {name} failed: {e}")

for name, url in {"montgomery gis downloads": "https://www.mcohio.org/631/GIS-Downloads",
                  "lucas file downloads": "https://www.lucascountyohioauditor.gov/areis",
                  "stark data availability": "https://starkcountyohio.gov/government/offices/information_technology/geographic_information_systems/data_availability.php",
                  "lorain auditor": "https://www.loraincountyauditor.gov/"}.items():
    try:
        html = get(url, raw=True).decode("utf-8", "replace")
        import re
        links = sorted(set(re.findall(r'href="([^"]+\.(?:zip|mdb|accdb|csv|xlsx|txt)[^"]*)"', html, re.I)))
        say(f"== {name}: {len(html)} bytes; data links:", links[:30])
        for kw in ("CAMA", "download", "Download", "AREIS", "Access"):
            i = html.find(kw)
            if i >= 0:
                say(f"  near '{kw}':", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html[max(0, i - 200): i + 300]))[:400])
                break
    except Exception as e:
        say(f"  {name} failed: {e}")
