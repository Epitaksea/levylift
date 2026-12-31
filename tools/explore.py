"""Texas: Fort Bend 2026 export links, Williamson's Socrata catalog, Denton's extract page. Output: probe/explore.txt"""
import json, os, re, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()
def p(*a): print(*a, file=out, flush=True)
try:
    h, _ = get("https://www.fbcad.org/certified-and-supplements-reports/")
    for l in sorted(set(re.findall(r'href="([^"]+)"', h))):
        if "/2026/" in l or "/2025/1" in l: p("FB", l)
except Exception as e: p("FB err", e)
for u in ["https://data.wcad.org/api/catalog/v1?q=propertydataexport&limit=20", "https://api.us.socrata.com/api/catalog/v1?domains=data.wcad.org&limit=30"]:
    try:
        d = json.loads(get(u)[0])
        for r in d.get("results", []):
            x = r["resource"]; p("WC", x["id"], "|", x["name"], "|", x.get("data_updated_at"), "| cols", len(x.get("columns_field_name", [])))
    except Exception as e: p("WC err", u, e)
for u in ["https://www.dentoncad.com/?p=2815", "https://www.dentoncad.com/data-extracts/", "https://dentoncad.com/data-extracts/"]:
    try:
        h, f = get(u); p("DN", u, "->", f)
        for l in sorted(set(re.findall(r'href="([^"]+)"', h))):
            if re.search(r"(zip|csv|gdb|dbf|extract|export|schema)", l, re.I): p("  ", l)
    except Exception as e: p("DN err", u, e)
out.close()
