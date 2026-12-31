"""Look inside candidate states' free property data. Runs on the GitHub runner. Output: probe/explore.txt"""
import json, os, urllib.request, urllib.parse, traceback

os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
F = ["account_id_mdp_field_acctid", "current_cycle_data_land_value_mdp_field_names_nfmlndvl_curlndvl_and_sallndvl_sdat_field_164",
     "current_cycle_data_improvements_value_mdp_field_names_nfmimpvl_curimpvl_and_salimpvl_sdat_field_165",
     "current_assessment_year_total_phase_in_value_sdat_field_171", "current_assessment_year_total_assessment_sdat_field_172",
     "prior_assessment_year_total_assessment_sdat_field_161",
     "tax_roll_values_tax_year_as_of_july_1_sdat_field_246", "tax_roll_values_county_assessment_sdat_field_247",
     "tax_roll_values_state_assessment_sdat_field_248", "tax_roll_values_state_assessment_credit_sdat_field_250",
     "tax_roll_values_county_assessment_credit_sdat_field_251", "homestead_qualification_code_mdp_field_homqlcod_sdat_field_259",
     "homestead_qualification_date_mdp_field_homqldat_sdat_field_260", "mappable_latitude_and_longitude",
     "subdivision_code_mdp_field_subdivsn_sdat_field_37", "base_cycle_data_land_value_sdat_field_154",
     "base_cycle_data_improvements_value_sdat_field_155", "base_cycle_data_date_assessed_yyyy_mm_sdat_field_158",
     "prior_assessment_year_3_total_assessment_sdat_field_181", "prior_assessment_year_circuit_breaker_assessment_sdat_field_163",
     "sales_segment_1_transfer_date_yyyy_mm_dd_mdp_field_tradate_sdat_field_89"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def q(params):
    return json.loads(get("https://opendata.maryland.gov/resource/ed4q-f8tm.json?" + urllib.parse.urlencode(params)))


try:
    for where in ["county_name_mdp_field_cntyname='Montgomery' and homestead_qualification_code_mdp_field_homqlcod_sdat_field_259='A' and current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169='2024.01'",
                  "county_name_mdp_field_cntyname='Baltimore City' and current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169='2024.01' and land_use_code_mdp_field_lu_desclu_sdat_field_50='Residential (R)'"]:
        for r in q({"$select": ",".join(F), "$where": where, "$limit": 12}):
            print({k.split("_sdat")[0].split("_mdp")[0][-30:]: v for k, v in r.items() if "181" in k or "161" in k or "164" in k or "165" in k or "158" in k or "_89" in k or "171" in k}, file=out)
        print("---", file=out)
    print(q({"$select": "count(*)", "$where": "prior_assessment_year_3_total_assessment_sdat_field_181 > 0 and current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169='2024.01'"}), file=out)
    print(q({"$select": "count(*)", "$where": "mappable_latitude_and_longitude is null and land_use_code_mdp_field_lu_desclu_sdat_field_50 in('Residential (R)','Town House (TH)')"}), file=out)
    print(q({"$select": "tax_roll_values_tax_year_as_of_july_1_sdat_field_246, count(*)", "$group": "tax_roll_values_tax_year_as_of_july_1_sdat_field_246"}), file=out)
except Exception:
    traceback.print_exc(file=out)
out.flush()
