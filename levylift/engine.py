"""Find a home and compare it with similar homes in its neighborhood."""
import statistics as st

from config import COUNTIES, MIN_COMPS, MIN_PCT, MIN_SAVINGS
from data import connect, norm

FROZEN = {"OV65", "OV65S", "DP"}   # exemptions that freeze tax for entities with a ceiling
FULLY_EXEMPT = {"DVHS", "EX", "EX-XV"}


def label(r):
    return f'{r["address"]}, {r["city"]}' if r.get("city") else r["address"]


def _prefix(c, q, limit):
    """Addresses starting with q, using the index (q is already normalized)."""
    return c.execute("select * from homes where addr_n >= ? and addr_n < ? order by addr_n limit ?",
                     (q, q + "\x7f", limit)).fetchall()


def find(q):
    """Prefix-match an address, dropping trailing words (like a city or ZIP) until something matches."""
    words = norm((q or "").split(",")[0]).split()
    c = connect()
    while len(words) >= 2:
        rows = _prefix(c, " ".join(words), 8)
        if rows:
            return [dict(r) for r in rows]
        words = words[:-1]
    return []


def suggest(q, limit=6):
    q = norm((q or "").split(",")[0])
    if len(q) < 3:
        return []
    return [{"id": r["id"], "label": label(dict(r))} for r in _prefix(connect(), q, limit)]


def tax_rate(c, s, county):
    """This home's marginal tax rate: what each $1 of lower taxable value saves this year.
    Uses the home's own taxing entities and exemptions when the data has them."""
    exempt = set(filter(None, (s.get("exempt") or "").split(",")))
    codes = [x for x in (s.get("entities") or "").split(",") if x]
    if exempt & FULLY_EXEMPT:
        return 0.0, "exempt"
    rates = {r["code"]: dict(r) for r in c.execute(
        f"select * from rates where county=? and code in ({','.join('?' * len(codes))})",
        [s["county"]] + codes)} if codes else {}
    if not rates:
        return county["tax_rate"], "estimate"
    total = 0.0
    for r in rates.values():
        if r["freeze"] and exempt & FROZEN:
            continue  # tax ceiling: a lower value doesn't lower this entity's tax
        total += r["rate"] * (1 - (r["hspct"] or 0) if s.get("hs") else 1)
    return total, "actual"


def _comps(c, s, pid, strict):
    sql = ["county=? and nbhd=? and id!=? and sqft between ? and ? and abs(year - ?) <= 10"]
    args = [s["county"], s["nbhd"], pid, s["sqft"] * 0.8, s["sqft"] * 1.2, s["year"]]
    if s.get("cls"):
        sql.append("cls=?")
        args.append(s["cls"])
    if strict:
        sql.append("coalesce(pool, 0)=?")
        args.append(s.get("pool") or 0)
        if s.get("lot"):
            sql.append("(lot = 0 or lot between ? and ?)")
            args += [s["lot"] * 0.65, s["lot"] * 1.35]
    return [dict(r) for r in c.execute("select * from homes where " + " and ".join(sql), args)]


def analyze(pid):
    c = connect()
    s = c.execute("select * from homes where id=?", (pid,)).fetchone()
    if not s:
        return None
    s = dict(s)
    s["psf"] = s["value"] / s["sqft"]
    s["assessed"] = s.get("assessed") or s["value"]
    county = COUNTIES[s["county"]]

    rows, matched = _comps(c, s, pid, strict=True), "strict"
    if len(rows) < MIN_COMPS:
        rows, matched = _comps(c, s, pid, strict=False), "relaxed"

    def score(r):
        return abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs(r["year"] - s["year"]) / 40

    comps = sorted(rows, key=score)[:12]
    for r in comps:
        r["psf"] = r["value"] / r["sqft"]

    stats = c.execute("select * from nbhd_stats where county=? and nbhd=?", (s["county"], s["nbhd"])).fetchone()
    a = {"subject": s, "comps": comps, "status": "few", "label": label(s), "county": county, "matched": matched,
         "nbhd_stats": dict(stats) if stats and stats["protests"] >= 10 else None}
    if len(comps) < MIN_COMPS:
        return a

    med = st.median(r["psf"] for r in comps)
    target = round(med * s["sqft"], -3)
    rate, rate_source = tax_rate(c, s, county)
    # A homestead cap can keep the taxable (assessed) value below the appraised value. Lowering the
    # appraised value only saves money once it drops below the capped value.
    taxable_cut = max(0, s["assessed"] - target)
    high = round(taxable_cut * rate, -1)
    a.update(median_psf=med, target=target, excess=max(0, s["value"] - target),
             pct=(s["value"] - target) / s["value"], rate=rate, rate_source=rate_source,
             capped=s["assessed"] < s["value"], taxable_cut=taxable_cut,
             low=round(high * 0.5, -1), high=high, lower_count=sum(r["psf"] < s["psf"] for r in comps))
    exempt = set(filter(None, (s.get("exempt") or "").split(",")))
    a["limit"] = ("exempt" if rate_source == "exempt" else "frozen" if exempt & FROZEN
                  else "capped" if taxable_cut < a["excess"] else None)
    if a["pct"] < MIN_PCT:
        a["status"] = "ok"
    elif high < MIN_SAVINGS:
        a["status"] = "capped" if a["limit"] else "ok"
    else:
        a["status"] = "flag"
    return a


def county_stats(county_slug):
    rows = connect().execute("select * from county_stats where county=?", (county_slug,)).fetchall()
    return {r["kind"]: dict(r) for r in rows}
