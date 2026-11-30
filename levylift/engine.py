"""Find a home and compare it with similar homes in its neighborhood."""
import statistics as st

from config import COUNTIES, MIN_COMPS, MIN_PCT, MIN_SAVINGS
from data import connect, norm


def label(r):
    return f'{r["address"]}, {r["city"]}' if r.get("city") else r["address"]


def find(q):
    """Prefix-match an address, dropping trailing words (like a city or ZIP) until something matches."""
    words = norm((q or "").split(",")[0]).split()
    c = connect()
    while len(words) >= 2:
        rows = c.execute("select * from homes where addr_n like ? order by addr_n limit 8",
                         (" ".join(words) + "%",)).fetchall()
        if rows:
            return [dict(r) for r in rows]
        words = words[:-1]
    return []


def suggest(q, limit=6):
    q = norm((q or "").split(",")[0])
    if len(q) < 3:
        return []
    rows = connect().execute("select * from homes where addr_n like ? order by addr_n limit ?",
                             (q + "%", limit)).fetchall()
    return [{"id": r["id"], "label": label(dict(r))} for r in rows]


def analyze(pid):
    c = connect()
    s = c.execute("select * from homes where id=?", (pid,)).fetchone()
    if not s:
        return None
    s = dict(s)
    s["psf"] = s["value"] / s["sqft"]
    county = COUNTIES[s["county"]]
    rows = c.execute("""select * from homes where county=? and nbhd=? and id!=? and sqft between ? and ?
                        and abs(year - ?) <= 10""",
                     (s["county"], s["nbhd"], pid, s["sqft"] * 0.8, s["sqft"] * 1.2, s["year"])).fetchall()

    def score(r):
        return abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs(r["year"] - s["year"]) / 40

    comps = sorted((dict(r) for r in rows), key=score)[:12]
    for r in comps:
        r["psf"] = r["value"] / r["sqft"]
    a = {"subject": s, "comps": comps, "status": "few", "label": label(s), "county": county}
    if len(comps) < MIN_COMPS:
        return a

    med = st.median(r["psf"] for r in comps)
    target = round(med * s["sqft"], -3)
    excess = max(0, s["value"] - target)
    rate = county["tax_rate"]
    a.update(median_psf=med, target=target, excess=excess, pct=(s["value"] - target) / s["value"],
             low=round(excess * rate * 0.5, -1), high=round(excess * rate, -1),
             lower_count=sum(r["psf"] < s["psf"] for r in comps))
    a["status"] = "flag" if a["pct"] >= MIN_PCT and a["high"] >= MIN_SAVINGS else "ok"
    return a
