"""Backtest the Cook check on real 2026 Assessor appeals of single-family homes.

For each home that appealed, run the check on the value the Assessor first mailed (before the appeal), then
compare our call with what happened: did the Assessor lower it (certified < mailed)?"""
import collections, csv, io, os, sys, urllib.parse, urllib.request
sys.path.insert(0, "levylift")
os.environ.setdefault("DEMO_MODE", "1")
import app  # noqa
import counties_illinois as IL
os.makedirs("probe", exist_ok=True)
out = open("probe/health.txt", "w")
def p(*a):
    print(*a); print(*a, file=out); out.flush()
appeals = {}
for r in IL.rows("y282-6ig3", f"year=2026 and appeal_type='residential' and " + IL._in("class", IL.SINGLE_FAMILY),
                 "pin,mailed_tot,certified_tot,change,agent_code"):
    m, c = float(r["mailed_tot"] or 0), float(r["certified_tot"] or 0)
    if m and c:
        appeals[r["pin"]] = (m, c, bool((r.get("agent_code") or "").strip()))
p(f"{len(appeals):,} single-family Assessor appeals in 2026")
res = collections.Counter(); cut = collections.defaultdict(list)
for i, (pin, (m, c, agent)) in enumerate(appeals.items()):
    a = app.analyze(f"cook-il-{pin}", {"value": float(int(m * 10))})
    if not a:
        continue
    call = app.tier(a) or a["status"]
    won = c < m - 1
    res[(call, won)] += 1
    if won:
        cut[call].append(1 - c / m)
    if i % 5000 == 0:
        print(i)
p("call, won -> count")
for k in sorted(res, key=str):
    p(k, res[k])
for call in sorted({k[0] for k in res}, key=str):
    n = res[(call, True)] + res[(call, False)]
    w = res[(call, True)]
    avg = sum(cut[call]) / len(cut[call]) if cut[call] else 0
    p(f"{str(call):12} appeals {n:7,}  won {w/n:6.1%}  avg cut when won {avg:6.1%}")
