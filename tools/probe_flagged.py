"""Real Ohio addresses for testing, grouped by the result they show today. Output: probe/flagged.txt"""
import os, random, sys
sys.path.insert(0, "levylift")
os.makedirs("probe", exist_ok=True)
import data
data.download()
import engine
c = data.connect()
out = open("probe/flagged.txt", "w")
want = {"flag": 3, "borderline": 1, "ok": 1, "own": 1}
for county in ("hamilton-oh", "cuyahoga-oh", "franklin-oh", "summit-oh", "delaware-oh", "fairfield-oh"):
    ids = [r["id"] for r in c.execute("select id from homes where county=?", (county,))]
    random.seed(11)
    random.shuffle(ids)
    got = {k: 0 for k in want}
    for pid in ids[:700]:
        try:
            a = engine.analyze(pid)
        except Exception:
            continue
        if not a:
            continue
        st = a["status"]
        key = ("own" if a.get("basis") == "own_sale" and st == "flag" else "flag" if st == "flag" else
               "borderline" if st == "borderline" else "ok" if st == "ok" else None)
        if key and got[key] < want[key]:
            got[key] += 1
            sv = a.get("savings")
            out.write(f"{county}\t{key}\t{a['label']}\tstatus={st}\tsavings={sv}\n")
            out.flush()
        if got == want:
            break
out.close()
print(open("probe/flagged.txt").read())
