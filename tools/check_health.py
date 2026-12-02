"""Live site status: /healthz, the home page, and how long each takes. Output: probe/health.txt"""
import os, time, urllib.error, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
for path in ("/healthz", "/", "/admin?token=wrong", "/healthz"):
    t = time.time()
    try:
        with urllib.request.urlopen("https://levylift.com" + path, timeout=90) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        code = f"{type(e).__name__}: {e}"
    lines.append(f"{path} -> {code} in {time.time() - t:.1f}s")
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
