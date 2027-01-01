"""Texas batch 2 layouts: full headers and 2 sample rows for Smith, Midland, Johnson, Ector; Brazoria layout links.
Output: probe/explore.txt"""
import io, os, re, urllib.parse, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
def zget(u): return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
def head(z, name, n=3):
    with z.open(name) as f:
        txt = f.read(20000).decode("latin-1", "replace").splitlines()
    p(f"-- {name}")
    for l in txt[:n]: p("   ", l[:1800])
try:
    z = zget("https://www.smithcad.org/data/2026/2026_Real_Property_Certifled_AppraisalRoll_cd.zip")
    for n in z.namelist(): head(z, n)
except Exception as e: p("smith err", e)
try:
    z = zget("https://midcad.org/wp-content/uploads/2026/08/2026-MIDLAND-CERTIFIED-WEB-3.zip")
    for n in ("export_webprop.txt", "export_webbld.txt", "export_webxbld.txt"): head(z, n)
except Exception as e: p("midland err", e)
try:
    z = zget("https://johnsoncad.com/wp-content/uploads/2026/10/2026-Supplemental-Data.zip")
    for n in z.namelist():
        if any(k in n for k in ("bld_N", "land_N", "exemptions", "nal")): head(z, n)
    p("johnson members", z.namelist())
except Exception as e: p("johnson err", e)
try:
    import openpyxl
    z = zget("https://www.ectorcad.org/datafiles/2026_CERTIFIED_RE_APPRAISAL_ROLL-7222026_1.zip")
    wb = openpyxl.load_workbook(io.BytesIO(z.read(z.namelist()[0])), read_only=True)
    ws = wb.worksheets[0]
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        p("ector", row); 
        if i >= 3: break
except Exception as e: p("ector err", e)
try:
    h = urllib.request.urlopen(urllib.request.Request("https://brazoriacad.org/public-gis-and-property-data-downloads/", headers=UA), timeout=60).read().decode("utf-8", "replace")
    for l in sorted(set(re.findall(r'href="([^"]+)"', h))):
        if re.search(r"(layout|protax|export|\.pdf|\.xlsx)", l, re.I): p("brazoria link", l)
except Exception as e: p("brazoria err", e)
out.close()
