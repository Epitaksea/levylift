"""Cook County, Illinois: the Assessor's open data on datacatalog.cookcountyil.gov (Socrata).

Single-family homes only for now (classes below). Condos (299) and 2-6 unit buildings (211, 212) are left out:
condos have no building square footage in this data, and small apartment buildings need a different comparison.

The Assessor values class 2 homes at 10% of market value, so market value = assessed value x 10.
"""
import collections
import re

import data
from counties_ohio import write_rows

DOMAIN = "datacatalog.cookcountyil.gov"
UNIVERSE = "pabr-t5kh"   # Assessor - Parcel Universe (Current): class, township, neighborhood, ZIP
CHARS = "x54s-btds"      # Assessor - Residential Single and Multi-Family Improvement Characteristics
VALUES = "uzyt-m557"     # Assessor - Assessed Values: mailed, certified (Assessor) and Board of Review totals
ADDRESSES = "3723-97qp"  # Assessor - Parcel Addresses
SALES = "wvhk-k5uv"      # Assessor - Parcel Sales

YEAR = 2026
LEVEL = 0.10  # Cook County Real Property Assessment Classification Ordinance: class 2 at 10% of market value

# Class 2 single-family homes: 1-story, 1.5-story, 2-story, 1-story large, old-style, split-level, townhome-style,
# and individually owned townhomes/row houses.
SINGLE_FAMILY = ["202", "203", "204", "205", "206", "207", "208", "209", "210", "234", "278", "295"]
STYLE = {"202": "1 story, small", "203": "1 story", "204": "1 story, large", "205": "2+ story, older",
         "206": "2+ story, older, large", "207": "2+ story, newer", "208": "2+ story, newer, large",
         "209": "2+ story, large", "210": "Townhome (old style)", "234": "Split level", "278": "2+ story, newer",
         "295": "Townhome / row house"}
SALES_FROM = "2024-07-01"


def _in(col, vals):
    return f"{col} in(" + ",".join(f"'{v}'" for v in vals) + ")"


def rows(dataset, where, select, order="pin", page=50000):
    """All rows, paged by PIN (keyset paging): deep $offset pages on these big tables are very slow."""
    import csv
    import io
    last, total = "", 0
    while True:
        w = f"({where}) and pin>'{last}'" if last else where
        text = data._get(data.soql_url(DOMAIN, dataset, {"$where": w, "$select": select, "$order": order,
                                                          "$limit": page}))
        got = list(csv.DictReader(io.StringIO(text)))
        del text
        if not got:
            return
        # A page can end partway through one PIN's rows: hold that PIN's rows back and fetch them whole next time.
        end = got[-1]["pin"]
        keep = [r for r in got if r["pin"] != end] if len(got) == page else got
        if not keep:  # one PIN filled a whole page (can't happen here, but don't loop forever)
            keep = got
        yield from keep
        total += len(keep)
        print(f"  {dataset}: {total:,} rows")
        if len(got) < page:
            return
        last = keep[-1]["pin"]


def load_cook():
    county = "cook-il"
    uni = {}
    for r in rows(UNIVERSE, f"year={YEAR} and " + _in("class", SINGLE_FAMILY),
                  "pin,class,township_name,nbhd_code,zip_code"):
        uni[r["pin"]] = r
    print(f"  {len(uni):,} single-family parcels in {YEAR}")

    # Building characteristics: the latest year each home has, one building (card) only.
    chars, cards = {}, collections.Counter()
    for r in rows(CHARS, f"year>={YEAR - 1} and " + _in("class", SINGLE_FAMILY),
                  "pin,year,card,char_bldg_sf,char_yrblt,pin_num_cards", order="pin,year"):
        if r["pin"] not in uni:
            continue
        cards[r["pin"]] = max(cards[r["pin"]], int(data.num(r.get("pin_num_cards")) or 1))
        chars[r["pin"]] = (data.num(r.get("char_bldg_sf")), data.num(r.get("char_yrblt")))
    print(f"  {len(chars):,} with building data; {sum(1 for p in cards if cards[p] > 1):,} with more than one building")

    # Assessed value: the Board of Review's if it has acted, else the Assessor's certified, else the mailed value.
    values, stage = {}, collections.Counter()
    for r in rows(VALUES, f"year={YEAR}", "pin,mailed_tot,certified_tot,board_tot"):
        if r["pin"] not in uni:
            continue
        for k in ("board_tot", "certified_tot", "mailed_tot"):
            v = data.num(r.get(k))
            if v:
                values[r["pin"]] = v
                stage[k] += 1
                break
    print(f"  {len(values):,} with a {YEAR} assessed value; by stage {dict(stage)}")

    addr = {}
    for r in rows(ADDRESSES, f"year={YEAR}", "pin,prop_address_full,prop_address_city_name,prop_address_zipcode_1"):
        if r["pin"] in uni and r.get("prop_address_full"):
            a = (r["prop_address_full"] or "").strip()
            a = re.sub(r"(?<=\S)\s+(HSE|HOUSE|HOME)$", "", a, flags=re.I)  # the Assessor's "house" marker on a lot
            addr[r["pin"]] = (a, (r.get("prop_address_city_name") or "").strip())
    print(f"  {len(addr):,} with an address")

    sales = {}
    where = (f"sale_date>='{SALES_FROM}' and sale_price>=20000 and is_multisale=false and "
             "sale_filter_same_sale_within_365=false and sale_filter_less_than_10k=false and "
             "sale_filter_deed_type=false and " + _in("class", SINGLE_FAMILY))
    for r in rows(SALES, where, "pin,sale_date,sale_price,num_parcels_sale", order="pin,sale_date"):
        if r["pin"] not in uni or (data.num(r.get("num_parcels_sale")) or 1) > 1:
            continue
        d = (r.get("sale_date") or "")[:10]
        price = data.num(r.get("sale_price"))
        if d and (r["pin"] not in sales or d > sales[r["pin"]][1]):
            sales[r["pin"]] = (price, d)
    print(f"  {len(sales):,} valid single-parcel sales since {SALES_FROM}")

    out = []
    for pin, u in uni.items():
        if pin not in values or pin not in addr or cards.get(pin, 1) > 1:
            continue
        sqft, yr = chars.get(pin, (0, 0))
        a, city = addr[pin]
        out.append({"acct": pin, "addr": a, "city": city.title(), "nbhd": u.get("nbhd_code") or "",
                    "sqft": sqft, "year": yr, "value": round(values[pin] / LEVEL), "style": STYLE.get(u["class"], ""),
                    "lot": 0, "taxes": 0})
    write_rows(county, out, {p: s for p, s in sales.items() if p in values})
    data.save_county_year(county, YEAR)


LOADERS = {"cook-il": load_cook}
