"""Probe: data sources for more Ohio counties (Clermont, Greene, Butler, Montgomery, Stark). Output: probe/health.txt"""
import io, json, os, re, urllib.parse, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = []
def say(*a):
    line = " ".join(str(x) for x in a); print(line, flush=True); out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
def get(url, raw=False, n=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        b = r.read() if n is None else r.read(n)
    return b if raw else json.loads(b.decode("utf-8", "replace"))
def tryit(name, f):
    try: f()
    except Exception as e: say(f"  {name} failed: {e}")
def layer(url, where="1=1"):
    meta = get(url + "?f=json")
    say(f"   fields: {', '.join(f['name'] for f in meta.get('fields', []))[:3000]}")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "resultRecordCount": 2, "returnGeometry": "false", "f": "json"})
    for f in get(f"{url}/query?{q}").get("features", []):
        say("   sample:", json.dumps(f["attributes"])[:2500])
    say("   count:", get(f"{url}/query?" + urllib.parse.urlencode({"where": where, "returnCountOnly": "true", "f": "json"})).get("count"))
# Clermont: Tyler Data & Insights (Socrata)
def clermont():
    j = get("https://opendata.clermontauditor.org/api/views.json?limit=200")
    say("== clermont datasets:", len(j))
    for v in j:
        say(f"  {v['id']} | {v['name']} | rows? {v.get('rowsUpdatedAt')} | cols: {', '.join(c['fieldName'] for c in v.get('columns', []))[:600]}")
tryit("clermont", clermont)
# Greene: hub item -> service
def greene():
    it = get("https://www.arcgis.com/sharing/rest/content/items/9a203896be6c44f083080c4bf22f9358?f=json")
    say("== greene item:", it.get("title"), it.get("url"))
    url = it["url"].rstrip("/")
    meta = get(url + "?f=json")
    say("  layers:", [(l["id"], l["name"]) for l in meta.get("layers", []) + meta.get("tables", [])])
    for l in meta.get("layers", [])[:2] + meta.get("tables", [])[:3]:
        say(f"  -- layer {l['id']} {l['name']}"); tryit("greene layer", lambda: layer(f"{url}/{l['id']}"))
tryit("greene", greene)
# Butler and Montgomery: ArcGIS REST directories
for name, root in (("butler", "https://maps.butlercountyauditor.org/arcgis/rest/services"),
                   ("montgomery", "https://gis.mcohio.org/arcgis/rest/services"),
                   ("montgomery2", "https://gis.mcohio.org/server/rest/services")):
    def walk(root=root, name=name):
        j = get(root + "?f=json")
        say(f"== {name} folders:", j.get("folders"), "services:", [(s["name"], s["type"]) for s in j.get("services", [])])
        for fo in (j.get("folders") or [])[:12]:
            k = get(f"{root}/{fo}?f=json")
            say(f"  {fo}:", [(s["name"], s["type"]) for s in k.get("services", [])])
    tryit(name, walk)
def butler_parcels():
    for svc in ("TopographyData/MapServer", "Parcels/MapServer", "ParcelData/MapServer"):
        try:
            meta = get(f"https://maps.butlercountyauditor.org/arcgis/rest/services/{svc}?f=json")
            say(f"== butler {svc}:", [(l["id"], l["name"]) for l in meta.get("layers", []) + meta.get("tables", [])])
        except Exception as e:
            say(f"  butler {svc}: {e}")
tryit("butler parcels", butler_parcels)
# Montgomery downloads page
def mont_page():
    html = get("https://www.mcohio.org/631/GIS-Downloads", raw=True).decode("utf-8", "replace")
    say("== montgomery page links:", sorted(set(re.findall(r'href="([^"]+)"', html)))[:200])
tryit("montgomery page", mont_page)
# Stark CAMA zip
def stark():
    b = get("https://scwebnet.starkcountyohio.gov/cama_public/cama_data_stark_oh.zip", raw=True)
    z = zipfile.ZipFile(io.BytesIO(b))
    say("== stark zip", len(b), [(i.filename, i.file_size) for i in z.infolist()])
    for i in z.infolist()[:12]:
        with z.open(i) as f:
            head = f.read(1500).decode("latin-1")
        say(f"  -- {i.filename}:", head.replace("\r", "")[:900])
tryit("stark", stark)
