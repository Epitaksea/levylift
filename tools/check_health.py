"""After the Cook County merge: Cook pages work, and Ohio still works (after the Illinois page fix).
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
    ("/home/cook-il-13061140380000", "Full refund if you don't win", "Cook refund badge"),
    ("/home/summit-oh-5101535", "Get my packet for $79", "Ohio price $79"),
    ("/sitemap.xml", "cook-county-illinois", "sitemap lists Cook"),
    ("/llms.txt", "Cook County", "llms.txt lists Cook"),
    ("/llms.txt", "$79", "llms.txt price"),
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
