"""Does checking Hamilton homes freeze the whole app? Runs the real app with real data and times "/"
(Render's health check) every 0.5s while uncached Hamilton homes load. Output: probe/block.txt"""
import os, subprocess, sys, threading, time, urllib.request
os.makedirs("probe", exist_ok=True)
sys.path.insert(0, os.path.abspath("levylift"))
os.chdir("levylift")
import data
data.download()
out = open("../probe/block.txt", "w")
g = subprocess.Popen(["gunicorn", "app:app", "--bind", "127.0.0.1:8765", "--workers", "1", "--threads", "8",
                      "--timeout", "120"])
time.sleep(8)
def get(p):
    t = time.time()
    try:
        urllib.request.urlopen("http://127.0.0.1:8765" + p, timeout=120).read(); code = 200
    except Exception as e:
        code = type(e).__name__
    return code, time.time() - t
stop = False; worst = []
def health():
    while not stop:
        code, dt = get("/")
        worst.append(dt)
        if dt > 1: out.write(f"  health / slow: {dt:.1f}s ({code})\n"); out.flush()
        time.sleep(0.5)
h = threading.Thread(target=health); h.start()
import sqlite3
ids = [r[0] for r in sqlite3.connect(data.DB).execute(
    "select id from homes where county='hamilton-oh' order by random() limit 12")]
for pid in ids:
    code, dt = get("/home/" + pid)
    out.write(f"{pid}: {code} {dt:.1f}s\n"); out.flush()
for pid in ids[:6]:
    code, dt = get("/home/" + pid)
    out.write(f"again {pid}: {code} {dt:.1f}s\n"); out.flush()
for q in ("/ohio", "/check?q=6501+Windward", "/api/suggest?q=6501+Wind"):
    code, dt = get(q); out.write(f"{q}: {code} {dt:.1f}s\n")
stop = True; h.join()
out.write(f"health checks: {len(worst)}, max {max(worst):.1f}s, over 5s: {sum(1 for w in worst if w > 5)}\n")
g.terminate(); out.close()
print(open("../probe/block.txt").read())
