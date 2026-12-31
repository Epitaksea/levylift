"""Probe Ohio counties' free parcel data. Runs on the GitHub runner. Output: probe/explore.txt"""
import io, json, os, re, urllib.parse, urllib.request, zipfile, traceback

os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}


def say(*a):
    print(" ".join(str(x) for x in a), file=out, flush=True)


def get(url, raw=False, n=None, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        b = r.read() if n is None else r.read(n)
        return (b, r.geturl()) if raw else json.loads(b.decode("utf-8", "replace"))


def tryit(name, f):
    try:
        f()
    except Exception as e:
        say(f"  {name} failed: {type(e).__name__} {e}")


def layer(url, n=1, where="1=1"):
    meta = get(url + "?f=json")
    names = [f["name"] for f in meta.get("fields") or []]
    say(f"   {meta.get('name')} ({len(names)} fields, max {meta.get('maxRecordCount')}): {', '.join(names)[:3000]}")
    q = urllib.parse.urlencode({"where": where, "outFields": "*", "resultRecordCount": n, "returnGeometry": "false", "f": "json"})
    for f in get(f"{url}/query?{q}").get("features", []):
        say("   sample:", json.dumps(f["attributes"])[:2500])
    try:
        c = get(f"{url}/query?" + urllib.parse.urlencode({"where": "1=1", "returnCountOnly": "true", "f": "json"}))
        say("   count:", c.get("count"))
    except Exception:
        pass


def service(url, maxl=6):
    m = get(url + "?f=json")
    ls = (m.get("layers") or []) + (m.get("tables") or [])
    say(f"== {url}: {[(l['id'], l['name']) for l in ls][:30]}")
    for l in ls[:maxl]:
        tryit(l["name"], lambda l=l: layer(f"{url}/{l['id']}"))


SALE = re.compile(r"sale|price|transfer|conv", re.I)
SIZE = re.compile(r"sq|sfla|liv|area|finish", re.I)


def arcsearch(county):
    q = urllib.parse.urlencode({"q": f'"{county} County" Ohio parcel', "num": 25, "f": "json"})
    res = get(f"https://www.arcgis.com/sharing/rest/search?{q}")
    for it in res.get("results", []):
        url = it.get("url")
        if not url:
            continue
        try:
            svc = get(url + "?f=json", timeout=30)
        except Exception:
            continue
        ls = (svc.get("layers") or []) + (svc.get("tables") or [])
        if not ls and svc.get("fields"):
            ls = [{"id": None}]
        for l in ls[:10]:
            lu = url if l["id"] is None else f"{url}/{l['id']}"
            try:
                info = get(lu + "?f=json", timeout=30)
            except Exception:
                continue
            names = [f["name"] for f in info.get("fields") or []]
            s, z = [n for n in names if SALE.search(n)], [n for n in names if SIZE.search(n)]
            if s and z:
                say(f"  ** {it.get('title')} | {it.get('owner')} | {lu}\n     sale {s[:6]} size {z[:6]} | {len(names)} fields")


def org(u, pat):
    j = get(u + "?f=json")
    names = [x["name"] for x in j.get("services", [])]
    say(f"== {u}: {len(names)} services; matching: {[n for n in names if re.search(pat, n, re.I)]}")
    for f in j.get("folders", []):
        try:
            jj = get(f"{u}/{f}?f=json")
            say(f"   folder {f}: {[x['name'] for x in jj.get('services', [])]}")
        except Exception as e:
            say(f"   folder {f}: {e}")
tryit("wayne org", lambda: org("https://services6.arcgis.com/WiOy9S7NUTWyXUe4/arcgis/rest/services", r"parcel|sale|cama|auditor|tax"))
tryit("union org", lambda: org("https://www7.co.union.oh.us/unioncountyohio/rest/services", r"parcel|sale|dwell|cama|value"))
tryit("trumbull ddti", lambda: service("https://webgis.co.trumbull.oh.us/gisserver/rest/services/Maps/DDTI/MapServer", maxl=4))
tryit("licking sales", lambda: service("https://gis.lickingcounty.gov/server/rest/services/Auditor/Sales/MapServer", maxl=3))
for name, u in [("portage ddti", "https://portageoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("erie ddti", "https://erieoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("trumbull ddti site", "https://trumbulloh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("mahoning ddti", "https://mahoningoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("wood ddti", "https://woodoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("richland ddti", "https://richlandoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("wayne ddti", "https://wayneoh-auditor.ddti.net/site-links/realpropertydownloads/"),
                ("geauga ddti", "https://geaugaoh-auditor.ddti.net/site-links/realpropertydownloads/")]:
    def go(u=u, name=name):
        html, url = get(u, raw=True, timeout=60)
        html = html.decode("utf-8", "replace")
        say(f"== {name} {url} {len(html)}")
        for href, txt in re.findall(r'href="([^"]+)"[^>]*>([^<]{0,90})', html):
            if re.search(r"\.(zip|csv|xlsx?|txt|mdb)|download", href + txt, re.I):
                say(f"  {txt.strip()[:80]} -> {href[:220]}")
    tryit(name, go)
out.close()
