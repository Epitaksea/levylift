"""Levy Lift settings. Anything marked VERIFY must be checked before launch."""
import os

BRAND = "Levy Lift"
DOMAIN = "levylift.com"
COMPANY = os.getenv("COMPANY_NAME", "Levy Lift")  # put your LLC's legal name here
PRICE = 49  # USD, one-time, per property
GUARANTEE = True  # refund on request when the packet recommends not filing (AppealDesk-style). Not tied to the appeal result.
VALUE_YEAR = 2026  # the appraisal year of the data you loaded. Update when new values come out.

# Each state works differently. "open" turns packet sales on or off for the whole state: when it's off,
# homes still get the free check, and flagged homes are offered an email alert instead of a packet.
# Everything marked VERIFY changes yearly.
STATES = {
    "TX": {
        "code": "TX", "name": "Texas", "slug": "texas",
        "open": False,            # Texas waitlist mode until 2027 values come out
        "opens": "April 2027",    # VERIFY: when 2027 appraisal notices arrive
        "method": "equity",       # compare appraised values of similar homes (unequal appraisal)
        "value_label": "appraised value", "authority": "appraisal district",
        "board": "Appraisal Review Board", "action": "protest",
        # VERIFY every year. Texas law sets this statewide; the notice shows each owner's exact date.
        "deadline": "May 15, or 30 days after your appraisal notice was delivered, whichever is later",
        "season": {"months": [3, 4], "note": "Notices arrive", "deadline_month": 4, "deadline_frac": 0.5, "deadline": "Usual deadline: May 15"},
        "steps": [
            "Find your appraisal notice and your property account number.",
            "File a Notice of Protest with the {district}, online or on the state protest form (Form 50-132). "
            "Choose the reasons for incorrect value and unequal appraisal.",
            "Upload or bring this packet as your evidence for the informal review or the Appraisal Review Board "
            "hearing.",
            "Ask for the requested value in this packet, and point to the similar homes appraised lower per square "
            "foot.",
            "Keep a copy of everything you submit and the written decision you receive.",
        ],
    },
    "OH": {
        "code": "OH", "name": "Ohio", "slug": "ohio",
        "open": True,
        "opens": "",
        "method": "sales",        # compare with recent sales of similar homes (market value)
        "value_label": "market value", "authority": "county auditor",
        "board": "Board of Revision", "action": "complaint",
        # VERIFY: complaints about tax year 2026 values are due March 31, 2027 (ORC 5715.19).
        "deadline": "March 31, 2027",
        "season": {"months": [0, 1, 2], "note": "Filing window", "deadline_month": 2, "deadline_frac": 1.0, "deadline": "Deadline: March 31"},
        "steps": [
            "Find your parcel number on the {district}'s website or your tax bill.",
            "Fill out the Complaint Against the Valuation of Real Property (Ohio form DTE 1). Enter the requested "
            "value from this packet as your opinion of value as of January 1, {year}.",
            "File it with the {board} by March 31. {filing}",
            "Attach this packet, plus your closing statement if you bought the home recently.",
            "Watch for your hearing notice. Bring copies of this packet, ask for the requested value and walk the "
            "board through the comparable sales.",
            "Keep a copy of everything you submit and the written decision you receive.",
        ],
    },
    "NJ": {
        "code": "NJ", "name": "New Jersey", "slug": "new-jersey",
        "open": True,
        "opens": "",
        "method": "nj",           # Chapter 123: assessed value vs. market value from sales, against the town's ratio
        "value_label": "assessment", "authority": "tax assessor",
        "board": "County Board of Taxation", "action": "appeal",
        # VERIFY yearly. Form A-1 instructions: April 1; May 1 where a town-wide revaluation or reassessment took
        # effect. Burlington, Gloucester and Monmouth use January 15 and aren't covered for 2027.
        "deadline": "April 1, 2027",
        "season": {"months": [1, 2], "note": "Filing window", "deadline_month": 3, "deadline_frac": 0.0, "deadline": "Deadline: April 1"},
        "steps": [],
    },
}

# Counties Levy Lift knows about. A county only shows as covered once its data is loaded
# (python data.py build <county>). tax_rate is a fallback when a home's own rate isn't in the data.
COUNTIES = {
    "collin": {"name": "Collin County", "district": "Collin Central Appraisal District", "tax_rate": 0.020,
               # Real data from the Texas Open Data Portal: `python data.py fetch collin`.
               # Each spring, point "homes" at the new year's dataset and update "year".
               "source": {"domain": "data.texas.gov", "year": 2026, "homes": "5tkr-3759",
                          "entities": "6jr2-fr7b", "protests": "xmrt-bxjr"}},
    "dallas": {"name": "Dallas County", "district": "Dallas Central Appraisal District", "tax_rate": 0.022},
    "harris": {"name": "Harris County", "district": "Harris Central Appraisal District", "tax_rate": 0.021},
    "tarrant": {"name": "Tarrant County", "district": "Tarrant Appraisal District", "tax_rate": 0.022},
    "bexar": {"name": "Bexar County", "district": "Bexar Appraisal District", "tax_rate": 0.021},
    "travis": {"name": "Travis County", "district": "Travis Central Appraisal District", "tax_rate": 0.018},
    "denton": {"name": "Denton County", "district": "Denton Central Appraisal District", "tax_rate": 0.020},
    "fort-bend": {"name": "Fort Bend County", "district": "Fort Bend Central Appraisal District", "tax_rate": 0.022},
    "williamson": {"name": "Williamson County", "district": "Williamson Central Appraisal District", "tax_rate": 0.019},
    # Ohio. Slugs end in -oh because Texas has a Franklin and a Hamilton County too.
    "franklin-oh": {"name": "Franklin County", "state": "OH", "city": "Columbus",
                    # The bulk files still carry tax-year 2025 values; the 2026 update (about +10% for homes) is
                    # final in December. Until the files have 2026 values, ask owners for the value on their notice.
                    "bulk_year": 2025,
                    "update_note": "Franklin County mailed new 2026 values in June (up about 10% for homes on "
                                   "average) and finalizes them in December.",
                    "district": "Franklin County Auditor", "board": "Franklin County Board of Revision",
                    "tax_rate": 0.017,
                    "nbhd_wide": 4,  # NBHD 03801000 -> area 0380, when a neighborhood has too few sales
                    "filing": "Franklin County lets you e-file on the auditor's website, or email a signed form to "
                              "BOR@franklincountyohio.gov.",
                    "bor_url": "https://auditor.franklincountyohio.gov/Real-Estate/Board-of-Revision"},
    "hamilton-oh": {"name": "Hamilton County", "state": "OH", "city": "Cincinnati",
                    "district": "Hamilton County Auditor", "board": "Hamilton County Board of Revision",
                    "tax_rate": 0.018,
                    "nbhd_wide": 3,  # appraisal area 00100 -> 001 (Mt Washington), when too few sales
                    "live_year": 2026,  # bulk files are tax year 2025: read the 2026 value from the website
                    "filing": "Hamilton County doesn't accept complaints by email: mail it (postmarked by March 31) "
                              "or drop it off at the auditor's office, 138 E Court St, Cincinnati.",
                    "bor_url": "https://hcauditor.org/bor.asp"},
    "summit-oh": {"name": "Summit County", "state": "OH", "city": "Akron",
                  "district": "Summit County Fiscal Office", "board": "Summit County Board of Revision",
                  "tax_rate": 0.019,  # no per-home tax data in the download: a county-typical estimate
                  "nbhd_wide": 5,  # NBHDP 30100 + NBHDS 018 -> 30100
                  "filing": "Summit County takes complaints online through its SmartFile system or by mail "
                            "(postmarked by March 31). Questions: 330-926-2559.",
                  "bor_url": "https://fiscaloffice.summitoh.net/index.php/board-of-revision-complaint"},
    "cuyahoga-oh": {"name": "Cuyahoga County", "state": "OH", "city": "Cleveland",
                    "district": "Cuyahoga County Fiscal Office", "board": "Cuyahoga County Board of Revision",
                    "tax_rate": 0.022,
                    "nbhd_wide": 3,
                    # Cuyahoga's data doesn't mark arm's-length sales; the loader screens them instead.
                    "sales_note": "Cuyahoga's public data doesn't mark which sales were arm's-length, so check "
                                  "each sale before you file.",
                    "filing": "Cuyahoga County takes complaints online on the Board of Revision website (free, "
                              "no notary needed) or by mail on a notarized form, postmarked by March 31. "
                              "Questions: 216-443-7195.",
                    "bor_url": "https://cuyahogacounty.gov/bor/forms"},
    "delaware-oh": {"name": "Delaware County", "state": "OH", "city": "Delaware",
                    "bulk_year": 2025,  # see Franklin: the county's public parcel layer still has 2025 values
                    "update_note": "Delaware County updated values for 2026, and its public data still shows "
                                   "2025 values.",
                    "district": "Delaware County Auditor", "board": "Delaware County Board of Revision",
                    "tax_rate": 0.02, "nbhd_wide": 3,
                    "sales_note": "Delaware County's public data doesn't mark which sales were arm's-length, so "
                                  "check each sale before you file.",
                    "filing": "Delaware County takes complaints by mail (postmarked by March 31) or in person at the "
                              "Auditor's office, 145 N Union St, Delaware. Call 740-833-2900 to ask about email.",
                    "bor_url": "https://auditor.co.delaware.oh.us/board-of-revision/"},
    "fairfield-oh": {"name": "Fairfield County", "state": "OH", "city": "Lancaster",
                     "district": "Fairfield County Auditor", "board": "Fairfield County Board of Revision",
                     "tax_rate": 0.018,  # no per-home tax data in the layer: a county-typical estimate
                     "nbhd_wide": 5,  # 00060.029 -> 00060
                     "filing": "Fairfield County takes complaints by email at boardofrevision@fairfieldcountyohio.gov, "
                               "by mail (postmarked by March 31) or in person at 108 N High St, Lancaster.",
                     "bor_url": "https://www.co.fairfield.oh.us/auditor/fc-board-of-revision.html"},
}
# New Jersey: one statewide data set (MOD IV assessments, SR1A sales). County code -> name. Burlington (03),
# Gloucester (08) and Monmouth (13) file by January 15, too soon for 2027, so they're left out.
NJ_COUNTY_CODES = {"01": "Atlantic", "02": "Bergen", "04": "Camden", "05": "Cape May", "06": "Cumberland",
                   "07": "Essex", "09": "Hudson", "10": "Hunterdon", "11": "Mercer", "12": "Middlesex",
                   "14": "Morris", "15": "Ocean", "16": "Passaic", "17": "Salem", "18": "Somerset", "19": "Sussex",
                   "20": "Union", "21": "Warren"}
NJ_SEATS = {"Atlantic": "Atlantic City", "Bergen": "Hackensack", "Camden": "Camden", "Cape May": "Cape May Court House",
            "Cumberland": "Vineland", "Essex": "Newark", "Hudson": "Jersey City", "Hunterdon": "Flemington",
            "Mercer": "Trenton", "Middlesex": "New Brunswick", "Morris": "Morristown", "Ocean": "Toms River",
            "Passaic": "Paterson", "Salem": "Salem", "Somerset": "Somerville", "Sussex": "Newton",
            "Union": "Westfield", "Warren": "Belvidere"}
for _code, _name in NJ_COUNTY_CODES.items():
    COUNTIES[f"{_name.lower().replace(' ', '-')}-nj"] = {
        "name": f"{_name} County", "state": "NJ", "city": NJ_SEATS[_name], "nj_code": _code,
        "district": "municipal tax assessor", "board": f"{_name} County Board of Taxation", "tax_rate": 0.02}

for _slug, _c in COUNTIES.items():
    _c["slug"] = _slug
    _c.setdefault("state", "TX")
    _st = STATES[_c["state"]]
    _base = _slug[:-3] if _slug.endswith(("-oh", "-nj")) else _slug
    _c["guide"] = f"{_base}-county" + ("" if _c["state"] == "TX" else f"-{_st['slug']}")
    _c.setdefault("board", "Appraisal Review Board")
    _c["steps"] = [s.format(district=_c["district"], board=_c["board"], filing=_c.get("filing", ""),
                            year=VALUE_YEAR).strip() for s in _st["steps"]]

# How each Ohio board takes a signed DTE 1, easiest way first. Checked on each county's site, Dec 2026;
# re-check every January. "send" is the step-by-step guide's main instruction.
FILE_HOW = {
    "franklin-oh": {"send": "Email the signed form to BOR@franklincountyohio.gov (scan or phone photos of each page "
                            "are fine), or mail it to Franklin County Board of Revision, 373 S. High St., 20th Floor, "
                            "Columbus, OH 43215.",
                    "phone": "614-525-3913"},
    "hamilton-oh": {"send": "Mail it to Hamilton County Board of Revision, 138 E. Court St., Cincinnati, OH 45202, "
                            "or drop it off there. Hamilton County doesn't take complaints by email.",
                    "phone": "513-946-4035"},
    "summit-oh": {"send": "Mail it to the Summit County Board of Revision at the Fiscal Office, 175 S. Main St., Akron, "
                          "OH 44308, or drop it off there. You can also file online with Summit's SmartFile system.",
                  "phone": "330-926-2559"},
    "cuyahoga-oh": {"send": "File online at the Cuyahoga County Board of Revision website, copying the numbers from "
                            "your filled form and attaching the PDF. That's free and needs no notary. Mailed forms "
                            "must be notarized and go to 2079 East 9th St., 2nd Floor, Cleveland, OH 44115.",
                    "phone": "216-443-7195"},
    "delaware-oh": {"send": "Mail it to Delaware County Board of Revision, Delaware County Auditor, 145 N. Union St., "
                            "Delaware, OH 43015, or drop it off there.",
                    "phone": "740-833-2900"},
    "fairfield-oh": {"send": "Email the signed form to boardofrevision@fairfieldcountyohio.gov, or mail it to Board "
                             "of Revision, 108 N. High St., Lancaster, OH 43130.",
                     "phone": "740-652-7030"},
}
for _slug, _f in FILE_HOW.items():
    COUNTIES[_slug]["file_how"] = _f

# When to recommend a protest (Texas: appraised values of similar homes)
MIN_COMPS = 5        # need at least this many similar homes
MIN_PCT = 0.05       # appraised at least 5% above the median of similar homes
MIN_SAVINGS = 150    # and the high-end yearly estimate is at least $150

# Ohio: recent sales of similar homes. Owners get one complaint per three-year cycle, so the bar is higher.
OH_MIN_SALES = 5             # valid sales of similar homes needed
OH_MIN_PCT = 0.10            # county value at least 10% above what similar homes sold for
OH_BORDER_PCT = 0.05         # 5-10% above: shown as borderline, with the sales, but no packet
OH_SCATTER = 0.30       # sales "scattered" when the middle half spans more than 30% of the median per sq ft
OH_STRONG_SALES = 7     # a "strong case" needs at least this many sales, tightly grouped, mostly below the home
OH_OWN_SALE_PCT = 0.05       # or the owner's own recent purchase was at least 5% below the county value
OH_LIEN_DATE = "2026-01-01"  # values are as of January 1 of the tax year
OH_SALES_FROM = "2024-07-01"  # sales window around the lien date
OH_SALES_TO = "2026-10-31"
OH_OWN_SALE_FROM = "2025-01-01"  # a purchase this close to the lien date is strong evidence
# Ohio condition packets: homes the sales call fair or borderline, whose owners report serious problems. The sales
# show what the home would sell for in typical condition; the case is that value less documented repairs.
OH_CONDITION_MAX_NEED = 0.20  # offer one only if the break-even repair total is at most 20% of the county value
OH_RAISE_RISK = None  # e.g. 0.10: also refuse when similar homes sold 10%+ above the value. None: only when the
                      # owner's own recent purchase was above it (a complaint would most likely raise the value)
REFUND_IF_DENIED = True  # $49 back on request if the board doesn't lower the value (or the packet says don't file)
OH_CONDITION_MAX_CUT = 0.40   # and never ask for more than 40% off the county value (that needs an appraiser)
OH_CONDITION_DATED_OK = False  # True: "dated or needs work" alone qualifies; False: only "big problems: yes" does

# New Jersey (Chapter 123). An assessment is cut only when assessed / market value is above the town's upper limit
# (115% of its average ratio); below the lower limit (85%) the board must raise it. Values are as of October 1.
NJ_TAX_YEAR = 2027
NJ_VALUE_YEAR = 2026            # the assessments in the state's MOD IV file (2027's are mailed by February 1)
NJ_VALUATION_DATE = "2026-10-01"
NJ_SALES_FROM = "2025-10-01"    # boards want sales from the year before October 1 of the pre-tax year
NJ_SALES_TO = "2026-10-01"
NJ_MIN_SALES = 5                # sales needed to estimate a market value
NJ_STRONG_SALES = 7
NJ_FLAG_MARGIN = 0.05           # the green check: estimated ratio at least 5% past the upper limit (backtest: right
                                # about 58% of the time when matched by assessment)
NJ_MATCH_BAND = (0.15, 0.25)    # comparable sales assessed within 15% of the home, then 25%
NJ_RAISE_MARGIN = 0.15          # block checkout only when every estimate puts the ratio 15%+ under the lower limit
# Towns with a town-wide revaluation or reassessment taking effect in 2027: the 2026 values in the state file are
# out of date, Chapter 123 doesn't apply (the new assessment should equal market value) and the deadline is May 1.
# From county board lists and notices, Dec 2026. VERIFY in January against the state's 2027 list.
NJ_REVAL_2027 = {
    # Bergen
    "0203", "0206", "0214", "0215", "0217", "0219", "0220", "0221", "0222", "0223", "0224", "0226", "0227",
    "0231", "0233", "0235", "0236", "0247", "0251", "0253", "0256", "0261", "0263", "0270",
    # Essex: Caldwell, Fairfield, Newark, West Caldwell
    "0703", "0707", "0714", "0721",
    # Hunterdon annual reassessments (2026 list)
    "1005", "1009", "1014", "1016", "1017", "1020", "1026",
    # Middlesex: annual reassessments (Dunellen, Middlesex, Piscataway), Old Bridge, Plainsboro, South Plainfield
    "1203", "1210", "1217", "1215", "1218", "1222",
    # Morris: Boonton Town, Chatham Twp, Jefferson
    "1401", "1405", "1414",
    # Ocean: Berkeley
    "1506",
    # Union: Hillside, New Providence, Scotch Plains
    "2007", "2011", "2016",
}
NJ_FILING_FEES = [(150000, 5), (500000, 25), (1000000, 100), (float("inf"), 150)]

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PRICE_ID = os.getenv("STRIPE_PRICE_ID", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
META_PIXEL_ID = os.getenv("META_PIXEL_ID", "")
GOOGLE_TAG_ID = os.getenv("GOOGLE_TAG_ID", "GTM-WG6ZFHMK")  # Google Ads tag; set to "" to turn off
# Ad landing pages (/start/<city>): the cities where the most homes sold below their county value.
TARGET_CITIES = ["Garfield Heights", "Warrensville Heights", "Maple Heights", "Euclid", "Cleveland Heights",
                 "Bedford Heights", "Cleveland", "Bedford", "Richmond Heights", "Independence", "South Euclid",
                 "Barberton", "Northfield", "Akron", "Brook Park", "Berea", "Cuyahoga Falls", "Shaker Heights",
                 "University Heights", "Mayfield Heights"]
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "hello@levylift.com")
ALERT_EMAIL = os.getenv("ALERT_EMAIL", CONTACT_EMAIL)  # where "address not found" alerts go
MISS_ALERTS_PER_DAY = 25  # at most this many alert emails a day (every miss is still saved)
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")  # opens /admin, the owner's order and signup lookup
DEMO_MODE = os.getenv("DEMO_MODE") == "1"  # skips payment. Never turn on in production.
