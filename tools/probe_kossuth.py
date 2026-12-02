"""Why didn't '734 Kossuth Ct, Cincinnati' match? Output: probe/kossuth.txt"""
import os, sys
sys.path.insert(0, "levylift")
os.makedirs("probe", exist_ok=True)
import data
data.download()
c = data.connect()
out = open("probe/kossuth.txt", "w")
for r in c.execute("select id, address, city, county, sqft, value from homes where addr_n like '%KOSSUTH%' limit 40"):
    out.write(f"{dict(r)}\n")
out.write("\nHamilton cities:\n")
for r in c.execute("select city, count(*) n from homes where county='hamilton-oh' group by city order by n desc limit 30"):
    out.write(f"{r['city']}: {r['n']}\n")
out.write("\nDistinct cities per county (count):\n")
for r in c.execute("select county, count(distinct city) n from homes group by county"):
    out.write(f"{r['county']}: {r['n']}\n")
import engine
for q in ("734 Kossuth Ct, Cincinnati, OH 45203", "734 Kossuth", "734 KOSSUTH CT"):
    out.write(f"\nfind({q!r}) -> {[(m['id'], m['address'], m['city']) for m in engine.find(q)]}\n")
out.close()
print(open("probe/kossuth.txt").read())
