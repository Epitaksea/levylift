import sys, csv, sqlite3
sys.path.insert(0, "/home/claude/repo/levylift")
import app
part, parts = int(sys.argv[1]), int(sys.argv[2])
FULL = ["CLEVELAND HEIGHTS", "EUCLID", "GARFIELD HEIGHTS", "WARRENSVILLE HEIGHTS", "ROCKY RIVER", "WESTLAKE",
        "FAIRVIEW PARK", "LAKEWOOD", "MAPLE HEIGHTS", "SHAKER HEIGHTS", "SOUTH EUCLID", "PARMA", "BEDFORD",
        "NEW ALBANY", "TALLMADGE", "CUYAHOGA FALLS", "STOW", "HUDSON", "BARBERTON", "NORTH OLMSTED", "STRONGSVILLE"]
SAMPLE = ["CLEVELAND", "AKRON", "CANTON", "COLUMBUS"]
db = sqlite3.connect('/home/claude/work/new/levylift.db')
q = ",".join("?" * len(FULL)); q2 = ",".join("?" * len(SAMPLE))
ids = db.execute(f"select id, county, city from homes where county in ('cuyahoga-oh','summit-oh','franklin-oh','stark-oh') "
                 f"and (upper(city) in ({q}) or (upper(city) in ({q2}) and abs(random()) % 5 = 0)) order by id", FULL + SAMPLE).fetchall()
if part == 0: print(len(ids), "homes", flush=True)
w = csv.writer(open(f"/home/claude/work/zip/full{part}.csv", "w"))
for i, (pid, county, city) in enumerate(ids):
    if i % parts != part: continue
    try:
        a = app.analyze(pid, {})
        if not a: continue
        t = app.tier(a)
        lo = hi = ""
        if t in ("strong", "possible"):
            lo, hi = a.get("low") or "", a.get("high") or ""
        w.writerow([pid, county, city, a["status"], t or "", round(a.get("pct") or 0, 3), a["subject"]["value"], lo, hi])
    except Exception as e:
        w.writerow([pid, county, city, "error", "", "", "", "", ""])
