"""Time the main live pages a few times. Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first
paths = ["/", "/healthz", "/home/hamilton-oh-0370002050400"]
for rnd in range(3):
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
    time.sleep(60)
for p in ["/guides", "/guides/how-to-fill-out-dte-1", "/fairfield-county-ohio", "/franklin-county-ohio", "/sitemap.xml"]:
    try:
        r = urllib.request.urlopen("https://levylift.com" + p, timeout=90)
        h = r.read().decode()
        lines.append(f"{p}: {r.status}, canonical {'rel=\"canonical\"' in h}, guides linked {'/guides/' in h}")
    except urllib.error.HTTPError as e:
        lines.append(f"{p}: HTTP {e.code}")
    except Exception as e:
        lines.append(f"{p}: {e}")
    print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
