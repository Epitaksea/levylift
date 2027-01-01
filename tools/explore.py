"""Google Ads geo target ids: Maryland, and Allegany, Garrett, Somerset counties. Output: probe/explore.txt"""
import csv, io, os, re, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()
html = get("https://developers.google.com/google-ads/api/data/geotargets").decode("utf-8", "replace")
links = sorted(set(re.findall(r'href="([^"]*geotargets[^"]*\.(?:csv|zip))"', html)))
u = links[-1]
if u.startswith("/"): u = "https://developers.google.com" + u
b = get(u)
text = zipfile.ZipFile(io.BytesIO(b)).read(zipfile.ZipFile(io.BytesIO(b)).namelist()[0]).decode() if u.endswith(".zip") else b.decode()
for row in csv.reader(io.StringIO(text)):
    if len(row) > 5 and ((row[5] == "State" and row[1] == "Maryland") or (row[5] == "County" and row[2].endswith("Maryland,United States"))):
        print(row, file=out)
out.close()
