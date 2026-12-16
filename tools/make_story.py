"""Aggregate tools/story_run.py's per-home results (CSV, kept out of the repo) into levylift/story.json: per-city
shares only, no addresses. Run: python3 tools/make_story.py /path/to/full*.csv"""
import csv, collections, json, statistics, sys
SAMPLED = {"CLEVELAND", "AKRON", "CANTON", "COLUMBUS"}  # 1 in 5 homes checked; every home elsewhere
by = collections.defaultdict(list)
for f in sys.argv[1:]:
    for pid, county, city, status, tier, pct, value, lo, hi in csv.reader(open(f)):
        if status not in ("unavailable", "error", ""):
            by[(county, city.title())].append((tier, float(pct or 0), float(value or 0), float(hi or 0)))
cities = []
for (county, city), v in by.items():
    if len(v) < 300:
        continue
    strong = [x for x in v if x[0] == "strong"]
    possible = [x for x in v if x[0] == "possible"]
    cities.append({"city": city, "county": county, "checked": len(v), "sampled": city.upper() in SAMPLED,
                   "strong": round(len(strong) / len(v), 4), "flagged": round((len(strong) + len(possible)) / len(v), 4),
                   "gap": round(statistics.median(x[1] for x in strong), 3) if strong else None,
                   "save": round(statistics.median(x[3] for x in strong if x[3]), -1) if strong else None,
                   "value": round(statistics.median(x[2] for x in v), -2)})
cities.sort(key=lambda d: -d["strong"])
allv = [x for v in by.values() for x in v]
json.dump({"updated": "December 2026", "value_year": 2026, "checked": len(allv), "cities": cities},
          open("levylift/story.json", "w"), indent=1)
print(len(cities), "cities,", len(allv), "homes")
