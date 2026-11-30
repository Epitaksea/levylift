"""Load property data into SQLite.

  python data.py sample                   fake Collin and Dallas homes, for testing only
  python data.py load county.csv collin   load a real appraisal-district export for one county
                                          (county keys are listed in COUNTIES in config.py)
"""
import csv
import os
import random
import re
import sqlite3
import sys

DB = os.getenv("DB_PATH", "levylift.db")

# Candidate header names for each field (lowercase). If the loader can't map a column,
# add your file's header name to the right list.
CANDS = {
    "id": ["prop_id", "propid", "account", "account_number", "geo_id", "parcel_id", "pid"],
    "address": ["situs", "situs_address", "situs_addr", "site_address", "address",
                "property_address", "full_address", "situs_display"],
    "city": ["situs_city", "city", "site_city", "prop_city"],
    "nbhd": ["nbhd_cd", "neighborhood", "nbhd", "nbhd_code", "neighborhood_code", "market_area"],
    "sqft": ["living_area", "imprv_living_area", "sqft", "square_feet", "bldg_sqft",
             "building_area", "total_living_area", "living_sqft"],
    "year": ["year_built", "yr_built", "actual_year_built", "imprv_year_built", "effective_year_built"],
    "value": ["appraised_val", "appraised_value", "total_appraised", "market_value", "market_val",
              "total_value", "tot_appr_val", "curr_appraised_val"],
    "type": ["state_cd", "state_code", "ptd_code", "prop_type_cd", "property_type", "use_code"],
}
OPTIONAL = {"city", "type"}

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


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    cols = [r[1] for r in c.execute("pragma table_info(homes)")]
    if cols and "county" not in cols:  # older single-county database: rebuild the homes table
        c.execute("drop table homes")
    c.executescript("""
        create table if not exists homes(id text primary key, county text, acct text, address text,
                                         city text, addr_n text, nbhd text, sqft real, year real, value real);
        create index if not exists homes_addr on homes(addr_n);
        create index if not exists homes_nbhd on homes(county, nbhd);
        create table if not exists orders(session_id text primary key, pid text, email text,
                                          amount integer, created text default current_timestamp);
        create table if not exists leads(email text, pid text, area text, kind text,
                                         created text default current_timestamp);
    """)
    return c


def save_homes(county, rows):
    """Replace one county's homes. rows: (acct, address, city, addr_n, nbhd, sqft, year, value)."""
    c = connect()
    c.execute("delete from homes where county=?", (county,))
    c.executemany("insert or replace into homes values(?,?,?,?,?,?,?,?,?,?)",
                  [(f"{county}-{r[0]}", county) + tuple(r) for r in rows])
    c.commit()
    print(f"{len(rows):,} {county} homes saved to {DB}")


def covered():
    """Slugs of counties that have data loaded."""
    return [r[0] for r in connect().execute("select distinct county from homes")]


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
            city = (d.get(m["city"]) or "").strip().title() if m["city"] else ""
            rows.append((str(d[m["id"]]).strip(), addr.title(), city, norm(addr),
                         str(d.get(m["nbhd"]) or "").strip(), sqft, num(d.get(m["year"])), value))
    save_homes(county, rows)
    print(f"Skipped {skipped:,} rows without an address, value or 500+ sq ft. "
          f"Skipped {non_res:,} non-residential rows.")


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
            rows.append((f"S{i:05d}", addr, city, norm(addr), f"{city[:3].upper()}-{h:02d}",
                         sqft, era + random.randint(-3, 3), round(sqft * psf, -2)))
            i += 1
    save_homes(county, rows)


if __name__ == "__main__":
    if sys.argv[1:] == ["sample"]:
        sample()
    elif len(sys.argv) == 4 and sys.argv[1] == "load":
        load(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
