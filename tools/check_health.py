"""After tracking events.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/home/cuyahoga-oh-02103008", "check_completed", "Google event: check completed"),
    ("/home/cuyahoga-oh-02103008", "strong_case", "Google event: strong case"),
    ("/home/cuyahoga-oh-02103008", "CheckCompleted", "Meta event: check completed (needs META_PIXEL_ID)"),
    ("/home/cuyahoga-oh-02103008", "StrongCase", "Meta event: strong case (needs META_PIXEL_ID)"),
    ("/static/app.js", "begin_checkout", "click events to Google"),
    ("/", "within 60 days of the board", "homepage"),
    ("/healthz", "email_sending", "healthz ok"),
]
for p, want, name in checks:
    t = time.time()
    try:
        code, h, url = get(p)
        lines.append(f"{name}: {code} found={want in h} {time.time()-t:4.1f}s {url if 'check' in p else ''}")
    except urllib.error.HTTPError as e:
        lines.append(f"{name}: HTTP {e.code}")
    except Exception as e:
        lines.append(f"{name}: {type(e).__name__} {e}")
    print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
