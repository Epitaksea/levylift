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
        r = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace", newline=""),
                       delimiter="\t", quoting=csv.QUOTE_NONE)
        head = [h.strip() for h in next(r)]
        for rec in r:
            yield {h: v.strip() for h, v in zip(head, rec)}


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
    return m.group(0) if m else ""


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
    for r in tab_rows(tz, "Value.txt"):
        pid = r.get("Parcel Id")
        if pid in parcels and r.get("ValueType") in ("BASE", "TIF") and r.get("TaxYear") == base_year:
            base[pid] += data.num(r.get("MarketLand")) + data.num(r.get("MarketImpr"))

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


LOADERS = {"franklin-oh": load_franklin, "hamilton-oh": load_hamilton}
