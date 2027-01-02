"""After ad-matching landing pages and the About page (plus earlier checks).
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(480)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/start?area=cuyahoga", "How do I appeal my Cuyahoga County property tax?", "start variant: Cuyahoga questions"),
    ("/start?area=maryland", "Is your new Maryland assessment too high?", "start variant: Maryland headline"),
    ("/start?area=cook", "Which townships can appeal to the Board of Review right now?", "start variant: Cook open townships"),
    ("/start", "Could your property taxes be lower?", "plain /start unchanged"),
    ("/cook-county-illinois", "Is your Cook County property tax too high?", "Cook page opening"),
    ("/cook-county-illinois", "Open now at the Cook County Board of Review", "Cook open townships line"),
    ("/maryland", "Is your new Maryland assessment too high?", "Maryland page opening"),
    ("/maryland", "February 12", "Maryland deadline line"),
    ("/about", "About Levy Lift", "About page"),
    ("/", "/about", "About link in footer"),
    ("/sitemap.xml", "/about", "About in sitemap"),
    ("/start", "Everything in your $79 packet", "free check page packet section"),
    ("/", "Everything in your $79 packet", "homepage packet section"),
    ("/home/fairfield-oh-0090187200", "Coonpath Rd NW", "NW capitals on result page"),
    ("/home/fairfield-oh-0090187200", "house-photo", "photo tag present (key set in Render)"),
    ("/home/franklin-oh-180-000517-00", "Your property tax appeal packet is ready", "fair-value buy box wording (Ohio)"),
    ("/home/cook-il-29024250260000", "Get my appeal packet", "fair-value buy box button (Cook)"),
    ("/home/fairfield-oh-0090187200", "or the packet says not to file, we refund", "strong-case buy box wording"),
    ("/home/franklin-oh-530-229937-00", "Get my appeal packet", "possible-case buy box button"),
    ("/ector-county", "Ector", "Ector guide page"),
    ("/cameron-county", "Cameron", "Cameron guide page"),
    ("/kaufman-county", "Kaufman", "Kaufman guide page"),
    ("/jefferson-county", "Jefferson", "Jefferson guide page"),
    ("/williamson-county", "Williamson", "Williamson guide page"),
    ("/fort-bend-county", "Fort Bend", "Fort Bend guide page"),
    ("/galveston-county", "Galveston", "Galveston guide page"),
    ("/hays-county", "Hays", "Hays guide page"),
    ("/home/williamson-367884", "Great Path", "Williamson home result"),
    ("/static/brand/levy-lift-logo-1200.png", "PNG", "square logo for ads"),
    ("/", "levy-lift-logo-1200.png", "logo in page metadata"),
    ("/static/style.css", "shield-line", "refund line styles"),
    ("/static/style.css", "buy-pages", "buy box page styles"),
    ("/home/fairfield-oh-0090187200", "buy-pages", "real pages in Ohio buy box"),
    ("/static/sample/evidence-sm.jpg", "JFIF", "small evidence page image"),
    ("/static/sample/form-sm.jpg", "JFIF", "small form page image"),
    ("/static/sample/guide-sm.jpg", "JFIF", "small guide page image"),
    ("/home/cuyahoga-oh-30317054", "You could save", "Ohio strong result still renders"),
    ("/healthz", "email_sending", "healthz ok"),
]
for p, want, name in checks:
    t = time.time()
    try:
        code, h, url = get(p)
        lines.append(f"{name}: {code} found={want in h} {time.time()-t:4.1f}s {url if 'check' in p else ''}")
    except urllib.error.HTTPError as e:
        lines.append(f"{name}: HTTP {e.code}")
    except Exception as e:
        lines.append(f"{name}: {type(e).__name__} {e}")
    print(lines[-1], flush=True)
# Fetch the photo the way a visitor's browser would (with a levylift.com referrer). The key is never printed.
import html as H, re
try:
    _, h, _ = get("/home/fairfield-oh-0090187200")
    m = re.search(r'class="house-photo"><img src="([^"]+)"', h)
    if not m:
        lines.append("street view: no photo tag")
    else:
        req = urllib.request.Request(H.unescape(m.group(1)), headers={"Referer": "https://levylift.com/home/fairfield-oh-0090187200"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                lines.append(f"street view: {r.status} {r.headers.get('Content-Type')} {len(body)} bytes")
        except urllib.error.HTTPError as e:
            lines.append(f"street view: HTTP {e.code} {e.read()[:300].decode(errors='ignore')}")
        # A different size makes this a fresh request, so Google's cached copy of the first one can't answer it.
        req = urllib.request.Request(H.unescape(m.group(1)).replace("size=640x250", "size=320x200"), headers={"Referer": "https://example.com/"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                lines.append(f"street view from another site: {r.status} (key is NOT referrer-restricted)")
        except urllib.error.HTTPError as e:
            lines.append(f"street view from another site: HTTP {e.code} (blocked, good)")
except Exception as e:
    lines.append(f"street view: {type(e).__name__} {e}")
print(lines[-1], flush=True)
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
