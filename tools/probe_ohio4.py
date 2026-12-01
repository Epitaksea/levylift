"""Probe more Ohio counties' bulk downloads: list zip members and show headers / first rows.
Output: probe/oh4_<name>.txt"""
import csv, io, os, re, sys, urllib.request, zipfile

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
SUMMIT = "https://fiscaloffice.summitoh.net/sites/default/files/assets/forms/"
SRC = {
    "summit_pardat": SUMMIT + "SC705_PARDAT_6.zip",
    "summit_dwell": SUMMIT + "SC710_DWELL_7.zip",
    "summit_sales": SUMMIT + "SC706_SALES_7.zip",
    "summit_nxmp": SUMMIT + "SC750_NXMPSALES_8.zip",
    "summit_aprval": SUMMIT + "SC704_APRVAL_6.zip",
    "summit_asmt": SUMMIT + "SC703_ASMT_6.zip",
    "ottawa_issg": "https://auditor.co.ottawa.oh.us/api/Document/PublicRecordsExtract.zip",
    "logan_issg": "https://realestate.logancountyohio.gov/api/Document/PublicRecordsExcel.zip",
    "trumbull_issg": "https://property.co.trumbull.oh.us/api/Document/PublicRecordsExtract.zip",
    "trumbull_excel": "https://property.co.trumbull.oh.us/api/Document/PublicRecordsExcel.zip",
}


def get(url, path):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=900) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return path


def show_text(out, name, raw):
    text = raw.decode("utf-8-sig", "replace")
    lines = text.splitlines()
    out.write(f"\n## {name}: {len(lines):,} lines\n")
    first = lines[0] if lines else ""
    delim = "\t" if first.count("\t") > first.count(",") else ("|" if first.count("|") > first.count(",") else ",")
    rows = list(csv.reader(lines[:6], delimiter=delim))
    if rows:
        head = rows[0]
        out.write(f"columns ({len(head)}): {head}\n")
        for r in rows[1:4]:
            out.write("  " + repr(dict(zip(head, r)))[:2500] + "\n")


def show_xlsx(out, name, raw):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        head = next(it, None)
        out.write(f"\n## {name} / {ws.title}: max_row {ws.max_row}\ncolumns: {head}\n")
        for _ in range(2):
            r = next(it, None)
            if r:
                out.write("  " + repr(dict(zip(head, r)))[:2500] + "\n")


os.makedirs("probe", exist_ok=True)
want = sys.argv[1:]
for name, url in SRC.items():
    if want and not any(name.startswith(w) for w in want):
        continue
    out = open(f"probe/oh4_{name}.txt", "w")
    try:
        path = get(url, f"/tmp/{name}.zip")
        out.write(f"{url}\n{os.path.getsize(path):,} bytes\n")
        z = zipfile.ZipFile(path)
        out.write("members: " + repr([(i.filename, i.file_size) for i in z.infolist()][:60]) + "\n")
        for info in z.infolist()[:40]:
            raw = z.read(info)
            low = info.filename.lower()
            if low.endswith((".xlsx", ".xls")):
                show_xlsx(out, info.filename, raw)
            elif low.endswith(".xml"):
                t = raw[:6000].decode("utf-8", "replace")
                out.write(f"\n## {info.filename} (xml, {len(raw):,} bytes)\n{t}\n")
                tags = re.findall(r"<([A-Za-z_][\w.-]*)[ >]", raw[:3_000_000].decode("utf-8", "replace"))
                from collections import Counter
                out.write(f"tag counts (first 3MB): {Counter(tags).most_common(80)}\n")
            else:
                show_text(out, info.filename, raw[:4_000_000])
    except Exception as e:
        out.write(f"ERROR {type(e).__name__}: {e}\n")
    out.close()
    print(open(f"probe/oh4_{name}.txt").read()[:1500])
