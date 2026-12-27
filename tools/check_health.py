"""After SEO round 2.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/ohio", "How to appeal property taxes in Ohio (2027 guide)", "Ohio guide title"),
    ("/ohio", "The process, step by step", "Ohio guide body"),
    ("/cuyahoga-county-ohio/garfield-heights", "Garfield Heights property tax appeal 2027 (Cuyahoga County, OH)", "city title"),
    ("/cuyahoga-county-ohio", "Cuyahoga County Board of Revision 2027: deadline and how to appeal", "county title"),
    ("/guides/how-to-fill-out-dte-1", "Ohio DTE 1 form (2027)", "DTE 1 guide title"),
    ("/sitemap.xml", "<lastmod>", "sitemap dates"),
    ("/", "\"Organization\"", "organization data"),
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
