"""A home's current tax-year value, read live from the county auditor's website.

Used for counties whose bulk download still carries last year's values (Hamilton's monthly tax file is
tax year 2025 until the county rolls it over). One request per home checked, cached in the database.
"""
import re
import time
import urllib.request

from data import connect

UA = {"User-Agent": "Mozilla/5.0 (compatible; LevyLift/1.0; +https://levylift.com)"}
FRESH = 3 * 86400  # re-read after this many seconds

SOURCES = {
    "hamilton-oh": {
        "url": "https://wedge.hcauditor.org/view/re/{acct}/{year}/summary",
        "pattern": r"Market Total Value(?:\s|<[^>]*>)*\$?([\d,]{4,})",
    },
}


def _table(c):
    c.execute("""create table if not exists live_values(county text, acct text, year integer, value real,
                 fetched real, primary key(county, acct, year))""")


def parse(county, html, year):
    src = SOURCES[county]
    if f"{year} Payable" not in html:  # make sure the page is for the tax year we asked about
        return None
    m = re.search(src["pattern"], html, re.S)
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return v if v >= 1000 else None


def value(county, acct, year, allow_stale=False):
    """The home's market value for `year`, or None if the site can't be read right now."""
    if county not in SOURCES:
        return None
    c = connect()
    _table(c)
    row = c.execute("select value, fetched from live_values where county=? and acct=? and year=?",
                    (county, acct, year)).fetchone()
    if row and (allow_stale or time.time() - row["fetched"] < FRESH):
        return row["value"]
    try:
        req = urllib.request.Request(SOURCES[county]["url"].format(acct=acct, year=year), headers=UA)
        with urllib.request.urlopen(req, timeout=8) as r:
            v = parse(county, r.read().decode("utf-8", "replace"), year)
    except Exception:
        v = None
    if v:
        c.execute("insert or replace into live_values values(?,?,?,?,?)", (county, acct, year, v, time.time()))
        c.commit()
        return v
    return row["value"] if row else None
