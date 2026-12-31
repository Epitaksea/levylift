"""After the Maryland launch.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(600)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/home/cuyahoga-oh-30317054", "You could save", "Ohio strong result still renders"),
    ("/home/franklin-oh-273-000080-00", "living area", "Franklin result page renders"),
    ("/maryland", "How to appeal your new Maryland assessment", "Maryland state page"),
    ("/montgomery-county-maryland", "45 days of the date on your notice", "Montgomery guide"),
    ("/baltimore-city-maryland", "Baltimore City", "Baltimore City guide"),
    ("/home/anne-arundel-md-020100007167500", "Enter your new value", "MD stale result asks for the new value"),
    ("/home/anne-arundel-md-020171190084134?value=1396872", "over 3 years", "MD result with a new value shows 3-year savings"),
    ("/home/anne-arundel-md-020266408920800", "Not your reassessment year", "MD home outside Group 3"),
    ("/check?q=5257+Ferry+Branch+Ln%2C+Lothian%2C+MD", "Ferry Branch", "MD address search"),
    ("/sitemap.xml", "montgomery-county-maryland", "sitemap lists Maryland"),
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
