"""Ohio how-to guides (SEO pages). Each guide's body is templates/guides/<slug>.html.

Facts in these pages were checked against the sources listed with each guide in December 2026. Re-check every
December: deadlines, county update years and the property tax relief laws change.
"""

UPDATED = "2026-12-03"

ORC_5715_19 = ("Ohio Revised Code 5715.19", "https://codes.ohio.gov/orc/section-5715.19")
DTE1_FORM = ("Ohio form DTE 1 and instructions", "https://dam.assets.ohio.gov/image/upload/tax.ohio.gov/forms/real_property/dte-dte1-fi.pdf")
SCHEDULE = ("Ohio reappraisal and update schedule, 2025-2030",
            "https://dam.assets.ohio.gov/image/upload/tax.ohio.gov/real_estate/yearofsexennialreappraisalandupdate-2025-2030.pdf")
HB126 = ("Taft: what Ohio House Bill 126 changed",
         "https://www.taftlaw.com/news-events/law-bulletins/ohio-house-bill-126-revises-school-board-role-in-property-tax-valuation-appeal/")
REFORM = ("Fairfield County Auditor: 2025-26 property tax reform",
          "https://www.fairfieldcountyohio.gov/auditor/pdf/PRESS-Property-Tax-Reform-01.2026.pdf")
VORYS = ("Vorys: Ohio's new property tax laws, effective March 2026",
         "https://www.vorys.com/publication-ohios-new-property-tax-legislation-key-changes-effective-march-2026")

AD_TERMS = ("AppealDesk terms of service (refunds, Section 5; data, Section 7)", "https://www.appealdesk.com/terms")
AD_OHIO = ("AppealDesk Ohio appeal guide", "https://www.appealdesk.com/appeals/ohio")
AD_FACTS = ("AppealDesk product summary (llms-full.txt)", "https://www.appealdesk.com/llms-full.txt")

GUIDES = [
    {"slug": "how-to-fill-out-dte-1",
     "title": "Ohio DTE 1 form (2027): how to fill out every box",
     "nav": "Filling out the DTE 1",
     "desc": "Fill out Ohio's DTE 1 property value complaint: what goes in Columns A, B and C, what to write as your "
             "reason, and common mistakes. Due March 31, 2027.",
     "sources": [DTE1_FORM, ORC_5715_19]},
    {"slug": "ohio-board-of-revision-deadline",
     "title": "Ohio property tax appeal deadline 2027: March 31",
     "nav": "Deadline and filing rules",
     "desc": "Complaints about 2026 Ohio home values are due by March 31, 2027. Who can file, how each county takes "
             "complaints, and the once-per-cycle rule.",
     "sources": [ORC_5715_19, DTE1_FORM]},
    {"slug": "why-did-my-property-taxes-go-up-ohio",
     "title": "Why did my Ohio property taxes go up? What to do",
     "nav": "Why your value went up",
     "desc": "Reappraisals, updates and levies raised many Ohio values. See why yours went up, what the 2025-26 "
             "relief laws change, and when it's worth challenging.",
     "sources": [SCHEDULE, REFORM, VORYS]},
    {"slug": "ohio-property-tax-appeal-evidence",
     "title": "What evidence wins an Ohio property value complaint",
     "nav": "Evidence that wins",
     "desc": "What Ohio Boards of Revision actually weigh: your own purchase, comparable sales, appraisals and "
             "condition problems, and the honest odds for each.",
     "sources": [DTE1_FORM, ORC_5715_19]},
    {"slug": "can-my-property-value-go-up-if-i-appeal-ohio",
     "title": "Can my property value go up if I appeal in Ohio?",
     "nav": "Can my value go up?",
     "desc": "When an Ohio Board of Revision can raise a value, when your school district can file a counter-complaint, "
             "and how to keep the risk low.",
     "sources": [ORC_5715_19, HB126, DTE1_FORM]},
    {"slug": "ohio-board-of-revision-hearing",
     "title": "What happens at an Ohio Board of Revision hearing",
     "nav": "The hearing",
     "desc": "How a Board of Revision hearing works, how long it takes, what to bring, what the board asks, and what to "
             "do if you disagree with the decision.",
     "sources": [DTE1_FORM, ORC_5715_19]},
    {"slug": "levy-lift-vs-appealdesk",
     "title": "Levy Lift vs AppealDesk for Ohio property tax appeals",
     "nav": "Levy Lift vs AppealDesk",
     "desc": "An honest comparison for Ohio homeowners: price, what's in the packet, where the sales data comes from, "
             "and what each refunds if your appeal doesn't work.",
     "sources": [AD_TERMS, AD_OHIO, AD_FACTS]},
]
BY_SLUG = {g["slug"]: g for g in GUIDES}

# County pages: what happened to values for tax year 2026, from the county or state sources listed.
COUNTY_2026 = {
    "franklin-oh": {"what": "Franklin County ran its triennial update for tax year 2026. Residential values rose about 9% "
                            "on average in the tentative values released in May.",
                    "source": ("Axios Columbus, May 2026",
                               "https://www.axios.com/local/columbus/2026/05/20/franklin-county-property-value-update-2026")},
    "hamilton-oh": {"what": "Hamilton County ran its triennial update for tax year 2026, a statistical review of more than "
                            "350,000 parcels. Value change letters go out around the end of 2026.",
                    "source": ("Hamilton County Auditor, triennial update", "https://hamiltoncountyauditor.org/Triennial.asp")},
    "summit-oh": {"what": "Summit County completed a full reappraisal for tax year 2026. Values rose about 18% on average "
                          "countywide, with bigger jumps in some communities.",
                  "source": ("WYSU, August 2026",
                             "https://wysu.org/ohio-news/2026-08-06/2026-reappraisals-reflect-rising-northeast-ohio-property-values")},
    "cuyahoga-oh": {"what": "Cuyahoga County's last full reappraisal was in 2024, and its next update is scheduled for 2027. "
                            "Most tax-year 2026 values carry over from the 2024 reappraisal, so if you already filed a "
                            "complaint since then, you can only file again if one of the exceptions applies.",
                    "source": SCHEDULE},
    "delaware-oh": {"what": "Delaware County's last full reappraisal was in 2023, and its triennial update falls in 2026. "
                            "The next full reappraisal has moved to 2030.",
                    "source": SCHEDULE},
    "greene-oh": {"what": "Greene County completed its six-yearly full reappraisal for tax year 2026, so most "
                          "homes have a new value. The new values show up on the tax bills mailed in early 2027.",
                  "source": SCHEDULE},
    "stark-oh": {"what": "Stark County had no reappraisal or update for tax year 2026, so most values carry over from "
                         "2025. If you already filed a complaint since the last update, you can only file again if one of "
                         "the exceptions applies.",
                 "source": SCHEDULE},
    "lorain-oh": {"what": "Lorain County had no reappraisal or update for tax year 2026, so most values carry over from "
                          "2025. If you already filed a complaint since the last update, you can only file again if one of "
                          "the exceptions applies.",
                  "source": SCHEDULE},
    "licking-oh": {"what": "Licking County ran its triennial update for tax year 2026, adjusting values to sales since its "
                           "last reappraisal. The new values show up on the tax bills mailed in early 2027.",
                   "source": SCHEDULE},
    "wayne-oh": {"what": "Wayne County completed its six-yearly full reappraisal for tax year 2026, so most homes have a new "
                         "value. The new values show up on the tax bills mailed in early 2027.",
                 "source": SCHEDULE},
    "clermont-oh": {"what": "Clermont County completed its six-yearly full reappraisal for tax year 2026, so most homes have "
                            "a new value. The new values show up on the tax bills mailed in early 2027.",
                    "source": SCHEDULE},
    "logan-oh": {"what": "Logan County had no reappraisal or update for tax year 2026, so most values carry over from "
                         "2025. If you already filed a complaint since the last update, you can only file again if one of "
                         "the exceptions applies.",
                 "source": SCHEDULE},
    "union-oh": {"what": "Union County completed a full reappraisal for tax year 2025, so most tax-year 2026 values carry "
                         "over. If you already filed a complaint about the 2025 values, you can only file again if one of "
                         "the exceptions applies.",
                 "source": SCHEDULE},
    "fairfield-oh": {"what": "Fairfield County completed a full reappraisal for tax year 2025, so most tax-year 2026 values "
                             "carry over. If you already filed a complaint about the 2025 values, you can only file again "
                             "if one of the exceptions applies.",
                     "source": SCHEDULE},
}


# "Why did my value go up?" pages for the counties whose values changed for tax year 2026. These are what people
# search when the first bill at the new value arrives in January.
VALUE_UP = {
    "summit-oh": {"kind": "full reappraisal", "change": "about 18% on average countywide",
                  "how": "Appraisers reviewed every property in the county against sales from the last few years, "
                         "the full reappraisal Ohio requires every six years."},
    "franklin-oh": {"kind": "triennial update", "change": "about 9% on average for homes, in the tentative values "
                                                          "released in May",
                    "how": "An update doesn't visit every home. The auditor measures how sale prices moved in each "
                           "neighborhood and adjusts values by that amount, three years after the last full "
                           "reappraisal."},
    "hamilton-oh": {"kind": "triennial update", "change": None,
                    "how": "An update doesn't visit every home. The auditor measures how sale prices moved in each "
                           "neighborhood and adjusts values by that amount, three years after the last full "
                           "reappraisal. Hamilton's covered more than 350,000 parcels."},
    "greene-oh": {"kind": "full reappraisal", "change": None,
                  "how": "Appraisers reviewed every property in the county against sales from the last few years, "
                         "the full reappraisal Ohio requires every six years."},
    "wayne-oh": {"kind": "full reappraisal", "change": None,
                 "how": "Appraisers reviewed every property in the county against sales from the last few years, "
                        "the full reappraisal Ohio requires every six years."},
    "clermont-oh": {"kind": "full reappraisal", "change": None,
                    "how": "Appraisers reviewed every property in the county against sales from the last few years, "
                           "the full reappraisal Ohio requires every six years."},
    "licking-oh": {"kind": "triennial update", "change": None,
                   "how": "An update doesn't visit every home. The auditor measures how sale prices moved in each "
                          "neighborhood and adjusts values by that amount, three years after the last full "
                          "reappraisal."},
}

