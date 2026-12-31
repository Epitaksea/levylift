"""Williamson CAD datasets: columns and one sample row each. Output: probe/explore.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
def js(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return json.loads(r.read())
def p(*a): print(*a, file=out, flush=True)
for ds in ("ai3c-c9pf", "553d-hn26", "cvyp-ab5t", "xs93-mfpk", "2a8c-uwfx", "nbn7-h4pp"):
    try:
        rows = js(f"https://data.wcad.org/resource/{ds}.json?$limit=1")
        n = js(f"https://data.wcad.org/resource/{ds}.json?$select=count(*)")
        p("==", ds, n, json.dumps(rows[0])[:2500])
    except Exception as e:
        p("err", ds, e)
for ds, col in (("ai3c-c9pf", None),):
    pass
out.close()
