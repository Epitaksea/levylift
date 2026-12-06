"""New Jersey: is a home's assessment above its town's Chapter 123 range?

Every town assesses at its own fraction of market value (its average ratio). A county board lowers an assessment
only when assessed value / market value is above the upper limit, 115% of the average ratio, and then sets it to
market value x the average ratio. Below the lower limit (85%) it must raise it. In a town whose revaluation or
reassessment takes effect this year, the ratio doesn't apply: the assessment should equal market value.

Market value comes from sales in the year before October 1 of the pre-tax year, three ways:
  own     the home's own usable sale in that year: the strongest evidence there is
  assess  sales in the same town of homes the assessor valued within 15% of this one (then 25%). This is the
          green check: in a backtest on 22,000 sales it was right about 58% of the time, but it fires rarely.
  sqft    sales in the same town of homes of similar size and age, by price per square foot. Fires more often,
          right about 1 time in 4. Shown as data, and used for the packet's case.
Boards don't accept assessments as evidence, only sales: the assessment match is how we pick the sales.
"""
import statistics as st

import config as C
from config import MIN_SAVINGS


def district(c, code):
    r = c.execute("select * from districts where code=?", (code,)).fetchone()
    return dict(r) if r else None


def parse_info(s):
    parts = (s.get("info") or "").split("|") + [""] * 5
    return {"block": parts[0], "lot": parts[1], "qual": parts[2], "lot_desc": parts[3], "building": parts[4]}


def parcel(s):
    i = parse_info(s)
    if not i["block"]:
        return ""
    return f"Block {i['block']}, Lot {i['lot']}" + (f", Qual. {i['qual']}" if i["qual"] else "")


def _block(r):
    """The tax-map block number: nearby blocks are usually nearby streets, so it breaks ties toward close sales."""
    b = (r.get("info") or "").split("|")[0].split(".")[0]
    return int(b) if b.isdigit() else 0


def _rows(c, sql, args):
    return [dict(r) for r in c.execute("select * from homes where " + sql, args)]


def _spread(vals):
    vals = sorted(vals)
    med = st.median(vals)
    q1, _, q3 = st.quantiles(vals, n=4, method="inclusive")
    return med, q3, (q3 - q1) / med if med else 0


def assess_estimate(c, s, pid, match_value):
    """Market value from sales of homes assessed like this one, in the same town."""
    base = ["county=? and nbhd=? and id!=? and sale_adj > 0 and sale_date between ? and ? and cls=?"]
    args = [s["county"], s["nbhd"], pid, C.NJ_SALES_FROM, C.NJ_SALES_TO, s["cls"]]
    rows = []
    for band in C.NJ_MATCH_BAND:
        rows = _rows(c, " and ".join(base + ["value between ? and ?"]),
                     args + [match_value * (1 - band), match_value * (1 + band)])
        if len(rows) >= C.NJ_MIN_SALES:
            break
    if len(rows) < C.NJ_MIN_SALES:
        return None
    b = _block(s)
    rows = sorted(rows, key=lambda r: abs(r["value"] / match_value - 1) + abs(_block(r) - b) / 100)[:10]
    mult = [r["sale_adj"] / r["value"] for r in rows]  # sale price per $1 the assessor put on it
    med, q3, spread = _spread(mult)
    scattered = spread > C.OH_SCATTER
    m = med + (q3 - med) / 2 if scattered else med  # sales vary: lean high, so the case doesn't overreach
    return {"kind": "assess", "comps": rows, "market": round(match_value * m, -3),
            "market_mid": round(match_value * med, -3), "scattered": scattered, "n": len(rows)}


def sqft_estimate(c, s, pid):
    """Market value from sales of similar-size homes in the same town, by price per square foot."""
    if not s.get("sqft"):
        return None
    rows = []
    for lo, hi, yrs in ((0.8, 1.2, 15), (0.75, 1.25, 25)):
        sql = ["county=? and nbhd=? and id!=? and sale_adj > 0 and sale_date between ? and ? and cls=?",
               "sqft between ? and ?"]
        args = [s["county"], s["nbhd"], pid, C.NJ_SALES_FROM, C.NJ_SALES_TO, s["cls"], s["sqft"] * lo, s["sqft"] * hi]
        if s.get("year"):
            sql.append("(year = 0 or abs(year - ?) <= ?)")
            args += [s["year"], yrs]
        rows = _rows(c, " and ".join(sql), args)
        if len(rows) >= C.NJ_MIN_SALES:
            break
    if len(rows) < C.NJ_MIN_SALES:
        return None
    b = _block(s)
    rows = sorted(rows, key=lambda r: abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs(_block(r) - b) / 100
                  + (abs(r["year"] - s["year"]) / 40 if r["year"] and s.get("year") else 0.1))[:10]
    for r in rows:
        r["psf"] = r["sale_adj"] / r["sqft"]
    med, q3, spread = _spread(r["psf"] for r in rows)
    scattered = spread > C.OH_SCATTER
    psf = med + (q3 - med) / 2 if scattered else med
    return {"kind": "sqft", "comps": rows, "market": round(psf * s["sqft"], -3), "market_mid": round(med * s["sqft"], -3),
            "median_psf": med, "target_psf": psf, "scattered": scattered, "n": len(rows)}


def analyze(c, s, pid, county, fix):
    from engine import label
    d = district(c, s["nbhd"])
    s["value_2026"] = (s.get("record") or {}).get("value") or s["value"]
    a = {"subject": s, "comps": [], "status": "few", "label": label(s), "county": county,
         "state": C.STATES["NJ"], "basis": "nj", "matched": "town", "nbhd_stats": None, "capped": False,
         "limit": None, "fix": fix, "info": parse_info(s), "parcel": parcel(s)}
    if not d:
        a["status"] = "unavailable"
        return a
    reval = s["nbhd"] in C.NJ_REVAL_2027
    if fix.get("value") and not reval and d["avg"] < 85 and fix["value"] > s["value_2026"] * 1.25:
        reval = True  # a much higher new assessment in a town assessed well under market: a revaluation
    avg, lo, hi = (100.0, 100.0, 100.0) if reval else (d["avg"], d["lo"], d["hi"])
    rate = s.get("rate") or d.get("rate") or county["tax_rate"]
    a.update(town=d["name"], reval=reval, avg=avg, lo=lo, hi=hi, ratio_avg=d["avg"], rate=rate,
             rate_source="actual" if s.get("rate") or d.get("rate") else "estimate",
             value_year=C.NJ_TAX_YEAR if fix.get("value") else C.NJ_VALUE_YEAR,
             stale=reval and not fix.get("value"),
             deadline="May 1, 2027" if reval else C.STATES["NJ"]["deadline"])
    a["implied"] = round(s["value"] / (avg / 100), -3)  # the market value the assessment stands for

    own = None
    if s.get("sale_price") and C.NJ_SALES_FROM <= (s.get("sale_date") or "") <= C.NJ_SALES_TO:
        own = {"kind": "own", "market": s["sale_price"], "market_mid": s["sale_price"], "comps": [],
               "price": s["sale_price"], "date": s["sale_date"]}
    a["own_sale"] = own
    est = {"assess": assess_estimate(c, s, pid, s["value_2026"]), "sqft": sqft_estimate(c, s, pid), "own": own}
    for e in est.values():
        if e:
            e["ratio"] = s["value"] / e["market"] * 100
            e["ratio_mid"] = s["value"] / e["market_mid"] * 100
    a["est"] = est
    have = [e for e in est.values() if e]
    if not have:
        return a

    # Filing would likely get the assessment raised: the home's own sale says so, or every estimate does, by a
    # wide margin. The one case where we don't sell a packet.
    if own:
        a["raise"] = own["ratio"] < lo
    else:
        a["raise"] = all(e["ratio_mid"] < lo * (1 - C.NJ_RAISE_MARGIN) for e in have)

    # The case: the owner's sale if there is one; otherwise the lowest market value the sales support. What the
    # board sees is the (at most five) sales filed with the form, so the case's market value comes from those.
    for e in have:
        case_market(e, s)
    cands = [e for e in have if e["kind"] != "own"]
    case = own or min(cands, key=lambda e: e["case_market"])
    green = own or est["assess"]
    if (not a["raise"] and not a["stale"] and green and green["ratio"] > hi * (1 + C.NJ_FLAG_MARGIN)
            and _outcome(green, s, avg, hi, rate)["file"]):
        a["status"] = "flag"
        case = green
        a["strength"] = "strong" if own or (green["n"] >= C.NJ_STRONG_SALES and not green["scattered"]) else "good"
    else:
        a["status"] = "ok"
    a.update(_outcome(case, s, avg, hi, rate))
    # Say "file" only if no estimate puts the home under the lower limit: when the methods disagree that much, the
    # board may well side with the higher value, and then it must raise the assessment.
    a["split"] = not own and any(e["ratio_mid"] < lo for e in cands)
    a["file"] = a["file"] and not a["raise"] and not a["stale"] and not a["split"]
    if a["status"] == "flag" and not a["file"]:
        a["status"] = "ok"
    a["case"] = case["kind"]
    a["comps"] = (case["comps"] or (est["assess"] or est["sqft"] or {}).get("comps", []))[:FILED]
    if case["kind"] == "sqft":
        a.update(median_psf=case["filed_psf"], target_psf=case["filed_target_psf"])
    a["risk"] = "raise" if a["raise"] else None
    a["lower_count"] = sum((r.get("sale_adj") or 0) < a["implied"] for r in a["comps"])
    return a


FILED = 5  # Form A-1 takes at most five comparable sales


def case_market(e, s):
    """The market value the filed sales show: their median price (assessment-matched sales) or median price per
    square foot times the home's living area. Leans high when they vary, so the case doesn't overreach."""
    if e["kind"] == "own":
        e["case_market"] = e["price"]
        return
    filed = e["comps"][:FILED]
    vals = [r["sale_adj"] / r["sqft"] for r in filed] if e["kind"] == "sqft" else [r["sale_adj"] for r in filed]
    med, q3, spread = _spread(vals)
    m = med + (q3 - med) / 2 if spread > C.OH_SCATTER else med
    if e["kind"] == "sqft":
        e["filed_psf"], e["filed_target_psf"] = med, m
        m *= s["sqft"]
    e["case_market"] = round(m, -3)


def _outcome(e, s, avg, hi, rate):
    market = e["case_market"]
    ratio = s["value"] / market * 100
    target = min(round(market * avg / 100, -2), s["value"])
    cut = max(0, s["value"] - target)
    high = round(cut * rate, -1)
    return {"market": market, "ratio": ratio, "target": target, "excess": cut, "taxable_cut": cut, "high": high,
            "low": round(high * 0.5, -1), "pct": cut / s["value"] if s["value"] else 0,
            "file": ratio > hi and high >= MIN_SAVINGS}


def filing_fee(value):
    return next(fee for limit, fee in C.NJ_FILING_FEES if value < limit)
