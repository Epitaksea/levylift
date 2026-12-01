"""Summit County: field counts and codes needed for a loader. Output: probe/oh5_summit.txt"""
import collections, csv, io, os, urllib.request, zipfile

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
BASE = "https://fiscaloffice.summitoh.net/sites/default/files/assets/forms/"


def rows(name):
    path = f"/tmp/{name}.zip"
    if not os.path.exists(path):
        req = urllib.request.Request(BASE + name + ".zip", headers=UA)
        with urllib.request.urlopen(req, timeout=900) as r, open(path, "wb") as f:
            f.write(r.read())
    z = zipfile.ZipFile(path)
    with z.open(z.namelist()[0]) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding="latin-1", newline=""))
        head = next(r)
        for rec in r:
            yield head, rec


os.makedirs("probe", exist_ok=True)
out = open("probe/oh5_summit.txt", "w")
C = collections.Counter

n, widths, luc, cls, city, nb = 0, C(), C(), C(), C(), C()
for head, r in rows("SC705_PARDAT_6"):
    n += 1
    widths[len(r) - len(head)] += 1
    luc[r[13]] += 1
    cls[r[12]] += 1
    city[r[-5].strip()] += 1
    nb[(r[10], r[11])] += 1
out.write(f"PARDAT {n:,} rows; extra fields: {widths.most_common(6)}\nLUC {luc.most_common(12)}\nCLASS {cls.most_common(5)}\n"
          f"CITY(-5) {city.most_common(25)}\nNBHDP/NBHDS distinct {len(nb):,}; top {nb.most_common(5)}\n")

ty, n = C(), 0
for head, r in rows("SC704_APRVAL_6"):
    n += 1
    ty[(r[2], r[3])] += 1
out.write(f"\nAPRVAL {n:,} rows; TAXYR/SEQ {ty.most_common(10)}\n")

style, grade, cdu, widths, n = C(), C(), C(), C(), 0
for head, r in rows("SC710_DWELL_7"):
    n += 1
    widths[len(r) - len(head)] += 1
    style[r[7]] += 1
    grade[r[39]] += 1
    cdu[r[41]] += 1
out.write(f"\nDWELL {n:,}; extra fields {widths.most_common(4)}\nSTYLE {style.most_common(30)}\nGRADE {grade.most_common(15)}\nCDU {cdu.most_common(10)}\n")

sv, src, st, yrs, n, ex = C(), C(), C(), C(), 0, []
for head, r in rows("SC706_SALES_7"):
    d = r[12]
    if not d[-4:].isdigit() or int(d[-4:]) < 2024:
        continue
    n += 1
    yrs[d[-4:]] += 1
    sv[r[16]] += 1
    src[r[14]] += 1
    st[r[15]] += 1
    if len(ex) < 12 and r[13]:
        ex.append((r[1], d, r[13], r[14], r[15], r[16]))
out.write(f"\nSALES since 2024: {n:,}; years {yrs}\nSALEVAL {sv.most_common(30)}\nSOURCECODE {src.most_common(15)}\nSALETYPE {st.most_common(15)}\n")
for e in ex:
    out.write(f"  {e}\n")
out.close()
print(open("probe/oh5_summit.txt").read())
