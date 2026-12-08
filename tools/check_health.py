"""After the Cook County merge: Cook pages work, and Ohio still works (rerun after the data deploy).
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/cook-county-illinois", "How to appeal your Cook County", "Cook guide"),
    ("/illinois", "Cook County", "Illinois page"),
    ("/home/cook-il-13061140380000", "Peterson", "Cook result page"),
    ("/home/cook-il-13061140380000", "No refund if you file and the board turns you down", "Cook refund rule"),
    ("/sitemap.xml", "cook-county-illinois", "sitemap lists Cook"),
    ("/llms.txt", "Cook County", "llms.txt lists Cook"),
    ("/terms", "doesn't apply in Illinois", "terms updated"),
    ("/", "Ohio", "home page still leads with Ohio"),
    ("/home/stark-oh-2100227", "Lost Trail", "existing Ohio result page still works"),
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
