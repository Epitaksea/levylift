"""Full field lists, counts and sample rows for candidate Ohio county parcel layers. Output: probe/oh8.txt"""
import json, os, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
LAYERS = {
    "lorain": "https://services1.arcgis.com/vGBb7WYV10mOJRNM/arcgis/rest/services/OwnershipParcels_2025_Public_View/FeatureServer/1",
    "lake": "https://gis.lakecountyohio.gov/arcgis/rest/services/Sharing/LCGIS_SHARE_2023/FeatureServer/0",
    "delaware": "https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/Parcel/FeatureServer/0",
    "greene": "https://gis.greenecountyohio.gov/webgis2/rest/services/OpenData/OpenData/MapServer/1",
    "fairfield": "https://services2.arcgis.com/L7YSCDUQyC7Biss6/arcgis/rest/services/ParcelBoundaries/FeatureServer/0",
    "stark": "https://scgisa.starkcountyohio.gov/arcgis/rest/services/Auditor/StarkCountyParcels/FeatureServer/0",
    "stark_sales": "https://scgisa.starkcountyohio.gov/arcgis/rest/services/Auditor/StarkCountySales/MapServer/0",
    "trumbull_sales": "https://webgis.co.trumbull.oh.us/gisserver/rest/services/Maps/Sales/MapServer/0",
}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


os.makedirs("probe", exist_ok=True)
out = open("probe/oh8.txt", "w")
for name, lu in LAYERS.items():
    try:
        info = get(lu + "?f=json")
        fields = [f["name"] for f in info.get("fields") or []]
        cnt = get(lu + "/query?where=1%3D1&returnCountOnly=true&f=json").get("count")
        q = get(lu + "/query?" + urllib.parse.urlencode({"where": "1=1", "outFields": "*", "resultRecordCount": 2,
                                                         "returnGeometry": "false", "f": "json"}))
        out.write(f"\n=== {name}: {cnt} rows | maxRecordCount {info.get('maxRecordCount')} | "
                  f"edited {info.get('editingInfo', {}).get('lastEditDate')}\nfields: {fields}\n")
        for f in q.get("features", [])[:2]:
            a = {k: v for k, v in f["attributes"].items() if v not in (None, "", " ", 0)}
            out.write("  " + json.dumps(a)[:3500] + "\n")
    except Exception as e:
        out.write(f"\n=== {name}: ERROR {type(e).__name__}: {e}\n")
    out.flush()
out.close()
print(open("probe/oh8.txt").read()[:30000])
