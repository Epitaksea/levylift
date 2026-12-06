"""Time the main live pages, then check the condition packet is live. Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first
paths = ["/", "/healthz", "/home/hamilton-oh-0370002050400"]


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=90) as r:
        return r.status, r.read().decode()


for rnd in range(3):
    for p in paths:
        t = time.time()
        try:
            code, _ = get(p)
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            code = type(e).__name__
        lines.append(f"{time.strftime('%H:%M:%S')} {code} {time.time()-t:5.1f}s {p}")
        print(lines[-1], flush=True)
    time.sleep(60)
checks = [("/home/franklin-oh-010-003706-00", "Enter your 2026 value", "franklin: asks for the 2026 value"),
          ("/home/franklin-oh-010-003706-00", "2025 market value", "franklin: labeled 2025"),
          ("/home/franklin-oh-010-003706-00?value=600000", "Get my", "franklin: buy box after entering a value"),
          ("/api/suggest?q=618+Rock+Mill", "Lancaster", "fairfield: city names"),
          ("/api/suggest?q=4571+Northampton", "Cuyahoga Falls", "summit: full city name"),
          ("/home/cuyahoga-oh-78503175", "Enter your 2026 value", "cuyahoga: no 2025 prompt (want False)")]
for p, want, name in checks:
    try:
        code, h = get(p)
        lines.append(f"{name}: {code} {want in h}")
    except Exception as e:
        lines.append(f"{name}: {e}")
    print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
