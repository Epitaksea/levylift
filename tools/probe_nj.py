"""NJ discovery 2: forms, district names, MOD-IV address/tax fields, sale-to-parcel matching. Output: probe/nj2.txt + PDFs."""
import collections, os, re, urllib.request, zipfile
from pypdf import PdfReader
os.makedirs("probe", exist_ok=True); os.makedirs("nj", exist_ok=True)
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
def get(url, name):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=900) as r, open(name, "wb") as f:
        while (b := r.read(1 << 20)):
            f.write(b)
    log("got", url, os.path.getsize(name))
B = "https://www.nj.gov/treasury/taxation/"
get("https://nj.gov/treasury/unclaimed-property/treasury/taxation/pdf/other_forms/lpt/petappl.pdf", "probe/petappl.pdf")
get("https://www.nj.gov/www.nj.gov/treasury/taxation/pdf/other_forms/lpt/a1compsales.pdf", "probe/a1compsales.pdf")
for f in ("probe/petappl.pdf", "probe/a1compsales.pdf"):
    r = PdfReader(f)
    log(f"\n=== {f}: {len(r.pages)} pages, fields:")
    for k, v in (r.get_fields() or {}).items():
        log(f"  {k!r} type={v.get('/FT')} val={v.get('/V')!r} opts={v.get('/_States_', '')}")
    for i, p in enumerate(r.pages):
        log(f"--- page {i+1} size {p.mediabox} text:")
        log((p.extract_text() or "")[:3500])
get(B + "pdf/lpt/chap123/2027CH123.pdf", "nj/ch123.pdf")
names = []
for p in PdfReader("nj/ch123.pdf").pages:
    for line in (p.extract_text() or "").splitlines():
        m = re.match(r"\s*(\d{4})\s+(.+?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", line)
        if m: names.append((m[1], m[2], m[3]))
log("\n=== Ch123 districts", len(names))
log(" | ".join(f"{a} {b} {c}" for a, b, c in names))
get(B + "pdf/lpt/revaluation/2026RevalList.pdf", "nj/reval2026.pdf")
log("\n=== 2026 reval list text"); log("\n".join((p.extract_text() or "") for p in PdfReader("nj/reval2026.pdf").pages)[:6000])
get(B + "pdf/lpt/modiv-2026.zip", "nj/modiv.zip")
z = zipfile.ZipFile("nj/modiv.zip")
log("\n=== MOD IV members", [(i.filename, i.file_size) for i in z.infolist()])
per = collections.Counter(); taxes = collections.Counter(); shown = collections.Counter(); keys = collections.defaultdict(set)
for info in z.infolist():
    with z.open(info) as f:
        for raw in f:
            l = raw.decode("latin-1").rstrip("\r\n")
            if len(l) < 618 or l[55:58].strip() != "2": continue
            d = l[0:4]; per[d[:2]] += 1
            taxes[l[608]] += 1
            if shown[d[:2]] < 2:
                shown[d[:2]] += 1
                log(f"{d} blk[{l[4:13]}] lot[{l[13:22]}] q[{l[22:33]}] loc[{l[58:83]}] bld[{l[83:98]}] land[{l[98:118]}] "
                    f"owner[{l[175:210]}] oaddr[{l[210:235]}] ocity[{l[235:260]}] zip[{l[260:269]}] yr[{l[415:419]}] "
                    f"lv[{l[420:429]}] iv[{l[429:438]}] net[{l[438:447]}] tract[{l[550:555]}] lytax[{l[600:609]}] cytax[{l[609:618]}] dw[{l[350:352]}]")
            keys[d].add((l[4:13].strip(), l[13:22].strip(), l[22:33].strip()))
log("class 2 per county:", sorted(per.items()))
log("last char of last-year tax:", taxes.most_common(25))
get(B + "lpt/statdata/Sales2026.zip", "nj/s26.zip"); get(B + "lpt/statdata/YTDSR1A2027.zip", "nj/ytd.zip")
nu = collections.Counter(); unt = collections.Counter(); miss = []; hit = 0; tot = 0; dates = collections.Counter()
for zn in ("nj/s26.zip", "nj/ytd.zip"):
    for info in zipfile.ZipFile(zn).infolist():
        with zipfile.ZipFile(zn).open(info) as f:
            for raw in f:
                l = raw.decode("latin-1").rstrip("\r\n")
                if len(l) < 663 or l[626:629].strip() != "2": continue
                unt[l[33]] += 1; nu[l[34:37] + "|" + l[638:641]] += 1
                dd = l[338:344]; dates[(zn, "20" + dd[0:2] + "-" + dd[2:4])] += 1
                d = l[0:4]; tot += 1
                b, bs, lo, ls = l[350:355].strip(), l[355:359].strip(), l[359:364].strip(), l[364:368].strip()
                cand = [k for k in keys[d] if k[0].lstrip("0").split(".")[0] == b.lstrip("0") and k[1].lstrip("0").split(".")[0] == lo.lstrip("0")]
                if cand: hit += 1
                elif len(miss) < 40: miss.append((d, b, bs, lo, ls, l[297:322], l[387:392]))
log("\nSR1A class 2 rows:", tot, "block+lot base match:", hit)
log("U-N-TYPE:", unt.most_common(10)); log("NU codes (pos35-37|639-641):", nu.most_common(25))
log("deed months:", sorted(dates.items())[-40:])
log("unmatched samples:"); [log("  ", m) for m in miss]
open("probe/nj2.txt", "w").write("\n".join(out) + "\n")
