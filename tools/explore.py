"""Look inside candidate states' free property data. Runs on the GitHub runner. Output: probe/explore.txt"""
import json, os, urllib.request, traceback

os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


try:
    meta = json.loads(get("https://opendata.maryland.gov/api/views/ed4q-f8tm.json"))
    print("rowsUpdatedAt", meta.get("rowsUpdatedAt"), file=out)
    for c in meta["columns"]:
        print("COL", c["fieldName"], file=out)
except Exception:
    traceback.print_exc(file=out)
out.flush()
