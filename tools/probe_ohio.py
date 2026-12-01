"""Probe Ohio auditor exports: list files, headers, sample rows and key value counts.
Output: probe/<name>.txt"""
import collections, csv, io, os, sys, urllib.request, zipfile

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
FR = "https://apps.franklincountyauditor.com/Outside_User_Files/2026/2026-11-20%20"
HC = "https://hcauditor.org/download/"
SRC = {
    "franklin_appraisal": FR + "Appraisal/Tab-Delimited.zip",
    "franklin_tax": FR + "Tax%20Accounting/Tab-Delimited.zip",
    "hamilton_tax": HC + "revalue/Monthly_tax_information.xlsx",
    "hamilton_bldg": HC + "revalue/bldginfo.xlsx",
    "hamilton_sales": HC + "revalue/HistoricSalesExport.xlsx",
    "hamilton_transfers_2025": HC + "transfer_files_ytd_2025.csv",
    "hamilton_transfers_ytd": HC + "transfer_ytd_new.csv",
}
KEYS = ("CLASS", "LUC", "LANDUSE", "USE", "VALID", "SALE", "TYPE", "STYLE", "STORY", "COND", "GRADE", "NBHD",
        "DIST", "INSTR", "DEED", "CONV", "YEAR", "QUAL")


def get(url, path):
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=900) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    return path


def report(out, name, header, rows_iter, limit=None):
    counts = {h: collections.Counter() for h in header if any(k in h.upper() for k in KEYS)}
    n, samples = 0, []
    for row in rows_iter:
        n += 1
        if len(samples) < 4:
            samples.append(row)
        for h, c in counts.items():
            i = header.index(h)
            if i < len(row) and len(c) < 400:
                c[str(row[i])[:30]] += 1
            elif i < len(row) and str(row[i])[:30] in c:
                c[str(row[i])[:30]] += 1
        if limit and n >= limit:
            break
    out.write(f"\n## {name}: {n:,} rows\ncolumns ({len(header)}): {header}\n")
    for s in samples:
        out.write("  " + repr(dict(zip(header, s)))[:3000] + "\n")
    for h, c in counts.items():
        out.write(f"  {h}: {c.most_common(30)}\n")


def from_text(f, delim):
    r = csv.reader(io.TextIOWrapper(f, encoding="latin-1", newline=""), delimiter=delim)
    header = [h.strip() for h in next(r)]
    return header, r


def from_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(it)]
        yield ws.title, header, ([("" if v is None else v) for v in row] for row in it)


os.makedirs("probe", exist_ok=True)
want = sys.argv[1:]
for name, url in SRC.items():
    if want and not any(name.startswith(w) for w in want):
        continue
    out = open(f"probe/{name}.txt", "w")
    try:
        path = get(url, f"/tmp/{name}{os.path.splitext(url)[1]}")
        out.write(f"{url}\n{os.path.getsize(path):,} bytes\n")
        if path.endswith(".zip"):
            z = zipfile.ZipFile(path)
            out.write("members: " + repr([(i.filename, i.file_size) for i in z.infolist()]) + "\n")
            for info in z.infolist():
                with z.open(info) as f:
                    first = f.readline().decode("latin-1")
                delim = "\t" if first.count("\t") >= first.count(",") else ","
                with z.open(info) as f:
                    header, r = from_text(f, delim)
                    report(out, info.filename, header, r)
        elif path.endswith(".csv"):
            with open(path, "rb") as f:
                header, r = from_text(f, ",")
                report(out, name, header, r)
        else:
            for title, header, r in from_xlsx(path):
                report(out, f"{name} / {title}", header, r)
    except Exception as e:
        out.write(f"ERROR {type(e).__name__}: {e}\n")
    out.close()
    print(open(f"probe/{name}.txt").read()[:3000])
