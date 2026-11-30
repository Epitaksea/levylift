"""Download each county's data files and write a report of what's inside (file names, sizes,
headers and sample rows). Used to fit the county loaders. Output: probe/<county>.txt"""
import io, os, sys, zipfile, urllib.request, traceback

FILES = {
    "dallas": ["https://www.dallascad.org/ViewPDFs.aspx?type=3&id=%5C%5CDCAD.ORG%5CWEB%5CWEBDATA%5CWEBFORMS%5CDATA%20PRODUCTS%5CDCAD2026_CURRENT.ZIP",
               "https://www.dallascad.org/ViewPDFs.aspx?type=3&id=%5C%5CDCAD.ORG%5CWEB%5CWEBDATA%5CWEBFORMS%5CDATA%20PRODUCTS%5CARB_CURRENT.zip"],
    "harris": ["https://download.hcad.org/data/CAMA/2026/Real_acct_owner.zip",
               "https://download.hcad.org/data/CAMA/2026/Real_building_land.zip",
               "https://download.hcad.org/data/CAMA/2026/Real_jur_exempt.zip",
               "https://download.hcad.org/data/CAMA/2026/Hearing_files.zip"],
    "tarrant": ["https://www.tad.org/content/data-download/TP_Legacy8.0.33-AppraisalExportLayout.zip",
                "https://www.tad.org/content/data-download/000_Tarrant_All_Taxing_Units.zip",
                "https://www.tad.org/content/data-download/PropertyData(Delimited)_R.ZIP"],
    "travis": ["https://traviscad.org/wp-content/largefiles/2026%20Certified%20Appraisal%20Export%20Supp%200_07182026.zip"],
}
os.makedirs("probe", exist_ok=True)


def show_zip(z, out, depth=0):
    pad = "  " * depth
    for info in z.infolist():
        out.write(f"{pad}- {info.filename}  {info.file_size:,} bytes\n")
    for info in z.infolist():
        name = info.filename.lower()
        if info.is_dir():
            continue
        with z.open(info) as f:
            if name.endswith(".zip"):
                show_zip(zipfile.ZipFile(io.BytesIO(f.read())), out, depth + 1)
            elif name.endswith((".xlsx", ".xls")):
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(io.BytesIO(f.read()), read_only=True, data_only=True)
                    for ws in wb.worksheets:
                        out.write(f"\n{pad}=== {info.filename} / sheet {ws.title}\n")
                        for row in ws.iter_rows(values_only=True):
                            if any(c is not None for c in row):
                                out.write(pad + " | ".join("" if c is None else str(c) for c in row)[:300] + "\n")
                except Exception as e:
                    out.write(f"{pad}(xlsx read failed: {e})\n")
            elif name.endswith((".txt", ".csv", ".dat", "")) and not name.endswith(".pdf"):
                out.write(f"\n{pad}=== {info.filename} first lines\n")
                for i, line in enumerate(f):
                    if i >= 4:
                        break
                    out.write(pad + repr(line[:700]) + "\n")


for county, urls in FILES.items():
    if len(sys.argv) > 1 and county not in sys.argv[1:]:
        continue
    with open(f"probe/{county}.txt", "w") as out:
        for url in urls:
            out.write(f"\n##### {url}\n")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 LevyLift"})
                with urllib.request.urlopen(req, timeout=600) as r:
                    data = r.read()
                out.write(f"downloaded {len(data):,} bytes, starts {data[:8]!r}\n")
                show_zip(zipfile.ZipFile(io.BytesIO(data)), out)
            except Exception:
                out.write(traceback.format_exc())
            out.flush()
    print(open(f"probe/{county}.txt").read()[:3000])
