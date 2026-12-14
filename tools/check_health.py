"""After Cook condition packets.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/home/cook-il-06081150300000", "Get my condition packet", "Cook fair result offers the condition packet"),
    ("/home/cook-il-06081150300000", "Only big repairs could make a case here", "Cook headline matches the sales"),
    ("/home/cook-il-28314010490000", "Does your home need big repairs", "Cook 'about right' headline"),
    ("/home/summit-oh-5604270", "Get my condition packet", "Ohio fair result still sells"),
    ("/home/cook-il-06081150300000?probs=1", "An appeal makes sense", "Cook 'Yes, problems' answer"),
    ("/home/cook-il-06081150300000", "is the county's record of your home right", "record question still shows"),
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
