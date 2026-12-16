"""Build static/sample-packet.pdf: a real Summit County strong case, with the home's address and parcel hidden and
the sold homes' house numbers shortened. Run from levylift/: python3 ../tools/make_sample.py <pid>"""
import re, sys
from io import BytesIO
from pypdf import PdfReader, PdfWriter
import app, packet

pid = sys.argv[1]
a = app.analyze(pid, {})
city = a["subject"].get("city", "").title()
a["label"] = f"Sample home, {city}, OH"
a["subject"]["acct"] = ""
for r in a.get("comps", []):
    r["address"] = re.sub(r"^(\d)\d*", lambda m: m.group(1) + "xx", r["address"])
w = PdfWriter()
for part in ("evidence", "guide"):
    w.append(PdfReader(BytesIO(packet.build_ohio(a, "SAMPLE", part=part).getvalue())))
out = BytesIO(); w.write(out)
open("static/sample-packet.pdf", "wb").write(out.getvalue())
print(a["label"], len(w.pages), "pages")
