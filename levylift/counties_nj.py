"""New Jersey loader. The state publishes everything statewide, free:

  MOD IV     every parcel's assessment (land, improvements, net), building and lot description, year built
  SR1A       every deed recorded, with the assessor's usable/non-usable code and the home's living area
  Chapter 123 each town's average ratio of assessments to market value, and the range around it

Assessments in New Jersey are a fraction of market value that differs by town, so a home's assessment means
little until it's divided by its town's average ratio. The engine compares that with what similar homes sold for.

MOD IV has no living area: it comes from the SR1A record of the home's last sale (any year since 2020), so
homes that haven't sold since then have none. Owners can type theirs in on the result page.
"""
import collections
import io
import os
import re
import statistics
import zipfile

import config as C
import data

WORK = os.getenv("LEVYLIFT_WORK", "/tmp")
B = "https://www.nj.gov/treasury/taxation/"
TYPES = {"CITY", "BORO", "BOROUGH", "TWP", "TOWNSHIP", "TOWN", "VILLAGE"}
WORDS = {"E": "East", "W": "West", "N": "North", "S": "South", "SO": "South", "NO": "North", "HGHTS": "Heights",
         "HGTS": "Heights", "HTS": "Heights", "RIV": "River", "PK": "Park", "MT": "Mount", "PT": "Point",
         "BCH": "Beach", "SPGS": "Springs", "ST": "Saint", "UPR": "Upper", "TWSP": "Township"}
JOINED = {"FAIRLAWN": "Fair Lawn", "RIVEREDGE": "River Edge", "RIVERVALE": "River Vale", "HOHOKUS": "Ho-Ho-Kus",
          "WOOD RIDGE": "Wood-Ridge"}
_state = {}


def fetch(name, url):
    path = os.path.join(WORK, name)
    if not os.path.exists(path):
        data.download_file(url, path)
    return path


def town_name(raw):
    """'HASBROUCK HGHTS BORO' -> 'Hasbrouck Heights', 'ATLANTIC CITY CITY' -> 'Atlantic City'."""
    words = raw.upper().split()
    while len(words) > 1 and words[-1] in TYPES and not (words[-1] == "CITY" and len(words) == 2 and
                                                           words[0] in ("JERSEY", "UNION")):
        words = words[:-1]
        if words[-1] == "CITY" and len(words) >= 2:  # "ATLANTIC CITY CITY": the second CITY is the name
            break
    name = " ".join(words)
    if name in JOINED:
        return JOINED[name]
    return " ".join(WORDS.get(w, w.capitalize()) for w in words)


def ratios():
    """{district: (town, average ratio %, lower limit, upper limit)} for the tax year's appeals. Ratios over 100%
    count as 100% (Form A-1 instructions), and the range is 15% either side."""
    from pypdf import PdfReader
    path = fetch(f"nj_ch123_{C.NJ_TAX_YEAR}.pdf", B + f"pdf/lpt/chap123/{C.NJ_TAX_YEAR}CH123.pdf")
    out = {}
    for page in PdfReader(path).pages:
        for line in (page.extract_text() or "").splitlines():
            m = re.match(r"\s*(\d{4})\s+(.+?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\**\s*$", line)
            if m:
                avg = min(float(m[3]), 100.0)
                out[m[1]] = (town_name(m[2].strip(" *")), avg, round(avg * 0.85, 2), round(avg * 1.15, 2))
    if len(out) < 500:
        raise RuntimeError(f"only {len(out)} Chapter 123 ratios read")
    return out


def _n(s):
    s = s.strip()
    return int(s) if s.isdigit() else 0


def _part(main, suffix):
    """'00171', '02' -> '171.02' (block or lot as the tax map writes it)."""
    m = main.strip().lstrip("0") or "0"
    x = suffix.strip().lstrip("0")
    return f"{m}.{suffix.strip()}" if x else m


def _key(d, block, bsuf, lot, lsuf):
    return d, block.strip().lstrip("0") or "0", bsuf.strip().lstrip("0"), lot.strip().lstrip("0") or "0", \
        lsuf.strip().lstrip("0")


def sales():
    """Living area for every home sold since 2020, and each home's latest usable sale in the window boards use.
    Returns (living {key: (sqft, year)}, usable {key: (price, date)})."""
    files = [f"Sales{y}.zip" for y in range(2020, C.NJ_VALUE_YEAR + 1)] + [f"YTDSR1A{C.NJ_TAX_YEAR}.zip"]
    living, usable = {}, {}
    rows = 0
    for name in files:
        try:
            path = fetch("nj_" + name, B + "lpt/statdata/" + name)
        except Exception as e:
            print(f"  {name}: {e}")
            continue
        z = zipfile.ZipFile(path)
        for info in z.infolist():
            with z.open(info) as f:
                for raw in f:
                    l = raw.decode("latin-1").rstrip("\r\n")
                    if len(l) < 663 or l[626:629].strip() != "2":
                        continue
                    rows += 1
                    k = _key(l[0:4], l[350:355], l[355:359], l[359:364], l[364:368])
                    dd = l[338:344]
                    if not dd.isdigit():
                        continue
                    d = f"20{dd[0:2]}-{dd[2:4]}-{dd[4:6]}"
                    sqft, yr = _n(l[656:663]), _n(l[652:656])
                    if sqft >= 300 and (k not in living or d >= living[k][2]):
                        living[k] = (sqft, yr, d)
                    price = _n(l[46:55]) or _n(l[37:46])
                    ok = l[33] == "U" and not l[34:37].strip() and not l[638:641].strip()
                    if ok and price >= 25000 and C.NJ_SALES_FROM <= d <= C.NJ_SALES_TO:
                        if k not in usable or d > usable[k][1]:
                            usable[k] = (price, d)
    print(f"  SR1A: {rows:,} home sale records, living area for {len(living):,} homes, "
          f"{len(usable):,} usable sales {C.NJ_SALES_FROM} to {C.NJ_SALES_TO}")
    return living, usable


def state():
    if not _state:
        _state["ratios"] = ratios()
        _state["living"], _state["usable"] = sales()
        _state["modiv"] = fetch(f"nj_modiv{C.NJ_VALUE_YEAR}.zip", B + f"pdf/lpt/modiv-{C.NJ_VALUE_YEAR}.zip")
    return _state


def load_county(code):
    st = state()
    name = C.NJ_COUNTY_CODES[code]
    slug = f"{name.lower().replace(' ', '-')}-nj"
    z = zipfile.ZipFile(st["modiv"])
    member = next(i for i in z.infolist() if i.filename.lower().startswith(name.lower() + " "))
    recs, seen = [], collections.Counter()
    with z.open(member) as f:
        for raw in f:
            l = raw.decode("latin-1").rstrip("\r\n")
            if len(l) < 618 or l[55:58].strip() != "2" or l[0:4] not in st["ratios"]:
                continue
            k = _key(l[0:4], l[4:9], l[9:13], l[13:18], l[18:22])
            seen[k] += 1
            recs.append((k, l))
    print(f"  {len(recs):,} residential parcels in {name} County")
    # Town tax rates: last year's tax over this year's assessment, the town's median (the file has no rates).
    by_town = collections.defaultdict(list)
    for k, l in recs:
        net, tax = _n(l[438:447]), _n(l[600:609]) / 100
        if net > 20000 and tax > 0:
            by_town[l[0:4]].append(tax / net)
    rate = {d: statistics.median(v) for d, v in by_town.items() if len(v) >= 20}
    towns = collections.Counter()
    sold = collections.Counter()
    this_year = C.NJ_VALUE_YEAR
    with data.CountyWriter(slug, minimum=500, need_sqft=False) as w:
        for k, l in recs:
            d = l[0:4]
            loc = re.sub(r"\s+", " ", l[58:83]).strip()
            net, land = _n(l[438:447]), _n(l[420:429])
            if not net or not re.match(r"^\d", loc):
                w.add(None)
                continue
            qual = l[22:33].strip()
            bld, landdesc = l[83:98].strip(), l[98:118].strip()
            condo = qual.upper().startswith("C") or "CONDO" in bld.upper() or "CNDO" in bld.upper()
            dw = _n(l[350:352]) or 1
            cls = "condo" if condo else ("1fam" if dw <= 1 else "multi")
            yr = _n(l[415:419])
            liv = st["living"].get(k) if seen[k] == 1 else None
            sqft = liv[0] if liv else 0
            if not (1700 < yr <= this_year + 1):
                yr = liv[1] if liv and 1700 < liv[1] <= this_year + 1 else 0
            sale = st["usable"].get(k) if seen[k] == 1 else None
            block, lot = _part(l[4:9], l[9:13]), _part(l[13:18], l[18:22])
            acres = _n(l[118:127]) / 10000
            town = st["ratios"][d][0]
            towns[d] += 1
            sold[d] += bool(sale)
            w.add(data.home_row(f"{d}-{block}-{lot}" + (f"-{qual}" if qual else ""), loc, town, d, sqft, yr, net,
                                cls, 0, acres * 43560, net, 0, "", d,
                                sale[0] if sale else None, sale[1] if sale else None, sale[0] if sale else None,
                                round(rate[d], 5) if d in rate and rate[d] < 0.08 else None,
                                land, "|".join((block, lot, qual, landdesc, bld))))
    c = data.connect()
    c.executemany("insert or replace into districts values(?,?,?,?,?,?,?,?,?)",
                  [(d, slug) + st["ratios"][d] + (rate.get(d), towns[d], sold[d]) for d in towns])
    c.commit()
    matched = sum(sold.values())
    print(f"  {len(towns)} towns; {matched:,} homes with a usable sale in the window")


LOADERS = {f"{name.lower().replace(' ', '-')}-nj": (lambda code=code: load_county(code))
           for code, name in C.NJ_COUNTY_CODES.items()}
