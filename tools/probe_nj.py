"""New Jersey: how many homes look overassessed under the Chapter 123 test, and how good is the data.
Output: probe/nj_stats.txt"""
import collections, os, re, statistics as st, urllib.request, zipfile
from pypdf import PdfReader
os.makedirs("probe", exist_ok=True); os.makedirs("nj", exist_ok=True)
B = "https://www.nj.gov/treasury/taxation/"
FILES = {"ch123_2027.pdf": B + "pdf/lpt/chap123/2027CH123.pdf", "modiv2026.zip": B + "pdf/lpt/modiv-2026.zip",
         "ytd2027.zip": B + "lpt/statdata/YTDSR1A2027.zip"}
for y in range(2020, 2027):
    FILES[f"sales{y}.zip"] = B + f"lpt/statdata/Sales{y}.zip"
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
for name, url in FILES.items():
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=900) as r, open("nj/" + name, "wb") as f:
        while (b := r.read(1 << 20)):
            f.write(b)
# Chapter 123 table for tax year 2027: district -> (avg ratio, low, high)
clr, names = {}, {}
for p in PdfReader("nj/ch123_2027.pdf").pages:
    for line in (p.extract_text() or "").splitlines():
        m = re.match(r"\s*(\d{4})\s+(.+?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", line)
        if m:
            clr[m[1]] = (float(m[3]), float(m[4]), float(m[5])); names[m[1]] = m[2]
log("chapter 123 districts:", len(clr))
COUNTY = {"01": "Atlantic", "02": "Bergen", "03": "Burlington", "04": "Camden", "05": "Cape May", "06": "Cumberland",
          "07": "Essex", "08": "Gloucester", "09": "Hudson", "10": "Hunterdon", "11": "Mercer", "12": "Middlesex",
          "13": "Monmouth", "14": "Morris", "15": "Ocean", "16": "Passaic", "17": "Salem", "18": "Somerset",
          "19": "Sussex", "20": "Union", "21": "Warren"}
def num(s):
    s = s.strip(); return int(s) if s.isdigit() else 0
# Sales: usable class 2 (residential) sales
sales = []          # (district, block, lot, price, assessed, ratio, sqft, yr, assess_year, deed_date)
sold_keys = {}      # (district, block, lot) -> sqft
cov = collections.Counter()
for name in sorted(n for n in FILES if n.endswith(".zip") and n != "modiv2026.zip"):
    z = zipfile.ZipFile("nj/" + name)
    for info in z.infolist():
        with z.open(info) as f:
            for raw in f:
                l = raw.decode("latin-1").rstrip("\r\n")
                if len(l) < 663:
                    continue
                cls = l[626:629].strip()
                if cls != "2":
                    continue
                dist = l[0:4]; block = l[350:355].strip().lstrip("0"); lot = l[359:364].strip().lstrip("0")
                sqft, yr = num(l[656:663]), num(l[652:656])
                if sqft:
                    sold_keys[(dist, block, lot)] = sqft
                usable = l[33] == "U" and not l[34:37].strip() and not l[638:641].strip()
                price = num(l[46:55]) or num(l[37:46]); assessed = num(l[73:82])
                cov["sales_class2"] += 1; cov["sales_with_sqft"] += bool(sqft)
                if not usable or price < 50000 or assessed <= 0:
                    continue
                cov["usable"] += 1
                sales.append((dist, block, lot, price, assessed, assessed / price * 100, sqft, yr,
                              l[624:626], l[338:344], name))
log(f"class 2 sales rows: {cov['sales_class2']:,}, with living space: {cov['sales_with_sqft']:,}, usable: {cov['usable']:,}")
log("assess years in latest file:", collections.Counter(s[8] for s in sales if s[10] == "ytd2027.zip").most_common(4))
log("assess years in sales2026:", collections.Counter(s[8] for s in sales if s[10] == "sales2026.zip").most_common(4))
# Flag proxy: recent usable sales whose own price puts the assessment above the 2027 upper limit
recent = [s for s in sales if s[10] in ("sales2026.zip", "ytd2027.zip") and s[0] in clr]
by_cty = collections.defaultdict(list)
for s in recent:
    hi = clr[s[0]][2]; avg = clr[s[0]][0]
    by_cty[s[0][:2]].append((s[5] > hi, s[5] / avg))
log("\nRecent usable home sales over the 2027 upper limit (share of sales):")
tot = [0, 0]
for c in sorted(by_cty):
    v = by_cty[c]; n = len(v); f = sum(x for x, _ in v); tot[0] += f; tot[1] += n
    log(f"  {COUNTY.get(c, c):11s} sales {n:6,}  over limit {f/n:6.1%}  median assessed/avg-ratio vs price {st.median(r for _, r in v):.2f}")
log(f"  ALL         sales {tot[1]:6,}  over limit {tot[0]/max(tot[1],1):6.1%}")
# MOD IV: class 2 homes, tax rate, and how many have a living space from any sale since 2020
homes = 0; with_sqft = 0; taxes = collections.defaultdict(list); bdesc = collections.Counter(); yrs = 0
z = zipfile.ZipFile("nj/modiv2026.zip")
for info in z.infolist():
    with z.open(info) as f:
        for raw in f:
            l = raw.decode("latin-1").rstrip("\r\n")
            if len(l) < 691 or l[55:58].strip() != "2":
                continue
            homes += 1
            dist = l[0:4]; block = l[4:13].strip().lstrip("0"); lot = l[13:22].strip().lstrip("0")
            with_sqft += (dist, block, lot) in sold_keys
            net, tax = num(l[438:447]), num(l[609:617]) / 10  # signed field: drop the last (sign) character
            if net > 50000 and tax > 0:
                taxes[dist[:2]].append(tax)
            if homes % 50 == 0:
                bdesc[l[83:98].strip()] += 1
            yrs += num(l[415:419]) > 1700
log(f"\nMOD IV class 2 homes: {homes:,}; with a living space from a 2020-2027 sale: {with_sqft:,} ({with_sqft/max(homes,1):.0%}); with year built: {yrs/max(homes,1):.0%}")
log("median yearly tax on a home by county:")
for c in sorted(taxes):
    log(f"  {COUNTY.get(c, c):11s} ${st.median(taxes[c]):,.0f}")
log("sample building descriptions:", bdesc.most_common(25))
open("probe/nj_stats.txt", "w").write("\n".join(out) + "\n")
