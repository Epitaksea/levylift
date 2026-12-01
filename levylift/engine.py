"""Find a home and compare it with similar homes in its neighborhood."""
import statistics as st

import config as C
from config import COUNTIES, MIN_COMPS, MIN_PCT, MIN_SAVINGS, STATES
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


def parse_fix(args):
    """Owner corrections from their notice: {'value': ..., 'sqft': ...}, only sane numbers kept."""
    fix = {}
    for key, lo, hi in (("value", 10000, 50000000), ("sqft", 300, 20000)):
        raw = str(args.get(key) or "").replace(",", "").replace("$", "").strip()
        try:
            v = float(raw)
        except ValueError:
            continue
        if lo <= v <= hi:
            fix[key] = round(v)
    return fix


def fix_str(fix):
    return ";".join(f"{k}={v}" for k, v in sorted((fix or {}).items()))


def fix_from_str(text):
    return parse_fix(dict(p.split("=", 1) for p in (text or "").split(";") if "=" in p))


def analyze(pid, fix=None):
    fix = fix or {}
    c = connect()
    s = c.execute("select * from homes where id=?", (pid,)).fetchone()
    if not s:
        return None
    s = dict(s)
    s["psf"] = s["value"] / s["sqft"]
    s["assessed"] = s.get("assessed") or s["value"]
    county = COUNTIES[s["county"]]
    if county.get("live_year"):
        # The bulk file has last year's value; read this year's from the auditor's website.
        import live
        v = live.value(s["county"], s["acct"], county["live_year"]) or fix.get("value")
        if not v:
            return {"subject": s, "comps": [], "status": "unavailable", "label": label(s), "county": county,
                    "state": STATES[county["state"]], "basis": "sales", "nbhd_stats": None}
        if s.get("rate"):
            s["rate"] = s["rate"] * s["value"] / v  # about the same tax bill spread over the new value
        s["value"] = s["assessed"] = v
        s["psf"] = v / s["sqft"]
    if fix:
        s["record"] = {"value": s["value"], "sqft": s["sqft"]}
        if fix.get("value") and fix["value"] != s["value"]:
            if s.get("rate"):
                s["rate"] = s["rate"] * s["value"] / fix["value"]
            sales_state = STATES[county["state"]]["method"] == "sales"
            # Texas: a homestead cap keeps the taxable value at or below the appraised value
            s["assessed"] = fix["value"] if sales_state else min(s["assessed"], fix["value"])
            s["value"] = fix["value"]
        if fix.get("sqft"):
            s["sqft"] = fix["sqft"]
        s["psf"] = s["value"] / s["sqft"]
    if STATES[county["state"]]["method"] == "sales":
        a = analyze_sales(c, s, pid, county)
        a["fix"] = fix
        return a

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
         "state": STATES[county["state"]], "basis": "equity", "fix": fix,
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


# Ohio: compare the county's market value with what similar homes actually sold for.

def _sales_comps(c, s, pid, level):
    """level 0: same neighborhood, close match; 1: same neighborhood, looser; 2: wider area, looser."""
    county = COUNTIES[s["county"]]
    wide = county.get("nbhd_wide") if level == 2 else None
    sql = ["county=? and id!=? and sale_adj > 0 and sale_date between ? and ?",
           f"substr(nbhd, 1, {int(wide)})=?" if wide else "nbhd=?",
           "sqft between ? and ?", "abs(year - ?) <= ?"]
    args = [s["county"], pid, C.OH_SALES_FROM, C.OH_SALES_TO, (s["nbhd"] or "")[:wide] if wide else s["nbhd"],
            s["sqft"] * (0.8 if level == 0 else 0.75), s["sqft"] * (1.2 if level == 0 else 1.25), s["year"],
            15 if level == 0 else 25]
    if level in (0, 2) and s.get("cls"):  # the wider area only counts homes of the same style
        sql.append("cls=?")
        args.append(s["cls"])
    return [dict(r) for r in c.execute("select * from homes where " + " and ".join(sql), args)]


def _months(d1, d2):
    """Whole months between two YYYY-MM-DD dates."""
    return abs((int(d1[:4]) - int(d2[:4])) * 12 + int(d1[5:7]) - int(d2[5:7]))


def analyze_sales(c, s, pid, county):
    rows, matched = _sales_comps(c, s, pid, 0), "strict"
    if len(rows) < C.OH_MIN_SALES:
        rows, matched = _sales_comps(c, s, pid, 1), "relaxed"
    if len(rows) < C.OH_MIN_SALES and county.get("nbhd_wide"):
        rows, matched = _sales_comps(c, s, pid, 2), "wide"

    def score(r):
        return (abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs(r["year"] - s["year"]) / 40
                + _months(r["sale_date"], C.OH_LIEN_DATE) / 60)

    comps = sorted(rows, key=score)[:10]
    for r in comps:
        r["psf"] = r["sale_adj"] / r["sqft"]
    rate = s.get("rate") or county["tax_rate"]
    a = {"subject": s, "comps": comps, "status": "few", "label": label(s), "county": county,
         "state": STATES[county["state"]], "matched": matched, "basis": "sales", "nbhd_stats": None,
         "rate": rate, "rate_source": "actual" if s.get("rate") else "estimate", "capped": False, "limit": None}

    # The owner's own purchase near the January 1 value date is the strongest evidence in Ohio.
    own = s.get("sale_price") and (s.get("sale_date") or "") >= C.OH_OWN_SALE_FROM
    a["own_sale"] = {"price": s["sale_price"], "date": s["sale_date"]} if own else None

    if len(comps) >= C.OH_MIN_SALES:
        med = st.median(r["psf"] for r in comps)
        a.update(median_psf=med, target=round(med * s["sqft"], -3),
                 lower_count=sum(r["psf"] < s["psf"] for r in comps))
    if own and s["sale_price"] < s["value"] * (1 - C.OH_OWN_SALE_PCT):
        a.update(basis="own_sale", target=round(s["sale_price"], -2))
    elif own and s["sale_price"] > s["value"] * (1 + C.OH_OWN_SALE_PCT):
        a["status"], a["risk"] = "ok", "own_sale_higher"  # a complaint could raise the value
        return a
    elif own:
        # They paid about the county's value recently: the board will weigh that sale over other homes' sales.
        a["status"], a["risk"] = "ok", "own_sale_near"
        return a
    if not a.get("target"):
        return a

    cut = max(0, s["value"] - a["target"])
    high = round(cut * rate, -1)
    a.update(excess=cut, taxable_cut=cut, pct=cut / s["value"], high=high, low=round(high * 0.5, -1))
    bar = C.OH_OWN_SALE_PCT if a["basis"] == "own_sale" else C.OH_MIN_PCT
    a["status"] = "flag" if a["pct"] >= bar and high >= MIN_SAVINGS else "ok"
    if a["status"] == "flag" and a["basis"] == "sales" and matched == "wide":
        # Sales from the wider area are too mixed to bet a once-per-cycle complaint on.
        a["status"], a["thin"] = "few", True
    elif (a["status"] == "ok" and a["basis"] == "sales" and matched != "wide"
          and a["pct"] >= C.OH_BORDER_PCT and high >= MIN_SAVINGS):
        a["status"] = "borderline"
    return a


def county_stats(county_slug):
    rows = connect().execute("select * from county_stats where county=?", (county_slug,)).fetchall()
    return {r["kind"]: dict(r) for r in rows}
