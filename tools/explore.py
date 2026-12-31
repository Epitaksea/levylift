"""Look inside candidate states' free property data. Runs on the GitHub runner. Output: probe/explore.txt"""
import json, os, urllib.request, urllib.parse, traceback

os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
MD = "https://opendata.maryland.gov/resource/ed4q-f8tm.json"
F = {
    "lu": "land_use_code_mdp_field_lu_desclu_sdat_field_50",
    "conv": "sales_segment_1_how_conveyed_ind_mdp_field_convey1_sdat_field_87",
    "tdate": "sales_segment_1_transfer_date_yyyy_mm_dd_mdp_field_tradate_sdat_field_89",
    "price": "sales_segment_1_consideration_mdp_field_considr1_sdat_field_90",
    "assd": "current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169",
    "type": "additional_c_a_m_a_data_dwelling_type_mdp_field_strubldg_sdat_field_265",
    "style": "additional_c_a_m_a_data_building_style_code_and_description_mdp_field_strustyl_descstyl_sdat_field_264",
    "sqft": "c_a_m_a_system_data_structure_area_sq_ft_mdp_field_sqftstrc_sdat_field_241",
    "cnty": "county_name_mdp_field_cntyname",
    "ooi": "record_key_owner_occupancy_code_mdp_field_ooi_sdat_field_6",
    "hom": "homestead_qualification_code_mdp_field_homqlcod_sdat_field_259",
    "cyc": "assessment_cycle_year_sdat_field_399",
    "subd": "subdivision_code_mdp_field_subdivsn_sdat_field_37",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def q(params):
    return json.loads(get(MD + "?" + urllib.parse.urlencode(params)))


def section(title, fn):
    out.write(f"\n===== {title}\n")
    try:
        fn()
    except Exception:
        out.write(traceback.format_exc()[-1500:] + "\n")
    out.flush()


def group(field, where=None, limit=60):
    p = {"$select": f"{field} as k, count(*) as n", "$group": field, "$order": "n desc", "$limit": limit}
    if where:
        p["$where"] = where
    for r in q(p):
        out.write(f"  {r.get('k')!r}: {r.get('n')}\n")


RES = f"{F['lu']} = 'Residential (R)'"
section("land use", lambda: group(F["lu"]))
section("how conveyed (segment 1), residential", lambda: group(F["conv"], RES))
section("current cycle date assessed, residential", lambda: group(F["assd"], RES, 20))
section("assessment cycle year, residential", lambda: group(F["cyc"], RES, 20))
section("dwelling type, residential", lambda: group(F["type"], RES, 40))
section("building style, residential", lambda: group(F["style"], RES, 40))
section("owner occupancy, residential", lambda: group(F["ooi"], RES, 10))
section("homestead code, residential", lambda: group(F["hom"], RES, 10))
section("group 3 by county", lambda: group(F["cnty"], f"{RES} and {F['assd']} = '2024.01'", 30))
section("residential sqft>0 count", lambda: out.write(json.dumps(q({"$select": "count(*)", "$where": f"{RES} and {F['sqft']} > 0"})) + "\n"))
section("arm's-length sales by month (2024+)", lambda: group(f"substring({F['tdate']}, 1, 7)",
        f"{RES} and {F['tdate']} >= '2024.01.01' and {F['conv']} like 'Arms length improved%'", 40))
section("sample group 3 row", lambda: out.write(json.dumps(q({"$where": f"{RES} and {F['assd']} = '2024.01' and {F['sqft']} > 0", "$limit": 1}), indent=1)[:6000] + "\n"))
section("open data portal update date sample", lambda: group("date_of_most_recent_open_data_portal_record_update", None, 10))
out.close()
