"""Check the live site: key pages load and real Ohio and Texas homes show the expected result.
Output: probe/live_site.txt"""
import os, re, time, urllib.parse, urllib.request

BASE = os.getenv("SITE", "https://levylift.com")
UA = {"User-Agent": "Mozilla/5.0 (LevyLift site check)"}


def get(path):
    req = urllib.request.Request(BASE + path, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def text(html, pattern):
    m = re.search(pattern, html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip() if m else None


os.makedirs("probe", exist_ok=True)
out = open("probe/live_site.txt", "w")
for path in ("/", "/ohio", "/texas", "/franklin-county-ohio", "/hamilton-county-ohio", "/tarrant-county",
             "/sitemap.xml", "/terms"):
    code, html = get(path)
    out.write(f"{code} {path} {text(html, r'<title>(.*?)</title>')}\n")

for q in ("126 S Oakley", "1077 Duxberry", "7548 Sagewood", "2270 Suffolk", "1058 Nimitz", "4205 Sophias",
          "8489 Touraine", "308 Foxhunter", "323 W Lorino"):
    code, js = get("/api/suggest?q=" + urllib.parse.quote(q))
    ids = re.findall(r'"id":\s*"([^"]+)"', js)
    if not ids:
        out.write(f"\n{q}: no match ({code})\n")
        continue
    t0 = time.time()
    code, html = get("/home/" + ids[0])
    out.write(f"\n{q} -> {ids[0]} HTTP {code} in {time.time() - t0:.1f}s\n")
    stats = re.findall(r"<div><span>(.*?)</span><b>(.*?)</b></div>", html)
    out.write(f"  stats: {stats}\n")
    out.write(f"  badge: {text(html, r'class=.status[^>]*>(.*?)</span>')}\n")
    out.write(f"  lead: {text(html, r'class=.lead-strong.>(.*?)</p>')}\n")
    out.write(f"  savings: {text(html, r'class=.savings.>(.*?)</p>')}\n")
    out.write(f"  buy button: {'Get my packet' in html}; waitlist: {'packets open' in html}\n")
    time.sleep(1)
out.close()
print(open("probe/live_site.txt").read())
