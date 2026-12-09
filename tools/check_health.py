"""After the city refund fix: city pages use the full refund sentence.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/", "See if your home is overtaxed", "new homepage headline"),
    ("/static/style.css", "center the hero copy", "phone centering CSS"),
    ("/", "No cut of your savings", "new price heading"),
    ("/", "you keep $721", "price example uses $79"),
    ("/", "Ohio filing deadline: March", "filing banner"),
    ("/", "Illinois</a>, <a", "state list with commas"),
    ("/home/summit-oh-5101535", "refund what you paid", "refund wording"),
    ("/home/summit-oh-5101535", "Get my packet for $79", "Ohio price $79"),
    ("/home/cook-il-13061140380000", "Full refund if you don't win", "Cook refund badge"),
    ("/llms.txt", "refunds what the homeowner paid", "llms.txt refund wording"),
    ("/summit-county-ohio/akron", "If we recommend not filing, or you file", "city page refund sentence"),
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
