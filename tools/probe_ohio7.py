"""Find more Ohio counties' public parcel data: ArcGIS layers that carry sales and home size, plus the DDTI
downloads page. Output: probe/oh7.txt"""
import json, os, re, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (LevyLift data probe)"}
COUNTIES = ["Stark", "Lorain", "Lake", "Warren", "Mahoning", "Delaware", "Clark", "Licking", "Clermont", "Greene",
            "Medina", "Portage", "Fairfield", "Wood", "Trumbull", "Butler", "Montgomery", "Lucas", "Richland",
            "Allen", "Wayne", "Columbiana", "Geauga", "Miami", "Erie", "Ashtabula", "Tuscarawas", "Muskingum",
            "Hancock", "Ross", "Union", "Marion", "Pickaway", "Knox", "Scioto", "Lawrence", "Belmont", "Jefferson"]
SALE = re.compile(r"sale|price|transfer|conv", re.I)
SIZE = re.compile(r"sq|sfla|liv|area|finish", re.I)
YEAR = re.compile(r"yr|year|built|age", re.I)


def get(url, raw=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read().decode("utf-8", "replace")
    return b if raw else json.loads(b)


os.makedirs("probe", exist_ok=True)
out = open("probe/oh7.txt", "w")
seen = set()
for county in COUNTIES:
    out.write(f"\n=== {county}\n")
    try:
        q = urllib.parse.urlencode({"q": f'"{county} County" Ohio parcel (type:"Feature Service" OR type:"Map Service")',
                                    "num": 12, "f": "json"})
        res = get(f"https://www.arcgis.com/sharing/rest/search?{q}")
    except Exception as e:
        out.write(f"  search error {e}\n")
        continue
    for it in res.get("results", []):
        url = it.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        try:
            svc = get(url + "?f=json")
        except Exception:
            continue
        layers = (svc.get("layers") or []) + (svc.get("tables") or [])
        if not layers and svc.get("fields"):
            layers = [{"id": None, "name": svc.get("name")}]
        for l in layers[:8]:
            lu = url if l["id"] is None else f"{url}/{l['id']}"
            try:
                info = get(lu + "?f=json")
            except Exception:
                continue
            names = [f["name"] for f in info.get("fields") or []]
            s = [n for n in names if SALE.search(n)]
            z = [n for n in names if SIZE.search(n)]
            y = [n for n in names if YEAR.search(n)]
            if s and z:
                out.write(f"  ** {it.get('title')} | {it.get('owner')} | {lu}\n     sale {s[:6]} size {z[:6]} year {y[:4]}"
                          f" | {len(names)} fields, maxRecords {info.get('maxRecordCount')}\n")
    out.flush()

out.write("\n=== DDTI (Erie)\n")
for u in ("https://erieoh-auditor.ddti.net/site-links/realpropertydownloads/",):
    try:
        html = get(u, raw=True)
        for href, txt in re.findall(r'href="([^"]+)"[^>]*>([^<]{0,80})', html):
            if re.search(r"zip|csv|xls|txt|download|\.mdb|data", href + txt, re.I):
                out.write(f"  {txt.strip()} -> {href}\n")
    except Exception as e:
        out.write(f"  {u}: {e}\n")
out.close()
print(open("probe/oh7.txt").read()[:20000])
