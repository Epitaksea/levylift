"""Levy Lift settings. Anything marked VERIFY must be checked before launch."""
import os

BRAND = "Levy Lift"
DOMAIN = "levylift.com"
COMPANY = os.getenv("COMPANY_NAME", "Levy Lift")  # put your LLC's legal name here
PRICE = 49  # USD, one-time, per property
GUARANTEE = True  # refund if the district denies the protest. Budget for it, or set False.
VALUE_YEAR = 2026  # the appraisal year of the data you loaded. Update when new values come out.

COUNTY = {
    "slug": "collin-county",
    "name": "Collin County",
    "state": "Texas",
    "district": "Collin Central Appraisal District",
    "tax_rate": 0.020,  # VERIFY: placeholder combined rate. Better: load each home's real rate.
    # VERIFY every year against the appraisal district and the notice itself.
    "deadline": "May 15, or 30 days after your appraisal notice was delivered, whichever is later",
    "steps": [
        "Find your appraisal notice and your property account number.",
        "File a Notice of Protest with the Collin Central Appraisal District, online or on the state "
        "protest form (Form 50-132). Choose the reasons for incorrect value and unequal appraisal.",
        "Upload or bring this packet as your evidence for the informal review or the Appraisal Review Board hearing.",
        "Ask for the requested value in this packet, and point to the similar homes appraised lower per square foot.",
        "Keep a copy of everything you submit and the written decision you receive.",
    ],
}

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
