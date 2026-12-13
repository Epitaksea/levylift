"""After the address-direction fix.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/check?q=5859+Bryn+Mawr+Ave%2C+Chicago", "Bryn Mawr", "Chicago address without W finds the home"),
    ("/api/suggest?q=5859+Bryn+Mawr", "5859 W Bryn Mawr Ave", "autocomplete without W"),
    ("/check?q=2821+Bailey+Rd%2C+Cuyahoga+Falls", "Bailey", "Ohio address without W finds the home"),
    ("/check?q=2821+W+Bailey+Rd%2C+Cuyahoga+Falls", "Bailey", "Ohio address as listed still works"),
    ("/", "See if your home is overtaxed", "homepage"),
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
