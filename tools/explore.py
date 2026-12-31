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


def peek(h, path):
    u = f"https://{h}{path}"
    req = urllib.request.Request(u, headers=UA)
    with urllib.request.urlopen(req, timeout=900) as r:
        b = r.read()
    say(f"== {u}: {len(b):,} bytes, starts {b[:4]!r}")
    if b[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(b))
        say("   files:", [(i.filename, i.file_size, i.date_time[:3]) for i in z.infolist()][:20])
        for i in z.infolist():
            if i.filename.endswith(".db"):
                import sqlite3, tempfile
                tmp = tempfile.mktemp(suffix=".db")
                open(tmp, "wb").write(z.read(i))
                c = sqlite3.connect(tmp)
                say("   tables:", [t for (t,) in c.execute("select name from sqlite_master where type='table'")][:40])
                try:
                    say("   tax year:", c.execute("select Current_Parcel_Tax_Year from County").fetchone())
                    say("   newest transfer:", c.execute("select max(Date_Conveyed), count(*) from Parcel_Transfer").fetchone())
                    say("   dwellings:", c.execute("select count(*) from Parcel_Dwelling").fetchone())
                except Exception as e:
                    say("   ", e)
    else:
        say("   ", b[:300])
def logan_full():
    import openpyxl
    b, u = get("https://realestate.logancountyohio.gov/api/Document/PublicRecordsExcel.zip", raw=True, timeout=900)
    z = zipfile.ZipFile(io.BytesIO(b))
    say("== logan full", len(b), [(i.filename, i.file_size) for i in z.infolist()])
    for i in z.infolist():
        if not i.filename.endswith(".xlsx"):
            continue
        wb = openpyxl.load_workbook(io.BytesIO(z.read(i)), read_only=True)
        for ws in wb.worksheets[:12]:
            rows = ws.iter_rows(values_only=True)
            head = next(rows, None)
            first = next(rows, None)
            say(f"  {i.filename}/{ws.title} ({ws.max_row} rows): {head}")
            say(f"     {first}")
tryit("logan full", logan_full)
def medina_http():
    for f in ("download-data.htm", "MedinaGovernmaxExtract.zip"):
        req = urllib.request.Request("http://medinacountyauditor.org/" + f, headers=UA)
        with urllib.request.urlopen(req, timeout=300) as r:
            b = r.read()
        say(f"== medina http {f}: {len(b):,} starts {b[:4]!r} final {r.geturl()}")
tryit("medina http", medina_http)
out.close()
