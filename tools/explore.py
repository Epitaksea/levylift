"""Fort Bend: header and first rows of the nested Property, Segment and Owner exports. Output: probe/explore.txt"""
import io, os, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def p(*a): print(*a, file=out, flush=True)
u = "https://www.fbcad.org/wp-content/uploads/2026/11/November-PropertyData-Redacted.zip"
z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))
for n in z.namelist():
    if not n.endswith(".zip") or not any(k in n for k in ("Property Data", "Segment", "Exemption", "Land")): continue
    inner = zipfile.ZipFile(io.BytesIO(z.read(n)))
    for m in inner.namelist():
        with inner.open(m) as f:
            head = f.read(6000).decode("utf-8-sig", "replace")
        p("==", n, "->", m, inner.getinfo(m).file_size)
        for line in head.splitlines()[:3]:
            p("  |", line[:2500])
out.close()
