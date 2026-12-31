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
    "base_assd": "base_cycle_data_date_assessed_yyyy_mm_sdat_field_158",
    "hom": "homestead_qualification_code_mdp_field_homqlcod_sdat_field_259",
    "homdate": "homestead_qualification_date_mdp_field_homqldat_sdat_field_260",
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


# Held back: in a holdout test (predicting recent sale prices from the comparable sales, Dec 2026), these counties'
# comparisons were off by more than 20% for the typical home, against 6-14% elsewhere. Too few similar sales.
HOLD = {"allegany-md", "garrett-md", "somerset-md"}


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


# Group 3's county-wide change in full cash value at its January 2024 reassessment (SDAT Table R-3, residential
# and commercial). The open data carries no earlier value, so a home's January 2021 value is estimated from it.
G3_2024 = {"allegany-md": .244, "anne-arundel-md": .220, "baltimore-city-md": .179, "baltimore-md": .233,
           "calvert-md": .249, "caroline-md": .266, "carroll-md": .235, "cecil-md": .220, "charles-md": .262,
           "dorchester-md": .210, "frederick-md": .308, "garrett-md": .442, "harford-md": .220, "howard-md": .205,
           "kent-md": .193, "montgomery-md": .210, "prince-georges-md": .230, "queen-annes-md": .252,
           "st-marys-md": .259, "somerset-md": .405, "talbot-md": .184, "washington-md": .291, "wicomico-md": .324,
           "worcester-md": .461}


def taxable_2026(v21, v24, cap, since):
    """Estimated county taxable assessment for tax year 2026-27 of a Group 3 homestead owner. The open data has
    no tax roll figures, so this replays the last cycle: the January 2024 increase phased in a third a year
    (2024-25, 2025-26, 2026-27), with the homestead credit holding the taxable value to the county's cap a year.
    Assumes the taxable value had caught up with the full value by 2023-24 (true for most owners: the cycle before
    rose about 8%, under most caps), or starts the cap in the year the owner qualified."""
    if not v21 or v21 <= 0 or v24 <= v21:
        return v24
    taxable = None
    for k, year in ((1, 2024), (2, 2025), (3, 2026)):
        phased = v21 + (v24 - v21) * k / 3
        if taxable is None:
            taxable = phased if since >= year else min(phased, v21 * (1 + cap))
        else:
            taxable = phased if since >= year else min(phased, taxable * (1 + cap))
    return round(taxable, -2)


def home_taxable(r, slug, v24, cap):
    """The county assessment a Group 3 homestead owner is taxed on now (tax year 2026-27), estimated: see
    taxable_2026. v24 is the January 2024 value (the current one until SDAT loads the 2027 values, the base value
    after). The January 2021 value is in the file only while its base cycle is 2021."""
    since = int((r.get(F["homdate"]) or "0")[:4] or 0)
    base = data.num(r.get(F["base_land"])) + data.num(r.get(F["base_impr"]))
    v21 = base if (r.get(F["base_assd"]) or "")[:4] == "2021" and base else v24 / (1 + G3_2024[slug])
    return taxable_2026(v21, v24, cap, since)


def neighborhood(r):
    """District, then a map area about 1.5 km across, then the subdivision where SDAT records one (otherwise a
    map cell about 500 m across). Some counties file whole districts under one catch-all subdivision code, so the
    map area keeps even those comparisons local. The wider match (nbhd_wide=NBHD_WIDE) is the 1.5 km area."""
    district, subd = (r.get(F["district"]) or "00").zfill(2)[:2], (r.get(F["subd"]) or "").strip()
    nums = re.findall(r"-?\d+\.\d+", r.get(F["latlon"]) or "")
    if len(nums) >= 2:
        a, b = float(nums[0]), float(nums[1])
        lat, lon = (a, b) if a > 0 else (b, a)
        area = f"{int(lat / 0.0135):04d}{int(-lon / 0.0175):04d}"
        fine = f"G{int(lat / 0.0045):05d}{int(-lon / 0.0058):05d}"
    else:
        area, fine = "XXXXXXXX", "X"
    return district + area + (f"S{subd}" if subd and subd.strip("0") else fine)


NBHD_WIDE = 10  # district + the 1.5 km map area


def load_maryland():
    import config as C
    homes = collections.defaultdict(list)
    sales = collections.defaultdict(dict)
    g3_values = collections.defaultdict(dict)
    g3_dates = collections.Counter()
    county_dates = collections.defaultdict(collections.Counter)
    styles = collections.Counter()
    for r in rows():
        slug = SLUGS.get(r.get(F["county"]) or "")
        if not slug or slug in HOLD:
            continue
        acct = r[F["acct"]]
        value = data.num(r.get(F["land"])) + data.num(r.get(F["impr"]))
        assd = (r.get(F["assd"]) or "").strip()
        g3 = assd in GROUP_NOW
        # The value before this reassessment: the same as the current one until SDAT loads Group 3's 2027 values.
        old = (data.num(r.get(F["base_land"])) + data.num(r.get(F["base_impr"]))) if assd == "2027.01" else value
        if g3:
            g3_dates[assd] += 1
            county_dates[slug][assd] += 1
        styles[(r.get(F["lu"]), (r.get(F["style"]) or "")[:40])] += 1
        s = sale(r)
        if s:
            sales[slug][acct] = s
        if g3 and old:
            g3_values[slug][acct] = old
        homestead = (r.get(F["hom"]) or "").strip().upper() == "A"
        taxable = home_taxable(r, slug, old, C.COUNTIES[slug]["md_cap"]) if homestead and g3 else old
        city = (r.get(F["city"]) or "").strip() or (r.get(F["mdpcity"]) or "").strip()
        homes[slug].append((acct, address(r), city, neighborhood(r), data.num(r.get(F["sqft"])),
                            data.num(r.get(F["year"])), value, style_class(r), 1 if homestead else 0,
                            "g3" if g3 else (f"a{assd[:4]}" if assd[:4].isdigit() else ""), s, taxable, old))
    print("  top styles: " + "; ".join(f"{k} {n:,}" for k, n in styles.most_common(40)))
    print(f"  Group 3 date assessed: {dict(g3_dates)}")
    # Statewide monthly index
    all_sales = {(k, a): v for k, d in sales.items() for a, v in d.items()}
    all_values = {(k, a): v for k, d in g3_values.items() for a, v in d.items()}
    statewide = time_index(all_sales, all_values)
    print(f"  statewide index: {len(statewide)} months: " + ", ".join(f"{m} {f:.3f}" for m, f in sorted(statewide.items())))
    for slug, recs in sorted(homes.items()):
        # One statewide index for every county: a county's own index leans on its newest, partly recorded months
        # (the value date is past the end of the data), which shifted whole counties by 3-7% in testing.
        index = statewide
        year = 2027 if county_dates[slug]["2027.01"] > county_dates[slug]["2024.01"] else 2024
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
