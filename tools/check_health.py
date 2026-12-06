"""Time address searches on the live site (no deploy wait). Output: probe/health.txt"""
import os, time, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
qs = ["9010 Lost Trail Ave NE, Canton, OH", "419 Metcalf Rd, Elyria, OH", "1453 Corry St, Yellow Springs, OH",
      "123 Main St, Akron, OH", "500 Euclid Ave, Cleveland, OH"]
for rnd in range(2):
    for q in qs:
        t = time.time()
        try:
            with urllib.request.urlopen("https://levylift.com/check?" + urllib.parse.urlencode({"q": q}), timeout=120) as r:
                code, url = r.status, r.geturl()
        except Exception as e:
            code, url = type(e).__name__, str(e)[:80]
        lines.append(f"{rnd} {code} {time.time()-t:5.1f}s {q} -> {url}")
        print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
