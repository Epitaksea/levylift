"""Levy Lift settings. Anything marked VERIFY must be checked before launch."""
import os

BRAND = "Levy Lift"
DOMAIN = "levylift.com"
COMPANY = os.getenv("COMPANY_NAME", "Levy Lift")  # put your LLC's legal name here
PRICE = 49  # USD, one-time, per property
GUARANTEE = True  # refund if the district denies the protest. Budget for it, or set False.
VALUE_YEAR = 2026  # the appraisal year of the data you loaded. Update when new values come out.

STATE = "Texas"
# VERIFY every year. Texas law sets this statewide; the notice shows each owner's exact date.
DEADLINE = "May 15, or 30 days after your appraisal notice was delivered, whichever is later"
STEPS = [
    "Find your appraisal notice and your property account number.",
    "File a Notice of Protest with the {district}, online or on the state protest form (Form 50-132). "
    "Choose the reasons for incorrect value and unequal appraisal.",
    "Upload or bring this packet as your evidence for the informal review or the Appraisal Review Board hearing.",
    "Ask for the requested value in this packet, and point to the similar homes appraised lower per square foot.",
    "Keep a copy of everything you submit and the written decision you receive.",
]

# Counties Levy Lift knows about. A county only shows as covered once its data is loaded:
#   python data.py load dallas.csv dallas
# tax_rate values are VERIFY placeholders. Better: load each home's real combined rate.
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
}
for _slug, _c in COUNTIES.items():
    _c["slug"] = _slug
    _c["guide"] = f"{_slug}-county" if not _slug.endswith("county") else _slug
    _c["steps"] = [s.format(district=_c["district"]) for s in STEPS]

# When to recommend a protest
MIN_COMPS = 5        # need at least this many similar homes
MIN_PCT = 0.05       # appraised at least 5% above the median of similar homes
MIN_SAVINGS = 150    # and the high-end yearly estimate is at least $150

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PRICE_ID = os.getenv("STRIPE_PRICE_ID", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
META_PIXEL_ID = os.getenv("META_PIXEL_ID", "")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "hello@levylift.com")
DEMO_MODE = os.getenv("DEMO_MODE") == "1"  # skips payment. Never turn on in production.
