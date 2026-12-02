"""Run the real app with the real data under gunicorn and measure memory while hitting pages.
Output: probe/memory.txt"""
import os, subprocess, sys, time, urllib.parse, urllib.request, threading
os.makedirs("probe", exist_ok=True)
sys.path.insert(0, os.path.abspath("levylift"))
os.chdir("levylift")
import data
data.download()
out = open("../probe/memory.txt", "w")
def rss_tree(pid):
    tot = 0
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            st = open(f"/proc/{p}/status").read()
            if f"PPid:\t{pid}" in st or p == str(pid):
                tot += int([l for l in st.splitlines() if l.startswith("VmRSS")][0].split()[1])
        except Exception: pass
    return tot // 1024
env = dict(os.environ, PORT="8765")
g = subprocess.Popen(["gunicorn", "app:app", "--bind", "127.0.0.1:8765", "--workers", "1", "--threads", "8",
                      "--timeout", "120"], env=env)
time.sleep(8)
out.write(f"after boot: {rss_tree(g.pid)} MB\n")
import sqlite3
ids = [r[0] for r in sqlite3.connect(data.DB).execute(
    "select id from homes where county in ('franklin-oh','cuyahoga-oh','summit-oh','hamilton-oh') order by random() limit 300")]
def hit(path):
    try:
        urllib.request.urlopen("http://127.0.0.1:8765" + path, timeout=120).read()
    except Exception as e:
        pass
for i in range(0, len(ids), 8):
    ts = [threading.Thread(target=hit, args=("/home/" + x,)) for x in ids[i:i + 8]]
    [t.start() for t in ts]; [t.join() for t in ts]
    if i % 40 == 0:
        out.write(f"after {i+8} home pages: {rss_tree(g.pid)} MB\n"); out.flush()
for q in ("734 Kossuth Ct, Cincinnati, OH 45203", "1 Foo, Springfield, OH 45506"):
    hit("/check?q=" + urllib.parse.quote(q))
out.write(f"after misses: {rss_tree(g.pid)} MB\n")
# packet builds via demo-like path: build PDFs directly in-process to compare
g.terminate()
out.close()
print(open("../probe/memory.txt").read())
