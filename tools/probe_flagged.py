"""Find a few real Ohio homes that currently flag, for a test purchase. Output: probe/flagged.txt"""
import os, random, sys
sys.path.insert(0, "levylift")
os.makedirs("probe", exist_ok=True)
import data
data.download()
import engine
c = data.connect()
out = open("probe/flagged.txt", "w")
for county, want in (("cuyahoga-oh", 4), ("franklin-oh", 2), ("hamilton-oh", 3)):
    ids = [r["id"] for r in c.execute("select id from homes where county=? and sale_price is null", (county,))]
    random.seed(7)
    random.shuffle(ids)
    found = 0
    for pid in ids[:400]:
        try:
            a = engine.analyze(pid)
        except Exception as e:
            continue
        if a and a["status"] == "flag":
            out.write(f"{county}: {a['label']} -> /home/{pid} savings={a.get('savings')}\n")
            found += 1
            if found >= want:
                break
out.close()
print(open("probe/flagged.txt").read())
