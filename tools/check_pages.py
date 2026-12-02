"""Hit the live pages a test buyer goes through (no purchase). Output: probe/pages.txt"""
import os, re, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
B = "https://levylift.com"
out = open("probe/pages.txt", "w")
def get(path, data=None):
    req = urllib.request.Request(B + path, data=data, headers={"User-Agent": "Mozilla/5.0 LevyLift check"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    op = urllib.request.build_opener(NoRedirect)
    try:
        r = op.open(req, timeout=90); return r.status, r.headers.get("Location"), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), e.read().decode("utf-8", "replace")
import time
for _ in range(25):  # wait for the new deploy: the miss page stops failing
    if get("/check?q=" + urllib.parse.quote("734 Kossuth Ct, Cincinnati, OH 45203"))[0] == 404:
        break
    time.sleep(40)
for p in ["/healthz", "/check?q=" + urllib.parse.quote("1 Foo St, Springfield, OH 45506"), "/check?q=" + urllib.parse.quote("734 Kossuth Ct, Cincinnati, OH 45203"),
          "/check?q=6501+Windward", "/api/suggest?q=6501+Windward", "/home/hamilton-oh-0370002050400",
          "/home/cuyahoga-oh-13812015", "/home/franklin-oh-010-144044-00", "/success?session_id=cs_test_bogus"]:
    code, loc, body = get(p)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    out.write(f"{code} {p} loc={loc} h1={h1.group(1).strip()[:90] if h1 else body[:150]!r} buy={'Get my packet' in body}\n")
out.close(); print(open("probe/pages.txt").read())
