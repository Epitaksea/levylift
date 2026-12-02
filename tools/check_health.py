"""Poll the live site for ~12 minutes and record status over time. Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
for i in range(24):
    t = time.time()
    try:
        with urllib.request.urlopen("https://levylift.com/healthz", timeout=60) as r:
            code, body = r.status, r.read().decode()[:200]
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read().decode("utf-8", "replace")[:80].replace("\n", " ")
    except Exception as e:
        code, body = type(e).__name__, str(e)[:80]
    lines.append(f"{time.strftime('%H:%M:%S')} {code} {time.time()-t:.1f}s {body}")
    print(lines[-1], flush=True)
    if code == 200 and "stripe_mode" in body:
        break
    time.sleep(30)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
