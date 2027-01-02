"""Ad landing variants of /start (?area=...). Each sets the banner, headline and a short question section at the
bottom, written around the searches that ad group buys. /start is noindex, so this is for ad visitors and Google
Ads' landing-page check, not for search rankings. Keep every answer true and plain: no keyword lists."""

OH_DEADLINE = "March 31, 2027"

_OH_COMMON = [
    ("How do I appeal my property tax in Ohio?",
     "You file a complaint about your home's value (the DTE 1 form) with your county Board of Revision by "
     f"{OH_DEADLINE}. Filing is free and you don't need a lawyer. The board holds a short hearing and decides."),
    ("Why did my property taxes go up?",
     "Usually because the county auditor raised your home's value in a reappraisal or update, or because voters "
     "passed a new levy. You can challenge the value. You can't appeal a levy."),
    ("Can I lower my property taxes by appealing?",
     "If the board agrees your home is worth less than the auditor says, your taxable value goes down and so does "
     "your bill. The free check tells you whether recent sales of similar homes support a lower value."),
    ("Can my property value go up if I appeal?",
     "Yes, the board can raise a value as well as lower it. That's why the free check also tells you when not to file."),
]

AREAS = {
    "ohio": {"state": "OH", "pill": "Ohio homeowners", "faq": _OH_COMMON},
    "cuyahoga": {"state": "OH", "pill": "Cuyahoga County homeowners", "faq": [
        ("How do I appeal my Cuyahoga County property tax?",
         "File a complaint (DTE 1) about your home's value with the Cuyahoga County Board of Revision by "
         f"{OH_DEADLINE}. It's free, and you don't need a lawyer."),
        ("What does the Cuyahoga County Board of Revision look at?",
         "Evidence of what your home would sell for on January 1: recent sales of similar homes nearby, your own "
         "recent purchase price, or repairs the county doesn't know about.")] + _OH_COMMON[1:]},
    "summit": {"state": "OH", "pill": "Summit County homeowners", "faq": [
        ("How do I appeal my Summit County property tax?",
         "File a complaint (DTE 1) about your home's value with the Summit County Board of Revision by "
         f"{OH_DEADLINE}. It's free, and you don't need a lawyer."),
        ("Why did my Summit County property value increase?",
         "Summit County updated values to match recent sales. If similar homes near you sold for less than your new "
         "value, you can ask the Board of Revision to lower it.")] + _OH_COMMON[2:]},
    "franklin": {"state": "OH", "pill": "Franklin County homeowners", "faq": [
        ("How do I appeal my Franklin County property tax?",
         "File a complaint (DTE 1) about your home's value with the Franklin County Board of Revision by "
         f"{OH_DEADLINE}. It's free, and you don't need a lawyer."),
        ("Why did my Franklin County property value increase?",
         "Franklin County updated values to match recent sales. If similar homes near you sold for less than your "
         "new value, you can ask the Board of Revision to lower it.")] + _OH_COMMON[2:]},
    "dte1": {"state": "OH", "pill": "Ohio homeowners", "faq": [
        ("What is the DTE 1 form?",
         "It's Ohio's complaint form for challenging your property's value with your county Board of Revision. "
         f"For this year's values it's due by {OH_DEADLINE}."),
        ("How do I fill out the DTE 1?",
         "You need your parcel number, the value you're asking for and your reasons. Your packet includes a DTE 1 "
         "already filled in for your home, with the comparable sales to back it up.")] + _OH_COMMON[1:]},
    "taxes-up": {"state": "OH", "pill": "Ohio homeowners", "faq": [_OH_COMMON[1], _OH_COMMON[0]] + _OH_COMMON[2:]},
    "maryland": {"state": "MD", "pill": "Maryland homeowners", "h1": "Is your new Maryland assessment too high?",
                 "faq": [
        ("How do I appeal my Maryland property tax assessment?",
         "File an appeal with SDAT within 45 days of the date on your assessment notice. For notices dated "
         "December 29, 2026, that's February 12, 2027. It's free, online or by mail, and you don't need a lawyer."),
        ("Why did my Maryland property taxes go up?",
         "SDAT reassesses a third of homes every three years. If your value went up, the increase is phased in over "
         "three years, so your bill can keep rising. You can appeal the new value now."),
        ("Can I lower my property taxes by appealing?",
         "If SDAT agrees your home is worth less, your assessment and your bill go down. The free check compares "
         "SDAT's value with recent sales of similar homes near you."),
        ("What's in the $79 packet?",
         "Comparable sales for your home, the value to ask for, a short statement for your review and SDAT filing "
         "steps for your county. If SDAT doesn't lower your value, you get your money back.")]},
    "cook": {"state": "IL", "pill": "Cook County homeowners", "h1": "Is your Cook County property tax too high?",
             "faq": [
        ("How do I appeal my Cook County property tax?",
         "Appeals open township by township, first with the Assessor and then with the Board of Review, about 30 "
         "days each. Filing is free and you don't need a lawyer."),
        ("Which townships can appeal to the Board of Review right now?", None),  # filled in from the live windows
        ("Why did my Cook County property taxes go up?",
         "Usually because the Assessor raised your home's estimated market value in a reassessment, or local tax "
         "rates rose. You can challenge the value every year."),
        ("What's in the $79 packet?",
         "Comparable sales for your home, the value to ask for and step-by-step filing instructions. If the Board "
         "of Review doesn't lower your value, you get your money back.")]},
}
