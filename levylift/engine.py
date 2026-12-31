"""Find a home and compare it with similar homes in its neighborhood."""
import math
import re
import statistics as st

import config as C
from config import COUNTIES, MIN_COMPS, MIN_PCT, MIN_SAVINGS, STATES
from data import connect, norm

FROZEN = {"OV65", "OV65S", "DP"}   # exemptions that freeze tax for entities with a ceiling
FULLY_EXEMPT = {"DVHS", "EX", "EX-XV"}


CAPS = re.compile(r"\b(Nw|Ne|Sw|Se|Us|Ii|Iii)\b")


def tidy_address(a):
    """'731 Nw Renfro St' -> '731 NW Renfro St': the county files title-case directions and route names."""
    return CAPS.sub(lambda m: m.group(1).upper(), a) if a else a


def home_row(r):
    d = dict(r)
    if d.get("address"):
        d["address"] = tidy_address(d["address"])
    return d


def label(r):
    return f'{r["address"]}, {r["city"]}' if r.get("city") else r["address"]


def _prefix(c, q, limit):
    """Addresses starting with q, using the index (q is already normalized)."""
    # Homes of a county this code doesn't know (data published ahead of, or after rolling back, its settings) are
    # left out rather than breaking the search.
    return [r for r in c.execute("select * from homes where addr_n >= ? and addr_n < ? order by addr_n limit ?",
                                 (q, q + "\x7f", limit)).fetchall() if r["county"] in COUNTIES]


US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
                "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
STATE_NAMES = {"OHIO": "OH", "TEXAS": "TX", "ILLINOIS": "IL", "MARYLAND": "MD"}
DIRECTIONS = {"N", "S", "E", "W", "NE", "NW", "SE", "SW"}


def place_hint(q):
    """What the person typed after the street: ('OH', 'SPRINGFIELD'), ('other', None) for a state we don't
    cover, or (None, None). Reads a ZIP code, a state code or name, and the city."""
    parts = [p.strip() for p in (q or "").split(",")]
    tail = " ".join(parts[1:]).upper()
    state = None
    m = re.search(r"\b(\d{5})(?:-\d{4})?\b", tail)
    if m:
        z = int(m.group(1))
        state = ("OH" if 43000 <= z <= 45999 else "TX" if 75000 <= z <= 79999 or 88500 <= z <= 88599
                 else "IL" if 60000 <= z <= 62999 else "MD" if 20600 <= z <= 21999 else "other")
    alpha = re.findall(r"[A-Z]+", tail)
    if alpha and alpha[-1] in STATE_NAMES:
        state = STATE_NAMES[alpha[-1]]
    elif alpha and alpha[-1] in US_STATES and len(alpha) >= 1 and (len(parts) > 2 or len(alpha) > 1 or
                                                                  re.search(r"\d{5}", tail)):
        state = alpha[-1] if alpha[-1] in ("OH", "TX", "IL", "MD") else "other"
    city = None
    if len(parts) > 1:
        c = re.sub(r"\b\d{5}(-\d{4})?\b", "", parts[1].upper())
        c = re.sub(r"\s+(OH|TX|OHIO|TEXAS|MD|MARYLAND)\s*$", "", c).strip()
        if c and not (c in US_STATES or c in STATE_NAMES):
            city = norm(c)
    return state, city


_cities = None


# First three ZIP digits each county's homes use, so "Springfield, OH 45506" (Clark County) isn't taken for
# Springfield Township in Hamilton County.
ZIP3 = {"collin": "750", "dallas": "750 751 752 753", "harris": "770 772 773 774 775", "tarrant": "760 761",
        "travis": "786 787", "franklin-oh": "430 432", "hamilton-oh": "450 452", "summit-oh": "440 442 443",
        "cuyahoga-oh": "440 441", "delaware-oh": "430 433", "fairfield-oh": "430 431", "stark-oh": "446 447", "cook-il": "600 601 602 603 604 605 606 607 608",
        "greene-oh": "453", "lorain-oh": "440", "licking-oh": "430 431", "wayne-oh": "446 442",
        "clermont-oh": "451 452", "union-oh": "430 433", "logan-oh": "433 430 453"}


def covered_city(state, city, zipcode=None):
    """The county we cover for a city name typed in a search ("CINCINNATI" -> Hamilton), or None.
    Lets a failed search say "we couldn't find that address" instead of "we don't cover your city"."""
    global _cities
    if not city:
        return None
    if _cities is None:
        import json
        import data
        found = {}
        try:  # written when the data is downloaded; without it, fall back to the plain "not covered" message
            for county, name, n in sorted(json.load(open(data.CITIES)), key=lambda r: -r[2]):
                if county in COUNTIES:
                    found.setdefault((COUNTIES[county]["state"], norm(name)), county)
        except (OSError, ValueError):
            pass
        _cities = found
    if state:
        slug = _cities.get((state, city))
    else:
        slug = next((v for (st, c), v in _cities.items() if c == city), None)
    if slug and zipcode and slug in ZIP3 and zipcode[:3] not in ZIP3[slug].split():
        return None
    return COUNTIES[slug] if slug else None


def find(q):
    """Match the street address. Drops trailing words (a unit or a typo) but never below the house number and
    street name, and keeps to the state and city the person typed, when they typed one."""
    words = norm((q or "").split(",")[0]).split()
    state, city = place_hint(q)
    if state == "other":
        return []
    keep = 3 if len(words) > 2 and words[1] in DIRECTIONS else 2
    c = connect()
    typed = " ".join(words)
    rows = []
    for variant in _ordinal_variants(words):
        rows = _find_words(c, variant, keep, state, city)
        if rows:
            break
    def good(r):  # the whole typed street matched, in the city they typed (if they typed one)
        return (norm(r.get("address") or "").startswith(typed.split(" ", 1)[0])
                and all(w in norm(r.get("address") or "").split() for w in words[1:])
                and (not city or norm(r.get("city") or "") == city))
    if any(good(r) for r in rows):
        return rows
    first = rows
    # Nothing as typed: people often leave off the street's direction (5859 BRYN MAWR AVE for 5859 W BRYN
    # MAWR AVE), or add one the county doesn't use. Try those, and let the person pick if more than one fits.
    found, seen = [], set()
    for variant in _direction_variants(words):
        for v in _ordinal_variants(variant):
            for r in _find_words(c, v, 3 if v[1:2] and v[1] in DIRECTIONS else 2, state, city):
                if r["id"] not in seen:
                    seen.add(r["id"])
                    found.append(r)
            if found:
                break
    best = [r for r in found if good(r) or (city and norm(r.get("city") or "") == city)]
    if best:
        return best[:8]
    return (first or found)[:8]


def _direction_variants(words):
    """The address with the direction after the house number dropped, or each direction added."""
    if len(words) < 2 or not words[0][:1].isdigit():
        return
    if words[1] in DIRECTIONS:
        if len(words) > 2:
            yield [words[0]] + words[2:]
        return
    for d in ("N", "S", "E", "W"):
        yield [words[0], d] + words[1:]


def _ordinal_variants(words):
    """Counties write numbered streets both ways (E 178TH ST, E 178 ST): try as typed, then the other way."""
    yield words
    alt = [re.sub(r"^(\d+)(ST|ND|RD|TH)$", r"\1", w) if i else w for i, w in enumerate(words)]
    if alt != words:
        yield alt
    else:
        def ordinal(n):
            n = int(n)
            return f"{n}{'TH' if 10 <= n % 100 <= 20 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')}"
        alt = [ordinal(w) if i and w.isdigit() and i < len(words) - 1 else w for i, w in enumerate(words)]
        if alt != words:
            yield alt


def _find_words(c, words, keep, state, city):
    while len(words) >= keep:
        rows = [home_row(r) for r in _prefix(c, " ".join(words), 200)]
        if state:
            rows = [r for r in rows if COUNTIES[r["county"]]["state"] == state]
        if rows:
            if city:  # the city they typed first; other places on the same street after
                rows.sort(key=lambda r: norm(r.get("city") or "") != city)
                same = [r for r in rows if norm(r.get("city") or "") == city]
                if same:
                    rows = same
            return rows[:8]
        words = words[:-1]
    return []


def suggest(q, limit=6):
    q = norm((q or "").split(",")[0])
    if len(q) < 3:
        return []
    c = connect()
    rows = list(_prefix(c, q, limit))
    if not rows:  # same direction fallback as find()
        for variant in _direction_variants(q.split()):
            rows += [r for r in _prefix(c, " ".join(variant), limit) if r["id"] not in {x["id"] for x in rows}]
        rows = rows[:limit]
    return [{"id": r["id"], "label": f'{label(home_row(r))}, {COUNTIES[r["county"]]["state"]}'} for r in rows]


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
    return [home_row(r) for r in c.execute("select * from homes where " + " and ".join(sql), args)]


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
    if not s or s["county"] not in COUNTIES:  # a county whose settings this code doesn't have
        return None
    s = home_row(s)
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
            # Texas: a homestead cap keeps the taxable value at or below the appraised value. Maryland keeps
            # today's taxable assessment: the new value phases in from it (see md_savings).
            if county["state"] != "MD":
                s["assessed"] = fix["value"] if sales_state else min(s["assessed"], fix["value"])
            s["value"] = fix["value"]
        if fix.get("sqft"):
            s["sqft"] = fix["sqft"]
        s["psf"] = s["value"] / s["sqft"]
    size_fix = None
    if fix.get("sqft") and s.get("record"):
        ratio = fix["sqft"] / s["record"]["sqft"]
        size_fix = "smaller" if ratio < 0.97 else "bigger" if ratio > 1.03 else None
    if STATES[county["state"]]["method"] == "sales":
        a = analyze_sales(c, s, pid, county)
        a["fix"] = fix
        # A recent purchase already prices the real house, so a size the county undercounts only matters when the
        # case rests on neighbors' sales: then the value is likely low, and the page says don't file.
        a["size_fix"] = size_fix if not (size_fix == "bigger" and a.get("basis") == "own_sale") else None
        if a["size_fix"] == "bigger" and a.get("status") in ("flag", "borderline"):
            a["status"] = "ok"
        # The county's data is a year behind: the result uses last year's value until the owner enters this year's.
        import data
        year = a["state"]["year"]
        a["year"] = year
        a["data_year"] = data.county_year(s["county"]) or county.get("bulk_year", year)
        a["value_year"] = year if fix.get("value") else a["data_year"]
        a["stale"] = a["value_year"] < year
        a["township"] = cook_township(s) if s["county"] == "cook-il" else None
        if county["state"] == "MD":
            md_adjust(a)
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
    a["strength"] = case_strength(a)
    return a


# Ohio: compare the county's market value with what similar homes actually sold for.

def _sales_comps(c, s, pid, level):
    """level 0: same neighborhood, close match; 1: same neighborhood, looser; 2: wider area, looser; 3: wider still
    (counties with "nbhd_wider"), looser."""
    county = COUNTIES[s["county"]]
    wide = county.get("nbhd_wide") if level == 2 else county.get("nbhd_wider") if level == 3 else None
    sql = ["county=? and id!=? and sale_adj > 0 and sale_date between ? and ?",
           f"substr(nbhd, 1, {int(wide)})=?" if wide else "nbhd=?",
           "sqft between ? and ?", "abs(year - ?) <= ?"]
    st_ = STATES[county["state"]]
    args = [s["county"], pid, st_["sales_from"], st_["sales_to"], (s["nbhd"] or "")[:wide] if wide else s["nbhd"],
            s["sqft"] * (0.8 if level == 0 else 0.75), s["sqft"] * (1.2 if level == 0 else 1.25), s["year"],
            15 if level == 0 else 25]
    if level in (0, 2, 3) and s.get("cls"):  # the wider area only counts homes of the same style
        sql.append("cls=?")
        args.append(s["cls"])
    return [home_row(r) for r in c.execute("select * from homes where " + " and ".join(sql), args)]


def _months(d1, d2):
    """Whole months between two YYYY-MM-DD dates."""
    return abs((int(d1[:4]) - int(d2[:4])) * 12 + int(d1[5:7]) - int(d2[5:7]))


def _drop_outliers(rows):
    """Leave out sales priced per square foot at more than double, or under half, the middle of the candidates:
    a mansion or a teardown among ordinary homes. The median barely moves, but a board reading the table would
    question the whole list. Keeps everything when too few sales would be left."""
    if len(rows) < C.OH_MIN_SALES + 2:
        return rows, 0
    med = st.median(r["sale_adj"] / r["sqft"] for r in rows)
    keep = [r for r in rows if 0.5 * med <= r["sale_adj"] / r["sqft"] <= 2 * med]
    return (keep, len(rows) - len(keep)) if len(keep) >= C.OH_MIN_SALES else (rows, 0)


def analyze_sales(c, s, pid, county):
    rows, matched = _sales_comps(c, s, pid, 0), "strict"
    if len(rows) < C.OH_MIN_SALES:
        rows, matched = _sales_comps(c, s, pid, 1), "relaxed"
    if len(rows) < C.OH_MIN_SALES and county.get("nbhd_wide"):
        rows, matched = _sales_comps(c, s, pid, 2), "wide"
    wider = False
    if len(rows) < C.OH_MIN_SALES and county.get("nbhd_wider"):
        rows, matched, wider = _sales_comps(c, s, pid, 3), "wide", True

    rows, dropped = _drop_outliers(rows)

    def score(r):
        return (abs(r["sqft"] - s["sqft"]) / s["sqft"] + abs(r["year"] - s["year"]) / 40
                + _months(r["sale_date"], STATES[county["state"]]["lien"]) / 60)

    comps = sorted(rows, key=score)[:10]
    for r in comps:
        r["psf"] = r["sale_adj"] / r["sqft"]
    rate = s.get("rate") or county["tax_rate"]
    a = {"subject": s, "comps": comps, "status": "few", "label": label(s), "county": county,
         "state": STATES[county["state"]], "matched": matched, "basis": "sales", "nbhd_stats": None,
         "rate": rate, "rate_source": "actual" if s.get("rate") else "estimate", "capped": False, "limit": None,
         "outliers_dropped": dropped, "wider": wider}

    # The owner's own purchase near the January 1 value date is the strongest evidence in Ohio.
    own = s.get("sale_price") and (s.get("sale_date") or "") >= STATES[county["state"]]["own_from"]
    a["own_sale"] = {"price": s["sale_price"], "date": s["sale_date"]} if own else None

    if len(comps) >= C.OH_MIN_SALES:
        psfs = sorted(r["psf"] for r in comps)
        med = st.median(psfs)
        q1, _, q3 = st.quantiles(psfs, n=4, method="inclusive")
        spread = (q3 - q1) / med
        # Widely scattered sales invite "were those fixer-uppers?" from the board, and a partial win. Then ask
        # for a value halfway between the median and the upper quartile: still backed by most of the sales, and
        # far more likely to be accepted than the bare median.
        scattered = spread > C.OH_SCATTER
        target_psf = med + (q3 - med) / 2 if scattered else med
        a.update(median_psf=med, q3_psf=q3, spread=spread, target_psf=target_psf,
                 target_basis="conservative" if scattered else "median",
                 target=round(target_psf * s["sqft"], -3),
                 lower_count=sum(r["psf"] < s["psf"] for r in comps),
                 above_target=sum(r["psf"] > target_psf for r in comps))
    if own and s["sale_price"] < s["value"] * (1 - C.OH_OWN_SALE_PCT):
        # When similar homes sold for more than the county's value, those sales argue against the owner: the
        # case rests on the purchase alone and the packet leaves them out.
        a["comps_against"] = bool(a.get("target") and a["target"] > s["value"])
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
    a["strength"] = case_strength(a)
    return a


def md_savings(a, value=None, target=None):
    """Maryland: what a win saves over the three tax years of the cycle, as [year 1, year 2, year 3].

    An increase phases in a third a year; a decrease takes effect at once. A homestead owner's taxable assessment
    can't rise faster than the homestead cap (10% for state tax, the county's own cap, often 0-5%, for county
    tax), counted from today's taxable assessment (estimated by the loader: the open data has no tax roll). So a long-time owner whose credit already holds the taxable
    value far below the market value may save little or nothing from a lower value."""
    s, county = a["subject"], a["county"]
    old, new = s.get("lot") or s["value"], value or s["value"]
    target = a["target"] if target is None else target
    taxable = s.get("assessed") or old
    homestead = bool(s.get("hs"))

    def phased(v, k):
        return old + (v - old) * k / 3 if v > old else v

    out = []
    for k in (1, 2, 3):
        saved = 0.0
        # County tax: the cap counts from today's (estimated) taxable assessment. State tax: its 10% cap rarely
        # held last cycle's increase back, so it counts from the full value.
        for rate, cap, base in ((county["md_county_rate"], county["md_cap"], taxable), (C.MD_STATE_RATE, 0.10, old)):
            before, after = phased(new, k), phased(min(target, new), k)
            if homestead:
                limit = base * (1 + cap) ** k
                before, after = min(before, limit), min(after, limit)
            saved += rate * max(0.0, before - after)
        out.append(round(saved, -1))
    return out


def md_adjust(a):
    """Maryland: only Group 3 (reassessed for 2027) can appeal now; the old value can't be judged against sales
    adjusted to 2027; and savings follow the phase-in and the homestead cap. Sets a["md_hold"] when there's no
    verdict to give ("not_g3", "stale", "capped"), with status "hold" so nothing is sold."""
    s = a["subject"]
    a["md_hold"] = None
    if "g3" not in (s.get("entities") or "").split(","):
        a["md_hold"], a["status"] = "not_g3", "hold"
        return
    if a["stale"]:
        if a.get("target"):
            # The new value at which this home would start to look high against the sales
            a["md_hint"] = round(a["target"] / (1 - C.OH_MIN_PCT), -3)
        a["md_hold"], a["status"] = "stale", "hold"
        return
    thin = a["status"] == "few" and a.get("thin")
    if not a.get("target") or (a["status"] not in ("flag", "borderline", "ok") and not thin) or a.get("risk"):
        return
    years = md_savings(a)
    a["md_years"], a["md_total"] = years, sum(years)
    a["low"], a["high"] = years[0], years[2]
    if (a["status"] in ("flag", "borderline") or thin) and a["md_total"] < C.MD_MIN_TOTAL:
        # The sales point lower, but the homestead cap already holds the taxable value below either figure.
        a["md_hold"], a["status"] = "capped", "hold"
        a["strength"] = None


def case_strength(a):
    """'strong' or 'good', for a flagged home: how well the evidence should hold up at a hearing."""
    if a.get("status") != "flag":
        return None
    if a["basis"] == "own_sale":
        return "strong"  # the owner's own recent arm's-length purchase is the best evidence there is
    comps = a.get("comps") or []
    if a["basis"] == "sales":
        ok = (len(comps) >= C.OH_STRONG_SALES and a.get("target_basis") == "median"
              and a["lower_count"] >= 0.75 * len(comps) and a.get("matched") != "wide")
    else:  # Texas unequal appraisal
        ok = len(comps) >= C.MIN_COMPS + 3 and a.get("lower_count", 0) >= 0.75 * len(comps)
    return "strong" if ok else "good"


def cook_township(s, today=None):
    """The home's Cook County township and where its Board of Review window stands: {"name", "status": open /
    closed / upcoming, "opens", "closes"} (dates as ISO strings, closes may be None), or None if unknown."""
    import datetime
    from zoneinfo import ZoneInfo
    name = C.COOK_TOWNSHIPS.get(str(s.get("nbhd") or "")[:2])
    if not name:
        return None
    today = today or datetime.datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    opens, closes = C.COOK_BOR_WINDOWS.get(name, (None, None))
    # A window with no announced close is about 30 days long.
    last = closes or (datetime.date.fromisoformat(opens) + datetime.timedelta(days=31)).isoformat() if opens else None
    status = "upcoming" if not opens or today < opens else "closed" if today > last else "open"
    return {"name": name, "status": status, "opens": opens, "closes": closes}


def raise_risk(a):
    """Whether filing would likely get an Ohio value raised: the owner bought for more than the county's value, or
    similar homes sold for well above it. The only case where we don't sell a packet."""
    if not a or a["state"]["method"] != "sales":
        return False
    if a.get("risk") == "own_sale_higher":
        return True
    if a.get("size_fix") == "bigger":  # the county's record undercounts the home: a board could correct it upward
        return True
    if C.OH_RAISE_RISK is None:
        return False
    return bool(a.get("target")) and a["target"] > a["subject"]["value"] * (1 + C.OH_RAISE_RISK)


def condition_offer(a):
    """Whether an Ohio or Cook County home the sales call fair or borderline could still have a case from serious repairs.

    The sales of similar homes show what this one would sell for in typical condition (a["target"]). A condition
    case asks for that value less the documented repairs, so it only makes sense when the repairs are big enough
    to bring it below the county's value, by enough to be worth filing. Returns None when this doesn't apply, else:
    base: the typical-condition value from the sales; need: the repair total where a complaint starts to make
    sense; per10k: yearly savings for each $10,000 of repairs past that point; ok: whether to offer a packet."""
    if (not a or a["state"]["code"] not in ("OH", "IL") or a.get("status") not in ("ok", "borderline", "few")
            or a.get("risk") == "own_sale_higher"):
        return None
    value, rate = a["subject"]["value"], a["rate"]
    # Without enough comparable sales, the county's own value is the starting point.
    base = a["target"] if a.get("basis") == "sales" and a.get("target") and a.get("median_psf") else value
    need = math.ceil((max(0.0, base - value) + MIN_SAVINGS / rate) / 1000) * 1000
    return {"base": base, "need": need, "per10k": round(10000 * rate, -1), "ok": not raise_risk(a)}


def condition_request(base, value, rate, repairs):
    """(requested value, yearly savings if the board agrees in full, capped) for a condition complaint.
    requested is None when the repairs don't bring the sales-based value far enough below the county's."""
    floor = value * (1 - C.OH_CONDITION_MAX_CUT)
    req = round(max(floor, base - repairs), -2)
    savings = round(max(0.0, value - req) * rate, -1)
    if req >= value or savings < MIN_SAVINGS:
        return None, savings, False
    return req, savings, base - repairs < floor


def county_stats(county_slug):
    rows = connect().execute("select * from county_stats where county=?", (county_slug,)).fetchall()
    return {r["kind"]: dict(r) for r in rows}


def sales_math(a, first_person=False):
    """The sales argument in one or two sentences, for the statement, the DTE 1 and the hearing script."""
    s, n = a["subject"], len(a["comps"])
    who = "my home's" if first_person else "the property's"
    kind = a["county"].get("sales_kind") or ("recorded" if a["county"].get("sales_note") else "valid, arm's-length")
    base = (f"{n} {kind} sales of comparable homes sold for a median of ${a['median_psf']:,.0f} per "
            f"square foot, adjusted to January 1, {a.get('year') or C.VALUE_YEAR}.")
    if a.get("target_basis") == "conservative":
        return (base + f" Because these sales vary, the requested value uses a conservative ${a['target_psf']:,.0f} "
                f"per square foot, above the median, with only {a['above_target']} of the {n} sales higher. "
                f"Applied to {who} {s['sqft']:,.0f} square feet, that is ${a['target']:,.0f}.")
    return base + f" Applied to {who} {s['sqft']:,.0f} square feet, the median gives ${a['target']:,.0f}."


def parcel_number(s):
    """The parcel number as the county prints it on the tax bill, or "" when our data doesn't carry it."""
    acct, county = str(s.get("acct") or ""), s.get("county")
    d = re.sub(r"\D", "", acct)
    a = re.sub(r"[^0-9A-Za-z]", "", acct).upper()
    if county == "hamilton-oh" and len(a) == 13:  # book-page-parcel-multi; pages can carry a letter (0A06)
        return f"{a[:3]}-{a[3:7]}-{a[7:11]}-{a[11:]}"
    if county == "cuyahoga-oh" and len(d) == 8:
        return f"{d[:3]}-{d[3:5]}-{d[5:]}"
    if county == "summit-oh" and len(d) == 7:
        return f"{d[:2]}-{d[2:]}"
    if county == "cook-il" and len(d) == 14:  # Cook County PIN: 17-05-217-004-0000
        return f"{d[:2]}-{d[2:4]}-{d[4:7]}-{d[7:10]}-{d[10:]}"
    if county == "delaware-oh":
        return ""  # the county's public layer has only part of the parcel number
    return acct
