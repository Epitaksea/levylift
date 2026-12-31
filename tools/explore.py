"""NYC class 1: how far the cap holds taxable value below 6% of market value. A lower market value only cuts the
bill once 6% of it drops below the capped value. Output: probe/explore.txt"""
import json, os, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0"}
def q(ds, soql):
    u = f"https://data.cityofnewyork.us/resource/{ds}.json?" + urllib.parse.urlencode({"$query": soql})
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600) as r:
        return json.loads(r.read())
def p(*a):
    print(*a, file=out, flush=True)
D = "8y4t-faws"
try:
    p("years/periods:", q(D, "SELECT year, period, count(*) GROUP BY year, period ORDER BY year, period"))
except Exception as e:
    p("err", e)
base = "curtaxclass = '1' AND year = '2027' AND curmkttot > 50000 AND curacttot > 0 AND bldg_class in ('A0','A1','A2','A3','A4','A5','A6','A7','A8','A9','B1','B2','B3','B9','S0','S1','S2','S3','S9')"
try:
    p("periods for 2027:", q(D, f"SELECT period, count(*) WHERE {base} GROUP BY period"))
except Exception as e:
    p("err", e)
for per in ("1", "3"):
    try:
        tot = q(D, f"SELECT count(*) AS n WHERE {base} AND period = '{per}'")[0]["n"]
        p(f"== period {per}: class 1 homes", tot)
        for r in (0.99, 0.95, 0.90, 0.85, 0.80, 0.70):
            n = q(D, f"SELECT count(*) AS n WHERE {base} AND period = '{per}' AND curtrntot >= {r} * curacttot")[0]["n"]
            p(f"  taxable AV at least {r:.0%} of 6% x market (needs a cut under {1-r:.0%}): {n} ({int(n)/max(1,int(tot)):.1%})")
        p("  by borough (>=90%):", q(D, f"SELECT boro, count(*) WHERE {base} AND period = '{per}' AND curtrntot >= 0.9 * curacttot GROUP BY boro ORDER BY boro"))
        p("  by borough (all):", q(D, f"SELECT boro, count(*) WHERE {base} AND period = '{per}' GROUP BY boro ORDER BY boro"))
    except Exception as e:
        p("err", per, e)
try:
    p("== recent sales, class 1 homes:", q("usep-8jbt", "SELECT borough, count(*) WHERE tax_class_at_time_of_sale = '1' AND sale_price > 10000 GROUP BY borough ORDER BY borough"))
    p("sales date range:", q("usep-8jbt", "SELECT min(sale_date), max(sale_date)"))
    p("annualized years:", q("w2pb-icbu", "SELECT date_extract_y(sale_date) AS y, count(*) WHERE tax_class_at_time_of_sale = '1' GROUP BY y ORDER BY y"))
except Exception as e:
    p("err sales", e)
out.close()
