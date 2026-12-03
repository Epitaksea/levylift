"""New Jersey data discovery: download the state's statewide files and describe them. Output: probe/nj_*.txt"""
import io, os, sys, zipfile, urllib.request
os.makedirs("probe", exist_ok=True)
B = "https://www.nj.gov/treasury/taxation/"
FILES = {
    "sr1a_layout.pdf": B + "pdf/lpt/SR1Afilelayout.pdf",
    "modiv_layout.pdf": B + "pdf/lpt/modivlayout.pdf",
    "ch123_2027.pdf": B + "pdf/lpt/chap123/2027CH123.pdf",
    "ch123_def.pdf": B + "pdf/lpt/chap123/ch123definitions.pdf",
    "sales2026.zip": B + "lpt/statdata/Sales2026.zip",
    "ytd2027.zip": B + "lpt/statdata/YTDSR1A2027.zip",
    "modiv2026.zip": B + "pdf/lpt/modiv-2026.zip",
}
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
os.makedirs("nj", exist_ok=True)
for name, url in FILES.items():
    path = "nj/" + name
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 levylift-probe"})
        with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b)
        log(f"{name}: {os.path.getsize(path)/1e6:.1f} MB")
    except Exception as e:
        log(f"{name}: FAILED {e}")
from pypdf import PdfReader
for name in ["sr1a_layout.pdf", "modiv_layout.pdf", "ch123_def.pdf", "ch123_2027.pdf"]:
    try:
        r = PdfReader("nj/" + name)
        text = "\n".join((p.extract_text() or "") for p in r.pages[:12])
        open(f"probe/nj_{name}.txt", "w").write(text)
        log(f"{name}: {len(r.pages)} pages, text saved")
    except Exception as e:
        log(f"{name}: pdf read failed {e}")
for name in ["sales2026.zip", "ytd2027.zip", "modiv2026.zip"]:
    try:
        z = zipfile.ZipFile("nj/" + name)
        for i in z.infolist()[:40]:
            log(f"  {name} -> {i.filename} {i.file_size/1e6:.1f} MB")
        first = [i for i in z.infolist() if not i.is_dir()]
        for i in first[:3]:
            with z.open(i) as f:
                head = f.read(6000)
            open(f"probe/nj_head_{name}_{os.path.basename(i.filename)}.txt", "wb").write(head)
            lines = head.split(b"\n")[:4]
            log(f"  head of {i.filename}: line lengths {[len(l) for l in lines]}")
    except Exception as e:
        log(f"{name}: zip read failed {e}")
open("probe/nj_summary.txt", "w").write("\n".join(out) + "\n")
