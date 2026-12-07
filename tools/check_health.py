"""After the value-up merge: the four new county pages are live, and existing pages still work.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(), r.geturl()


checks = [
    ("/summit-county-ohio/why-did-my-value-go-up", "Why did my", "Summit value-up page"),
    ("/franklin-county-ohio/why-did-my-value-go-up", "Why did my", "Franklin value-up page"),
    ("/hamilton-county-ohio/why-did-my-value-go-up", "Why did my", "Hamilton value-up page"),
    ("/greene-county-ohio/why-did-my-value-go-up", "Why did my", "Greene value-up page"),
    ("/summit-county-ohio", "why-did-my-value-go-up", "Summit guide links to it"),
    ("/sitemap.xml", "franklin-county-ohio/why-did-my-value-go-up", "sitemap lists the new pages"),
    ("/cuyahoga-county-ohio/euclid", "Euclid", "existing city page still works"),
    ("/home/stark-oh-2100227", "Lost Trail", "existing Stark result page still works"),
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
