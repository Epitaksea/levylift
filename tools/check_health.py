"""After township windows and trust fixes.
Output: probe/health.txt"""
import os, time, urllib.error, urllib.parse, urllib.request
os.makedirs("probe", exist_ok=True)
lines = []
time.sleep(420)  # let the new deploy go live first


def get(p):
    with urllib.request.urlopen("https://levylift.com" + p, timeout=120) as r:
        return r.status, r.read().decode(errors="ignore"), r.geturl()


checks = [
    ("/home/cook-il-25092180280000", "Lake Township is open for appeals until December 30, 2026", "open township banner"),
    ("/home/cook-il-08142160030000", "appeal window has closed", "closed township banner"),
    ("/home/cook-il-08142160030000", "Check again next year", "closed township: no packet"),
    ("/home/cook-il-17212110740000", "hasn't opened South Chicago Township", "upcoming township banner"),
    ("/", "within 60 days of the board", "refund rule on homepage"),
    ("/", "we never sell your information", "privacy line"),
    ("/", "Ohio deadline: March 31, 2027", "deadline pill with year"),
    ("/static/sample-packet.pdf", "%PDF", "sample packet downloads"),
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
open("probe/health.txt", "w").write("\n".join(lines) + "\n")
