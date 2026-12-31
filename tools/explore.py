"""Hays export: members, headers, and state-code counts in the land table. Output: probe/explore.txt"""
import collections, csv, io, os, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
u = "https://hayscad.com/wp-content/uploads/2026/12/2026-Property-Data-Export-file-12-17-2026.zip"
z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (LevyLift data loader)"}), timeout=600).read()))
p(z.namelist())
for n in z.namelist():
    if n.endswith("/"): continue
    raw = z.read(n)
    if n.lower().endswith(".zip"):
        iz = zipfile.ZipFile(io.BytesIO(raw)); m = iz.namelist()[0]; raw = iz.read(m); n = n + " -> " + m
    text = raw.decode("utf-8-sig", "replace")
    lines = text.splitlines()
    p("==", n, len(lines)); p("  |", lines[0][:600]); p("  |", lines[1][:600] if len(lines) > 1 else "")
    if "land" in n.lower():
        r = csv.DictReader(io.StringIO(text)); c = collections.Counter(x.get("StateCode") for x in r); p("  state codes:", c.most_common(12))
out.close()
