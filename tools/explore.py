"""Texas next tier: for each district site, is it reachable from here, and which downloadable exports does it link?
Follows up to three 'data/download/export' pages per site. Output: probe/explore.txt"""
import os, re, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
def p(*a): print(*a, file=out, flush=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
SITES = {"el-paso": "https://www.epcad.org/", "brazoria": "https://brazoriacad.org/", "bell": "https://bellcad.org/",
         "nueces": "https://www.nuecescad.net/", "lubbock": "https://www.lubbockcad.org/", "cameron": "https://www.cameroncad.org/",
         "webb": "https://www.webbcad.org/", "comal": "https://www.comalad.org/", "guadalupe": "https://www.guadalupead.org/",
         "ellis": "https://www.elliscad.com/", "johnson": "https://www.johnsoncad.com/", "kaufman": "https://www.kaufman-cad.org/",
         "rockwall": "https://www.rockwallcad.com/", "parker": "https://www.parkercad.org/", "smith": "https://www.smithcad.org/",
         "mclennan": "https://www.mclennancad.org/", "jefferson": "https://www.jcad.org/", "midland": "https://www.midcad.org/",
         "ector": "https://www.ectorcad.org/", "brazos": "https://www.brazoscad.org/", "montgomery": "https://mcad-tx.org/",
         "denton": "https://www.dentoncad.com/", "hidalgo": "https://www.hidalgoad.org/"}
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45)
    return r.read().decode("utf-8", "replace"), r.geturl()
FILE = re.compile(r"\.(zip|csv|txt|xlsx?|gdb|7z)(\?|$)", re.I)
for k, u in SITES.items():
    try:
        h, final = get(u)
    except Exception as e:
        p(f"== {k}: ERR {str(e)[:80]}"); continue
    blocked = len(h) < 4000 and re.search(r"(challenge|captcha|just a moment|cf-|access denied)", h, re.I)
    links = {urllib.parse.urljoin(final, l) for l in re.findall(r'href="([^"#]+)"', h)}
    files = {l for l in links if FILE.search(l)}
    pages = [l for l in links if re.search(r"(data|download|export|gis|open-?records|public-?info)", l, re.I)
             and not FILE.search(l) and urllib.parse.urlparse(l).netloc.endswith(urllib.parse.urlparse(final).netloc.split("www.")[-1])][:3]
    for pg in pages:
        try:
            h2, f2 = get(pg)
            files |= {urllib.parse.urljoin(f2, l) for l in re.findall(r'href="([^"#]+)"', h2) if FILE.search(l)}
        except Exception:
            pass
    keep = sorted(l for l in files if re.search(r"(202[4-7]|export|appraisal|data|roll|prop)", l, re.I))
    p(f"== {k}: {final} {len(h)}b{' BLOCKED?' if blocked else ''} pages={len(pages)} files={len(keep)}")
    for l in keep[-12:]:
        p("    ", l[:170])
out.close()
