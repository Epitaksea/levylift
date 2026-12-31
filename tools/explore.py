"""Texas: newest export links for Hays, Galveston, Brazoria; Travis's current downloads page. Output: probe/explore.txt"""
import os, re, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
pages = ["https://hayscad.com/data-downloads/", "https://galvestoncad.org/preliminary-and-certified-roll-export-data/",
         "https://galvestoncad.org/current-and-historical-supplement-roll-export-data/",
         "https://brazoriacad.org/public-gis-and-property-data-downloads/", "https://traviscad.org/publicinformation/",
         "https://traviscad.org/data-downloads/"]
for u in pages:
    try:
        h = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
        links = sorted(set(re.findall(r'href="([^"]+)"', h)))
        keep = [l for l in links if re.search(r"(\.zip|\.csv|\.txt|ftp|dropbox|drive|sharepoint|onedrive)", l, re.I) and re.search(r"202[5-7]", l)]
        p(f"== {u} ok {len(h)}  ({len([l for l in links if '.zip' in l.lower()])} zip links)")
        for l in keep[-30:]: p("   ", l)
    except Exception as e:
        p(f"== {u} ERR {e}")
out.close()
