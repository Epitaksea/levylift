"""Wait for the live site's /healthz and print it. Output: probe/health.txt"""
import os, time, urllib.request
os.makedirs("probe", exist_ok=True)
out = "unreachable"
for _ in range(15):
    try:
        with urllib.request.urlopen("https://levylift.com/healthz", timeout=30) as r:
            out = f"HTTP {r.status} {r.read().decode()}"
            break
    except Exception as e:
        out = f"{type(e).__name__}: {e}"
        time.sleep(40)
open("probe/health.txt", "w").write(out + "\n")
print(out)
