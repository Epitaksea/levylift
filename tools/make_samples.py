"""Build the sample documents shown on the homepage, from a real home's analysis with its address and parcel hidden and
the sold homes' house numbers shortened. Writes static/sample/{form,evidence,guide,condition}.pdf, a first-page image
of each (JPEG), and static/sample-packet.pdf (all four). Run from levylift/: python3 ../tools/make_samples.py <pid>"""
import json, os, re, subprocess, sys
from io import BytesIO
from pypdf import PdfReader, PdfWriter
import app, packet, dte1, condition

pid = sys.argv[1]
a = app.analyze(pid, {})
city = (a["subject"].get("city") or "").title()
a["label"] = f"Sample home, {city}, OH"
a["subject"]["acct"] = ""
for r in a.get("comps", []):
    r["address"] = re.sub(r"^(\d)\d*", lambda m: m.group(1) + "xx", r["address"])
os.makedirs("static/sample", exist_ok=True)
docs = {}
fields = dte1.fields_for(a)
form = dte1.fill(fields, "Sample Homeowner", f"Sample home, {city}, OH", "(614) 555-0100", {"q13": "no"})
w = PdfWriter(); w.append(PdfReader(BytesIO(form)), pages=(0, 2)); b = BytesIO(); w.write(b)
docs["form"] = b.getvalue()
docs["evidence"] = packet.build_ohio(a, "SAMPLE", part="evidence").getvalue()
docs["guide"] = packet.build_ohio(a, "SAMPLE", part="guide").getvalue()
issues = [("roof", "Roof is old, leaking or needs replacing",
           "Example: original 2004 roof, two active leaks over the back bedroom. Roofer's quote attached.", 14500),
          ("windows", "Windows, siding or exterior need replacing",
           "Example: single-pane windows on the north side are rotting at the sills; quote for 9 windows.", 8200)]
docs["condition"] = condition.build(a["label"], "(see tax bill)", issues, [], None, None)
pages = {}
for k, pdf in docs.items():
    open(f"static/sample/{k}.pdf", "wb").write(pdf)
    pages[k] = len(PdfReader(BytesIO(pdf)).pages)
    subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=80", "-scale-to-x", "600", "-scale-to-y", "-1", "-f", "1",
                    "-l", "1", "-singlefile", f"static/sample/{k}.pdf", f"static/sample/{k}"], check=True)
    # Small copy for the buy box.
    subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=82", "-scale-to-x", "200", "-scale-to-y", "-1", "-f", "1",
                    "-l", "1", "-singlefile", f"static/sample/{k}.pdf", f"static/sample/{k}-sm"], check=True)
w = PdfWriter()
for k in ("form", "evidence", "guide", "condition"):
    w.append(PdfReader(BytesIO(docs[k])))
b = BytesIO(); w.write(b); open("static/sample-packet.pdf", "wb").write(b.getvalue())
json.dump({"pages": pages, "label": a["label"], "city": city, "county": a["county"]["name"], "comps": len(a["comps"]),
           "value": a["subject"]["value"], "target": a["target"]}, open("static/sample/sample.json", "w"))
print(pages, a["label"], len(a["comps"]), "sales")
