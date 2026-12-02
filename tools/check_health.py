"""Time the main live pages a few times. Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
paths = ["/", "/healthz", "/ohio", "/api/suggest?q=6501+Windward", "/home/hamilton-oh-0370002050400",
         "/home/cuyahoga-oh-13812015", "/check?q=6501+Windward"]
for rnd in range(8):
    for p in paths:
        t = time.time()
        try:
            with urllib.request.urlopen("https://levylift.com" + p, timeout=90) as r:
                code = r.status; r.read()
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            code = type(e).__name__
        lines.append(f"{time.strftime('%H:%M:%S')} {code} {time.time()-t:5.1f}s {p}")
        print(lines[-1], flush=True)
    time.sleep(75)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
