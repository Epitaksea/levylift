"""Wait for the new /healthz (the one with the setup checklist) on the live site and print it.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
out = "unreachable"
for _ in range(20):
    try:
        with urllib.request.urlopen("https://levylift.com/healthz", timeout=30) as r:
            out = f"HTTP {r.status} {r.read().decode()}"
    except urllib.error.HTTPError as e:
        out = f"HTTP {e.code} {e.read().decode()}"
    except Exception as e:
        out = f"{type(e).__name__}: {e}"
    if "demo" in out:
        break
    time.sleep(45)
open("probe/health.txt", "w").write(out + "\n")
print(out)
