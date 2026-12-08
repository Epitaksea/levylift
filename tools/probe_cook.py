"""Probe Cook County open data: list Assessor datasets, their columns, sample rows, row counts."""
import json, urllib.request, urllib.parse, os
os.makedirs("probe", exist_ok=True)
out = open("probe/health.txt", "w")
def p(*a):
    print(*a); print(*a, file=out); out.flush()
def get(u, t=60):
    req = urllib.request.Request(u, headers={"User-Agent": "levylift-probe"})
    return json.load(urllib.request.urlopen(req, timeout=t))
D = "https://datacatalog.cookcountyil.gov"
try:
    cat = get("https://api.us.socrata.com/api/catalog/v1?domains=datacatalog.cookcountyil.gov&q=assessor&limit=60")
    for r in cat["results"]:
        x = r["resource"]; p("DS", x["id"], "|", x["name"], "|", x.get("updatedAt"))
except Exception as e:
    p("catalog ERR", e)
ids = ["y282-6ig3", "7pny-nedm"]
for i in ids:
    try:
        meta = get(f"{D}/api/views/{i}.json")
        p("\n==", i, meta.get("name"), "rows?", meta.get("rowsUpdatedAt"))
        p("COLS", [c["fieldName"] for c in meta.get("columns", [])])
        rows = get(f"{D}/resource/{i}.json?$limit=2&$order=:id")
        p("SAMPLE", json.dumps(rows)[:2500])
        cnt = get(f"{D}/resource/{i}.json?$select=count(*)")
        p("COUNT", cnt)
    except Exception as e:
        p("ERR", i, e)
for i in ["y282-6ig3", "7pny-nedm"]:
    try:
        r = get(f"{D}/resource/{i}.json?$select=year,count(*)&$group=year&$order=year DESC&$limit=4", 120)
        p("YEARS", i, r)
    except Exception as e:
        p("YEARS ERR", i, e)
