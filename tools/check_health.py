"""After the SEO report and page refresh.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/reports/ohio-home-values-2026", "1 in 15", "report page"),
    ("/reports/ohio-home-values-2026", "Garfield Heights", "report table"),
    ("/cuyahoga-county-ohio", "Cuyahoga County Board of Revision 2027: deadline", "county title"),
    ("/cuyahoga-county-ohio", "FAQPage", "county FAQ data"),
    ("/cuyahoga-county-ohio/garfield-heights", "are valued at least 10% above recent sales", "city page stat"),
    ("/sitemap.xml", "ohio-home-values-2026", "sitemap"),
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
