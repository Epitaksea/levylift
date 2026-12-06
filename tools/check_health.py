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
checks = [("/privacy", "areas to add next", "privacy note live"),
          ("/healthz", "email_sending", "healthz ok")]
try:  # a search we can't match should come back as not found (and be saved + emailed)
    get("/check?q=1+Probe+Test+Ln%2C+Nowhere%2C+OH+45999&utm_source=probe")
except urllib.error.HTTPError as e:
    lines.append(f"miss search: {e.code} (404 expected)")
for p, want, name in checks:
    try:
        code, h = get(p)
        lines.append(f"{name}: {code} {want in h}")
    except Exception as e:
        lines.append(f"{name}: {e}")
    print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
