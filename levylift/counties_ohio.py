"""Ohio county loaders. Each reads a county auditor's free public downloads and writes its single-family
homes with each home's last valid sale, that sale adjusted to the January 1 value date, and the home's
tax rate.

Ohio evidence is about market value, so what matters is what similar homes sold for. Sale prices don't
change with the tax year, but values do: complaints this winter are about tax-year 2026 values, and the
bulk tax files still carry tax-year 2025. Where a county's bulk files don't have 2026 values yet, the
app reads each home's 2026 value from the auditor's website when someone checks it (see live.py).
"""
import collections
import csv
import io
import os
import re
import statistics
import sys
import zipfile
from datetime import date, datetime

import data
import config as C
from config import OH_LIEN_DATE, OH_SALES_FROM, OH_SALES_TO

csv.field_size_limit(sys.maxsize)
WORK = os.getenv("LEVYLIFT_WORK", "/tmp")
SINGLE_FAMILY = {"510", "511"}


def fetch(name, url):
    ext = os.path.splitext(url.split("?")[0])[1] or ".bin"
    path = os.path.join(WORK, f"{name}{ext}")
    if not os.path.exists(path):
        data.download_file(url, path)
    return path


def tab_rows(z, name):
    """Rows of a tab-delimited file inside a zip, as dicts. Handles the byte-order mark."""
    with z.open(name) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace", newline=""), delimiter="\t")
        head = [h.strip().strip('"') for h in next(r)]
        for rec in r:
            yield {h: v.strip().strip('"').strip() for h, v in zip(head, rec)}


def csv_rows(path):
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        r = csv.reader(f)
        head = [h.strip() for h in next(r)]
        for rec in r:
            yield {h: v.strip() for h, v in zip(head, rec)}


def xlsx_rows(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(h).strip() if h is not None else "" for h in next(it)]
    for rec in it:
        yield {h: ("" if v is None else v) for h, v in zip(head, rec)}
    wb.close()


def iso(d):
    """A date from mm/dd/yyyy, yyyy-mm-dd or a datetime, as YYYY-MM-DD ('' if unreadable)."""
    if isinstance(d, (datetime, date)):
        return d.strftime("%Y-%m-%d")
    d = str(d or "").strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", d)
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", d)
    if m:
        return m.group(0)
    m = re.match(r"^(\d{1,2})-([A-Za-z]{3})-(\d{4}|\d{2})\b", d)  # 30-DEC-2010, 18-DEC-09
    months = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    if m and m.group(2).upper() in months:
        y = int(m.group(3))
        y = y if y > 100 else (2000 + y if y <= 60 else 1900 + y)
        return f"{y}-{months.index(m.group(2).upper()) + 1:02d}-{int(m.group(1)):02d}"
    return ""


def time_index(sales, base_value):
    """Monthly market index from sale price / a fixed-year value, so sales from different months can be
    compared as of the January 1 value date. sales: {pid: (price, date)}; base_value: {pid: value}.
    Returns {YYYY-MM: factor to multiply a sale price by}."""
    by_month = collections.defaultdict(list)
    for pid, (price, d) in sales.items():
        v = base_value.get(pid)
        if v and price:
            by_month[d[:7]].append(price / v)
    med = {m: statistics.median(r) for m, r in by_month.items() if len(r) >= 30}
    lien = OH_LIEN_DATE[:7]
    near = [med[m] for m in med if abs(_mdiff(m, lien)) <= 1]
    if not near:
        return {}
    base = statistics.median(near)
    # Smooth with a 3-month window so one odd month doesn't swing prices
    out = {}
    for m in med:
        win = [med[k] for k in med if abs(_mdiff(k, m)) <= 1]
        out[m] = base / statistics.median(win)
    print("  market index (sale price multiplier to Jan 1): "
          + ", ".join(f"{m} {out[m]:.3f}" for m in sorted(out)))
    return out


def _mdiff(a, b):
    return (int(a[:4]) - int(b[:4])) * 12 + int(a[5:7]) - int(b[5:7])


def adjust(price, d, index):
    f = index.get(d[:7])
    if f is None:  # outside the months the index covers: use the nearest month
        if not index:
            return price
        k = min(index, key=lambda m: abs(_mdiff(m, d[:7])))
        f = index[k]
    return round(price * f, -2)


def in_window(d):
    return OH_SALES_FROM <= d <= OH_SALES_TO


# Franklin County (Columbus)

FRANKLIN = "https://apps.franklincountyauditor.com/Outside_User_Files/{year}/{stamp}%20{kind}/Tab-Delimited.zip"


def franklin_urls():
    """The newest monthly folder that has both the appraisal and tax files."""
    import urllib.request
    year = date.today().year
    for y in (year, year - 1):
        req = urllib.request.Request(f"https://apps.franklincountyauditor.com/Outside_User_Files/{y}/",
                                     headers={"User-Agent": "Mozilla/5.0 (LevyLift data loader)"})
        try:
            html = urllib.request.urlopen(req, timeout=60).read().decode("latin-1")
        except Exception as e:
            print(f"  couldn't list {y}: {e}")
            continue
        stamps = collections.defaultdict(set)
        for stamp, kind in re.findall(r"(\d{4}-\d{2}-\d{2})%20(Appraisal|Tax%20Accounting)/", html):
            stamps[stamp].add(kind)
        both = sorted(s for s, k in stamps.items() if len(k) == 2)
        if both:
            s = both[-1]
            print(f"  using Franklin files from {s}")
            return (FRANKLIN.format(year=y, stamp=s, kind="Appraisal"),
                    FRANKLIN.format(year=y, stamp=s, kind="Tax%20Accounting"))
    raise RuntimeError("no Franklin outside-user files found")


def load_franklin():
    county = "franklin-oh"
    appr_url, tax_url = franklin_urls()
    az = zipfile.ZipFile(fetch("franklin-appraisal", appr_url))
    tz = zipfile.ZipFile(fetch("franklin-tax", tax_url))

    print("  reading parcels")
    parcels = {}
    for r in tab_rows(az, "Parcel.txt"):
        if r.get("LUC") in SINGLE_FAMILY and r.get("PROPERTYCLASS") == "R":
            parcels[r["PARCEL ID"]] = r
    print(f"  {len(parcels):,} single-family parcels")

    print("  reading dwellings")
    dw = {}
    for r in tab_rows(az, "Dwelling.txt"):
        pid = r["PARCEL ID"]
        if pid in parcels and r.get("CARD") == "1" and pid not in dw:
            dw[pid] = r

    print("  reading tax records")
    tax = {}
    for r in tab_rows(tz, "Parcel.txt"):
        pid = r["PARCEL ID"]
        if pid in parcels:
            tax[pid] = r
    net = {}
    for r in tab_rows(tz, "TaxDetail.txt"):
        pid = r.get("Parcel Id")
        if pid in parcels:
            net[pid] = data.num(r.get("AnnualNet"))
    base = collections.Counter()  # last tax year's market value (the market index denominator)
    base_year = str(int(OH_LIEN_DATE[:4]) - 1)
    years = collections.Counter()
    for r in tab_rows(tz, "Value.txt"):
        pid = r.get("Parcel Id")
        if pid in parcels:
            years[r.get("TaxYear")] += 1
        if pid in parcels and r.get("ValueType") in ("BASE", "TIF") and r.get("TaxYear") == base_year:
            base[pid] += data.num(r.get("MarketLand")) + data.num(r.get("MarketImpr"))
    value_year = int(max(years, key=years.get)) if years else None
    print(f"  value years in the tax file: {dict(years)}")
    if len(base) < len(parcels) // 2:
        # Once the file rolls over to the new tax year, last year's values are gone: any fixed-year value works as
        # the index denominator, so use the appraisal file's own values.
        print(f"  only {len(base):,} {base_year} values; indexing on the appraisal file's values instead")
        base = {pid: data.num(p.get("APRTOT")) for pid, p in parcels.items() if data.num(p.get("APRTOT"))}

    print("  reading sales")
    sales = {}
    for name in az.namelist():
        if not name.upper().startswith("SALES"):
            continue
        for r in tab_rows(az, name):
            pid = r["PARCEL ID"]
            if pid not in parcels or not r.get("VALID", "").startswith("0 "):
                continue
            if r.get("NOPAR") not in ("", "1") or not r.get("SALETYPE", "").startswith("2"):
                continue
            d, price = iso(r.get("SALEDT")), data.num(r.get("PRICE"))
            if not d or price < 20000:
                continue
            if pid not in sales or d > sales[pid][1]:
                sales[pid] = (price, d)
    print(f"  {len(sales):,} homes with a valid sale on record")
    index = time_index({p: s for p, s in sales.items() if in_window(s[1])}, base)

    with data.CountyWriter(county) as w:
        for pid, p in parcels.items():
            d = dw.get(pid)
            sqft = data.num(d.get("SFLA")) if d else 0
            addr = " ".join(x for x in (p.get("ADRNOLOW"), p.get("ADRDIR"), p.get("ADRSTR"), p.get("ADRSUF"),
                                        p.get("ADRSUF2")) if x)
            if p.get("UNITNO"):
                addr += f" Unit {p['UNITNO']}"
            value = data.num(p.get("APRTOT")) or data.num(p.get("COSTTOT"))
            if not d or not sqft or not value or not re.match(r"^\d+\s+\S", addr):
                w.add(None)
                continue
            t = tax.get(pid, {})
            city = (t.get("SiteAddress", "").split(",")[1:2] or [""])[0].strip()
            sale = sales.get(pid)
            sale_price, sale_date = (sale if sale and sale[1] >= OH_SALES_FROM else (None, None))
            taxes = net.get(pid) or 0
            rate = taxes / value if taxes and value else None
            style = re.sub(r"^\d+\s*-\s*", "", d.get("STYLE", "")).title()
            w.add(data.home_row(pid, addr, city, p.get("NBHD"), sqft, data.num(d.get("YRBLT")), value,
                                style, 0, data.num(p.get("CALCACRES")) * 43560, value,
                                1 if t.get("IsHomestead") == "YES" else 0, "", t.get("TaxDistrict", ""),
                                sale_price, sale_date,
                                adjust(sale_price, sale_date, index) if sale_price else None,
                                round(rate, 5) if rate and rate < 0.06 else None))
    if value_year and value_year >= C.VALUE_YEAR:
        data.save_county_year(county, value_year)


# Hamilton County (Cincinnati)

HAMILTON = "https://hcauditor.org/download/"


def hamilton_city(district_desc):
    """'CINTI CORP-CINTI CSD' -> Cincinnati; 'GREEN TWP-OAK HILLS LSD' -> Green Twp."""
    place = (district_desc or "").split("-")[0].strip()
    place = re.sub(r"\bCINTI CORP\b|\bCINTI\b", "CINCINNATI", place)
    place = re.sub(r"\bTWP\b", "TWP", place)
    return place


def load_hamilton():
    county = "hamilton-oh"
    tax_path = fetch("hamilton-tax", HAMILTON + "revalue/Monthly_tax_information.xlsx")
    hist_path = fetch("hamilton-sales", HAMILTON + "revalue/HistoricSalesExport.xlsx")
    year = date.today().year
    transfer_paths = [fetch(f"hamilton-transfers-{y}", HAMILTON + f"transfer_files_ytd_{y}.csv")
                      for y in range(int(OH_SALES_FROM[:4]), year)]
    transfer_paths.append(fetch("hamilton-transfers-ytd", HAMILTON + "transfer_ytd_new.csv"))

    print("  reading home characteristics")
    homes = {}
    for r in xlsx_rows(hist_path):
        pid = str(r.get("parcel_number", "")).strip().zfill(13)
        if str(r.get("use_code")) not in SINGLE_FAMILY:
            continue
        homes[pid] = (data.num(r.get("total_finish_area")), data.num(r.get("year_built")),
                      str(r.get("style") or "").strip(), str(r.get("grade") or "").strip())
    print(f"  {len(homes):,} single-family homes with characteristics")

    print("  reading valid sales")
    sales = {}
    for path in transfer_paths:
        for r in csv_rows(path):
            pid = re.sub(r"\D", "", r.get("PropertyNumber", "")).zfill(13)
            if pid not in homes or r.get("Valid") != "Y" or r.get("NumberPropertiesInSale") != "1":
                continue
            try:
                d = f"{int(r['YearSale']):04d}-{int(r['MonthSale']):02d}-{int(r['DaySale']):02d}"
            except (KeyError, ValueError):
                continue
            price = data.num(r.get("SaleAmount"))
            if price < 20000 or not in_window(d):
                continue
            if pid not in sales or d > sales[pid][1]:
                sales[pid] = (price, d)
    print(f"  {len(sales):,} valid single-parcel sales in the window")

    print("  reading tax records")
    rows = {}
    for r in xlsx_rows(tax_path):
        pid = str(r.get("parcel_number", "")).strip().zfill(13)
        if pid in homes and str(r.get("prop_class_code")) in SINGLE_FAMILY:
            rows[pid] = r
    base = {pid: data.num(r.get("total_market_value")) for pid, r in rows.items()}
    index = time_index(sales, base)

    with data.CountyWriter(county) as w:
        for pid, r in rows.items():
            sqft, yr, style, grade = homes[pid]
            addr = " ".join(str(x).strip() for x in (r.get("location_house_number"),
                                                    r.get("location_street_direction"),
                                                    r.get("location_street_name"),
                                                    r.get("location_street_suffix")) if str(x or "").strip())
            value = data.num(r.get("total_market_value"))
            if not sqft or not value or not re.match(r"^\d+\s+\S", addr):
                w.add(None)
                continue
            sale = sales.get(pid)
            sale_price, sale_date = sale if sale else (None, None)
            taxes = data.num(r.get("current_RE_taxes_only")) or data.num(r.get("annual_taxes"))
            rate = taxes / value if taxes and value else None
            # value here is tax-year 2025; the app swaps in the 2026 value from the auditor's site.
            w.add(data.home_row(pid, addr, hamilton_city(r.get("tax_district_desc")), str(r.get("appraisal_area")),
                                sqft, yr, value, style, 0, data.num(r.get("deeded_acreage")) * 43560, value,
                                1 if r.get("homestead_flag") == "Y" else 0, "", str(r.get("tax_district", "")),
                                sale_price, sale_date,
                                adjust(sale_price, sale_date, index) if sale_price else None,
                                round(rate, 5) if rate and rate < 0.06 else None))


# Summit County (Akron). The fiscal office publishes its appraisal (CAMA) tables as zipped CSVs.

SUMMIT = "https://fiscaloffice.summitoh.net/"
SUMMIT_FILES = {"pardat": "SC705_PARDAT", "dwell": "SC710_DWELL", "aprval": "SC704_APRVAL",
                "sales": "SC706_SALES", "nxmp": "SC750_NXMPSALES"}


def summit_urls():
    """File names carry a version number (SC705_PARDAT_6.zip) that changes, so read them off the page."""
    import urllib.request
    req = urllib.request.Request(SUMMIT + "data-downloads", headers={"User-Agent": "Mozilla/5.0 (LevyLift)"})
    html = urllib.request.urlopen(req, timeout=60).read().decode("latin-1")
    urls = {}
    for key, stem in SUMMIT_FILES.items():
        found = sorted(set(re.findall(rf"(/sites/default/files/assets/forms/{stem}_(\d+)\.zip)", html)),
                       key=lambda m: int(m[1]))
        if not found:
            raise RuntimeError(f"Summit file {stem} not found on the downloads page")
        urls[key] = SUMMIT.rstrip("/") + found[-1][0]
    return urls


# Summit's parcel file cuts city names at 11 characters.
SUMMIT_CITY = {"Cuyahoga Fa": "Cuyahoga Falls", "Munroe Fall": "Munroe Falls", "North Canto": "North Canton",
               "Canal Fulto": "Canal Fulton", "Marshallvil": "Marshallville", "New Frankli": "New Franklin",
               "Coventry To": "Coventry Township", "Boston Heig": "Boston Heights", "E Barberton": "Barberton"}


def zip_csv_rows(path):
    z = zipfile.ZipFile(path)
    with z.open(z.namelist()[0]) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding="latin-1", newline=""))
        head = [h.strip() for h in next(r)]
        for rec in r:
            yield {h: v.strip() for h, v in zip(head, rec)}


def load_summit():
    county = "summit-oh"
    urls = summit_urls()
    path = {k: fetch(f"summit-{k}", u) for k, u in urls.items()}

    print("  reading parcels")
    parcels = {r["PARCEL"]: r for r in zip_csv_rows(path["pardat"])
               if r.get("CLASS") == "R" and r.get("LUC") in SINGLE_FAMILY}
    print(f"  {len(parcels):,} single-family parcels")
    dw = {}
    for r in zip_csv_rows(path["dwell"]):
        if r["PARCEL"] in parcels and r.get("CARD") == "1":
            dw[r["PARCEL"]] = r
    values = {}
    want = str(C.VALUE_YEAR)  # the file can already carry next year's rows; prefer the year being appealed

    def better(new, old):  # the latest year up to `want`; otherwise the earliest year after it
        return (old is None or (new <= want and (old > want or new > old)) or (new > want and old > want and new < old))
    for r in zip_csv_rows(path["aprval"]):
        if r["PARCEL"] in parcels and r.get("SEQ") == "0":
            yr = r.get("TAXYR", "")
            if better(yr, values.get(r["PARCEL"], (None,))[0]):
                values[r["PARCEL"]] = (yr, data.num(r.get("APRLAND")) + data.num(r.get("APRBLDG")))
    years = collections.Counter(y for y, _ in values.values())
    print(f"  value tax years used: {dict(years)}")
    # The parcel file has no city: learn each ZIP code's city from the sales file's mailing lines.
    zip_city = collections.defaultdict(collections.Counter)
    for r in zip_csv_rows(path["nxmp"]):
        m = re.match(r"^(.*?)\s+OH\s+(\d{5})", r.get("CITYZIPST", ""))
        if m:
            zip_city[m.group(2)][m.group(1).strip()] += 1

    print("  reading sales")
    sales = {}
    for r in zip_csv_rows(path["sales"]):
        pid = r["PARCEL"]
        if pid not in parcels or r.get("SALEVAL") != "1":  # 1 = valid arm's-length sale
            continue
        d, price = iso(r.get("SALEDATE")), data.num(r.get("PRICE"))
        if not d or price < 20000 or d > date.today().isoformat():
            continue
        if pid not in sales or d > sales[pid][1]:
            sales[pid] = (price, d)
    print(f"  {len(sales):,} homes with a valid sale on record")
    base = {pid: v for pid, (_, v) in values.items()}
    index = time_index({p: s for p, s in sales.items() if in_window(s[1])}, base)

    with data.CountyWriter(county) as w:
        for pid, p in parcels.items():
            d = dw.get(pid)
            sqft = data.num(d.get("SFLA")) if d else 0
            value = values.get(pid, (None, 0))[1]
            addr = " ".join(x for x in (p.get("ADRNO"), p.get("ADRADD"), p.get("ADRDIR"), p.get("ADRSTR"),
                                        p.get("ADRSUF"), p.get("ADRSUF2")) if x)
            if not d or not sqft or not value or not re.match(r"^\d+\s+\S", addr):
                w.add(None)
                continue
            # The parcel file's city is in UDATE1 and its ZIP in USER2 (ZIPCD holds something else).
            city = (p.get("UDATE1") or "").strip()
            city = SUMMIT_CITY.get(data.nice(city), city)
            if not re.fullmatch(r"[A-Za-z .'-]{3,}", city):
                zc = (p.get("USER2") or "")[:5]
                city = zip_city[zc].most_common(1)[0][0] if zip_city.get(zc) else ""
            sale = sales.get(pid)
            sale_price, sale_date = sale if sale and sale[1] >= OH_SALES_FROM else (None, None)
            w.add(data.home_row(pid, addr, city, (p.get("NBHDP") or "") + (p.get("NBHDS") or ""), sqft,
                                data.num(d.get("YRBLT")), value, d.get("STYLE", ""), 0,
                                data.num(p.get("ACRES")) * 43560, value, 0, "", "",
                                sale_price, sale_date,
                                adjust(sale_price, sale_date, index) if sale_price else None, None))


# Cuyahoga County (Cleveland). The fiscal office publishes a parcel table with values, last sale and
# building summary on its public ArcGIS server.

CUYAHOGA = "https://gis.cuyahogacounty.gov/server/rest/services/CCFO/Parcel_Fabric_Taxparcels/FeatureServer/1"
CUY_FIELDS = ["ObjectID", "parcel_id", "parcel_addr", "parcel_predir", "parcel_street", "parcel_suffix",
              "parcel_unit", "parcel_city", "neighborhood_code", "tax_luc", "property_class",
              "last_transfer_date", "last_sales_amount", "grantor", "grantee", "tax_market_total",
              "net_tax_total", "homestead_flag", "res_bldg_count", "res_styles", "total_res_liv_area",
              "max_age", "parcel_acreage", "cur_tax_year"]


def arcgis_rows(url, where, fields, page=2000, oid="ObjectID"):
    """All rows of an ArcGIS table, paged by object ID so a changing table can't skip or repeat rows."""
    import json
    import time
    import urllib.parse
    import urllib.request
    last = -1
    while True:
        q = urllib.parse.urlencode({"where": f"({where}) AND {oid} > {last}", "outFields": ",".join(fields),
                                    "orderByFields": oid, "resultRecordCount": page,
                                    "returnGeometry": "false", "f": "json"})
        for attempt in range(5):
            try:
                req = urllib.request.Request(f"{url}/query?{q}", headers={"User-Agent": "Mozilla/5.0 (LevyLift)"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    js = json.loads(r.read().decode("utf-8", "replace"))
                if "error" in js:
                    raise RuntimeError(js["error"])
                break
            except Exception as e:
                if attempt == 4:
                    raise
                print(f"  retrying page after {last}: {e}")
                time.sleep(10 * (attempt + 1))
        feats = js.get("features", [])
        if not feats:
            return
        for f in feats:
            yield f["attributes"]
        last = feats[-1]["attributes"][oid]


def load_cuyahoga():
    county = "cuyahoga-oh"
    rows = list(arcgis_rows(CUYAHOGA, "property_class='R' AND tax_luc LIKE '51%'", CUY_FIELDS))
    print(f"  {len(rows):,} single-family parcels")
    this_year = date.today().year

    def year_built(v):
        v = data.num(v)
        return v if v > 1700 else (this_year - v if 0 < v < 250 else 0)

    sales = {}
    for r in rows:
        price, value, ms = data.num(r.get("last_sales_amount")), data.num(r.get("tax_market_total")), r.get("last_transfer_date")
        if not ms or price < 30000 or not value:
            continue
        d = datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d")
        # The table doesn't say which sales were arm's-length, so screen out the obvious ones that weren't:
        # transfers to the same owner, and prices far from the county's value (family deals, bundles, flips).
        same = (r.get("grantor") or "").split(",")[0].strip().upper() == (r.get("grantee") or "").split(",")[0].strip().upper()
        if in_window(d) and not same and 0.6 <= price / value <= 2.0 and (r.get("res_bldg_count") or 0) == 1:
            sales[r["parcel_id"]] = (price, d)
    print(f"  {len(sales):,} usable sales in the window")
    base = {r["parcel_id"]: data.num(r.get("tax_market_total")) for r in rows}
    index = time_index(sales, base)

    with data.CountyWriter(county) as w:
        for r in rows:
            sqft, value = data.num(r.get("total_res_liv_area")), data.num(r.get("tax_market_total"))
            addr = " ".join(str(x).strip() for x in (r.get("parcel_addr"), r.get("parcel_predir"), r.get("parcel_street"),
                                                    r.get("parcel_suffix")) if str(x or "").strip())
            if r.get("parcel_unit") and str(r["parcel_unit"]).strip():
                addr += f" Unit {str(r['parcel_unit']).strip()}"
            if not sqft or not value or (r.get("res_bldg_count") or 0) != 1 or not re.match(r"^\d+\s+\S", addr):
                w.add(None)
                continue
            taxes = data.num(r.get("net_tax_total"))
            rate = taxes / value if taxes else None
            sale = sales.get(r["parcel_id"])
            sale_price, sale_date = sale if sale else (None, None)
            w.add(data.home_row(r["parcel_id"], addr, r.get("parcel_city") or "", r.get("neighborhood_code") or "",
                                sqft, year_built(r.get("max_age")), value, (r.get("res_styles") or "").strip(), 0,
                                data.num(r.get("parcel_acreage")) * 43560, value, 1 if r.get("homestead_flag") else 0,
                                "", "", sale_price, sale_date,
                                adjust(sale_price, sale_date, index) if sale_price else None,
                                round(rate, 5) if rate and rate < 0.06 else None))


def ms_date(ms):
    return datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d") if ms and ms > 0 else ""


def screened_sale(price, d, value, seller="", buyer=""):
    """For counties whose data has no valid-sale flag: keep sales that look arm's-length."""
    if not d or price < 30000 or not value or not in_window(d):
        return False
    same = seller and buyer and seller.split()[0].upper() == buyer.split()[0].upper()
    return not same and 0.6 <= price / value <= 2.0


def write_rows(county, rows, sales):
    """rows: dicts with acct, addr, city, nbhd, sqft, year, value, style, lot, hs, taxes."""
    index = time_index(sales, {r["acct"]: r["value"] for r in rows})
    with data.CountyWriter(county) as w:
        for r in rows:
            if not r["sqft"] or not r["value"] or not re.match(r"^\d+\s+\S", r["addr"] or ""):
                w.add(None)
                continue
            sale = sales.get(r["acct"])
            sp, sd = sale if sale else (None, None)
            rate = r["taxes"] / r["value"] if r.get("taxes") else None
            w.add(data.home_row(r["acct"], r["addr"], r["city"], r["nbhd"], r["sqft"], r["year"], r["value"],
                                r.get("style", ""), 0, r.get("lot", 0), r["value"], r.get("hs", 0), "", "",
                                sp, sd, adjust(sp, sd, index) if sp else None,
                                round(rate, 5) if rate and rate < 0.06 else None))


# Delaware County (north of Columbus): the auditor's public parcel layer. No valid-sale flag, so screened.
DELAWARE = "https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/Parcel/FeatureServer/0"


def load_delaware():
    fields = ["OBJECTID", "MAPSHEET", "SUBPARCEL", "NGHBRHDCD", "ADDR1", "ADDR2", "CLASS", "ACRES", "MARKET_TOT",
              "ANNUALTAX", "YRBUILT", "STORYHGT", "SALE_DATE", "SALE_AMNT", "SQFT", "OWNER1"]
    raw = list(arcgis_rows(DELAWARE, "CLASS IN ('510','511')", fields, oid="OBJECTID"))
    print(f"  {len(raw):,} single-family parcels")
    rows, sales = [], {}
    for r in raw:
        # The layer has no parcel number; map sheet + street address is unique per home and stable between builds.
        acct = f"{r['MAPSHEET']}-{r['SUBPARCEL']}-{data.norm(r.get('ADDR1') or '').replace(' ', '')}"
        city = (r.get("ADDR2") or "").split(",")[0].strip()
        value = data.num(r.get("MARKET_TOT"))
        rows.append({"acct": acct, "addr": (r.get("ADDR1") or "").strip(), "city": city, "nbhd": r.get("NGHBRHDCD") or "",
                     "sqft": data.num(r.get("SQFT")), "year": data.num(r.get("YRBUILT")), "value": value,
                     "style": str(r.get("STORYHGT") or ""), "lot": data.num(r.get("ACRES")) * 43560,
                     "taxes": data.num(r.get("ANNUALTAX"))})
        price, d = data.num(r.get("SALE_AMNT")), ms_date(r.get("SALE_DATE"))
        if screened_sale(price, d, value):
            sales[acct] = (price, d)
    print(f"  {len(sales):,} usable sales in the window")
    write_rows("delaware-oh", rows, sales)


# Fairfield County (Lancaster, Pickerington): the auditor's public parcel layer (iasWorld fields).
FAIRFIELD = "https://services2.arcgis.com/L7YSCDUQyC7Biss6/arcgis/rest/services/ParcelBoundaries/FeatureServer/0"


def load_fairfield():
    fields = ["FID", "PARID", "ADRNO", "ADRDIR", "ADRSTR", "ADRSUF", "ADRSUF2", "PADDR1", "MADDR1", "MCITYNAME",
              "MSTATECODE", "MZIP1", "LUC", "NBHD",
              "STYLE", "SFLA", "YRBLT", "SALEDT", "PRICE", "SALEVAL", "SALETYPE", "APPRVAL", "ACRES"]
    raw = list(arcgis_rows(FAIRFIELD, "LUC IN ('510','511')", fields, oid="FID"))
    print(f"  {len(raw):,} single-family parcels")
    rows, sales = [], {}
    for r in raw:
        addr = " ".join(str(x).strip() for x in (r.get("ADRNO"), r.get("ADRDIR"), r.get("ADRSTR"), r.get("ADRSUF"),
                                                r.get("ADRSUF2")) if str(x or "").strip())
        # The layer has only the owner's mailing city. Trust it when the owner gets mail at the home itself;
        # other homes take their neighborhood's most common city below.
        z = str(r.get("MZIP1") or "")[:5]
        local = z.startswith("431") or z in ("43046", "43062", "43076")  # Fairfield County ZIP codes
        same = local and data.norm(r.get("MADDR1") or "") == data.norm(r.get("PADDR1") or "")
        city = (r.get("MCITYNAME") or "").strip() if r.get("MSTATECODE") == "OH" and same else ""
        value = data.num(r.get("APPRVAL"))
        rows.append({"acct": r["PARID"], "addr": addr, "city": city, "nbhd": (r.get("NBHD") or "").strip(),
                     "sqft": data.num(r.get("SFLA")), "year": data.num(r.get("YRBLT")), "value": value,
                     "style": str(r.get("STYLE") or ""), "lot": data.num(r.get("ACRES")) * 43560})
        price, d = data.num(r.get("PRICE")), ms_date(r.get("SALEDT"))
        if str(r.get("SALEVAL")).strip() == "0" and str(r.get("SALETYPE")).strip() == "2" and price >= 20000 \
                and in_window(d):  # 0 = valid sale, 2 = land and building
            sales[r["PARID"]] = (price, d)
    print(f"  {len(sales):,} valid sales in the window")
    by_nbhd = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["city"]:
            by_nbhd[r["nbhd"]][r["city"]] += 1
    for r in rows:
        if not r["city"] and by_nbhd.get(r["nbhd"]):
            r["city"] = by_nbhd[r["nbhd"]].most_common(1)[0][0]
    write_rows("fairfield-oh", rows, sales)


# Stark County (Canton): the auditor's full CAMA export, one zip of CSV tables.
STARK = "https://scwebnet.starkcountyohio.gov/cama_public/cama_data_stark_oh.zip"
STARK_CITIES = ["NORTH CANTON", "EAST CANTON", "EAST SPARTA", "CANAL FULTON", "BEACH CITY", "NORTH LAWRENCE",
                "MEYERS LAKE", "HILLS AND DALES", "CANTON", "MASSILLON", "ALLIANCE", "LOUISVILLE", "HARTVILLE",
                "UNIONTOWN", "NAVARRE", "BELOIT", "BREWSTER", "MAGNOLIA", "MINERVA", "WAYNESBURG", "WILMOT",
                "HOMEWORTH", "LIMAVILLE", "GREENTOWN", "PARIS", "ROBERTSVILLE", "MAXIMO", "STRASBURG", "SEBRING",
                "DALTON", "MOGADORE", "BOLIVAR", "DUNDEE", "HOMEWORTH", "MALVERN", "WINESBURG"]


def stark_address(situs):
    """' 430 BELDEN AVE SE CANTON OH 44707 ' -> ('430 BELDEN AVE SE', 'CANTON')."""
    s = re.sub(r"\s+", " ", situs or "").strip()
    s = re.sub(r"\s+OH(\s+\d{5}([- ]?\d{4})?)?$", "", s)
    for c in sorted(STARK_CITIES, key=len, reverse=True):
        if s.endswith(" " + c):
            return s[: -len(c) - 1].strip(), c
    return s, ""


def load_stark():
    county = "stark-oh"
    z = zipfile.ZipFile(fetch("stark_cama", STARK))

    def rows(name):
        with z.open(name) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", newline=""))

    dwell = {}
    for r in rows("SC_EXP_BLDG_RES.csv"):
        if r["ROLL_TYPE"] != "RP_OH" or r["TAX_YEAR"] != str(C.VALUE_YEAR):
            continue
        p = r["PARCEL_ID"]
        dwell[p] = None if p in dwell else (data.num(r["LIVING_AREA_SQ_FT"]), data.num(r["ACT_YR_BUILT"]),
                                            (r["BLDG_TYPE"] or "").split("-", 1)[-1].strip())
    print(f"  {len(dwell):,} parcels with a dwelling record")
    desc, sales = collections.Counter(), {}
    for r in rows("SC_EXP_TRANSFERS.csv"):
        d, price = iso(r["TRANSFER_DATE"]), data.num(r["STATED_VALUE"])
        code = (r["SALE_DESC"] or "").upper()
        if not in_window(d) or price < 20000:
            continue
        desc[code] += 1
        valid = code.startswith("0-")  # 0-QUALIFIED - ARMSLENGTH (1- is "questionable", left out)
        if valid and data.num(r["NUMBER_OF_PARCELS"]) <= 1 and (r["PARCEL_ID"] not in sales or d > sales[r["PARCEL_ID"]][1]):
            sales[r["PARCEL_ID"]] = (price, d)
    print("  sale codes in the window:", desc.most_common(12))
    print(f"  {len(sales):,} qualified sales in the window")
    out, seen = [], set()
    for r in rows("SC_EXP_BASE.csv"):
        if r["ROLL_TYPE"] != "RP_OH" or r["TAX_YEAR"] != str(C.VALUE_YEAR) or r["USE_CODE"] not in SINGLE_FAMILY:
            continue
        p = r["PARCEL_ID"]
        if p in seen:
            continue
        seen.add(p)
        dw = dwell.get(p)
        addr, city = stark_address(r["SITUS_ADDRESS"])
        eff = data.num(r["EFFECTIVE_RATE"])  # mills on the 35% assessed value
        value = data.num(r["MKT_TOTAL_VAL"])
        out.append({"acct": p, "addr": addr, "city": city, "nbhd": (r["NBHD_ID"] or "").strip(),
                    "sqft": dw[0] if dw else 0, "year": dw[1] if dw else 0, "value": value,
                    "style": dw[2] if dw else "", "lot": data.num(r["TOTAL_ACRES"]) * 43560,
                    "taxes": value * 0.35 * eff / 1000 if eff else 0})
    print(f"  {len(out):,} single-family parcels")
    write_rows(county, out, sales)
    data.save_county_year(county, C.VALUE_YEAR)


# Greene County (Beavercreek, Fairborn, Xenia): the auditor's parcel layer carries the whole CAMA record.
GREENE = "https://gis.greenecountyohio.gov/webgis2/rest/services/OpenData/OpenData/MapServer/1"


def load_greene():
    fields = ["OBJECTID", "Tax_Year", "Parcel_Id", "Property_Address", "Property_City_St_Zip", "Neighborhood",
              "Living_Area", "Year_Built", "Style", "Sale_Date", "Sale_Price", "Valid_Sale", "Appraised_Total",
              "Total_Taxes", "Acres", "Land_Use_Code", "Card"]
    raw = list(arcgis_rows(GREENE, "Land_Use_Code IN ('510','511')", fields, oid="OBJECTID"))
    years = collections.Counter(r.get("Tax_Year") for r in raw)
    print(f"  {len(raw):,} single-family parcels; tax years {years.most_common(3)}; "
          f"valid-sale codes {collections.Counter(r.get('Valid_Sale') for r in raw).most_common(5)}")
    rows, sales, seen = [], {}, set()
    for r in raw:
        p = r["Parcel_Id"]
        if p in seen:
            continue
        seen.add(p)
        csz = (r.get("Property_City_St_Zip") or "").strip()
        city = re.sub(r"\s+OH(IO)?\s*\d{0,5}(-\d{4})?$", "", csz).strip()
        value = data.num(r.get("Appraised_Total"))
        rows.append({"acct": p, "addr": (r.get("Property_Address") or "").strip(), "city": city,
                     "nbhd": (r.get("Neighborhood") or "").strip(), "sqft": data.num(r.get("Living_Area")),
                     "year": data.num(r.get("Year_Built")), "value": value, "style": (r.get("Style") or "").strip(),
                     "lot": data.num(r.get("Acres")) * 43560, "taxes": data.num(r.get("Total_Taxes"))})
        price, d = data.num(r.get("Sale_Price")), ms_date(r.get("Sale_Date"))
        if str(r.get("Valid_Sale")) == "1" and price >= 20000 and in_window(d):
            sales[p] = (price, d)
    print(f"  {len(sales):,} valid sales in the window")
    write_rows("greene-oh", rows, sales)
    year = years.most_common(1)[0][0] if years else None
    if year:
        data.save_county_year("greene-oh", int(year))


# Lorain County (Elyria, Lorain, North Ridgeville, Avon): the auditor publishes the whole CAMA system as SQLite.
LORAIN = "https://loraincountyauditor.gov/api/Document/Public%20RecordsSqlite.zip"


def load_lorain():
    import shutil
    import sqlite3
    zpath = fetch("lorain_sqlite", LORAIN)
    db = os.path.join(WORK, "lorain_extract.db")
    if not os.path.exists(db):
        with zipfile.ZipFile(zpath) as z, z.open("extract.db") as src, open(db, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
    load_issg("lorain-oh", sqlite3.connect(db))


# Logan County (Bellefontaine): the same auditor software as Lorain, published as one Excel file per table.
LOGAN = "https://realestate.logancountyohio.gov/api/Document/PublicRecordsExcel.zip"
ISSG_TABLES = {"County": None, "Parcel": None, "Parcel Appraisal": None, "Parcel Location": None,
               "Parcel Dwelling": ["Property ID", "Tax Year", "Living Area", "Year Built", "Type"],
               "Parcel Value": ["Property ID", "Tax Year", "Effective Rate"],
               "Parcel Transfer": ["Property ID", "Consideration", "Date Conveyed", "Valid Sale", "Number Of Parcels",
                                   "Land Only"]}


def issg_excel_to_sqlite(zpath, db):
    """Rebuild the auditor's tables from the Excel export into SQLite, with the SQLite export's column names
    ('Property ID' -> Property_ID), so one loader reads both."""
    import openpyxl
    import sqlite3
    s = sqlite3.connect(db)
    with zipfile.ZipFile(zpath) as z:
        for table, keep in ISSG_TABLES.items():
            wb = openpyxl.load_workbook(io.BytesIO(z.read(table + ".xlsx")), read_only=True)
            rows = wb.active.iter_rows(values_only=True)
            head = list(next(rows))
            idx = [head.index(c) for c in keep] if keep else list(range(len(head)))
            cols = [re.sub(r"\W+", "_", head[k]).strip("_") for k in idx]
            name = table.replace(" ", "_")
            s.execute(f"drop table if exists {name}")
            s.execute(f"create table {name} ({', '.join(cols)})")
            s.executemany(f"insert into {name} values ({','.join('?' * len(cols))})",
                          ([r[k] for k in idx] for r in rows))
            s.commit()
            wb.close()
    return s


def load_logan():
    zpath = fetch("logan_excel", LOGAN)
    load_issg("logan-oh", issg_excel_to_sqlite(zpath, os.path.join(WORK, "logan_extract.db")))


def load_issg(county, s):
    """Counties on the ISSG auditor software (Lorain, Logan): the whole CAMA system as tables."""
    year = s.execute("select Current_Parcel_Tax_Year from County").fetchone()[0]
    appr = {pid: (luc, nbhd, (land or 0) + (impr or 0)) for pid, luc, nbhd, land, impr in s.execute(
        "select Property_ID, Land_Use_Code, Neighborhood, Total_Appraised_Land, Total_Appraised_Improvement "
        "from Parcel_Appraisal where Tax_Year=? and cast(Land_Use_Code as text) in ('510', '511')", (year,))}
    parcel = {pid: (num, acres) for pid, num, acres in s.execute(
        "select Property_ID, Parcel_Number, Acres from Parcel where Tax_Year=?", (year,)) if pid in appr}
    loc = {}
    for pid, n, pre, st, suf, post, city in s.execute(
            "select Property_ID, Number, PreDirection, Street, StreetSuffix, PostDirection, City from Parcel_Location "
            "where Tax_Year=? and Principal='YES'", (year,)):
        if pid in appr and pid not in loc:
            loc[pid] = (" ".join(str(x).strip() for x in (n, pre, st, suf, post) if x and str(x).strip()), city or "")
    dwell = {}
    for pid, area, yr, typ in s.execute(
            "select Property_ID, Living_Area, Year_Built, Type from Parcel_Dwelling where Tax_Year=?", (year,)):
        if pid in appr:
            dwell[pid] = None if pid in dwell else (area or 0, yr or 0, (typ or "").split("-", 1)[-1].strip())
    rate = {}
    for pid, eff in s.execute("select Property_ID, Effective_Rate from Parcel_Value where Tax_Year=?", (year,)):
        if pid in appr and pid not in rate:
            rate[pid] = eff or 0
    sales = {}
    for pid, price, d, valid, n, land_only in s.execute(
            "select Property_ID, Consideration, Date_Conveyed, Valid_Sale, Number_Of_Parcels, Land_Only "
            "from Parcel_Transfer"):
        d = iso(d)
        if pid in parcel and valid == "YES" and land_only != "YES" and (n or 1) <= 1 and (price or 0) >= 20000 \
                and in_window(d):
            acct = parcel[pid][0]
            if acct not in sales or d > sales[acct][1]:
                sales[acct] = (price, d)
    s.close()
    print(f"  tax year {year}: {len(appr):,} single-family parcels, {sum(1 for v in dwell.values() if v):,} with one "
          f"dwelling, {len(sales):,} valid sales in the window")
    rows = []
    for pid, (luc, nbhd, value) in appr.items():
        if pid not in parcel or pid not in loc:
            continue
        dw = dwell.get(pid)
        eff = rate.get(pid, 0)
        rows.append({"acct": parcel[pid][0], "addr": loc[pid][0], "city": loc[pid][1],
                     "nbhd": (nbhd or "").split("-", 1)[0].strip(), "sqft": dw[0] if dw else 0,
                     "year": dw[1] if dw else 0, "value": value, "style": dw[2] if dw else "",
                     "lot": data.num(parcel[pid][1]) * 43560, "taxes": value * 0.35 * eff / 1000 if eff else 0})
    write_rows(county, rows, sales)
    # Lorain and Logan had no 2026 reappraisal or update, so tax-year 2025 values carry into 2026 unchanged.
    data.save_county_year(county, max(int(year), C.VALUE_YEAR))




# Licking County (Newark, Heath, Pataskala): the auditor's parcel layer, joined nightly with the CAMA system. Each
# parcel carries its last three transfers with the auditor's valid-sale flag.
LICKING = "https://gis.lickingcounty.gov/server/rest/services/Auditor/Parcels/FeatureServer/0"


def load_licking():
    fields = ["OBJECTID", "Parcel", "SiteAddress", "SitePostalCity", "LUC", "Dwelling", "NeighborhoodID", "YearBuilt",
              "LivingAreaSqFt", "MarketTotalValue", "Homestead", "TaxAcres"] + \
             [f"T{i}{k}" for i in (1, 2, 3) for k in ("Date", "SaleAmount", "Valid", "Parcels")]
    raw = list(arcgis_rows(LICKING, "LUC IN (510, 511) AND Dwelling = 'Single Family'", fields, oid="OBJECTID"))
    print(f"  {len(raw):,} single-family parcels")
    rows, sales, seen = [], {}, set()
    for r in raw:
        p = r.get("Parcel")
        if not p or p in seen:
            continue
        seen.add(p)
        value = data.num(r.get("MarketTotalValue"))
        rows.append({"acct": p, "addr": re.sub(r"\s+", " ", r.get("SiteAddress") or "").strip(),
                     "city": (r.get("SitePostalCity") or "").strip(), "nbhd": (r.get("NeighborhoodID") or "").strip(),
                     "sqft": data.num(r.get("LivingAreaSqFt")), "year": data.num(r.get("YearBuilt")), "value": value,
                     "lot": data.num(r.get("TaxAcres")) * 43560, "hs": 1 if r.get("Homestead") == "Yes" else 0})
        best = None
        for i in (1, 2, 3):
            price, d = data.num(r.get(f"T{i}SaleAmount")), ms_date(r.get(f"T{i}Date"))
            if r.get(f"T{i}Valid") == "Y" and (r.get(f"T{i}Parcels") or 1) == 1 and price >= 20000 and in_window(d):
                if not best or d > best[1]:
                    best = (price, d)
        if best:
            sales[p] = best
    print(f"  {len(sales):,} valid single-parcel sales in the window")
    write_rows("licking-oh", rows, sales)
    data.save_county_year("licking-oh", C.VALUE_YEAR)


# Wayne County (Wooster, Orrville): the auditor's current parcel layer (values, last sale, home size), with each
# parcel's neighborhood taken from an older layer of the same parcels (neighborhood codes don't change). The sale has
# no valid-sale flag, so sales are screened. Addresses carry the city, state and ZIP.
WAYNE = "https://services6.arcgis.com/WiOy9S7NUTWyXUe4/arcgis/rest/services/parcel_joined/FeatureServer/0"
WAYNE_NBHD = "https://services6.arcgis.com/WiOy9S7NUTWyXUe4/arcgis/rest/services/Parcel_joined_FY/FeatureServer/0"


def wayne_address(a):
    """'11355 MARTIN RD WEST SALEM OH 44287 ' -> ('11355 MARTIN RD', 'WEST SALEM')."""
    a = re.sub(r"\s+", " ", a or "").strip()
    m = re.match(r"^(.*?)\s+OH\s*\d{5}(-\d{4})?$", a)
    a = m.group(1) if m else a
    for city in WAYNE_CITIES:
        if a.endswith(" " + city):
            return a[: -len(city) - 1].strip(), city
    return a, ""


WAYNE_CITIES = sorted(["WOOSTER", "ORRVILLE", "RITTMAN", "DOYLESTOWN", "WEST SALEM", "SHREVE", "DALTON", "SMITHVILLE",
                       "APPLE CREEK", "CRESTON", "KIDRON", "MARSHALLVILLE", "BURBANK", "FREDERICKSBURG", "MOUNT EATON",
                       "STERLING", "WEST LEBANON", "BIG PRAIRIE", "CANAL FULTON", "SEVILLE", "LODI", "JEROMESVILLE",
                       "HOMERVILLE", "POLK", "NASHVILLE", "MILLERSBURG", "MASSILLON", "CHIPPEWA LAKE", "NORTH LAWRENCE",
                       "WILMOT", "BENTON RIDGE", "HAYESVILLE", "LOUDONVILLE", "HOLMESVILLE", "WEST SALEM", "RIVERSIDE"],
                      key=len, reverse=True)


def load_wayne():
    nbhd = {r["Name"]: str(r.get("Neighborhood") or "") for r in
            arcgis_rows(WAYNE_NBHD, "1=1", ["OBJECTID", "Name", "Neighborhood"], oid="OBJECTID") if r.get("Name")}
    fields = ["OBJECTID", "Parcel", "PPAddress", "PPClassCode", "PPLivingArea", "PPYearBuilt", "PPDwellCount",
              "PPSaleDate", "PPAmount", "PPTotalValue", "PPAcres", "PPHasCAUV"]
    raw = list(arcgis_rows(WAYNE, "PPClassCode IN (510, 511) AND PPHasCAUV = 0", fields, oid="OBJECTID"))
    print(f"  {len(raw):,} single-family parcels; {len(nbhd):,} neighborhood codes")
    rows, sales, seen = [], {}, set()
    for r in raw:
        p = r.get("Parcel")
        if not p or p in seen or (r.get("PPDwellCount") or 1) != 1:
            continue
        seen.add(p)
        addr, city = wayne_address(r.get("PPAddress"))
        value = data.num(r.get("PPTotalValue"))
        rows.append({"acct": p, "addr": addr, "city": city, "nbhd": nbhd.get(p, ""),
                     "sqft": data.num(r.get("PPLivingArea")), "year": data.num(r.get("PPYearBuilt")), "value": value,
                     "lot": data.num(r.get("PPAcres")) * 43560})
        price, d = data.num(r.get("PPAmount")), ms_date(r.get("PPSaleDate"))
        if screened_sale(price, d, value):
            sales[p] = (price, d)
    print(f"  {len(sales):,} screened sales in the window; no city {sum(not r['city'] for r in rows):,}; "
          f"no neighborhood {sum(not r['nbhd'] for r in rows):,}")
    write_rows("wayne-oh", rows, sales)
    # The layer still carries tax-year 2025 values: recent sales run about a third above them, the same gap as other
    # counties' pre-reappraisal values (Dec 2026). The result page asks owners for the 2026 value on their notice.
    data.save_county_year("wayne-oh", 2025)


# Clermont County (Milford, Batavia, Union Township): the auditor's parcel layer, joined nightly with the appraisal
# system. The sale has no valid-sale flag, so sales are screened. The layer has the owner's mailing city only.
CLERMONT = "https://maps.clermontcountyohio.gov/server/rest/services/WMAS/Parcels/MapServer/0"


def load_clermont():
    fields = ["OBJECTID", "PIN", "ADRNO", "ADRADD", "ADRDIR", "ADRSTR", "ADRSUF", "MADDR1", "MADDR2", "MADDR3", "ACRES",
              "NBHD", "APRTOT", "LAND_USE", "SALETYPE", "PRICE", "SALESDATE", "SQ_FT", "YRBLT", "STYLE", "OWN1", "HMSDBLDG",
              "CARD_"]
    raw = list(arcgis_rows(CLERMONT, "LAND_USE IN ('510', '511')", fields, page=2000, oid="OBJECTID"))
    print(f"  {len(raw):,} single-family parcel rows")
    rows, sales, seen = [], {}, set()
    for r in raw:
        p = (r.get("PIN") or "").strip()
        if not p or p in seen:
            continue
        seen.add(p)
        no = str(r.get("ADRNO") or "").strip()
        addr = " ".join(x for x in (no + (str(r.get("ADRADD") or "").strip()), str(r.get("ADRDIR") or "").strip(),
                                    str(r.get("ADRSTR") or "").strip(), str(r.get("ADRSUF") or "").strip()) if x)
        # The owner's mailing city is the home's city when the mail goes to the home itself.
        mail = [str(r.get(k) or "").strip() for k in ("MADDR1", "MADDR2", "MADDR3")]
        csz = next((m for m in reversed(mail) if re.search(r"\bOH\b\s*\d{5}", m)), "")
        city = ""
        if mail and data.norm(mail[0]) == data.norm(addr) and csz:
            city = re.sub(r"\s+OH\b.*$", "", csz).strip()
        value = data.num(r.get("APRTOT"))
        rows.append({"acct": p, "addr": addr, "city": city, "nbhd": (r.get("NBHD") or "").strip(),
                     "sqft": data.num(r.get("SQ_FT")), "year": data.num(r.get("YRBLT")), "value": value,
                     "style": str(r.get("STYLE") or "").strip(), "lot": data.num(r.get("ACRES")) * 43560,
                     "hs": 1 if data.num(r.get("HMSDBLDG")) else 0})
        price, d = data.num(r.get("PRICE")), ms_date(r.get("SALESDATE"))
        if (r.get("SALETYPE") or "").strip().upper() == "LAND & BUILDING" and screened_sale(price, d, value):
            sales[p] = (price, d)
    by_nbhd = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["city"]:
            by_nbhd[r["nbhd"]][r["city"]] += 1
    for r in rows:
        if not r["city"] and by_nbhd.get(r["nbhd"]):
            r["city"] = by_nbhd[r["nbhd"]].most_common(1)[0][0]
    print(f"  {len(sales):,} screened sales in the window; no city {sum(not r['city'] for r in rows):,}")
    write_rows("clermont-oh", rows, sales)
    data.save_county_year("clermont-oh", C.VALUE_YEAR)


# Union County (Marysville, Dublin's west side): the auditor's map services. One layer has every parcel with its
# home's size, age and last sale; another has each parcel's values and whether its last sale was valid.
UNION = "https://www7.co.union.oh.us/unioncountyohio/rest/services"


def load_union():
    parcels = list(arcgis_rows(f"{UNION}/ParcelAllSaleinfoBuildingInfo/MapServer/0", "ParcelClass IN ('510', '511')",
                               ["objectid", "camano", "Address", "city", "NeighborhoodCode", "ParcelClass", "LivingArea",
                                "AgeYear", "Acreage", "floornumber"], page=2000, oid="objectid"))
    print(f"  {len(parcels):,} single-family parcels")
    info = {}
    for r in arcgis_rows(f"{UNION}/SaleInfo/MapServer/0", "1=1",
                         ["OBJECTID_1", "CAMANO", "saleDate", "salePrice", "buildValue", "landValue", "isValidSale",
                          "NumberofParcelsInSale", "typeOfSale"], page=2000, oid="OBJECTID_1"):
        info[(r.get("CAMANO") or "").strip()] = r
    print(f"  {len(info):,} parcels with values")
    rows, sales, seen = [], {}, set()
    for r in parcels:
        p = (r.get("camano") or "").strip()
        v = info.get(p)
        if not p or p in seen or not v:
            continue
        seen.add(p)
        value = data.num(v.get("buildValue")) + data.num(v.get("landValue"))
        rows.append({"acct": p, "addr": re.sub(r"\s+", " ", r.get("Address") or "").strip(),
                     "city": (r.get("city") or "").strip(), "nbhd": str(r.get("NeighborhoodCode") or "").strip(),
                     "sqft": data.num(r.get("LivingArea")), "year": data.num(r.get("AgeYear")), "value": value,
                     "style": str(r.get("floornumber") or ""), "lot": data.num(r.get("Acreage")) * 43560})
        price, d = data.num(v.get("salePrice")), ms_date(v.get("saleDate"))
        if str(v.get("isValidSale")) == "1" and (v.get("NumberofParcelsInSale") or 1) == 1 and price >= 20000 \
                and in_window(d):
            sales[p] = (price, d)
    print(f"  {len(sales):,} valid sales in the window; year built sample "
          f"{collections.Counter(int(r['year'] // 10 * 10) for r in rows).most_common(5)}")
    write_rows("union-oh", rows, sales)
    data.save_county_year("union-oh", C.VALUE_YEAR)


LOADERS = {"franklin-oh": load_franklin, "hamilton-oh": load_hamilton, "summit-oh": load_summit,
           "cuyahoga-oh": load_cuyahoga, "delaware-oh": load_delaware, "fairfield-oh": load_fairfield,
           "stark-oh": load_stark, "greene-oh": load_greene, "lorain-oh": load_lorain,
           "licking-oh": load_licking, "wayne-oh": load_wayne,
           "clermont-oh": load_clermont, "union-oh": load_union, "logan-oh": load_logan}
