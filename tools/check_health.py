"""Probe: run the Fairfield and Summit loaders into a scratch database and count homes by city.
Output: probe/health.txt"""
import collections, os, sqlite3, sys
os.makedirs("probe", exist_ok=True)
os.environ["DB_PATH"] = "/tmp/cities.db"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "levylift"))
import counties_ohio as O  # noqa: E402

out = []


def say(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    out.append(line)
    open("probe/health.txt", "w").write("\n".join(out) + "\n")


for name in ("fairfield-oh", "summit-oh"):
    try:
        O.LOADERS[name]()
    except Exception as e:
        say(f"{name} failed: {e}")
c = sqlite3.connect("/tmp/cities.db")
for name in ("fairfield-oh", "summit-oh"):
    rows = c.execute("select city, count(*) from homes where county=? group by city order by 2 desc", (name,)).fetchall()
    total = sum(n for _, n in rows)
    say(f"== {name}: {total:,} homes, {sum(n for cty, n in rows if not cty):,} without a city")
    say("  " + ", ".join(f"{cty or '(none)'} {n:,}" for cty, n in rows[:40]))
