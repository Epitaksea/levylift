"""County loaders. Each reads one appraisal district's free public download and writes its
single-family homes (plus tax rates and protest results when the district publishes them).

Formats differ by district:
- Collin: Texas Open Data Portal API (data.fetch)
- Harris: HCAD tab-delimited text files
- Dallas: DCAD comma-delimited CSV files
- Travis, Tarrant: the standard "PACS Legacy 8.0.x" fixed-width appraisal export that most Texas
  districts publish, so more counties can be added with one line each (see PACS_COUNTIES).
"""
import collections
import csv
import io
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

import data
from config import COUNTIES

csv.field_size_limit(sys.maxsize)
WORK = os.getenv("LEVYLIFT_WORK", tempfile.gettempdir())


def fetch_zip(county, url):
    path = os.path.join(WORK, f"{county}-{abs(hash(url)) % 10**8}.zip")
    if not os.path.exists(path):
        data.download_file(url, path)
    return zipfile.ZipFile(path)


def member(z, *names):
    """Find a file in a zip by the end of its name, ignoring case and date prefixes."""
    for n in z.namelist():
        if any(n.upper().endswith(x.upper()) for x in names):
            return n
    raise KeyError(f"none of {names} in {z.namelist()[:30]}")


def rows(z, name, delimiter=",", encoding="latin-1"):
    """Stream a delimited file inside a zip as dicts (keys stripped)."""
    with z.open(name) as f:
        text = io.TextIOWrapper(f, encoding=encoding, newline="")
        quoting = csv.QUOTE_NONE if delimiter == "\t" else csv.QUOTE_MINIMAL
        r = csv.reader(text, delimiter=delimiter, quoting=quoting)
        head = [h.strip() for h in next(r)]
        for rec in r:
            yield {h: (v.strip() if v else "") for h, v in zip(head, rec)}


def lines(z, name):
    with z.open(name) as f:
        yield from io.TextIOWrapper(f, encoding="latin-1")


def street_ok(addr):
    return bool(re.match(r"^\d+[A-Z]?\s+\S", addr or "")) and not re.match(r"^0+\s", addr)


# Harris (HCAD)

HCAD = "https://download.hcad.org/data/CAMA/{year}/{name}.zip"
# HCAD exemption categories (from jur_exemption_dscr.txt)
HARRIS_HS = {"RES", "APR", "PAR"}               # residence homestead, incl. partial/apportioned
HARRIS_OV65 = {"OVR", "APO", "POV", "SUR"}      # over-65 (tax ceiling)
HARRIS_DP = {"DIS", "APD", "PDS", "SSD"}        # disability (tax ceiling)
HARRIS_TOTAL = {"TOT", "VTX", "STX", "STT"}     # totally exempt


def load_harris(year=2026):
    county = "harris"
    acct_zip = fetch_zip(county, HCAD.format(year=year, name="Real_acct_owner"))
    bld_zip = fetch_zip(county, HCAD.format(year=year, name="Real_building_land"))
    jur_zip = fetch_zip(county, HCAD.format(year=year, name="Real_jur_exempt"))

    print("  reading building records")
    bld = {}
    for r in rows(bld_zip, "building_res.txt", "\t"):
        if r.get("bld_num") != "1":
            continue
        bld[r["acct"]] = (data.num(r.get("im_sq_ft")) or data.num(r.get("heat_ar")),
                          data.num(r.get("date_erected")), r.get("qa_cd", ""))
    print(f"  {len(bld):,} main buildings")

    pools = set()
    for r in rows(bld_zip, "extra_features.txt", "\t"):
        if r.get("cd", "").startswith("RRP"):
            pools.add(r["acct"])

    print("  reading exemptions")
    ex = collections.defaultdict(set)
    descr = {}
    for r in rows(jur_zip, "jur_exemption_dscr.txt", "\t"):
        descr[r["exempt_cat"]] = r.get("exemption_dscr", "")
    print("  exemption codes: " + "; ".join(f"{k}={v}" for k, v in sorted(descr.items())))
    for r in rows(jur_zip, "jur_exempt_cd.txt", "\t"):
        if r.get("exempt_cat"):
            ex[r["acct"]].add(r["exempt_cat"])

    print("  reading accounts")
    nbhd_of = {}
    with data.CountyWriter(county) as w:
        for r in rows(acct_zip, "real_acct.txt", "\t"):
            if r.get("state_class") != "A1":
                continue
            acct = r["acct"]
            b = bld.get(acct)
            addr = r.get("site_addr_1", "")
            if not b or not street_ok(addr):
                w.add(None)
                continue
            codes = ex.get(acct, set())
            exempt = []
            if codes & HARRIS_HS:
                exempt.append("HS")
            if codes & HARRIS_OV65:
                exempt.append("OV65")
            if codes & HARRIS_DP:
                exempt.append("DP")
            if codes & HARRIS_TOTAL:
                exempt.append("EX")
            jurs = ",".join(list(r.values())[-1].split())
            nbhd_of[acct] = r.get("Neighborhood_Code", "")
            w.add(data.home_row(acct, addr, r.get("site_addr_2"), r.get("Neighborhood_Code"), b[0],
                                b[1] or data.num(r.get("yr_impr")), data.num(r.get("tot_appr_val")), b[2],
                                1 if acct in pools else 0, data.num(r.get("land_ar")),
                                data.num(r.get("assessed_val")), 1 if "HS" in exempt else 0,
                                ",".join(exempt), jurs))

    print("  reading tax rates")
    rates = {}
    for r in rows(jur_zip, "jur_tax_dist_exempt_value_rate.txt", "\t"):
        if r.get("RP_TYPE") != "Real":
            continue
        code = r["tax_dist"]
        rate = data.num(r.get("curr")) or data.num(r.get("prop"))
        cur = rates.setdefault(code, [code, r.get("name", ""), rate / 100, 0.0, 1 if "ISD" in r.get("name", "") else 0])
        if r.get("exempt_cd") in HARRIS_HS:
            cur[3] = max(cur[3], data.num(r.get("exempt_rate")))
    data.save_rates(county, [tuple(v) for v in rates.values()])

    print("  reading hearings")
    hz = fetch_zip(county, HCAD.format(year=year, name="Hearing_files"))
    by_nbhd, kinds = collections.defaultdict(lambda: [0, 0]), {"owner": [0, 0, 0.0], "agent": [0, 0, 0.0]}
    for r in rows(hz, "arb_hearings_real.txt", "\t"):
        if r.get("Tax_Year") != str(year) or r["acct"] not in nbhd_of:
            continue
        start, final = data.num(r.get("Initial_Appraised_Value")), data.num(r.get("Final_Appraised_Value"))
        if not start or not final:
            continue
        cut = (start - final) / start if final < start else 0
        s = by_nbhd[nbhd_of[r["acct"]]]
        s[0] += 1
        s[1] += 1 if cut > 0 else 0
        k = kinds["owner" if r.get("Agent_Code", "").lower().startswith("owner") else "agent"]
        k[0] += 1
        k[1] += 1 if cut > 0 else 0
        k[2] += cut
    data.save_protest_stats(county, {k: tuple(v) for k, v in by_nbhd.items()}, year,
                            *[(v[0], v[1], v[2] / v[0]) if v[0] else None for v in (kinds["owner"], kinds["agent"])])


# Dallas (DCAD)

DCAD = ("https://www.dallascad.org/ViewPDFs.aspx?type=3&id=%5C%5CDCAD.ORG%5CWEB%5CWEBDATA%5CWEBFORMS"
        "%5CDATA%20PRODUCTS%5C{name}")


def load_dallas(year=2026):
    county = "dallas"
    z = fetch_zip(county, DCAD.format(name=f"DCAD{year}_CURRENT.ZIP"))

    print("  reading values")
    vals = {}
    for r in rows(z, member(z, "ACCOUNT_APPRL_YEAR.CSV")):
        if r.get("DIVISION_CD") != "RES" or not r.get("SPTD_CODE", "").startswith("A1"):
            continue
        ents = [r.get(k, "") for k in ("COUNTY_JURIS_DESC", "CITY_JURIS_DESC", "ISD_JURIS_DESC",
                                       "COLLEGE_JURIS_DESC", "HOSPITAL_JURIS_DESC", "SPECIAL_DIST_JURIS_DESC")]
        vals[r["ACCOUNT_NUM"]] = (data.num(r.get("TOT_VAL")), data.num(r.get("HMSTD_CAP_VAL")),
                                  ",".join(e for e in ents if e and e != "UNASSIGNED"))
    print(f"  {len(vals):,} single-family accounts")

    detail = {}
    for r in rows(z, member(z, "RES_DETAIL.CSV")):
        a = r["ACCOUNT_NUM"]
        if a not in vals:
            continue
        area = data.num(r.get("TOT_LIVING_AREA_SF"))
        if area > detail.get(a, (0,))[0]:
            detail[a] = (area, data.num(r.get("YR_BUILT")), r.get("BLDG_CLASS_DESC", ""),
                         1 if r.get("POOL_IND") == "Y" else 0)

    lots = {}
    for r in rows(z, member(z, "LAND.CSV")):
        a = r["ACCOUNT_NUM"]
        if a in vals and r.get("AREA_UOM_DESC", "").startswith("SQUARE"):
            lots[a] = lots.get(a, 0) + data.num(r.get("AREA_SIZE"))

    exempt = {}
    for r in rows(z, member(z, "APPLIED_STD_EXEMPT.CSV")):
        a = r["ACCOUNT_NUM"]
        if a not in vals:
            continue
        codes = set(exempt.get(a, "").split(",")) - {""}
        if r.get("HOMESTEAD_EFF_DT", "")[-4:] not in ("", "1900"):
            codes.add("HS")
        if r.get("OVER65_DESC", "UNASSIGNED") not in ("", "UNASSIGNED"):
            codes.add("OV65")
        if r.get("DISABLED_DESC", "UNASSIGNED") not in ("", "UNASSIGNED"):
            codes.add("DP")
        if data.num(r.get("VET_DISABLE_PCT")) >= 100:
            codes.add("DVHS")
        exempt[a] = ",".join(sorted(codes))

    print("  reading addresses")
    nbhd_of = {}
    with data.CountyWriter(county) as w:
        for r in rows(z, member(z, "ACCOUNT_INFO.CSV")):
            a = r["ACCOUNT_NUM"]
            if a not in vals:
                continue
            d = detail.get(a)
            num = " ".join(x for x in (r.get("STREET_NUM"), r.get("STREET_HALF_NUM")) if x)
            addr = f"{num} {r.get('FULL_STREET_NAME', '')}".strip()
            if r.get("UNIT_ID"):
                addr += f" Unit {r['UNIT_ID']}"
            if not d or not street_ok(addr):
                w.add(None)
                continue
            city = re.sub(r"\s*\(.*\)$", "", r.get("PROPERTY_CITY", ""))
            value, capped, ents = vals[a]
            codes = exempt.get(a, "")
            nbhd_of[a] = r.get("NBHD_CD", "")
            w.add(data.home_row(a, addr, city, r.get("NBHD_CD"), d[0], d[1], value, d[2], d[3],
                                lots.get(a, 0), capped or value, 1 if "HS" in codes else 0, codes, ents))

    print("  reading protests")
    az = fetch_zip(county, DCAD.format(name="ARB_CURRENT.zip"))
    by_nbhd, kinds = collections.defaultdict(lambda: [0, 0]), {"owner": [0, 0, 0.0], "agent": [0, 0, 0.0]}
    for r in rows(az, member(az, "ARB_CURRENT.csv")):
        a = r.get("ACCOUNT_NUM")
        if r.get("PROTEST_YR") != str(year) or a not in nbhd_of:
            continue
        start = data.num(r.get("NOTIFIED_VAL"))
        final = data.num(r.get("PANEL_VAL")) or data.num(r.get("NEW_VAL"))
        if not start or not final:
            continue
        cut = (start - final) / start if final < start else 0
        s = by_nbhd[nbhd_of[a]]
        s[0] += 1
        s[1] += 1 if cut > 0 else 0
        k = kinds["owner" if r.get("OWNER_PROTEST_IND") == "Y" else "agent"]
        k[0] += 1
        k[1] += 1 if cut > 0 else 0
        k[2] += cut
    data.save_protest_stats(county, {k: tuple(v) for k, v in by_nbhd.items()}, year,
                            *[(v[0], v[1], v[2] / v[0]) if v[0] else None for v in (kinds["owner"], kinds["agent"])])


# Standard PACS "Legacy 8.0.x" appraisal export (fixed width). Positions are 1-based, inclusive.

PROP_F = {"prop_id": (1, 12), "type": (13, 17), "sup": (23, 34), "street_pfx": (1040, 1049),
          "street": (1050, 1099), "street_sfx": (1100, 1109), "city": (1110, 1139), "hood": (1686, 1695),
          "appraised": (1916, 1930), "assessed": (1946, 1960), "hs": (2609, 2609), "ov65": (2610, 2610),
          "ov65s": (2661, 2661), "dp": (2662, 2662), "ex": (2671, 2671), "state": (2732, 2741),
          "num": (4460, 4474), "unit": (4475, 4479), "entities": (5202, 5341), "dvhs": (5463, 5463),
          "udi": (680, 691)}

PACS_COUNTIES = {
    # states: state property codes for single-family homes
    # living: improvement-detail type codes that count as living area (see tools/probe_pacs.py)
    # Pools are detected by an improvement-detail description containing "POOL".
    "travis": {"url": "https://traviscad.org/wp-content/largefiles/2026%20Certified%20Appraisal%20Export%20Supp%200_07182026.zip",
               # Newest certified (or, in spring, preliminary) export on the public-information page; the url above
               # is the fallback if the page changes.
               "page": "https://traviscad.org/publicinformation/",
               "pattern": r"(certified|preliminary)(%20|[ _-])appraisal(%20|[ _-])export",
               "states": {"A1"},
               "living": {"1ST", "2ND", "3RD", "4TH", "1/2", "RSBLW", "FBSMT"}},
    "cameron": {"page": "https://www.cameroncad.org/Pages/Data",
                "pattern": r"(certified|preliminary)-appraisal-export-\d+\.zip$",
                "states": {"A", "A1"},
                "living": {"MA", "MAA", "MA2"},
                "hood_len": 4},  # 6-digit subdivision codes, some with class letters; the first 4 digits group nearby ones
    "kaufman": {"page": "https://kaufman-cad.org/public-info/",
                "pattern": r"/20\d\d-(certified-export-files|preliminary-full-roll-export)\.zip$",
                "states": {"A1"},
                "living": {"LA", "STR2", "ADNA"}},
    "jefferson": {"page": "https://jcad.org/data-download/",
                  "pattern": r"/(supl_grp_20\d\d_\d+_public|certified-20\d\d_0_public)\.zip$",
                  "states": {"A1"},
                  "living": {"HSE", "SEC", "LIVAREA"},
                  "hood_len": 6},  # 6-digit neighborhood plus a 3-digit quality tier
    "galveston": {"page": "https://galvestoncad.org/current-and-historical-supplement-roll-export-data/",
                  "pattern": r"/20\d\d_as_of_supp\d+_[^/]*export[^/]*owner[^/]*\.zip$",
                  "states": {"A1"},
                  "living": {"MA", "MAA", "MA2", "MA1.5", "MA2.5", "MA3", "MAAD", "FROG"}},
    "tarrant": {"url": "https://www.tad.org/content/data-download/000_Tarrant_All_Taxing_Units.zip",
                "states": {"A", "A1"},
                "living": {"ResMain", "ResAddn", "ResConvGar", "ResUpper", "ResER", "ResB"}},
}


def cut(line, span):
    return line[span[0] - 1:span[1]].strip()


def load_pacs(county):
    cfg = PACS_COUNTIES[county]
    url = cfg.get("url")
    if cfg.get("page"):
        try:
            url = newest_link(cfg["page"], cfg["pattern"])
        except Exception as e:
            if not url:
                raise
            print(f"  couldn't read {cfg['page']} ({e}); using the saved link")
    print(f"  {url}")
    z = fetch_zip(county, url)

    print("  reading property records")
    props = {}
    for line in lines(z, member(z, "PROP.TXT", "APPRAISAL_INFO.TXT")):
        if cut(line, PROP_F["state"]) not in cfg["states"] or cut(line, PROP_F["type"]) != "R":
            continue
        pid, sup = cut(line, PROP_F["prop_id"]).lstrip("0"), int(cut(line, PROP_F["sup"]) or 0)
        if pid in props and props[pid]["sup"] > sup:
            continue
        f = {k: cut(line, v) for k, v in PROP_F.items()}
        f["sup"] = sup
        props[pid] = f
    print(f"  {len(props):,} single-family records")

    print("  reading improvement details")
    imp = {}
    for line in lines(z, member(z, "IMP_DET.TXT", "IMPROVEMENT_DETAIL.TXT")):
        pid = line[0:12].strip().lstrip("0")
        if pid not in props:
            continue
        t, desc, cls = line[40:50].strip(), line[50:75].strip().upper(), line[75:85].strip()
        yr, area = data.num(line[85:89]), data.num(line[93:108])
        rec = imp.setdefault(pid, [0.0, 0.0, "", 0.0, 0])  # living area, year, class, largest piece, pool
        if t in cfg["living"]:
            rec[0] += area
            if area > rec[3]:
                rec[1], rec[2], rec[3] = yr, cls, area
        elif "POOL" in desc:
            rec[4] = 1

    print("  reading land")
    lots = collections.Counter()
    for line in lines(z, member(z, "LAND_DET.TXT", "LAND_DETAIL.TXT")):
        pid = line[0:12].strip().lstrip("0")
        if pid in props:
            lots[pid] += data.num(line[83:97])

    with data.CountyWriter(county) as w:
        for pid, f in props.items():
            i = imp.get(pid)
            addr = " ".join(x for x in (f["num"], f["street_pfx"], f["street"], f["street_sfx"]) if x)
            if f["unit"]:
                addr += f" Unit {f['unit']}"
            if not i or not i[0] or not street_ok(addr):
                w.add(None)
                continue
            exempt = [code for code, key in (("HS", "hs"), ("OV65", "ov65"), ("OV65", "ov65s"), ("DP", "dp"),
                                             ("DVHS", "dvhs"), ("EX", "ex")) if f[key] == "T"]
            # Some districts' neighborhood codes are so fine (a handful of homes each) that few homes have enough
            # neighbors to compare; "hood_len" keeps only the broader leading part of the code.
            hood = f["hood"][:cfg["hood_len"]] if cfg.get("hood_len") else f["hood"]
            w.add(data.home_row(pid, addr, f["city"], hood, i[0], i[1], data.num(f["appraised"]), i[2],
                                i[4], lots.get(pid, 0), data.num(f["assessed"]), 1 if "HS" in exempt else 0,
                                ",".join(sorted(set(exempt))), ",".join(f["entities"].split())))


# Williamson (WCAD): the district's own open data portal (Socrata). Certified values, building characteristics
# (living area, year built, state code) and exemptions are separate datasets keyed by property id.
WCAD = "data.wcad.org"
WCAD_SETS = {"property": "ai3c-c9pf", "chars": "cvyp-ab5t", "exemptions": "nbn7-h4pp"}


def load_williamson():
    print("  reading building characteristics")
    chars = {}
    for r in data.soql_rows(WCAD, WCAD_SETS["chars"], {
            "$select": "propertyid,sqftcur,actyrbuilt,fsptb,segclass", "$where": "starts_with(fsptb, 'A1')",
            "$order": "propertyid"}):
        sqft = data.num(r.get("sqftcur"))
        if sqft and sqft > chars.get(r["propertyid"], (0,))[0]:
            chars[r["propertyid"]] = (sqft, data.num(r.get("actyrbuilt")), (r.get("segclass") or "").strip())
    print(f"  {len(chars):,} single-family homes with a living area")
    print("  reading exemptions")
    ex = collections.defaultdict(set)
    for r in data.soql_rows(WCAD, WCAD_SETS["exemptions"], {
            "$select": "propertyid,exemptiontypedescription", "$where": "exemptionstatuscode = 'A'", "$order": "propertyid"}):
        d = (r.get("exemptiontypedescription") or "").upper()
        vet = "VET" in d
        for code, hit in (("HS", "HOMESTEAD" in d and not vet), ("OV65", "65" in d), ("DP", "DISAB" in d and not vet),
                          ("DVHS", vet and ("100" in d or "TOTAL" in d))):
            if hit:
                ex[r["propertyid"]].add(code)
    print("  reading certified values")
    with data.CountyWriter("williamson") as w:
        for r in data.soql_rows(WCAD, WCAD_SETS["property"], {
                "$select": "propertyid,streetnumber,streetdirectional,streetname,streetsuffix,streetsuffixdirectional,"
                           "unitnumber,city,neighborhoodcode,totalpropmktvalue,totalassessedvalue,taxingunitlist,acres",
                "$where": "propertystatuscode = 'A'", "$order": "propertyid"}):
            c = chars.get(r["propertyid"])
            if not c:
                continue
            addr = " ".join(x.strip() for x in (r.get("streetnumber"), r.get("streetdirectional"), r.get("streetname"),
                                                 r.get("streetsuffix"), r.get("streetsuffixdirectional")) if x and x.strip())
            if r.get("unitnumber"):
                addr += f" Unit {r['unitnumber'].strip()}"
            if not street_ok(addr):
                w.add(None)
                continue
            codes = ex.get(r["propertyid"], set())
            w.add(data.home_row(r["propertyid"], addr, r.get("city"), r.get("neighborhoodcode"), c[0], c[1],
                                data.num(r.get("totalpropmktvalue")), c[2], 0, data.num(r.get("acres")) * 43560,
                                data.num(r.get("totalassessedvalue")), 1 if "HS" in codes else 0,
                                ",".join(sorted(codes)), ",".join((r.get("taxingunitlist") or "").split(","))))


# Fort Bend (FBCAD) and Hays: a monthly "Property Data Export" zip on the district's site, holding one zip per
# table (property, land, segments...). The link changes each month, so read the newest one off the downloads page.
ORION_COUNTIES = {
    "fort-bend": ("https://www.fbcad.org/certified-and-supplements-reports/", r"property-?data"),
    "hays": ("https://hayscad.com/data-downloads/", r"(property|preliminary|certified)-data-export"),
}


def newest_link(page, pattern):
    """The newest download on a district's page whose link matches pattern: highest year in the file name, then the
    latest upload folder (/uploads/yyyy/mm/), then the highest supplement number. Districts rename files every
    month, and post next year's files on the same page, so this picks up new values without a code change."""
    req = urllib.request.Request(page, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    html = urllib.request.urlopen(req, timeout=120).read().decode("utf-8", "replace")
    base = re.match(r"https?://[^/]+", page).group(0)
    links = {(l if l.startswith("http") else base + l) for l in re.findall(r'href="([^"]+\.zip)"', html)
             if re.search(pattern, l, re.I)}
    if not links:
        raise RuntimeError(f"no download matching {pattern!r} on {page}")

    def key(l):
        name = urllib.parse.unquote(l.rsplit("/", 1)[-1])
        year = re.search(r"20\d\d", name)
        folder = re.search(r"/uploads/(\d{4})/(\d{2})/", l)
        supp = re.search(r"supp\D{0,3}(\d+)", name, re.I)
        return (int(year.group(0)) if year else 0, folder.groups() if folder else ("", ""),
                int(supp.group(1)) if supp else 0, name)
    return max(links, key=key)


def load_orion(county):
    """Districts on the newer appraisal system publish a "Property Data Export" zip holding one table per file
    (property, land, segments...). Fort Bend and Hays so far."""
    page, pattern = ORION_COUNTIES[county]
    url = newest_link(page, pattern)
    print(f"  {url}")
    z = fetch_zip(county, url)

    kinds = ("land", "segment", "improvement", "owner", "sales", "property")  # "owners" matches "owner"

    def kind(name):
        # "Land Data Export-November.zip", "Property Data - Land.zip", "Property Data Export-November.zip" (the
        # property table): drop the generic "Property Data" prefix, then look for a table word.
        letters = re.sub(r"[^a-z]", "", os.path.basename(name.rstrip("/")).lower())
        rest = letters[len("propertydata"):] if letters.startswith("propertydata") else letters
        return next((k for k in kinds if k in rest), "property" if letters.startswith("propertydata") else None)

    def table(word):
        names = [n for n in z.namelist() if not n.endswith("/") and kind(n) == word]
        if not names:
            raise KeyError(f"no {word} table in {z.namelist()}")
        name = names[0]
        if name.lower().endswith(".zip"):
            inner = zipfile.ZipFile(io.BytesIO(z.read(name)))
            raw = inner.open(inner.namelist()[0])
        else:
            raw = z.open(name)
        return csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))

    print("  reading improvements (single-family homes)")
    homes = set()
    for r in table("improvement"):
        code = (r.get("StateCode") or "").strip().upper()
        if code.startswith("A1") or code == "A":  # Hays codes single-family homes plain "A"
            homes.add(r["PropertyID"])
    print(f"  {len(homes):,} single-family homes")
    lots = collections.Counter()
    for r in table("land"):
        if r["PropertyID"] in homes:
            lots[r["PropertyID"]] += data.num(r.get("SquareFeet")) or data.num(r.get("Acres")) * 43560
    print("  reading owners (exemptions)")
    exempt = {}
    for r in table("owner"):
        if r["PropertyID"] in homes:
            ex = {x.strip().upper() for x in re.split(r"[,; ]+", r.get("ExemptionList") or "") if x.strip()}
            codes = {c for c in ("HS", "DP", "DVHS") if any(x.startswith(c) for x in ex)}
            if any(x.startswith("OV") or "65" in x for x in ex):
                codes.add("OV65")
            exempt[r["PropertyID"]] = sorted(codes)
    # Some districts blank the exemption column in their public ("redacted") export. Then a capped value (assessed
    # below market) is the only sign of a homestead.
    has_exemptions = any(exempt.values())
    if not has_exemptions:
        print("  no exemptions in the owner table; inferring homesteads from capped values")
    print("  reading building segments")
    built = {}
    for r in table("segment"):
        pid = r["PropertyID"]
        if pid in homes and r.get("Type") == "MA" and pid not in built:
            built[pid] = (data.num(r.get("ActYrBuilt")), (r.get("Class") or "").strip())
    print("  reading property values")
    with data.CountyWriter(county) as w:
        for r in table("property"):
            pid = r["PropertyID"]
            if pid not in homes or r.get("RecordType") != "1":
                continue
            sqft = data.num(r.get("SquareFootage"))
            addr = " ".join(x.strip() for x in (r.get("SitusStreetNumber"), r.get("SitusPreDirectional"),
                                                 r.get("SitusStreetName"), r.get("SitusStreetSuffix"),
                                                 r.get("SitusPostDirectional")) if x and x.strip())
            if not sqft or not street_ok(addr):
                w.add(None)
                continue
            value, assessed = data.num(r.get("MarketValue")), data.num(r.get("AssessedValue"))
            yr, cls = built.get(pid, (0, ""))
            if cls.upper().startswith("MH"):  # a manufactured home on a residential lot
                w.add(None)
                continue
            codes = exempt.get(pid, [])
            if not has_exemptions and assessed and value and assessed < value * 0.999:
                codes = ["HS"]
            w.add(data.home_row(pid, addr, r.get("SitusCity"), r.get("NbhdCode"), sqft, yr, value, cls, 0,
                                lots.get(pid, 0), assessed, 1 if "HS" in codes else 0, ",".join(codes),
                                ",".join(x.strip() for x in (r.get("TaxingUnitList") or "").split(",") if x.strip())))


def newest_or(pages, pattern, fallback):
    """newest_link over a few candidate pages; the saved link if none of them lists a match."""
    for page in pages:
        try:
            return newest_link(page, pattern)
        except Exception:
            continue
    return fallback


def city_from_units(names):
    """The home's town from its taxing units ("CITY OF TYLER" -> Tyler, else "WHITEHOUSE ISD" -> Whitehouse): these
    rolls only carry the owner's mailing city."""
    names = [re.sub(r"^\d+-", "", (n or "").strip().upper()) for n in names if n]
    for n in names:
        if n.startswith("CITY OF "):
            return n[8:].title()
    for n in names:
        m = re.match(r"(.+?)\s+(I\s?S\s?D|C\s?I\s?S\s?D)\b", n)
        if m and "COUNTY" not in m.group(1):
            return m.group(1).title()
    return ""


# Held back (not in LOADERS): the roll has no construction-quality class, so comparisons mix quality levels and about
# a fifth of homesteads came out "value looks high" (10-16% elsewhere). Add it once there's a quality field to match.
# Smith (Tyler): a certified "Real Property Appraisal Roll" CSV, one row per property with heated area, year built,
# neighborhood, market/assessed values and each taxing unit's tax, plus a second CSV of exemptions.
def load_smith():
    url = newest_or(["https://www.smithcad.org/", "https://www.smithcad.org/data/"],
                    r"real_property_(certifi?l?ed|preliminary)_appraisalroll",
                    "https://www.smithcad.org/data/2026/2026_Real_Property_Certifled_AppraisalRoll_cd.zip")
    print(f"  {url}")
    z = fetch_zip("smith", url)
    ex = collections.defaultdict(set)
    for r in csv.DictReader(io.TextIOWrapper(z.open(member(z, "Extract2.csv")), encoding="latin-1")):
        code = (r.get("EXEMPT CD") or "").upper()
        for tag, hit in (("HS", code.startswith("HS")), ("OV65", code.startswith("O65")), ("DP", code.startswith("DIS"))):
            if hit:
                ex[r["ACCOUNT"].strip()].add(tag)
    with data.CountyWriter("smith") as w:
        for r in csv.DictReader(io.TextIOWrapper(z.open(member(z, "Extract1.csv")), encoding="latin-1")):
            if r.get("IMPROVEMENT TYPE") != "RESIDENCE" or not (r.get("USE CODE") or "").startswith("A"):
                continue
            sqft, value = data.num(r.get("HEATED AREA")), data.num(r.get("MKT VAL"))
            addr = " ".join(x.strip() for x in (r.get("STREET_NUMBER"), r.get("STREET_DIRECTION"), r.get("STREET_NAME"),
                                                 r.get("STREET_SUFFIX")) if x and x.strip() and x.strip() not in ("0", "NULL"))
            if not sqft or not value or not street_ok(addr):
                w.add(None)
                continue
            acct = r["ACCOUNT NUM"].strip()
            codes = ex.get(acct, set())
            # Each home's own tax bill over its market value: the roll lists every taxing unit's tax.
            tax = sum(data.num(r.get(f"D{i}_TAX")) for i in range(1, 26))
            city = city_from_units(r.get(f"D{i}") for i in range(1, 26))
            w.add(data.home_row(acct, addr, city, r.get("NEIGHBORHOOD"), sqft,
                                data.num(r.get("YEAR_BUILT")), value, "", 0, data.num(r.get("ACREAGE")) * 43560,
                                data.num(r.get("ASSESSED VALUE")) or value, 1 if "HS" in codes else 0,
                                ",".join(sorted(codes)), "", rate=(tax / value) if tax and value else None))


# Ector: a certified real property appraisal roll as one Excel sheet (an improvement per row, so a home with two
# buildings appears twice; keep its largest).
def load_ector():
    import openpyxl
    url = newest_or(["https://www.ectorcad.org/", "https://www.ectorcad.org/datafiles/"],
                    r"_(certified|preliminary)_(re|real_property)_appraisal_roll",
                    "https://www.ectorcad.org/datafiles/2026_CERTIFIED_RE_APPRAISAL_ROLL-7222026_1.zip")
    print(f"  {url}")
    z = fetch_zip("ector", url)
    ws = openpyxl.load_workbook(io.BytesIO(z.read(member(z, ".xlsx"))), read_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    hdr = [str(h) for h in next(it)]
    best = {}
    for v in it:
        r = dict(zip(hdr, v))
        if r.get("PROPERTY_CLASSIFICATION_CODE") != "A1" or not str(r.get("IMPROVEMENT_TYPE") or "").startswith("RESIDENCE"):
            continue
        area = data.num(r.get("IMPROVEMENT_AREA"))
        if area and area > data.num((best.get(r["ACCOUNT_NUMBER"]) or {}).get("IMPROVEMENT_AREA")):
            best[r["ACCOUNT_NUMBER"]] = r
    with data.CountyWriter("ector") as w:
        for acct, r in best.items():
            addr = " ".join(str(x).strip() for x in (r.get("STREET_NUMBER"), r.get("STREET_DIRECTION"), r.get("STREET_NAME"),
                                                      r.get("STREET_SUFFIX")) if x and str(x).strip())
            value = data.num(r.get("TOTAL_VALUE"))
            if not value or not street_ok(addr):
                w.add(None)
                continue
            hs = 1 if (r.get("EXEMPTION") or "") == "HS" else 0
            # The sheet has two CITY columns (mailing city, then the city taxing unit); the second one wins here.
            city = city_from_units([r.get("CITY") or "", r.get("SCHOOL")])
            w.add(data.home_row(acct, addr, city, r.get("NEIGHBORHOOD"), data.num(r.get("IMPROVEMENT_AREA")),
                                data.num(r.get("YEAR_BUILT")), value, str(r.get("IMPROVEMENT_CODE") or ""), 0,
                                data.num(r.get("ACREAGE")) * 43560, value, hs, "HS" if hs else ""))


LOADERS = {
    "collin": lambda: data.fetch("collin"),
    "harris": load_harris,
    "dallas": load_dallas,
    "travis": lambda: load_pacs("travis"),
    "tarrant": lambda: load_pacs("tarrant"),
    "williamson": load_williamson,
    "fort-bend": lambda: load_orion("fort-bend"),
    "hays": lambda: load_orion("hays"),
    "galveston": lambda: load_pacs("galveston"),
    "cameron": lambda: load_pacs("cameron"),
    "kaufman": lambda: load_pacs("kaufman"),
    "jefferson": lambda: load_pacs("jefferson"),
    "ector": load_ector,
}

from counties_ohio import LOADERS as OHIO_LOADERS  # noqa: E402

LOADERS.update(OHIO_LOADERS)

from counties_illinois import LOADERS as ILLINOIS_LOADERS  # noqa: E402

LOADERS.update(ILLINOIS_LOADERS)

from counties_maryland import LOADERS as MARYLAND_LOADERS  # noqa: E402

LOADERS.update(MARYLAND_LOADERS)
