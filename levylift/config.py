"""Levy Lift settings. Anything marked VERIFY must be checked before launch."""
import os

BRAND = "Levy Lift"
DOMAIN = "levylift.com"
COMPANY = os.getenv("COMPANY_NAME", "Levy Lift")  # put your LLC's legal name here
PRICE = 79  # USD, one-time, per property
GUARANTEE = True  # refund on request when the packet recommends not filing (AppealDesk-style). Not tied to the appeal result.
VALUE_YEAR = 2026  # the appraisal year of the data you loaded. Update when new values come out.
# Google Street View Static API key for the home photo on result pages. Restrict it to levylift.com referrers and the
# Street View Static API in Google Cloud. Empty: no photo.
GOOGLE_MAPS_KEY = os.getenv("GOOGLE_MAPS_KEY", "")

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
        "season": {"months": [0, 1, 2], "note": "Filing window", "deadline_month": 2, "deadline_frac": 1.0, "deadline": "Deadline: March 31, 2027"},
        "steps": [
            "Find your parcel number on the {district}'s website or your tax bill.",
            "Fill out the Complaint Against the Valuation of Real Property (Ohio form DTE 1). Enter the requested "
            "value from this packet as your opinion of value as of January 1, {year}.",
            "File it with the {board} by March 31, 2027. {filing}",
            "Attach this packet, plus your closing statement if you bought the home recently.",
            "Watch for your hearing notice. Bring copies of this packet, ask for the requested value and walk the "
            "board through the comparable sales.",
            "Keep a copy of everything you submit and the written decision you receive.",
        ],
    },
    "IL": {
        "code": "IL", "name": "Illinois", "slug": "illinois",
        "open": True,
        "opens": "",
        "method": "sales",        # compare with recent sales of similar homes (market value)
        "value_label": "market value", "authority": "county assessor",
        "board": "Board of Review", "action": "appeal",
        # VERIFY: Cook County opens appeals township by township, about 30 days each, on the Assessor's calendar.
        "deadline": "about 30 days after your township opens for appeals (see the Assessor's calendar)",
        "season": {"months": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], "note": "Townships open one at a time",
                   "deadline_month": 11, "deadline_frac": 1.0, "deadline": "Deadline: set by your township"},
        "steps": [
            "Find your 14-digit PIN on your tax bill or the {district}'s website.",
            "Check when your township is open for appeals on the {district}'s Assessment & Appeal Calendar. Each "
            "township is open for about 30 days.",
            "File a residential appeal online with the {district} (it's free). Choose overvaluation, enter the "
            "market value from this packet and upload this packet as your evidence.",
            "If the Assessor doesn't lower it enough, appeal again to the {board} when your township opens there, "
            "with the same packet.",
            "Keep a copy of everything you submit and the written decision you receive.",
        ],
    },
    "MD": {
        "code": "MD", "name": "Maryland", "slug": "maryland",
        "open": True,
        "opens": "",
        "method": "sales",        # compare with recent sales of similar homes (market value)
        "value_label": "market value", "authority": "SDAT",
        "board": "Supervisor of Assessments", "action": "appeal",
        # Values for the tax year that starts July 1, 2027, set as of January 1, 2027.
        "year": 2027, "lien": "2027-01-01", "sales_from": "2024-07-01", "sales_to": "2026-12-31",
        "own_from": "2026-01-01",
        # VERIFY: Group 3 notices are dated December 29, 2026; appeals are due 45 days from the notice date.
        "deadline": "45 days from the date on your notice (February 12, 2027 for notices dated December 29, 2026)",
        "deadline_short": "February 12, 2027",
        "refund_headline": "Money back if SDAT doesn't lower your value",
        "refund_terms": ("If you file and SDAT's final notice doesn't lower your value at all, you get a full refund. "
                         "If your packet tells you not to file, you get your money back too."),
        "refund_how": ("To claim it, email {email} within 60 days of SDAT's final notice and attach it (or just your "
                       "receipt, if the packet said not to file). No questions asked."),
        "season": {"months": [0, 1], "note": "Appeal window", "deadline_month": 1, "deadline_frac": 0.4,
                   "deadline": "Deadline: 45 days from your notice"},
        "steps": [
            "Find the control number on your December 2026 Notice of Assessment.",
            "File your appeal online at assessmentappeals.dat.maryland.gov with that control number (it's free), "
            "or mail the appeal form that came with your notice to the {district}. Enter the requested value from "
            "this packet as the value you think is right.",
            "Choose a written appeal, or a phone, video or in-person hearing, and upload or attach this packet as "
            "your evidence.",
            "If you have a hearing, ask for the requested value and walk the assessor through the comparable sales. "
            "Hearings usually take about 15 minutes.",
            "Keep a copy of everything you submit and the final notice you receive. If you disagree with it, you "
            "have 30 days to appeal to the Property Tax Assessment Appeals Board.",
        ],
    },
}

MD_NOTE = ("SDAT mailed new values for your area on December 29, 2026, and its public data doesn't have them yet.")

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
    "hays": {"name": "Hays County", "district": "Hays Central Appraisal District", "tax_rate": 0.020},
    "galveston": {"name": "Galveston County", "district": "Galveston Central Appraisal District", "tax_rate": 0.022},
    "cameron": {"name": "Cameron County", "district": "Cameron Appraisal District", "tax_rate": 0.023},
    "kaufman": {"name": "Kaufman County", "district": "Kaufman Central Appraisal District", "tax_rate": 0.022},
    "jefferson": {"name": "Jefferson County", "district": "Jefferson Central Appraisal District", "tax_rate": 0.024},
    "smith": {"name": "Smith County", "district": "Smith County Appraisal District", "tax_rate": 0.019},
    "ector": {"name": "Ector County", "district": "Ector County Appraisal District", "tax_rate": 0.021},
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
                    "filing": "Hamilton County doesn't accept complaints by email: mail it (postmarked by March 31, 2027) "
                              "or drop it off at the auditor's office, 138 E Court St, Cincinnati.",
                    "bor_url": "https://hcauditor.org/bor.asp"},
    "summit-oh": {"name": "Summit County", "state": "OH", "city": "Akron",
                  "district": "Summit County Fiscal Office", "board": "Summit County Board of Revision",
                  "tax_rate": 0.019,  # no per-home tax data in the download: a county-typical estimate
                  "nbhd_wide": 5,  # NBHDP 30100 + NBHDS 018 -> 30100
                  "filing": "Summit County takes complaints online through its SmartFile system or by mail "
                            "(postmarked by March 31, 2027). Questions: 330-926-2559.",
                  "bor_url": "https://fiscaloffice.summitoh.net/index.php/board-of-revision-complaint"},
    "cuyahoga-oh": {"name": "Cuyahoga County", "state": "OH", "city": "Cleveland",
                    "district": "Cuyahoga County Fiscal Office", "board": "Cuyahoga County Board of Revision",
                    "tax_rate": 0.022,
                    "nbhd_wide": 3,
                    # Cuyahoga's data doesn't mark arm's-length sales; the loader screens them instead.
                    "sales_note": "Cuyahoga's public data doesn't mark which sales were arm's-length, so check "
                                  "each sale before you file.",
                    "filing": "Cuyahoga County takes complaints online on the Board of Revision website (free, "
                              "no notary needed) or by mail on a notarized form, postmarked by March 31, 2027. "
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
                    "filing": "Delaware County takes complaints by mail (postmarked by March 31, 2027) or in person at the "
                              "Auditor's office, 145 N Union St, Delaware. Call 740-833-2900 to ask about email.",
                    "bor_url": "https://auditor.co.delaware.oh.us/board-of-revision/"},
    "fairfield-oh": {"name": "Fairfield County", "state": "OH", "city": "Lancaster",
                     "district": "Fairfield County Auditor", "board": "Fairfield County Board of Revision",
                     "tax_rate": 0.018,  # no per-home tax data in the layer: a county-typical estimate
                     "nbhd_wide": 5,  # 00060.029 -> 00060
                     "filing": "Fairfield County takes complaints by email at boardofrevision@fairfieldcountyohio.gov, "
                               "by mail (postmarked by March 31, 2027) or in person at 108 N High St, Lancaster.",
                     "bor_url": "https://www.co.fairfield.oh.us/auditor/fc-board-of-revision.html"},
    "stark-oh": {"name": "Stark County", "state": "OH", "city": "Canton",
                 "district": "Stark County Auditor", "board": "Stark County Board of Revision",
                 "tax_rate": 0.018, "nbhd_wide": 5,  # RS12438 -> RS124
                 "filing": "Stark County takes complaints online through its SmartFile system, by mail or in person "
                           "at 110 Central Plaza South, Suite 220, Canton, by March 31, 2027. Questions: 330-451-7998.",
                 "bor_url": "https://starkcountyohio.gov/government/offices/auditor/relief_and_appeals/"
                            "board_of_revision_property_value_complaint.php"},
    "lorain-oh": {"name": "Lorain County", "state": "OH", "city": "Elyria",
                  "district": "Lorain County Auditor", "board": "Lorain County Board of Revision",
                  "tax_rate": 0.018, "nbhd_wide": 3,
                  "filing": "Lorain County takes complaints by mail (postmarked by March 31, 2027) or in person at 226 Middle "
                            "Ave., 2nd Floor, Elyria. The form must be notarized. Questions: 440-329-5207.",
                  "bor_url": "https://loraincountyauditor.gov/board-of-revision"},
    "greene-oh": {"name": "Greene County", "state": "OH", "city": "Beavercreek",
                  "update_note": "Greene County reappraised every home for 2026, and its public data still shows "
                                 "2025 values until the new tax year starts.",
                  "district": "Greene County Auditor", "board": "Greene County Board of Revision",
                  "tax_rate": 0.018, "nbhd_wide": 5,
                  "filing": "Greene County takes complaints at the Auditor's office, 69 Greene St., Xenia, by mail "
                            "(postmarked by March 31, 2027) or in person. Questions: 937-562-5072.",
                  "bor_url": "https://www.greenecountyohio.gov/366/Auditor"},
    "licking-oh": {"name": "Licking County", "state": "OH", "city": "Newark",
                   "district": "Licking County Auditor", "board": "Licking County Board of Revision",
                   "tax_rate": 0.015, "nbhd_wide": 3,
                   "filing": "Licking County takes complaints by mail (postmarked by March 31, 2027) or in person at the "
                             "Auditor's office, 20 S. Second St., Newark. Questions: 740-670-5040.",
                   "bor_url": "https://lickingcounty.gov/depts/auditor/"},
    "wayne-oh": {"name": "Wayne County", "state": "OH", "city": "Wooster",
                 "update_note": "Wayne County reappraised every home for 2026, and its public data still shows "
                                "2025 values until the new tax year starts.",
                 "district": "Wayne County Auditor", "board": "Wayne County Board of Revision",
                 "tax_rate": 0.015, "nbhd_wide": 3,
                 "filing": "Wayne County takes complaints at the Auditor's office, 428 W. Liberty St., Wooster, by mail "
                           "(postmarked by March 31, 2027) or in person. Questions: 330-287-5430.",
                 "bor_url": "https://www.waynecountyauditor.org/"},
    "clermont-oh": {"name": "Clermont County", "state": "OH", "city": "Milford",
                    "district": "Clermont County Auditor", "board": "Clermont County Board of Revision",
                    "tax_rate": 0.015, "nbhd_wide": 4,
                    "filing": "Clermont County takes complaints online, by email to BORappeals@clermontcountyohio.gov, by "
                              "mail to 101 E. Main St., Batavia (postmarked by March 31, 2027) or in person. Questions: "
                              "513-732-7150.",
                    "bor_url": "https://www.clermontauditor.org/real-estate/board-of-revision/"},
    "union-oh": {"name": "Union County", "state": "OH", "city": "Marysville",
                 "district": "Union County Auditor", "board": "Union County Board of Revision",
                 "tax_rate": 0.015, "nbhd_wide": 3,
                 "filing": "Union County takes complaints by mail to the Auditor's office, Attn: Board of Revision, 233 W. "
                           "Sixth St., Marysville (postmarked by March 31, 2027), or in person. Questions: 937-645-3003.",
                 "bor_url": "https://www.unioncountyohio.gov/auditor-faq"},
    "logan-oh": {"name": "Logan County", "state": "OH", "city": "Bellefontaine",
                 "district": "Logan County Auditor", "board": "Logan County Board of Revision",
                 "tax_rate": 0.015, "nbhd_wide": 3,
                 "filing": "Logan County takes complaints at the Auditor's office, 100 S. Madriver St., Bellefontaine, by "
                           "mail (postmarked by March 31, 2027) or in person. Questions: 937-599-7209.",
                 "bor_url": "https://www.logancountyohio.gov/auditor.html"},
    "cook-il": {"name": "Cook County", "state": "IL", "city": "Chicago",
                "district": "Cook County Assessor's Office", "board": "Cook County Board of Review",
                "tax_rate": 0.021, "nbhd_wide": 2,
                "sales_kind": "single-parcel, market",
                "filing": "File online at cookcountyassessoril.gov during your township's window (free). Questions: "
                          "312-443-7550.",
                "bor_url": "https://www.cookcountyboardofreview.com/"},
    # Maryland: SDAT's statewide file (counties_maryland.py). Rates are 2026-27 county real property rates per
    # $100 plus the state's $0.112, from SDAT's tax rate table; caps are each county's homestead credit cap.
    # VERIFY each July. Allegany, Garrett and Somerset are held back (see counties_maryland.HOLD).
    "anne-arundel-md": {"name": "Anne Arundel County", "state": "MD", "city": "Annapolis", "district": "SDAT Anne Arundel County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.0108, "md_county_rate": 0.00968, "md_cap": 0.02, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "baltimore-md": {"name": "Baltimore County", "state": "MD", "city": "Towson", "district": "SDAT Baltimore County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01212, "md_county_rate": 0.011, "md_cap": 0.04, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "baltimore-city-md": {"name": "Baltimore City", "state": "MD", "city": "Baltimore", "district": "SDAT Baltimore City assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.0236, "md_county_rate": 0.02248, "md_cap": 0.04, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "calvert-md": {"name": "Calvert County", "state": "MD", "city": "Prince Frederick", "district": "SDAT Calvert County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01079, "md_county_rate": 0.00967, "md_cap": 0.1, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "caroline-md": {"name": "Caroline County", "state": "MD", "city": "Denton", "district": "SDAT Caroline County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01072, "md_county_rate": 0.0096, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "carroll-md": {"name": "Carroll County", "state": "MD", "city": "Westminster", "district": "SDAT Carroll County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.0113, "md_county_rate": 0.01018, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "cecil-md": {"name": "Cecil County", "state": "MD", "city": "Elkton", "district": "SDAT Cecil County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.010844, "md_county_rate": 0.009724, "md_cap": 0.04, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "charles-md": {"name": "Charles County", "state": "MD", "city": "La Plata", "district": "SDAT Charles County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01253, "md_county_rate": 0.01141, "md_cap": 0.07, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "dorchester-md": {"name": "Dorchester County", "state": "MD", "city": "Cambridge", "district": "SDAT Dorchester County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01142, "md_county_rate": 0.0103, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "frederick-md": {"name": "Frederick County", "state": "MD", "city": "Frederick", "district": "SDAT Frederick County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01222, "md_county_rate": 0.0111, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "harford-md": {"name": "Harford County", "state": "MD", "city": "Bel Air", "district": "SDAT Harford County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.010899, "md_county_rate": 0.009779, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "howard-md": {"name": "Howard County", "state": "MD", "city": "Columbia", "district": "SDAT Howard County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01156, "md_county_rate": 0.01044, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "kent-md": {"name": "Kent County", "state": "MD", "city": "Chestertown", "district": "SDAT Kent County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01134, "md_county_rate": 0.01022, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "montgomery-md": {"name": "Montgomery County", "state": "MD", "city": "Rockville", "district": "SDAT Montgomery County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.007826, "md_county_rate": 0.006706, "md_cap": 0.1, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "prince-georges-md": {"name": "Prince George's County", "state": "MD", "city": "Upper Marlboro", "district": "SDAT Prince George's County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.01112, "md_county_rate": 0.01, "md_cap": 0.03, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "queen-annes-md": {"name": "Queen Anne's County", "state": "MD", "city": "Centreville", "district": "SDAT Queen Anne's County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.00912, "md_county_rate": 0.008, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "st-marys-md": {"name": "St. Mary's County", "state": "MD", "city": "Leonardtown", "district": "SDAT St. Mary's County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.009598, "md_county_rate": 0.008478, "md_cap": 0.03, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "talbot-md": {"name": "Talbot County", "state": "MD", "city": "Easton", "district": "SDAT Talbot County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.0093, "md_county_rate": 0.00818, "md_cap": 0.0, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "washington-md": {"name": "Washington County", "state": "MD", "city": "Hagerstown", "district": "SDAT Washington County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.0104, "md_county_rate": 0.00928, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "wicomico-md": {"name": "Wicomico County", "state": "MD", "city": "Salisbury", "district": "SDAT Wicomico County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.008919, "md_county_rate": 0.007799, "md_cap": 0.05, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
    "worcester-md": {"name": "Worcester County", "state": "MD", "city": "Snow Hill", "district": "SDAT Worcester County assessment office", "board": "Supervisor of Assessments", "tax_rate": 0.00927, "md_county_rate": 0.00815, "md_cap": 0.0, "nbhd_wide": 10, "nbhd_wider": 2, "bulk_year": 2024, "sales_kind": "arm's-length", "update_note": MD_NOTE},
}
# Cook County townships, by the first two digits of the Assessor's neighborhood code.
COOK_TOWNSHIPS = {
    "10": "Barrington", "11": "Berwyn", "12": "Bloom", "13": "Bremen", "14": "Calumet", "15": "Cicero",
    "16": "Elk Grove", "17": "Evanston", "18": "Hanover", "19": "Lemont", "20": "Leyden", "21": "Lyons",
    "22": "Maine", "23": "New Trier", "24": "Niles", "25": "Northfield", "26": "Norwood Park", "27": "Oak Park",
    "28": "Orland", "29": "Palatine", "30": "Palos", "31": "Proviso", "32": "Rich", "33": "River Forest",
    "34": "Riverside", "35": "Schaumburg", "36": "Stickney", "37": "Thornton", "38": "Wheeling", "39": "Worth",
    "70": "Hyde Park", "71": "Jefferson", "72": "Lake", "73": "Lake View", "74": "North Chicago",
    "75": "Rogers Park", "76": "South Chicago", "77": "West Chicago",
}
# Board of Review filing windows for the 2026 tax year (open, close; None = not announced). From the Board's
# 2026 opening announcements, checked Dec 13, 2026. Townships not listed haven't opened yet. UPDATE as groups open.
COOK_BOR_WINDOWS = {}
for _names, _open, _close in [
    ("Evanston|New Trier|Norwood Park|Oak Park|River Forest|Riverside|Rogers Park", "2026-08-03", None),
    ("Berwyn|Cicero|Elk Grove|Lake View|Maine|Palos", "2026-08-31", "2026-09-29"),
    ("Lyons|Northfield|Stickney|West Chicago", "2026-10-08", "2026-11-06"),
    ("Barrington|Bremen|Calumet|Hyde Park|Lemont", "2026-11-09", "2026-12-08"),
    ("Lake|Leyden|Proviso|Wheeling|Worth", "2026-12-01", "2026-12-30"),
]:
    for _n in _names.split("|"):
        COOK_BOR_WINDOWS[_n] = (_open, _close)
# Shown as "Updated ..." on county and city pages: change it when their facts are reviewed.
PAGES_UPDATED = "December 2026"
SITE_UPDATED = "2026-12-27"  # the sitemap's lastmod: change it when pages change

# Who collects each county's property tax, from the offices' own pages (checked Dec 26, 2026). "last" = the
# first-half due date in 2026; "rule" = a standing schedule the office publishes. UPDATE each January.
TAX_OFFICES = {
    "cuyahoga-oh": {"name": "Cuyahoga County Treasurer", "url": "https://cuyahogacounty.gov/treasury", "last": "February 19, 2026"},
    "franklin-oh": {"name": "Franklin County Treasurer", "url": "https://treasurer.franklincountyohio.gov/", "phone": "614-525-3438",
                    "rule": "February 28, or the next business day when that falls on a weekend"},
    "hamilton-oh": {"name": "Hamilton County Treasurer", "url": "https://www.hamiltoncountyohio.gov/treasurer", "phone": "513-946-4800",
                    "rule": "February 10, under the treasurer's permanent schedule"},
    "summit-oh": {"name": "Summit County Fiscal Office", "url": "https://fiscaloffice.summitoh.net/", "phone": "330-630-7226", "last": "February 27, 2026"},
    "stark-oh": {"name": "Stark County Treasurer", "url": "https://starkcountyohio.gov/government/offices/treasurer/real_estate.php", "last": "February 25, 2026"},
    "lorain-oh": {"name": "Lorain County Treasurer", "url": "https://loraincountytreasurer.gov/", "last": "February 13, 2026"},
    "fairfield-oh": {"name": "Fairfield County Treasurer", "url": "https://co.fairfield.oh.us/TREASURER", "phone": "740-652-7140",
                     "rule": "usually the third Thursday of February"},
}

# The refund promise, said the same way everywhere.
REFUND_HEADLINE = "Money back if the board doesn't lower your value"
REFUND_TERMS = ("If you file and the board's decision doesn't lower your value at all, you get a full refund. If your "
                "packet tells you not to file, you get your money back too.")
REFUND_HOW = ("To claim it, email {email} within 60 days of the board's decision letter and attach the letter (or just your "
              "receipt, if the packet said not to file). No questions asked.")

for _slug, _c in COUNTIES.items():
    _c["slug"] = _slug
    _c.setdefault("state", "TX")
    _st = STATES[_c["state"]]
    _base = _slug[:-3] if _slug.endswith(("-oh", "-il", "-md")) else _slug
    _c["guide"] = (f"{_base}-{_st['slug']}" if _base.endswith("-city") else
                   f"{_base}-county" + ("" if _c["state"] == "TX" else f"-{_st['slug']}"))
    _c.setdefault("board", "Appraisal Review Board")
    _c["steps"] = [s.format(district=_c["district"], board=_c["board"], filing=_c.get("filing", ""),
                            year=_st.get("year", VALUE_YEAR)).strip() for s in _st["steps"]]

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
    "stark-oh": {"send": "File online with Stark County's SmartFile system (attach the PDF), or mail it to Stark "
                         "County Board of Revision, 110 Central Plaza South, Suite 220, Canton, OH 44702, or drop it "
                         "off there.",
                 "phone": "330-451-7998"},
    "lorain-oh": {"send": "Sign it in front of a notary first (banks and UPS stores usually have one), then mail it to "
                          "Lorain County Board of Revision, 226 Middle Ave., 2nd Floor, Elyria, OH 44035, or drop it "
                          "off there.",
                  "phone": "440-329-5207"},
    "greene-oh": {"send": "Mail it to Greene County Auditor, Board of Revision, 69 Greene St., Xenia, OH 45385, or "
                          "drop it off there.",
                  "phone": "937-562-5072"},
    "licking-oh": {"send": "Mail it to Licking County Auditor, Board of Revision, 20 S. Second St., Newark, OH 43055, or "
                           "drop it off there.",
                   "phone": "740-670-5040"},
    "wayne-oh": {"send": "Mail it to Wayne County Auditor, Board of Revision, 428 W. Liberty St., Wooster, OH 44691, or "
                         "drop it off there.",
                 "phone": "330-287-5430"},
    "clermont-oh": {"send": "Email the signed form to BORappeals@clermontcountyohio.gov, file it online with Clermont's "
                            "SmartFile system, or mail it to Clermont County Auditor, Board of Revision, 101 E. Main St., "
                            "Batavia, OH 45103.",
                    "phone": "513-732-7150"},
    "logan-oh": {"send": "Mail it to Logan County Auditor, Board of Revision, 100 S. Madriver St., Bellefontaine, OH 43311, "
                         "or drop it off there.",
                 "phone": "937-599-7209"},
    "union-oh": {"send": "Mail it to Union County Auditor's Office, Attn: Board of Revision, 233 W. Sixth St., Marysville, "
                         "OH 43040, or drop it off there.",
                 "phone": "937-645-3003"},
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
REFUND_IF_DENIED = True  # the full price back on request if the board doesn't lower the value (or the packet says don't file)
OH_CONDITION_MAX_CUT = 0.40   # and never ask for more than 40% off the county value (that needs an appraiser)
OH_CONDITION_DATED_OK = False  # True: "dated or needs work" alone qualifies; False: only "big problems: yes" does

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

# Each state's value year, value date and sales window. Ohio's and Cook County's are the constants above.
for _st in STATES.values():
    _st.setdefault("year", VALUE_YEAR)
    _st.setdefault("lien", OH_LIEN_DATE)
    _st.setdefault("sales_from", OH_SALES_FROM)
    _st.setdefault("sales_to", OH_SALES_TO)
    _st.setdefault("own_from", OH_OWN_SALE_FROM)
MD_MIN_TOTAL = 300  # Maryland: flag only if a win saves at least this much over the three-year cycle
MD_PETITION_DUE = "January 4, 2027"  # VERIFY: the first working day after January 1, for a petition for review
MD_STATE_RATE = 0.00112  # the state's real property rate ($0.112 per $100); its homestead cap is 10%
