"""Texas batch 2 filters: code counts for Smith, Ector, Midland. Output: probe/explore.txt"""
import collections, csv, io, os, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
def zget(u): return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
C = collections.Counter
z = zget("https://www.smithcad.org/data/2026/2026_Real_Property_Certifled_AppraisalRoll_cd.zip")
n1 = [n for n in z.namelist() if "Extract1" in n][0]
r = list(csv.DictReader(io.TextIOWrapper(z.open(n1), encoding="latin-1")))
p("smith rows", len(r))
p(" use", C(x["USE CODE"] for x in r).most_common(20))
p(" imp type", C(x["IMPROVEMENT TYPE"] for x in r).most_common(15))
res = [x for x in r if x["IMPROVEMENT TYPE"] in ("RESIDENCE", "SINGLE FAMILY", "RESIDENTIAL")]
p(" nbhd groups", len(C(x["NEIGHBORHOOD"] for x in r)), "heated>0", sum(1 for x in r if (x["HEATED AREA"] or "0") not in ("0", "")))
n2 = [n for n in z.namelist() if "Extract2" in n][0]
p(" exempt codes", C(x["EXEMPT CD"] for x in csv.DictReader(io.TextIOWrapper(z.open(n2), encoding="latin-1"))).most_common(12))
import openpyxl
z = zget("https://www.ectorcad.org/datafiles/2026_CERTIFIED_RE_APPRAISAL_ROLL-7222026_1.zip")
ws = openpyxl.load_workbook(io.BytesIO(z.read(z.namelist()[0])), read_only=True).worksheets[0]
it = ws.iter_rows(values_only=True); hdr = next(it); rows = [dict(zip(hdr, v)) for v in it]
p("ector rows", len(rows))
p(" class", C(x["PROPERTY_CLASSIFICATION_CODE"] for x in rows).most_common(15))
p(" imp type", C(x["IMPROVEMENT_TYPE"] for x in rows).most_common(12))
p(" imp code", C(x["IMPROVEMENT_CODE"] for x in rows).most_common(12))
p(" exemption", C(x["EXEMPTION"] for x in rows).most_common(10))
a1 = [x for x in rows if x["PROPERTY_CLASSIFICATION_CODE"] == "A1"]
p(" A1 with area", sum(1 for x in a1 if x["IMPROVEMENT_AREA"]), "nbhds", len(C(x["NEIGHBORHOOD"] for x in a1)), "dup accounts", len(a1) - len({x["ACCOUNT_NUMBER"] for x in a1}))
z = zget("https://midcad.org/wp-content/uploads/2026/08/2026-MIDLAND-CERTIFIED-WEB-3.zip")
props = list(csv.DictReader(io.TextIOWrapper(z.open("export_webprop.txt"), encoding="latin-1")))
p("midland props", len(props), "ptdimp", C(x["webprop_ptdimp"] for x in props).most_common(12), "hscode", C(x["webprop_hscode"] for x in props).most_common(6))
xb = {x["webxbld_code"]: x for x in csv.DictReader(io.TextIOWrapper(z.open("export_webxbld.txt"), encoding="latin-1"))}
p(" main-area codes", [k for k, v in xb.items() if v["webxbld_ma"] == "True"])
bl = list(csv.DictReader(io.TextIOWrapper(z.open("export_webbld.txt"), encoding="latin-1")))
p(" bld codes", C(x["webbld_code"] for x in bl).most_common(15))
p(" sample situs", [x["webprop_situs"] for x in props if x["webprop_ptdimp"] == "A1"][:5])
out.close()
