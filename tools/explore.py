"""Texas: Tarrant download check, and data-download links for Denton, Bexar, Montgomery, El Paso, Hidalgo, Brazoria,
Galveston, Hays. Output: probe/explore.txt"""
import os, re, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
for ua in ({"User-Agent": "Mozilla/5.0 (LevyLift data loader)"}, UA):
    try:
        req = urllib.request.Request("https://www.tad.org/content/data-download/000_Tarrant_All_Taxing_Units.zip", headers=ua, method="HEAD")
        r = urllib.request.urlopen(req, timeout=60); p("tarrant", ua["User-Agent"][:30], r.status, r.headers.get("Content-Length"), r.headers.get("Last-Modified"))
    except Exception as e: p("tarrant", ua["User-Agent"][:30], e)
pages = {"tarrant": ["https://www.tad.org/resources/data-downloads", "https://www.tad.org/data-download"],
         "denton": ["https://www.dentoncad.com/data-extracts/", "https://www.dentoncad.com/?p=2815"],
         "bexar": ["https://bcad.org/data-and-maps/", "https://bcad.org/gis-data/", "https://bcad.org/?s=data+export"],
         "montgomery": ["https://mcad-tx.org/data-downloads/", "https://mcad-tx.org/"],
         "elpaso": ["https://epcad.org/Data", "https://epcad.org/"],
         "hidalgo": ["https://www.hidalgoad.org/data-downloads/", "https://www.hidalgoad.org/"],
         "brazoria": ["https://www.brazoriacad.org/data-downloads", "https://www.brazoriacad.org/"],
         "galveston": ["https://www.galvestoncad.org/data-downloads", "https://www.galvestoncad.org/"],
         "hays": ["https://hayscad.com/data-downloads/", "https://hayscad.com/"]}
for k, us in pages.items():
    for u in us:
        try:
            h = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
            links = sorted(set(re.findall(r'(?:href|src)="([^"]+)"', h)))
            keep = [l for l in links if re.search(r"(\.zip|\.csv|\.txt|export|download|data|gdb|ftp)", l, re.I) and not re.search(r"\.(css|js|png|jpg|svg)(\?|$)", l, re.I)]
            p(f"== {k} {u} ok {len(h)}")
            for l in keep[:40]: p("   ", l)
        except Exception as e:
            p(f"== {k} {u} ERR {e}")
out.close()
