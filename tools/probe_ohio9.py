"""Code values for the Lorain, Delaware and Fairfield layers. Output: probe/oh9.txt"""
import json, os, urllib.parse, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
L = {"lorain": ("https://services1.arcgis.com/vGBb7WYV10mOJRNM/arcgis/rest/services/OwnershipParcels_2025_Public_View/FeatureServer/1",
                ["USECD", "LASTSALEVALID", "CLASSCD", "MUNICIPALITY"], "USECD='510'", "LASTSALEDATE"),
     "delaware": ("https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/Parcel/FeatureServer/0",
                  ["CLASS", "MUN_NAME", "TWP_NAME"], "CLASS='510'", "SALE_DATE"),
     "fairfield": ("https://services2.arcgis.com/L7YSCDUQyC7Biss6/arcgis/rest/services/ParcelBoundaries/FeatureServer/0",
                   ["LUC", "SALEVAL", "SALETYPE", "MCITYNAME", "SALEYEAR"], "LUC='510'", "SALEDT")}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return json.loads(r.read().decode())
os.makedirs("probe", exist_ok=True); out = open("probe/oh9.txt", "w")
for name, (lu, fields, where, datef) in L.items():
    for f in fields:
        q = urllib.parse.urlencode({"where": where if f not in ("USECD", "CLASS", "LUC") else "1=1", "groupByFieldsForStatistics": f,
             "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID" if name != "fairfield" else "FID", "outStatisticFieldName": "n"}]), "f": "json"})
        try:
            js = get(f"{lu}/query?{q}")
            rows = sorted(((x["attributes"][f], x["attributes"]["n"]) for x in js.get("features", [])), key=lambda t: -t[1])
            out.write(f"{name}.{f}: {rows[:25]} {js.get('error', '')}\n")
        except Exception as e:
            out.write(f"{name}.{f}: ERROR {e}\n")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "orderByFields": f"{datef} DESC", "resultRecordCount": 3, "returnGeometry": "false", "f": "json"})
    try:
        for x in get(f"{lu}/query?{q}").get("features", []):
            a = {k: v for k, v in x["attributes"].items() if v not in (None, "", " ", 0)}
            out.write(f"  newest sale row: {json.dumps(a)[:1500]}\n")
    except Exception as e:
        out.write(f"  newest: ERROR {e}\n")
out.close(); print(open("probe/oh9.txt").read())
