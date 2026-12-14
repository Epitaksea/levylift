"""After the county-record question.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/home/cook-il-06081150300000", "is the county's record of your home right", "question shows on a result"),
    ("/home/cook-il-06081150300000?sqft=1553", "You entered 1,553 sq ft", "smaller size re-checks"),
    ("/home/cook-il-06081150300000?sqft=1553", "Your size correction", "smaller size: packet lists proof"),
    ("/home/cook-il-13082020500000?sqft=1400", "Don't file on this one", "bigger size says don't file"),
    ("/check?q=5859+Bryn+Mawr+Ave%2C+Chicago", "Bryn Mawr", "direction fix still works"),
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
