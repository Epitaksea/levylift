"""Can a server read a home's tax-year 2026 value from the auditor websites? Saves the raw pages.
Output: probe/live_*.html and probe/live.txt"""
import os, re, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; LevyLift/1.0; +https://levylift.com)"}
PAGES = {
    "franklin": "https://property.franklincountyauditor.com/_web/datalets/datalet.aspx?mode=profileall"
                "&UseSearch=no&pin=010-000672-00&jur=000",
    "franklin_values": "https://property.franklincountyauditor.com/_web/datalets/datalet.aspx?mode=values"
                       "&UseSearch=no&pin=010-000672-00&jur=000",
}
os.makedirs("probe", exist_ok=True)
log = open("probe/live.txt", "w")
for name, url in PAGES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
            log.write(f"{name}: HTTP {r.status}, {len(html):,} chars\n")
        open(f"probe/live_{name}.html", "w").write(html)
        flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
        log.write(f"  maintenance: {'maintenance' in flat.lower()}\n")
        for m in re.finditer(r"(20\d\d)[^0-9]{0,200}?(\d{2,3},\d{3})", flat):
            log.write(f"  [{m.group(0)[:240]}]\n")
        for label in ("Market Total Value", "Tax Year", "Total Value", "Appraised", "Market", "TOTAL"):
            for m in re.finditer(label, html):
                log.write(f"  [{label}] {re.sub(r'\\s+', ' ', html[m.start() - 150:m.start() + 250])}\n")
                break
    except Exception as e:
        log.write(f"{name}: ERROR {type(e).__name__}: {e}\n")
log.close()
print(open("probe/live.txt").read())
