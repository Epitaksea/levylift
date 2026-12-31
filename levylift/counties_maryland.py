"""Maryland: SDAT's statewide real property file on opendata.maryland.gov (Socrata dataset ed4q-f8tm).

One download covers all 23 counties and Baltimore City. Maryland reassesses each property once every three years,
in three groups. Only the group just reassessed can appeal its new value now: for the 2027 tax year that's
Group 3, whose notices (values as of January 1, 2027) were mailed December 29, 2026, with 45 days to appeal.

The open data file still carries Group 3's previous values (January 1, 2024) until SDAT refreshes it, so the
result page asks the owner for the new value on their notice. Group 3 homes are the ones whose current-cycle
value was assessed in January 2024; they're marked "g3" in the homes table's entities column.

Every home (all three groups) is loaded, because every arm's-length sale is evidence, whichever group the home
that sold is in. Single-family homes and town houses with a living area; condos are left out (no living area).
"""
import collections
import csv
import io
import re
import statistics

import data
from counties_ohio import adjust, _mdiff

DOMAIN = "opendata.maryland.gov"
DATASET = "ed4q-f8tm"
# Group 3's current-cycle "date assessed": 2024.01 until SDAT's file carries the new values, then 2027.01.
GROUP_NOW = ("2024.01", "2027.01")
LIEN = "2027-01-01"            # the value date of Group 3's new values
SALES_FROM = "2024-07-01"
MIN_PRICE = 30000

F = {
    "acct": "account_id_mdp_field_acctid",
    "county": "county_name_mdp_field_cntyname",
    "district": "record_key_district_ward_sdat_field_2",
    "subd": "subdivision_code_mdp_field_subdivsn_sdat_field_37",
    "num": "premise_address_number_mdp_field_premsnum_sdat_field_20",
    "sfx": "premise_address_number_suffix_sdat_field_21",
    "dir": "premise_address_direction_mdp_field_premsdir_sdat_field_22",
    "name": "premise_address_name_mdp_field_premsnam_sdat_field_23",
    "type": "premise_address_type_mdp_field_premstyp_sdat_field_24",
    "city": "premise_address_city_mdp_field_premcity_sdat_field_25",
    "lu": "land_use_code_mdp_field_lu_desclu_sdat_field_50",
    "sqft": "c_a_m_a_system_data_structure_area_sq_ft_mdp_field_sqftstrc_sdat_field_241",
    "year": "c_a_m_a_system_data_year_built_yyyy_mdp_field_yearblt_sdat_field_235",
    "style": "additional_c_a_m_a_data_building_style_code_and_description_mdp_field_strustyl_descstyl_sdat_field_264",
    "land": "current_cycle_data_land_value_mdp_field_names_nfmlndvl_curlndvl_and_sallndvl_sdat_field_164",
    "impr": "current_cycle_data_improvements_value_mdp_field_names_nfmimpvl_curimpvl_and_salimpvl_sdat_field_165",
    "assd": "current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169",
    "ooi": "record_key_owner_occupancy_code_mdp_field_ooi_sdat_field_6",
    "base_land": "base_cycle_data_land_value_sdat_field_154",
    "base_impr": "base_cycle_data_improvements_value_sdat_field_155",
    "cassess": "tax_roll_values_county_assessment_sdat_field_247",
    "ccredit": "tax_roll_values_county_assessment_credit_sdat_field_251",
    "hom": "homestead_qualification_code_mdp_field_homqlcod_sdat_field_259",
    "mdpcity": "mdp_street_address_city_mdp_field_city",
    "latlon": "mappable_latitude_and_longitude",
}
for _i, (_c, _d, _p) in enumerate([("87", "89", "90"), ("107", "109", "110"), ("127", "129", "130")], 1):
    _pre = f"sales_segment_{_i}_"
    F[f"conv{_i}"] = _pre + ("how_conveyed_ind_mdp_field_convey1_sdat_field_87" if _i == 1 else f"how_conveyed_ind_sdat_field_{_c}")
    F[f"date{_i}"] = _pre + ("transfer_date_yyyy_mm_dd_mdp_field_tradate_sdat_field_89" if _i == 1
                             else f"transfer_date_yyyy_mm_dd_sdat_field_{_d}")
    F[f"price{_i}"] = _pre + ("consideration_mdp_field_considr1_sdat_field_90" if _i == 1
                              else f"consideration_sdat_field_{_p}")

# SDAT county name -> our county slug
SLUGS = {"Allegany": "allegany-md", "Anne Arundel": "anne-arundel-md", "Baltimore": "baltimore-md",
         "Baltimore City": "baltimore-city-md", "Calvert": "calvert-md", "Caroline": "caroline-md",
         "Carroll": "carroll-md", "Cecil": "cecil-md", "Charles": "charles-md", "Dorchester": "dorchester-md",
         "Frederick": "frederick-md", "Garrett": "garrett-md", "Harford": "harford-md", "Howard": "howard-md",
         "Kent": "kent-md", "Montgomery": "montgomery-md", "Prince George's": "prince-georges-md",
         "Queen Anne's": "queen-annes-md", "St. Mary's": "st-marys-md", "Somerset": "somerset-md",
         "Talbot": "talbot-md", "Washington": "washington-md", "Wicomico": "wicomico-md", "Worcester": "worcester-md"}


def rows():
    """All single-family and town house records with a living area, paged by account (keyset paging)."""
    select = ",".join(F.values())
    where = (f"{F['lu']} in('Residential (R)','Town House (TH)') and {F['sqft']} > 0")
    last, total, page = "", 0, 50000
    while True:
        w = f"({where}) and {F['acct']} > '{last}'" if last else where
        text = data._get(data.soql_url(DOMAIN, DATASET, {"$select": select, "$where": w, "$order": F["acct"],
                                                         "$limit": page}))
        got = list(csv.DictReader(io.StringIO(text)))
        del text
        if not got:
            return
        yield from got
        total += len(got)
        print(f"  maryland: {total:,} rows")
        if len(got) < page:
            return
        last = got[-1][F["acct"]]


def address(r):
    num = (r.get(F["num"]) or "").lstrip("0")
    if not num:
        return ""
    parts = [num + (r.get(F["sfx"]) or "").strip(), r.get(F["dir"]), r.get(F["name"]), r.get(F["type"])]
    return " ".join(str(p).strip() for p in parts if str(p or "").strip())


def style_class(r):
    """Town houses compare with town houses (center and end units apart), detached homes with detached homes."""
    s = (r.get(F["style"]) or "").upper()
    if r.get(F["lu"]) == "Town House (TH)" or " TH " in f" {s} ":
        return "TH end" if "END" in s else "TH center"
    return "detached"


def sale(r):
    """The latest arm's-length sale of the improved home since SALES_FROM: (price, YYYY-MM-DD) or None."""
    best = None
    for i in (1, 2, 3):
        conv = r.get(F[f"conv{i}"]) or ""
        d = (r.get(F[f"date{i}"]) or "").replace(".", "-")[:10]
        price = data.num(r.get(F[f"price{i}"]))
        if conv.startswith("Private arms-length transfer, Improved") and d >= SALES_FROM and price >= MIN_PRICE:
            if not best or d > best[1]:
                best = (price, d)
    return best


def time_index(sales, values):
    """Monthly price index to the January 1, 2027 value date, from sale price / a value set on one date.
    Only Group 3's January 2024 values are used, so every ratio has the same base date."""
    by_month = collections.defaultdict(list)
    for k, (price, d) in sales.items():
        v = values.get(k)
        if v:
            by_month[d[:7]].append(price / v)
    med = {m: statistics.median(x) for m, x in by_month.items() if len(x) >= 30}
    if not med:
        return {}
    lien = LIEN[:7]
    # The newest months stand in for the value date when it's past the data (sales lag recording by weeks).
    near = sorted(med, key=lambda m: abs(_mdiff(m, lien)))[:2]
    base = statistics.median(med[m] for m in near)
    out = {}
    for m in med:
        win = [med[k] for k in med if abs(_mdiff(k, m)) <= 1]
        out[m] = base / statistics.median(win)
    return out


def neighborhood(r):
    """District + subdivision where SDAT records one; otherwise district + a small map cell (about 0.7 by 0.9 km),
    so homes without a subdivision code are compared with their actual neighbors, not the whole district. The
    district comes first so the wider match (nbhd_wide=2) is the election district."""
    district, subd = (r.get(F["district"]) or "00").zfill(2)[:2], (r.get(F["subd"]) or "").strip()
    if subd and subd.strip("0"):
        return f"{district}S{subd}"
    nums = re.findall(r"-?\d+\.\d+", r.get(F["latlon"]) or "")
    if len(nums) >= 2:
        a, b = float(nums[0]), float(nums[1])
        lat, lon = (a, b) if a > 0 else (b, a)
        return f"{district}G{int(lat / 0.0065)}:{int(-lon / 0.0105)}"
    return f"{district}X"


def load_maryland():
    homes = collections.defaultdict(list)
    sales = collections.defaultdict(dict)
    g3_values = collections.defaultdict(dict)
    g3_dates = collections.Counter()
    styles = collections.Counter()
    for r in rows():
        slug = SLUGS.get(r.get(F["county"]) or "")
        if not slug:
            continue
        acct = r[F["acct"]]
        value = data.num(r.get(F["land"])) + data.num(r.get(F["impr"]))
        assd = (r.get(F["assd"]) or "").strip()
        g3 = assd in GROUP_NOW
        # The value before this reassessment: the same as the current one until SDAT loads Group 3's 2027 values.
        old = (data.num(r.get(F["base_land"])) + data.num(r.get(F["base_impr"]))) if assd == "2027.01" else value
        if g3:
            g3_dates[assd] += 1
        styles[(r.get(F["lu"]), (r.get(F["style"]) or "")[:40])] += 1
        s = sale(r)
        if s:
            sales[slug][acct] = s
        if g3 and old:
            g3_values[slug][acct] = old
        homestead = (r.get(F["hom"]) or "").strip().upper() == "A"
        # The county assessment the owner is taxed on now (tax year 2026-27), after any homestead credit.
        taxable = max(0.0, data.num(r.get(F["cassess"])) - data.num(r.get(F["ccredit"]))) or value
        city = (r.get(F["city"]) or "").strip() or (r.get(F["mdpcity"]) or "").strip()
        homes[slug].append((acct, address(r), city, neighborhood(r), data.num(r.get(F["sqft"])),
                            data.num(r.get(F["year"])), value, style_class(r), 1 if homestead else 0,
                            "g3" if g3 else (f"a{assd[:4]}" if assd[:4].isdigit() else ""), s, taxable, old))
    print("  top styles: " + "; ".join(f"{k} {n:,}" for k, n in styles.most_common(40)))
    year = 2027 if g3_dates["2027.01"] > g3_dates["2024.01"] else 2024
    print(f"  Group 3 date assessed: {dict(g3_dates)}; values year {year}")
    # Statewide index for counties too small for a monthly index of their own
    all_sales = {(k, a): v for k, d in sales.items() for a, v in d.items()}
    all_values = {(k, a): v for k, d in g3_values.items() for a, v in d.items()}
    statewide = time_index(all_sales, all_values)
    print(f"  statewide index: {len(statewide)} months: " + ", ".join(f"{m} {f:.3f}" for m, f in sorted(statewide.items())))
    for slug, recs in sorted(homes.items()):
        index = time_index(sales[slug], g3_values[slug])
        if len(index) < 18:
            index = statewide
        cls = collections.Counter(h[7] for h in recs)
        print(f"  {slug}: {len(recs):,} homes, {sum(h[9] == 'g3' for h in recs):,} in Group 3, {len(sales[slug]):,} "
              f"arm's-length sales since {SALES_FROM}; index months {len(index)}; {dict(cls)}; "
              f"no city {sum(not h[2] for h in recs):,}; homestead {sum(h[8] for h in recs):,}")
        with data.CountyWriter(slug, minimum=500) as w:
            for acct, addr, city, nbhd, sqft, yr, value, cls_, hs, tags, s, taxable, old in recs:
                if not re.match(r"^\d+\S*\s+\S", addr) or not value:
                    w.add(None)
                    continue
                sp, sd = s if s else (None, None)
                # assessed: today's taxable county assessment; lot: the full value before this reassessment.
                w.add(data.home_row(acct, addr, city, nbhd, sqft, yr, value, cls_, 0, old, taxable, hs, "", tags,
                                    sp, sd, adjust(sp, sd, index) if sp else None, None))
            print(f"    saved {w.saved + len(w.batch):,}, skipped {w.skipped:,}")
        data.save_county_year(slug, year)
        recs.clear()


LOADERS = {"maryland": load_maryland}
