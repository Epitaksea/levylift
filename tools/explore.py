"""Texas next tier: list members of each candidate export and the first line of each text member, so I can tell the
format (PACS fixed width, Orion CSV, something else). Output: probe/explore.txt"""
import io, os, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
FILES = {
 "cameron": "https://www.cameroncad.org/cad/exports/certified/2026/cameron-2026-certified-appraisal-export-20260723.zip",
 "johnson": "https://johnsoncad.com/wp-content/uploads/2026/10/2026-Supplemental-Data.zip",
 "kaufman": "https://kaufman-cad.org/wp-content/uploads/2026/07/2026-Certified-Export-Files.zip",
 "jefferson": "https://jcad.org/wp-content/uploads/2026/12/SUPL_GRP_2026_13_PUBLIC.zip",
 "smith": "https://www.smithcad.org/data/2026/2026_Real_Property_Certifled_AppraisalRoll_cd.zip",
 "midland": "https://midcad.org/wp-content/uploads/2026/08/2026-MIDLAND-CERTIFIED-WEB-3.zip",
 "ector": "https://www.ectorcad.org/datafiles/2026_CERTIFIED_RE_APPRAISAL_ROLL-7222026_1.zip",
 "brazoria": "https://brazoriacad.org/wp-content/uploads/2026/11/ProTax_November_2026.zip",
 "brazos": "https://brazoscad.org/wp-content/uploads/2025/08/2025-CERTIFIED-EXPORT.zip",
}
def show(z, prefix=""):
    for n in z.namelist()[:25]:
        if n.endswith("/"): continue
        info = z.getinfo(n)
        line = ""
        if n.lower().endswith(".zip"):
            p(f"  {prefix}{n} {info.file_size:,} (nested)")
            try: show(zipfile.ZipFile(io.BytesIO(z.read(n))), prefix + "  ")
            except Exception as e: p("   nested err", e)
            continue
        try:
            with z.open(n) as f: line = f.read(400).decode("latin-1", "replace").splitlines()[0][:300]
        except Exception: pass
        p(f"  {prefix}{n} {info.file_size:,} | {line}")
for k, u in FILES.items():
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()
        p(f"== {k} {len(b)/1e6:.0f} MB")
        show(zipfile.ZipFile(io.BytesIO(b)))
    except Exception as e:
        p(f"== {k} ERR {str(e)[:100]}")
out.close()
