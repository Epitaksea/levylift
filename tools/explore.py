"""Fort Bend CAD export layouts: list zip members and the first lines of each. Output: probe/explore.txt"""
import io, os, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def p(*a): print(*a, file=out, flush=True)
for u in ["https://www.fbcad.org/wp-content/uploads/2026/11/November-PropertyData-Redacted.zip",
          "https://www.fbcad.org/wp-content/uploads/2026/12/12-1WebsiteResidentialSegs.zip"]:
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
        z = zipfile.ZipFile(io.BytesIO(b))
        p("==", u, len(b))
        for n in z.namelist():
            info = z.getinfo(n); p("  member", n, info.file_size)
            with z.open(n) as f:
                head = f.read(3000).decode("latin-1", "replace")
            for line in head.splitlines()[:4]:
                p("    |", line[:900])
    except Exception as e:
        p("err", u, e)
out.close()
