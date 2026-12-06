"""Probe 2: fields of Greene, Montgomery, Clermont sources; Stark transfers. Output: probe/health.txt"""
import io, json, os, re, urllib.parse, urllib.request, zipfile, csv, collections
os.makedirs("probe", exist_ok=True)
out = []
def say(*a):
    line = " ".join(str(x) for x in a); print(line, flush=True); out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
def get(url, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        b = r.read()
    return b if raw else json.loads(b.decode("utf-8", "replace"))
def tryit(name, f):
    try: f()
    except Exception as e: say(f"  {name} failed: {e}")
def layer(url, where="1=1"):
    meta = get(url + "?f=json")
    say(f"   name {meta.get('name')} maxRecord {meta.get('maxRecordCount')} fields: {', '.join(f['name'] for f in meta.get('fields') or [])}")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "resultRecordCount": 2, "returnGeometry": "false", "f": "json"})
    for f in get(f"{url}/query?{q}").get("features", []):
        say("   sample:", json.dumps(f["attributes"])[:3000])
    say("   count:", get(f"{url}/query?" + urllib.parse.urlencode({"where": where, "returnCountOnly": "true", "f": "json"})).get("count"))
say("== greene parcels"); tryit("greene", lambda: layer("https://gis.greenecountyohio.gov/webgis2/rest/services/OpenData/OpenData/MapServer/1"))
def greene_all():
    m = get("https://gis.greenecountyohio.gov/webgis2/rest/services/OpenData/OpenData/MapServer?f=json")
    say("   greene opendata layers:", [(l["id"], l["name"]) for l in m.get("layers", []) + m.get("tables", [])])
tryit("greene all", greene_all)
for svc in ("VantagePoints/AUDGIS_PUBLIC/MapServer", "TestData/mc_parcel_polygon/FeatureServer"):
    def mont(svc=svc):
        m = get(f"https://gis.mcohio.org/server/rest/services/{svc}?f=json")
        ls = m.get("layers", []) + m.get("tables", [])
        say(f"== montgomery {svc}:", [(l["id"], l["name"]) for l in ls])
        for l in ls[:6]:
            say(f"  -- {l['id']} {l['name']}"); tryit("mont layer", lambda: layer(f"https://gis.mcohio.org/server/rest/services/{svc}/{l['id']}"))
    tryit(f"montgomery {svc}", mont)
def clermont():
    for q in ("dwelling", "building", "sales", "parcel", "residential", "characteristics"):
        j = get("https://opendata.clermontauditor.org/api/catalog/v1?" + urllib.parse.urlencode({"q": q, "limit": 30}))
        for r in j.get("results", []):
            res = r["resource"]
            say(f"  [{q}] {res['id']} | {res['name']} | cols: {', '.join(res.get('columns_field_name', []))[:900]}")
tryit("clermont catalog", clermont)
for ds in ("mgkp-7yhm", "be5g-ew8c", "y78i-83qe", "8tsd-7bze", "we2p-mttt"):
    def cl(ds=ds):
        rows = get(f"https://opendata.clermontauditor.org/resource/{ds}.json?$limit=2")
        cnt = get(f"https://opendata.clermontauditor.org/resource/{ds}.json?$select=count(*)")
        say(f"== clermont {ds} count {cnt}:", json.dumps(rows)[:2500])
    tryit(f"clermont {ds}", cl)
def stark():
    b = get("https://scwebnet.starkcountyohio.gov/cama_public/cama_data_stark_oh.zip", raw=True)
    z = zipfile.ZipFile(io.BytesIO(b))
    with z.open("SC_EXP_TRANSFERS.csv") as f:
        r = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"))
        say("== stark transfers fields:", r.fieldnames)
        n = 0; val = collections.Counter(); yrs = collections.Counter()
        for row in r:
            n += 1
            if n <= 4: say("  ", json.dumps(row)[:800])
            for k in row:
                if "VALID" in k.upper() or "ARMS" in k.upper() or "TYPE" in k.upper():
                    val[(k, row[k])] += 1
            d = row.get("SALE_DATE") or row.get("TRANSFER_DATE") or ""
            yrs[d[-4:] if "/" in d else d[:4]] += 1
        say("  rows", n, "codes:", val.most_common(30)); say("  years:", sorted(yrs.items())[-8:])
    with z.open("SC_EXP_BASE.csv") as f:
        r = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"))
        uc = collections.Counter(); ty = collections.Counter()
        for row in r:
            uc[(row["USE_CODE"], row["USE_DESCRIPTION"])] += 1; ty[row["TAX_YEAR"]] += 1
        say("  base tax years:", ty.most_common(5)); say("  use codes:", uc.most_common(15))
tryit("stark", stark)
