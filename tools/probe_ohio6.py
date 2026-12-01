"""Cuyahoga County: what's in its public GIS tax parcel tables? Output: probe/oh6_cuyahoga.txt"""
import json, os, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
ITEMS = ["ffaaa1651d5540419469375d680f3245", "7f830d017ef94d029824530761115be9"]


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


os.makedirs("probe", exist_ok=True)
out = open("probe/oh6_cuyahoga.txt", "w")
for item in ITEMS:
    try:
        meta = get(f"https://www.arcgis.com/sharing/rest/content/items/{item}?f=json")
        out.write(f"\n=== {item}: {meta.get('title')} | owner {meta.get('owner')} | modified {meta.get('modified')} | "
                  f"url {meta.get('url')}\n{(meta.get('snippet') or '')[:300]}\n")
        url = meta.get("url")
        if not url:
            continue
        svc = get(url + "?f=json")
        layers = svc.get("layers", []) + svc.get("tables", [])
        out.write(f"layers/tables: {[(l['id'], l['name']) for l in layers]}\n")
        for l in layers[:6]:
            lu = f"{url}/{l['id']}"
            info = get(lu + "?f=json")
            fields = [(f["name"], f.get("type", "").replace("esriFieldType", "")) for f in info.get("fields", [])]
            out.write(f"\n-- {l['id']} {l['name']} fields ({len(fields)}): {fields}\n")
            cnt = get(lu + "/query?where=1%3D1&returnCountOnly=true&f=json")
            out.write(f"count: {cnt}\n")
            q = get(lu + "/query?" + urllib.parse.urlencode({"where": "1=1", "outFields": "*", "resultRecordCount": 3,
                                                             "returnGeometry": "false", "f": "json"}))
            for feat in q.get("features", [])[:3]:
                out.write("  " + json.dumps(feat.get("attributes"))[:2500] + "\n")
    except Exception as e:
        out.write(f"ERROR {item}: {type(e).__name__}: {e}\n")
out.close()
print(open("probe/oh6_cuyahoga.txt").read()[:5000])
