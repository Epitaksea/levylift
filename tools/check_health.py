"""After the homepage packet showcase.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(600)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/", "Everything in your $79 packet", "homepage packet section"),
    ("/static/sample/form.pdf", "%PDF", "sample form PDF"),
    ("/static/sample/evidence.jpg", "JFIF", "sample page image"),
    ("/static/app.js", "inside-stage", "animation script"),
    ("/static/style.css", "inside-stage", "animation styles"),
    ("/home/cuyahoga-oh-30317054", "You could save", "Ohio strong result still renders"),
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
