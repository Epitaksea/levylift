"""Download the official Ohio DTE 1 form and list its fillable fields. Output: probe/dte1.txt, probe/dte1.pdf"""
import os, urllib.request
os.makedirs("probe", exist_ok=True)
url = "https://dam.assets.ohio.gov/image/upload/tax.ohio.gov/forms/real_property/dte-dte1-fi.pdf"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
data = urllib.request.urlopen(req, timeout=60).read()
open("probe/dte1.pdf", "wb").write(data)
from pypdf import PdfReader
r = PdfReader("probe/dte1.pdf")
out = open("probe/dte1.txt", "w")
out.write(f"{len(data)} bytes, {len(r.pages)} pages\n")
for name, f in (r.get_fields() or {}).items():
    out.write(f"FIELD {name!r} type={f.get('/FT')} value={f.get('/V')!r} states={f.get('/_States_', '')}\n")
for i, p in enumerate(r.pages):
    for a in p.get("/Annots") or []:
        a = a.get_object()
        if a.get("/T"):
            out.write(f"page{i+1} {a.get('/T')!r} rect={[round(float(x)) for x in a['/Rect']]}\n")
    out.write(f"\n--- page {i+1} text ---\n{p.extract_text()}\n")
out.close()
print(open("probe/dte1.txt").read()[:3000])


