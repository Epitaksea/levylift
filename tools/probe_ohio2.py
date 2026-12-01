"""Which Franklin file holds tax-year 2026 values? Compare the appraisal (CAMA) parcel values and the
Parcel CSV with tax-year 2025 market values. Output: probe/franklin_values.txt"""
import collections, csv, io, os, statistics, urllib.request, zipfile

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
FR = "https://apps.franklincountyauditor.com/"
APPR = FR + "Outside_User_Files/2026/2026-11-20%20Appraisal/Tab-Delimited.zip"
TAX = FR + "Outside_User_Files/2026/2026-11-20%20Tax%20Accounting/Tab-Delimited.zip"
PCSV = FR + "Parcel_CSV/2025/07/Parcel.csv"


def get(url, path):
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=900) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    return path


def rows(f, delim="\t"):
    r = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=delim)
    head = [h.strip() for h in next(r)]
    for rec in r:
        yield dict(zip(head, (v.strip() for v in rec)))


def num(x):
    try:
        return float(str(x).replace(",", "") or 0)
    except ValueError:
        return 0.0


os.makedirs("probe", exist_ok=True)
out = open("probe/franklin_values.txt", "w")
tz = zipfile.ZipFile(get(TAX, "/tmp/ftax.zip"))
m2025 = {}
with tz.open("Value.txt") as f:
    for r in rows(f):
        if r["TaxYear"] == "2025" and r["ValueType"] == "BASE" and r["LUC"] == "510":
            m2025[r["PARCEL ID"] if "PARCEL ID" in r else r["Parcel Id"]] = num(r["MarketLand"]) + num(r["MarketImpr"])
out.write(f"2025 BASE 510 market values: {len(m2025):,}\n")

az = zipfile.ZipFile(get(APPR, "/tmp/fappr.zip"))
ratios, apr_blank, n, samples = [], 0, 0, []
fields = collections.Counter()
with az.open("Parcel.txt") as f:
    for r in rows(f):
        pid = r["PARCEL ID"]
        if r["LUC"] != "510":
            continue
        n += 1
        apr_blank += r["APRTOT"] == ""
        v = num(r["APRTOT"]) or num(r["COSTTOT"])
        if pid in m2025 and m2025[pid] and v:
            ratios.append(v / m2025[pid])
            if len(samples) < 15:
                samples.append((pid, r["ADRNOLOW"], r["ADRSTR"], r["COSTTOT"], r["APRTOT"], m2025[pid]))
ratios.sort()
out.write(f"CAMA 510 parcels: {n:,}; APRTOT blank: {apr_blank:,}\n")
if ratios:
    q = lambda p: ratios[int(len(ratios) * p)]
    out.write(f"CAMA value / 2025 market: n={len(ratios):,} p10={q(.1):.3f} p25={q(.25):.3f} "
              f"median={q(.5):.3f} p75={q(.75):.3f} p90={q(.9):.3f}; exactly 1.000: "
              f"{sum(abs(x - 1) < 0.001 for x in ratios):,}\n")
for s in samples:
    out.write(f"  {s}\n")

path = get(PCSV, "/tmp/fparcel.csv")
with open(path, "rb") as f:
    r = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
    head = [h.strip() for h in next(r)]
    out.write(f"\nParcel.csv columns: {head}\n")
    taxyr, pr, k = collections.Counter(), [], 0
    for rec in r:
        d = dict(zip(head, rec))
        for key in ("TAXYR", "TAX_YEAR", "TAXYEAR"):
            if key in d:
                taxyr[d[key]] += 1
        pid = d.get("PARCELID") or d.get("PARCEL ID") or ""
        if pid in m2025 and num(d.get("APPRTOT")):
            pr.append(num(d["APPRTOT"]) / m2025[pid])
        if k < 3:
            out.write("  " + repr(d)[:2500] + "\n")
            k += 1
    pr.sort()
    out.write(f"tax year counts: {taxyr.most_common(5)}\n")
    if pr:
        out.write(f"Parcel.csv APPRTOT / 2025 market: n={len(pr):,} median={pr[len(pr) // 2]:.3f} "
                  f"p10={pr[len(pr) // 10]:.3f} p90={pr[len(pr) * 9 // 10]:.3f}\n")
out.close()
print(open("probe/franklin_values.txt").read()[:6000])
