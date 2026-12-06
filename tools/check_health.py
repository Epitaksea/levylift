"""After the overnight Ohio expansion: the three new counties are live, and the existing pages still work.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/stark-county-ohio", "Stark County", "Stark guide page"),
    ("/lorain-county-ohio", "Lorain County", "Lorain guide page"),
    ("/greene-county-ohio", "Greene County", "Greene guide page"),
    ("/check?" + urllib.parse.urlencode({"q": "9010 Lost Trail Ave NE, Canton, OH"}), "Lost Trail", "search finds a Stark home"),
    ("/home/stark-oh-2100227", "Lost Trail", "Stark result page"),
    ("/home/lorain-oh-11-00-086-000-020", "Durkee", "Lorain result page"),
    ("/home/greene-oh-B42000100130016000", "Enter your 2026 value", "Greene asks for the 2026 value"),
    ("/home/hamilton-oh-0370002050400", "Hamilton", "existing Hamilton page still works"),
    ("/cuyahoga-county-ohio/euclid", "Euclid", "existing city page still works"),
    ("/healthz", "email_sending", "healthz ok"),
    ("/sitemap.xml", "stark-county-ohio", "sitemap lists the new counties"),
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
