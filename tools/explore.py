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


SIZE2 = re.compile(r"liv|sfla|finish|sqft|sq_ft|squarefeet|square_feet|bldg_?sq|res_?area|floorarea|flrarea", re.I)
def search(q, num=50):
    res = get("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q, "num": num, "f": "json"}))
    for it in res.get("results", []):
        url = it.get("url")
        if not url or "Feature" not in (it.get("type") or "") and "Map" not in (it.get("type") or ""):
            continue
        try:
            svc = get(url + "?f=json", timeout=30)
        except Exception:
            continue
        ls = (svc.get("layers") or []) + (svc.get("tables") or [])
        if not ls and svc.get("fields"):
            ls = [{"id": None}]
        for l in ls[:6]:
            lu = url if l["id"] is None else f"{url}/{l['id']}"
            try:
                info = get(lu + "?f=json", timeout=30)
            except Exception:
                continue
            names = [f["name"] for f in info.get("fields") or []]
            sz = [n for n in names if SIZE2.search(n)]
            sl = [n for n in names if SALE.search(n)]
            if sz and sl:
                say(f"  ** {it.get('title')} | {it.get('owner')} | {lu} | size {sz[:4]} sale {sl[:4]} | {len(names)} fields")
for q in ['owner:"rkaip@hullinc.com"', 'hullinc parcels Ohio', 'OH_ Parcels Auditor', '"County Auditor" Ohio parcels sales']:
    say(f"\n=== search {q}")
    tryit(q, lambda q=q: search(q))
for county in ["Medina", "Portage", "Mahoning", "Warren", "Clermont", "Richland", "Geauga", "Wood", "Miami", "Ashtabula", "Ross",
               "Muskingum", "Knox", "Pickaway", "Madison", "Marion", "Hancock", "Sandusky", "Huron", "Lake", "Erie", "Ottawa",
               "Athens", "Tuscarawas", "Columbiana", "Washington", "Belmont", "Scioto", "Champaign", "Shelby", "Darke"]:
    say(f"\n=== {county}")
    tryit(county, lambda c=county: search(f'{c} County Ohio parcels', num=30))
out.close()
