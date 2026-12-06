"""Probe 4: Lorain (SQLite export) and Medina (Governmax extracts). Output: probe/health.txt"""
import io, json, os, re, sqlite3, urllib.parse, urllib.request, zipfile
os.makedirs("probe", exist_ok=True)
out = []
def say(*a):
    line = " ".join(str(x) for x in a); print(line, flush=True); out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
        return r.read(), r.geturl()
def tryit(name, f):
    try: f()
    except Exception as e: say(f"  {name} failed: {e}")
def lorain():
    for page in ("https://loraincountyauditor.gov/links", "https://www.loraincountyauditor.gov/links"):
        try:
            html, u = get(page); break
        except Exception as e:
            say("  lorain page", page, e)
    html = html.decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+)"[^>]*>\s*Full Real Estate Data[^<]*', html)
    say("== lorain links:", links)
    for l in links:
        if "sql" in l.lower() or "SQL" in html[html.find(l):html.find(l) + 200]:
            pass
    for l in links:
        url = urllib.parse.urljoin(u, l)
        b, final = get(url)
        say(f"  {url} -> {final} {len(b):,} bytes, head {b[:8]!r}")
        if b[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(b)); say("   zip:", [(i.filename, i.file_size) for i in z.infolist()][:20])
            for i in z.infolist():
                if i.filename.lower().endswith((".db", ".sqlite", ".sqlite3")):
                    open("/tmp/lorain.db", "wb").write(z.read(i)); b = b"SQLite"
        elif b[:6] == b"SQLite":
            open("/tmp/lorain.db", "wb").write(b)
        if os.path.exists("/tmp/lorain.db"):
            c = sqlite3.connect("/tmp/lorain.db")
            for (t,) in c.execute("select name from sqlite_master where type='table'"):
                cols = [r[1] for r in c.execute(f"pragma table_info('{t}')")]
                n = c.execute(f"select count(*) from '{t}'").fetchone()[0]
                say(f"   table {t} rows {n:,}: {', '.join(cols)[:1500]}")
                say("     sample:", str(c.execute(f"select * from '{t}' limit 1").fetchone())[:1200])
            break
tryit("lorain", lorain)
def medina():
    for f in ("MedinaGovernmaxExtract.zip", "MedinaGovernmaxTransfer.zip", "MedinaGovernmaxCAMA.zip"):
        b, u = get("https://medinacountyauditor.org/" + f)
        z = zipfile.ZipFile(io.BytesIO(b))
        say(f"== medina {f} {len(b):,}:", [(i.filename, i.file_size) for i in z.infolist()])
        for i in z.infolist()[:6]:
            with z.open(i) as fh:
                head = fh.read(1600).decode("latin-1")
            say(f"  -- {i.filename}:", head.replace("\r", "")[:1200])
tryit("medina", medina)
