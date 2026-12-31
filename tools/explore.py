"""Find bulk appraisal export links for Fort Bend, Denton, Williamson and Bexar. Output: probe/explore.txt"""
import os, re, urllib.request
os.makedirs("probe", exist_ok=True)
out = open("probe/explore.txt", "w")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()
pages = ["https://www.fbcad.org/?p=1802", "https://www.fbcad.org/data-downloads/", "https://dentoncad.com/?p=2815",
         "https://www.wcad.org/historical-data/", "https://www.wcad.org/data-downloads/", "https://bcad.org/data-downloads/",
         "https://bcad.org/", "https://bcad.org/?s=export"]
for u in pages:
    try:
        h, final = get(u)
        links = sorted(set(re.findall(r'href="([^"]+)"', h)))
        keep = [l for l in links if re.search(r"(zip|csv|txt|gdb|export|download|dbf|xlsx)", l, re.I)]
        print(f"== {u} -> {final} ({len(h)} bytes)", file=out)
        for l in keep[:80]:
            print("  ", l, file=out)
    except Exception as e:
        print(f"== {u} ERR {e}", file=out)
out.close()
