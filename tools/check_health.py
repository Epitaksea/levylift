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
checks = [("/home/franklin-oh-570-225789-00?cond=dated&probs=1", "Get my condition packet", "fair home, big problems: offer"),
          ("/home/franklin-oh-010-127164-00?cond=average&probs=1", "Get my condition packet", "borderline, big problems: offer"),
          ("/home/franklin-oh-200-001402-00?cond=dated&probs=1", "Probably not enough to win", "far below sales: honest no"),
          ("/home/franklin-oh-570-225789-00?cond=dated&probs=0", "Dated finishes alone", "dated only: no offer"),
          ("/terms", "condition packet", "terms cover condition packets")]
for p, want, name in checks:
    try:
        code, h = get(p)
        lines.append(f"{name}: {code} {want in h}")
    except Exception as e:
        lines.append(f"{name}: {e}")
    print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
