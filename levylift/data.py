"""Load property data into SQLite.

  python data.py build all                build every county into one database (GitHub Actions does this)
  python data.py build dallas harris      build only some counties
  python data.py download                 get the prebuilt database (Render's build does this)
  python data.py fetch collin             download Collin straight from the Texas Open Data Portal
  python data.py load county.csv dallas   load an appraisal-district CSV export for one county
  python data.py sample                   fake Collin and Dallas homes, for testing only
"""
import csv
import io
import os
import random
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

DB = os.getenv("DB_PATH", "levylift.db")

HOME_COLS = ["acct", "address", "city", "addr_n", "nbhd", "sqft", "year", "value",
             "cls", "pool", "lot", "assessed", "hs", "exempt", "entities",
             # Ohio: the home's last valid sale, that price adjusted to the January 1 value date, and the
             # home's own tax rate (share of market value paid in tax each year)
             "sale_price", "sale_date", "sale_adj", "rate"]
NEW_COLS = {"sale_price": "real", "sale_date": "text", "sale_adj": "real", "rate": "real"}

# Candidate header names for CSV exports (lowercase). Add your file's header to the right list.
CANDS = {
    "id": ["prop_id", "propid", "account", "account_number", "geo_id", "parcel_id", "pid"],
    "address": ["situs", "situsconcatshort", "situs_address", "situs_addr", "site_address", "address",
                "property_address", "full_address", "situs_display"],
    "city": ["situs_city", "situscity", "city", "site_city", "prop_city"],
    "nbhd": ["nbhd_cd", "nbhdcode", "neighborhood", "nbhd", "nbhd_code", "neighborhood_code", "market_area"],
    "sqft": ["living_area", "imprvmainarea", "imprv_living_area", "sqft", "square_feet", "bldg_sqft",
             "building_area", "total_living_area", "living_sqft"],
    "year": ["year_built", "imprvyearbuilt", "yr_built", "actual_year_built", "imprv_year_built",
             "effective_year_built"],
    "value": ["appraised_val", "currvalappraised", "appraised_value", "total_appraised", "market_value",
              "market_val", "total_value", "tot_appr_val", "curr_appraised_val"],
    "type": ["state_cd", "propcategorycode", "state_code", "ptd_code", "prop_type_cd", "property_type",
             "use_code"],
    "cls": ["imprvclasscd", "class_cd", "imprv_class", "quality_class"],
    "pool": ["imprvpoolflag", "pool", "pool_flag"],
    "lot": ["landsizesqft", "land_sqft", "lot_sqft", "land_size_sqft"],
    "assessed": ["currvalassessed", "assessed_val", "assessed_value"],
    "hs": ["exempthmstdflag", "homestead", "hs_flag"],
    "exempt": ["exemptcodes", "exemptions", "exempt_codes"],
    "entities": ["entitycodes", "entities", "entity_codes"],
}
OPTIONAL = {"city", "type", "cls", "pool", "lot", "assessed", "hs", "exempt", "entities"}

SUFFIX = {"STREET": "ST", "DRIVE": "DR", "AVENUE": "AVE", "LANE": "LN", "ROAD": "RD", "COURT": "CT",
          "CIRCLE": "CIR", "BOULEVARD": "BLVD", "PARKWAY": "PKWY", "TRAIL": "TRL", "PLACE": "PL",
          "TERRACE": "TER", "HIGHWAY": "HWY", "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}


def norm(s):
    s = re.sub(r"[^A-Z0-9 ]", " ", (s or "").upper())
    return " ".join(SUFFIX.get(w, w) for w in s.split())


def num(x):
    try:
        return float(str(x).replace(",", "").replace("$", "").strip() or 0)
    except ValueError:
        return 0.0


def flag(x):
    return 1 if str(x).strip().lower() in {"true", "t", "1", "y", "yes"} else 0


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    cols = [r[1] for r in c.execute("pragma table_info(homes)")]
    if cols and "entities" not in cols:  # very old database layout: rebuild the homes table
        c.execute("drop table homes")
        cols = []
    for col, kind in NEW_COLS.items():  # older layout: add the newer columns in place
        if cols and col not in cols:
            c.execute(f"alter table homes add column {col} {kind}")
    c.executescript("""
        create table if not exists homes(id text primary key, county text, acct text, address text,
            city text, addr_n text, nbhd text, sqft real, year real, value real, cls text, pool integer,
            lot real, assessed real, hs integer, exempt text, entities text,
            sale_price real, sale_date text, sale_adj real, rate real);
        create index if not exists homes_addr on homes(addr_n);
        create index if not exists homes_nbhd on homes(county, nbhd);
        create index if not exists homes_sales on homes(county, nbhd, sale_date);
        create table if not exists rates(county text, code text, name text, rate real, hspct real,
            freeze integer, primary key(county, code));
        create table if not exists nbhd_stats(county text, nbhd text, protests integer, reduced integer,
            primary key(county, nbhd));
        create table if not exists county_stats(county text, kind text, protests integer, reduced integer,
            avgcut real, year integer, primary key(county, kind));
        create table if not exists county_years(county text primary key, year integer);
    """)
    # Orders and email signups live in store.py (Postgres in production).

    return c


def save_homes(county, rows):
    """Replace one county's homes. rows: dicts with the HOME_COLS keys."""
    c = connect()
    c.execute("delete from homes where county=?", (county,))
    c.executemany(f"insert or replace into homes values({','.join('?' * (len(HOME_COLS) + 2))})",
                  [(f"{county}-{r['acct']}", county) + tuple(r.get(k) for k in HOME_COLS) for r in rows])
    c.commit()
    print(f"{len(rows):,} {county} homes saved to {DB}")


def save_county_year(county, year):
    """The tax year of the values a county's data carries, so pages can say when a county's file is a year behind
    (and stop saying it the week the auditor's file rolls over)."""
    c = connect()
    c.execute("insert or replace into county_years values(?,?)", (county, int(year)))
    c.commit()


_years = {}


def county_year(county):
    if county not in _years:
        try:
            r = connect().execute("select year from county_years where county=?", (county,)).fetchone()
            _years[county] = r[0] if r else None
        except sqlite3.Error:
            _years[county] = None
    return _years[county]


def covered():
    """Slugs of counties that have data loaded. Reads the small city list written at download time when
    it's there (instant), otherwise asks the database."""
    import json
    try:
        return sorted({row[0] for row in json.load(open(CITIES))})
    except (OSError, ValueError, NameError):
        return [r[0] for r in connect().execute("select distinct county from homes")]


def nice(s):
    """Title-case an address or city: 17TH ST -> 17th St, MCKINNEY -> McKinney, CR 123 -> Cr 123."""
    words = []
    for w in (s or "").strip().split():
        w = w.capitalize()
        if re.match(r"^\d+(St|Nd|Rd|Th)$", w):
            w = w.lower()
        elif w.startswith("Mc") and len(w) > 3:
            w = "Mc" + w[2:].capitalize()
        words.append(w)
    return " ".join(words)


def home_row(acct, address, city, nbhd, sqft, year, value, cls="", pool=0, lot=0.0, assessed=None,
             hs=0, exempt="", entities="", sale_price=None, sale_date=None, sale_adj=None, rate=None):
    return {"acct": str(acct).strip(), "address": nice(address), "city": nice(city),
            "addr_n": norm(address), "nbhd": (nbhd or "").strip(), "sqft": sqft, "year": year, "value": value,
            "cls": (cls or "").strip(), "pool": pool, "lot": lot, "assessed": assessed if assessed else value,
            "hs": hs, "exempt": (exempt or "").strip(), "entities": (entities or "").strip(),
            "sale_price": sale_price, "sale_date": sale_date, "sale_adj": sale_adj, "rate": rate}


class CountyWriter:
    """Replaces one county's homes inside a transaction: if loading fails or finds too few homes,
    the county's old data stays."""

    def __init__(self, county, minimum=1000):
        self.county, self.minimum, self.saved, self.skipped, self.batch = county, minimum, 0, 0, []
        self.c = connect()
        self.ins = f"insert or replace into homes values({','.join('?' * (len(HOME_COLS) + 2))})"

    def __enter__(self):
        self.c.execute("delete from homes where county=?", (self.county,))
        return self

    def add(self, h):
        """h: a home_row() dict, or None to count a skipped record."""
        if h is None or not h["addr_n"] or not h["sqft"] or not h["value"]:
            self.skipped += 1
            return
        self.batch.append((f"{self.county}-{h['acct']}", self.county) + tuple(h[k] for k in HOME_COLS))
        if len(self.batch) >= 5000:
            self.flush()

    def flush(self):
        self.c.executemany(self.ins, self.batch)
        self.saved += len(self.batch)
        self.batch = []

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.flush()
            if self.saved >= self.minimum:
                self.c.commit()
                print(f"{self.saved:,} {self.county} homes saved. Skipped {self.skipped:,} records.")
                return False
            exc = RuntimeError(f"only {self.saved} {self.county} homes found; kept the old data")
        self.c.rollback()
        if exc_type is None:
            raise exc
        return False


def save_rates(county, rates):
    """rates: (code, name, rate as a fraction, homestead pct as a fraction, has a tax ceiling 0/1)."""
    c = connect()
    c.execute("delete from rates where county=?", (county,))
    c.executemany("insert or replace into rates values(?,?,?,?,?,?)", [(county,) + tuple(r) for r in rates])
    c.commit()
    print(f"{len(rates)} {county} taxing entities saved")


def save_protest_stats(county, by_nbhd, year, owner=None, agent=None):
    """by_nbhd: {nbhd: (protests, reduced)}; owner/agent: (protests, reduced, avg cut)."""
    c = connect()
    c.execute("delete from nbhd_stats where county=?", (county,))
    c.executemany("insert or replace into nbhd_stats values(?,?,?,?)",
                  [(county, k, n, r) for k, (n, r) in by_nbhd.items() if k])
    c.execute("delete from county_stats where county=?", (county,))
    for label, v in (("owner", owner), ("agent", agent)):
        if v:
            c.execute("insert into county_stats values(?,?,?,?,?,?)", (county, label) + tuple(v) + (year,))
    c.commit()
    print(f"{county} protest results saved for {len(by_nbhd):,} neighborhoods")


def download_file(url, dest, tries=3):
    """Stream a URL to a file (for big county zips)."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (LevyLift data loader)"})
            with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            print(f"  downloaded {os.path.getsize(dest) / 1e6:,.0f} MB from {url[:90]}")
            return dest
        except Exception as e:
            if i == tries - 1:
                raise
            print(f"  retrying after error: {e}")
            time.sleep(10 * (i + 1))


# Texas Open Data Portal (Socrata) download

def _get(url, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": "LevyLift/1.0"})
    token = os.getenv("SOCRATA_APP_TOKEN")
    if token:
        req.add_header("X-App-Token", token)
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # network hiccups or throttling: back off and retry
            if i == tries - 1:
                raise
            print(f"  retrying after error: {e}")
            time.sleep(5 * (i + 1))


def soql_url(domain, dataset, params, fmt="csv"):
    return f"https://{domain}/resource/{dataset}.{fmt}?" + urllib.parse.urlencode(params)


def soql_rows(domain, dataset, params, page=50000):
    """All rows of a SoQL query, paged. Yields dicts of strings."""
    offset = 0
    while True:
        text = _get(soql_url(domain, dataset, dict(params, **{"$limit": page, "$offset": offset})))
        rows = list(csv.DictReader(io.StringIO(text)))
        del text
        yield from rows
        print(f"  {offset + len(rows):,} rows")
        if len(rows) < page:
            return
        offset += page


HOME_FIELDS = ["propid", "situsconcatshort", "situscity", "nbhdcode", "imprvmainarea", "imprvyearbuilt",
               "imprvclasscd", "imprvpoolflag", "landsizesqft", "currvalappraised", "currvalassessed",
               "exempthmstdflag", "exemptcodes", "entitycodes"]


def fetch(county):
    from config import COUNTIES
    src = COUNTIES.get(county, {}).get("source")
    if not src:
        sys.exit(f"No download source for '{county}'. Use `python data.py load FILE.csv {county}` instead.")
    d = src["domain"]

    print(f"Downloading {county} {src['year']} homes")
    c = connect()
    c.execute("delete from homes where county=?", (county,))  # rolled back if the download fails
    ins = f"insert or replace into homes values({','.join('?' * (len(HOME_COLS) + 2))})"
    batch, saved, skipped = [], 0, 0
    for r in soql_rows(d, src["homes"], {
            "$select": ",".join(HOME_FIELDS),
            "$where": "propcategorycode='A' AND udipropflag=false AND imprvmainarea>=500 AND currvalappraised>0",
            "$order": "propid"}):
        addr = (r.get("situsconcatshort") or "").strip()
        if not addr or not re.match(r"^\d", addr):
            skipped += 1
            continue
        h = home_row(r["propid"], addr, r.get("situscity"), r.get("nbhdcode"),
                     num(r["imprvmainarea"]), num(r.get("imprvyearbuilt")), num(r["currvalappraised"]),
                     r.get("imprvclasscd"), flag(r.get("imprvpoolflag")), num(r.get("landsizesqft")),
                     num(r.get("currvalassessed")), flag(r.get("exempthmstdflag")),
                     r.get("exemptcodes"), r.get("entitycodes"))
        batch.append((f"{county}-{h['acct']}", county) + tuple(h[k] for k in HOME_COLS))
        if len(batch) >= 5000:
            c.executemany(ins, batch)
            saved += len(batch)
            batch = []
    c.executemany(ins, batch)
    saved += len(batch)
    if saved < 1000:
        c.rollback()
        sys.exit(f"Only {saved} homes downloaded for {county}; kept the old data.")
    c.commit()
    print(f"{saved:,} {county} homes saved to {DB}. Skipped {skipped:,} rows without a street address.")

    print("Downloading tax rates")
    rates = [(county, r["entitycode"], r.get("entityname", ""), num(r["tottaxrate"]) / 100,
              num(r.get("hslocalpct")), flag(r.get("ov65freeze")))
             for r in soql_rows(d, src["entities"], {
                 "$select": "entitycode,entityname,tottaxrate,hslocalpct,ov65freeze",
                 "$where": f"year={src['year']}"})]
    c.execute("delete from rates where county=?", (county,))
    c.executemany("insert or replace into rates values(?,?,?,?,?,?)", rates)
    c.commit()
    print(f"{len(rates)} taxing entities saved")

    if src.get("protests"):
        print("Downloading protest results")
        base = f"year={src['year']} AND propcategorycode='A' AND finalappraisedval IS NOT NULL"
        sel = "count(*) as n, sum(case(finalappraisedval < noticeappraisedval, 1, true, 0)) as reduced"
        nb = [(county, r["nbhdcode"], int(num(r["n"])), int(num(r["reduced"])))
              for r in soql_rows(d, src["protests"], {"$select": "nbhdcode, " + sel, "$where": base,
                                                      "$group": "nbhdcode", "$order": "nbhdcode"})
              if r.get("nbhdcode")]
        cut = ("avg(case(finalappraisedval < noticeappraisedval, "
               "(noticeappraisedval - finalappraisedval) / noticeappraisedval, true, 0)) as avgcut")
        kinds = {r["protbytype"]: r for r in soql_rows(d, src["protests"], {
            "$select": f"protbytype, {sel}, {cut}", "$where": base, "$group": "protbytype"})}
        c.execute("delete from nbhd_stats where county=?", (county,))
        c.executemany("insert or replace into nbhd_stats values(?,?,?,?)", nb)
        c.execute("delete from county_stats where county=?", (county,))
        for kind, label in (("OW", "owner"), ("AG", "agent")):
            if kind in kinds:
                k = kinds[kind]
                c.execute("insert into county_stats values(?,?,?,?,?,?)",
                          (county, label, int(num(k["n"])), int(num(k["reduced"])), num(k["avgcut"]), src["year"]))
        c.commit()
        print(f"Protest results saved for {len(nb):,} neighborhoods")


# CSV exports

def is_residential(code):
    code = (code or "").strip().upper()
    return code.startswith("A1") or code in {"A", "R", "RES", "RESIDENTIAL", "SFR"}


def load(path, county):
    from config import COUNTIES
    if county not in COUNTIES:
        sys.exit(f"Unknown county '{county}'. Add it to COUNTIES in config.py first. Known: {', '.join(COUNTIES)}")
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        head = f.read(8192)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(head, delimiters=",|\t;")
        except csv.Error:
            dialect = csv.excel
        r = csv.DictReader(f, dialect=dialect)
        heads = {h.lower().strip(): h for h in (r.fieldnames or []) if h}
        m = {k: next((heads[c] for c in v if c in heads), None) for k, v in CANDS.items()}
        print("Column mapping:")
        for k, v in m.items():
            print(f"  {k:8} <- {v}")
        missing = [k for k, v in m.items() if v is None and k not in OPTIONAL]
        if missing:
            sys.exit(f"\nCan't find columns for: {', '.join(missing)}. Add your header names to CANDS "
                     f"in data.py. Your file's headers start with: {list(heads)[:40]}")

        def get(d, k, conv=str):
            return conv(d.get(m[k]) or "") if m[k] else conv("")

        rows, skipped, non_res = [], 0, 0
        for d in r:
            if m["type"] and not is_residential(d.get(m["type"])):
                non_res += 1
                continue
            sqft, value = num(d.get(m["sqft"])), num(d.get(m["value"]))
            addr = (d.get(m["address"]) or "").strip()
            if sqft < 500 or value <= 0 or not addr:
                skipped += 1
                continue
            rows.append(home_row(d[m["id"]], addr, get(d, "city"), get(d, "nbhd"), sqft, num(d.get(m["year"])),
                                 value, get(d, "cls"), get(d, "pool", flag), get(d, "lot", num),
                                 get(d, "assessed", num), get(d, "hs", flag), get(d, "exempt"),
                                 get(d, "entities")))
    save_homes(county, rows)
    print(f"Skipped {skipped:,} rows without an address, value or 500+ sq ft. "
          f"Skipped {non_res:,} non-residential rows.")


# Sample data

SAMPLE_CITIES = {
    "collin": ["Plano", "Frisco", "McKinney", "Allen", "Prosper", "Wylie"],
    "dallas": ["Dallas", "Richardson", "Garland", "Irving", "Mesquite", "Rowlett"],
}


def sample():
    for seed, county in enumerate(SAMPLE_CITIES, 7):
        sample_county(county, seed)


def sample_county(county, seed, n_hoods=40, per=110):
    """Fake but plausible data. For testing only."""
    random.seed(seed)
    cities = SAMPLE_CITIES[county]
    names = ["Ridgeview", "Hollow Creek", "Quail Run", "Stonebrook", "Cottonwood", "Brookhaven",
             "Saddle Ridge", "Willow Bend", "Prairie View", "Timber Ridge", "Glen Abbey", "Bluebonnet",
             "Lone Star", "Shady Oak", "Red Bud", "Pecan Hollow"]
    suffixes = ["Dr", "Ln", "Ct", "Trl", "Way", "Cir"]
    rows, i = [], 0
    for h in range(n_hoods):
        city, base, era = cities[h % len(cities)], random.uniform(165, 235), random.randint(1996, 2021)
        streets = [f"{random.choice(names)} {random.choice(suffixes)}" for _ in range(4)]
        for _ in range(per):
            sqft = random.randint(1500, 4200)
            psf = base * (1 - (sqft - 2500) / 2500 * 0.08) + random.gauss(0, 4)
            if random.random() < 0.13:
                psf *= random.uniform(1.07, 1.22)  # some homes appraised above their neighbors
            addr = f"{random.randint(1000, 9999)} {random.choice(streets)}"
            rows.append(home_row(f"S{i:05d}", addr, city, f"{city[:3].upper()}-{h:02d}", sqft,
                                 era + random.randint(-3, 3), round(sqft * psf, -2), hs=1, exempt="HS"))
            i += 1
    save_homes(county, rows)


# Build everything (GitHub Actions) and download the result (Render)

DATA_URL = os.getenv("DATA_URL",
                     "https://github.com/Epitaksea/levylift/releases/download/data-latest/levylift.db.gz")


def build(names):
    """Load each county on its own; one county failing doesn't stop the others."""
    import traceback
    from counties import LOADERS
    names = list(LOADERS) if names == ["all"] else names
    results = {}
    for name in names:
        start = time.time()
        print(f"\n=== {name}")
        try:
            LOADERS[name]()
            results[name] = f"ok in {time.time() - start:,.0f}s"
        except Exception as e:
            traceback.print_exc()
            results[name] = f"FAILED: {e}"
    c = connect()
    if not os.environ.get("NO_VACUUM"):  # the weekly job runs each county on its own, then vacuums once
        c.execute("vacuum")
    counts = dict(c.execute("select county, count(*) from homes group by county").fetchall())
    print("\n=== Summary")
    for name, r in results.items():
        print(f"  {name:10} {counts.get(name, 0):>10,} homes   {r}")
    if not counts:
        sys.exit("No county loaded.")


def finish():
    """After the weekly job's one-county-at-a-time runs: compact the file and print what's in it."""
    c = connect()
    c.execute("vacuum")
    print("\n=== Homes by county")
    for county, n in c.execute("select county, count(*) from homes group by county order by county"):
        print(f"  {county:16} {n:>10,}")


CITIES = DB + ".cities.json"


def write_cities():
    """Save which cities each county's homes are in (a small file), so a failed search can tell
    "we cover Cincinnati but couldn't find that address" without scanning every home at request time."""
    import json
    from collections import Counter
    n = Counter()
    c = sqlite3.connect(DB)
    c2 = Counter()
    for county, city in c.execute("select county, city from homes"):
        c2[county] += 1
        if city:
            n[(county, city)] += 1
    c.close()
    rows = [[county, city, k] for (county, city), k in n.items() if k >= 20]
    # A county whose data has no city names still counts as covered (one row with a blank city).
    named = {r[0] for r in rows}
    for county, k in c2.items():
        if county not in named:
            rows.append([county, "", k])
    with open(CITIES, "w") as f:
        json.dump(rows, f)
    print(f"Saved {len(rows)} county cities to {CITIES}")


CITY_STATS = DB + ".citystats.json"


def write_city_stats(min_homes=300, min_sales=30):
    """Per-city numbers for the Ohio city pages, worked out once when the data loads: how many homes,
    the typical value and recent sale price, and what share of recent sales came in at least 5% below
    the county's value (only where the data has this year's values)."""
    import json
    import statistics
    import config as C
    c = sqlite3.connect(DB)
    out = {}
    for county in [k for k, v in C.COUNTIES.items() if v["state"] == "OH"]:
        cfg = C.COUNTIES[county]
        current = (county_year(county) or cfg.get("bulk_year", C.VALUE_YEAR)) >= C.VALUE_YEAR and not cfg.get("live_year")
        homes, sales = {}, {}
        for city, value, sale_adj, sale_date in c.execute(
                "select city, value, sale_adj, sale_date from homes where county=? and city != ''", (county,)):
            homes.setdefault(city, []).append(value)
            if sale_adj and sale_adj >= 50000 and value and sale_date and \
                    C.OH_OWN_SALE_FROM <= sale_date <= C.OH_SALES_TO:
                sales.setdefault(city, []).append((sale_adj, value))
        for city, vals in homes.items():
            s = sales.get(city, [])
            if len(vals) < min_homes or len(s) < min_sales:
                continue
            row = {"homes": len(vals), "sales": len(s), "median_sale": round(statistics.median(p for p, _ in s), -3)}
            if current:  # last year's values would make these numbers wrong
                row["median_value"] = round(statistics.median(vals), -3)
                row["below"] = round(sum(v >= p * 1.05 for p, v in s) / len(s), 3)
            out.setdefault(county, {})[city] = row
    c.close()
    with open(CITY_STATS, "w") as f:
        json.dump(out, f)
    print(f"Saved city stats for {sum(len(v) for v in out.values())} Ohio cities to {CITY_STATS}")


def download():
    """Fetch the prebuilt database. Falls back to downloading Collin directly if that fails."""
    import gzip
    import shutil
    tmp = DB + ".download"
    try:
        print(f"Downloading prebuilt data from {DATA_URL}")
        download_file(DATA_URL, tmp + ".gz")
        with gzip.open(tmp + ".gz", "rb") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        os.remove(tmp + ".gz")
        c = sqlite3.connect(tmp)
        counts = c.execute("select county, count(*) from homes group by county").fetchall()
        c.close()
        if not counts:
            raise RuntimeError("the prebuilt database has no homes")
        os.replace(tmp, DB)
        print("Loaded: " + ", ".join(f"{k} {n:,}" for k, n in counts))
        write_cities()
        try:
            write_city_stats()
        except Exception as e:  # the city pages are optional; never fail a deploy over them
            print(f"City stats skipped: {e}")
    except Exception as e:
        print(f"Prebuilt data unavailable ({e}); downloading Collin directly instead.")
        fetch("collin")


if __name__ == "__main__":
    if sys.argv[1:] == ["sample"]:
        sample()
        write_cities()
    elif sys.argv[1:] == ["citystats"]:
        write_city_stats()
    elif sys.argv[1:] == ["download"]:
        download()
    elif sys.argv[1:] == ["finish"]:
        finish()
    elif len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(sys.argv[2:])
    elif len(sys.argv) == 3 and sys.argv[1] == "fetch":
        fetch(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "load":
        load(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
