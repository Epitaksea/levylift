"""NYC class 1 feasibility: find the assessment and sales datasets, their fields, and how many homes the cap
leaves at the 6% ratio (the only ones a lower market value would help). Output: probe/explore.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()
def js(u):
    return json.loads(get(u))
def p(*a):
    print(*a, file=out, flush=True)
for q in ["property valuation assessment", "rolling sales", "annualized sales", "citywide sales"]:
    try:
        d = js("https://api.us.socrata.com/api/catalog/v1?domains=data.cityofnewyork.us&limit=8&q=" + urllib.parse.quote(q))
        p("== catalog:", q)
        for r in d["results"]:
            x = r["resource"]
            p(" ", x["id"], "|", x["name"], "| updated", x.get("data_updated_at"), "| cols", len(x.get("columns_field_name", [])))
    except Exception as e:
        p("catalog err", q, e)
for ds in ["8y4t-faws", "w2pb-icbu", "usep-8jbt"]:
    try:
        rows = js(f"https://data.cityofnewyork.us/resource/{ds}.json?$limit=2")
        p("== sample", ds)
        for r in rows:
            p(json.dumps(r)[:3000])
    except Exception as e:
        p("sample err", ds, e)
out.close()
