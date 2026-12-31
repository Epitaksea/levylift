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


import concurrent.futures
C88 = ["adams","allen","ashland","ashtabula","athens","auglaize","belmont","brown","butler","carroll","champaign","clark","clermont",
       "clinton","columbiana","coshocton","crawford","cuyahoga","darke","defiance","delaware","erie","fairfield","fayette","franklin",
       "fulton","gallia","geauga","greene","guernsey","hamilton","hancock","hardin","harrison","henry","highland","hocking","holmes",
       "huron","jackson","jefferson","knox","lake","lawrence","licking","logan","lorain","lucas","madison","mahoning","marion","medina",
       "meigs","mercer","miami","monroe","montgomery","morgan","morrow","muskingum","noble","ottawa","paulding","perry","pickaway",
       "pike","portage","preble","putnam","richland","ross","sandusky","scioto","seneca","shelby","stark","summit","trumbull",
       "tuscarawas","union","vanwert","vinton","warren","washington","wayne","williams","wood","wyandot"]
def hosts(c):
    return [f"realestate.{c}countyohio.gov", f"auditor.{c}countyohio.gov", f"property.co.{c}.oh.us", f"auditor.co.{c}.oh.us",
            f"{c}countyauditor.gov", f"www.{c}countyauditor.gov", f"{c}countyauditor.org", f"www.{c}countyauditor.org",
            f"realestate.{c}countyauditor.org", f"property.{c}countyohio.gov", f"{c}countyohioauditor.gov", f"auditor.{c}county.gov",
            f"realestate.co.{c}.oh.us", f"{c}auditor.org"]
def check(c, h):
    out_ = []
    for path in ("/api/Document/Public%20RecordsSqlite.zip", "/api/Document/PublicRecordsExcel.zip"):
        try:
            req = urllib.request.Request(f"https://{h}{path}", headers=UA, method="HEAD")
            with urllib.request.urlopen(req, timeout=10) as r:
                out_.append(f"{c} {h}{path} {r.status} {r.headers.get('Content-Length')} {r.headers.get('Last-Modified')}")
        except Exception as e:
            if "404" not in str(e) and "Name or service" not in str(e) and "nodename" not in str(e):
                pass
    return out_
with concurrent.futures.ThreadPoolExecutor(24) as ex:
    futs = [ex.submit(check, c, h) for c in C88 for h in hosts(c)]
    for f in concurrent.futures.as_completed(futs):
        for line in f.result():
            say(line)
out.close()
