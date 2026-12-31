"""List NYC assessment and annualized sales columns. Output: probe/explore.txt"""
import json, os, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
for ds in ("8y4t-faws", "w2pb-icbu"):
    u = f"https://api.us.socrata.com/api/catalog/v1?ids={ds}"
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        x = json.loads(r.read())["results"][0]["resource"]
    print(ds, x["columns_field_name"], file=out)
u = "https://data.cityofnewyork.us/resource/8y4t-faws.json?$where=year='2027' AND period='3' AND curtaxclass='1'&$limit=1".replace(" ", "%20")
with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
    print(json.dumps(json.loads(r.read())[0]), file=out)
out.close()
