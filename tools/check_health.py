"""After adding five Ohio counties.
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
    ("/home/anne-arundel-md-020171190084134?value=1396872", "over 3 years", "Maryland result still renders"),
    ("/licking-county-ohio", "Licking County Board of Revision", "Licking guide"),
    ("/wayne-county-ohio", "Wayne County Board of Revision", "Wayne guide"),
    ("/clermont-county-ohio", "BORappeals@clermontcountyohio.gov", "Clermont guide"),
    ("/union-county-ohio", "Union County Board of Revision", "Union guide"),
    ("/logan-county-ohio", "Logan County Board of Revision", "Logan guide"),
    ("/home/licking-oh-054-222210-00.000", "living area", "Licking result"),
    ("/home/clermont-oh-184631A061.", "living area", "Clermont result"),
    ("/home/union-oh-1700230031310", "living area", "Union result"),
    ("/home/logan-oh-12-109-00-00-036-001", "living area", "Logan result"),
    ("/ohio", "Wayne County", "Ohio state page lists the new counties"),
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
