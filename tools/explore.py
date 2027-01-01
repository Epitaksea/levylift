"""Texas open data portal: appraisal datasets for Tarrant, Denton, Bexar and others. Output: probe/explore.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
for q in ["appraisal", "tarrant appraisal", "denton appraisal", "bexar appraisal", "cad appraisal data"]:
    for dom in ("data.texas.gov", "data.austintexas.gov"):
        try:
            u = f"https://api.us.socrata.com/api/catalog/v1?domains={dom}&limit=20&q=" + urllib.parse.quote(q)
            d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
            for r in d["results"]:
                x = r["resource"]; p(dom, "|", q, "|", x["id"], "|", x["name"], "|", x.get("data_updated_at", "")[:10])
        except Exception as e: p("err", dom, q, e)
out.close()
