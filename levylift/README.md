# Levy Lift

levylift.com. A homeowner enters a Collin County, Texas address, sees how their appraised value per
square foot compares with similar homes in their neighborhood, and can buy a $49 evidence packet (PDF)
for an unequal appraisal protest they file themselves.

## What's in here

| File | What it does |
|---|---|
| `config.py` | Price, county facts, thresholds, keys. **Start here.** |
| `data.py` | Loads a county CSV (or fake sample data) into SQLite |
| `engine.py` | Address search and the comparison |
| `chart.py` | The dot chart on the site |
| `packet.py` | The paid PDF |
| `app.py` | The website: pages, Stripe checkout, downloads, email capture |
| `templates/`, `static/` | Page design |

## Try it on your computer (10 minutes)

You need Python 3.10 or newer.

    cd levylift
    pip install -r requirements.txt
    python data.py sample
    DEMO_MODE=1 python app.py

Open http://127.0.0.1:5000 and type `79` to see address suggestions. Demo mode skips payment so you
can download a packet. The sample addresses are fake.

On Windows, run `set DEMO_MODE=1` and then `python app.py`.

## Real data: how the lookup works

Collin County downloads straight from the Texas Open Data Portal during the build:

    python data.py fetch collin

It pulls the district's 2026 certified single-family homes (about 345,000), every taxing
entity's 2026 rate and homestead exemption, and 2026 protest results by neighborhood. For each
address the site then:

1. Finds similar homes: same appraisal neighborhood and building class, within 20% of the living
   area and 10 years of the age, and (when enough exist) the same pool status and a similar lot.
2. Compares appraised value per square foot with their median.
3. Works out what a lower value would actually save **this year**, using the home's own tax rates
   and exemptions, its homestead cap, and over-65/disability tax ceilings.
4. Shows how many protests in that neighborhood got a lower value last season.

A home is only offered a packet when it's appraised at least 5% above the median and the yearly
saving is at least $150. Homes that are high but wouldn't save money (capped or frozen) are told so.

**Each spring:** when the district publishes the new year's certified dataset on data.texas.gov,
update `source` for Collin in `config.py` (the dataset id and `year`) and `VALUE_YEAR`, then redeploy.

## Coverage

Texas (waitlist mode until April 2027): Collin, Dallas, Harris, Tarrant, Travis.
Ohio: Franklin (Columbus), Hamilton (Cincinnati), Summit (Akron), Cuyahoga (Cleveland), Delaware, Fairfield.

Ohio counties checked but not added: Lorain's public layer is stale (newest sale Jan 2025); Lake's and
Stark's layers have no living area; Greene's still carries tax-year 2025 values after its 2026 reappraisal;
Clark publishes nothing free (paid vendors like ReportAll/Regrid sell statewide parcel data). Montgomery and Butler publish no bulk download (a public
records request would be needed); Lucas needs an account login; Trumbull's ISSG extract URL 404s.
Smaller counties on the ISSG platform (Ottawa, Logan, ...) publish /api/Document/PublicRecordsExtract.zip
with a "File Layout.xlsx"; one loader could cover all of them.

## Ohio: case strength, condition page

- **Case strength.** When the comparable sales are scattered (middle half spans more than `OH_SCATTER` of
  the median), the requested value is halfway from the median to the upper quartile, and the result says
  "good case" instead of "strong". The packet, DTE 1 and hearing script explain the figure.
- **Condition page.** On the order page the owner checks problems, adds notes and repair quotes, and uploads
  photos; they get a PDF to attach. Photos are never stored. With `ANTHROPIC_API_KEY` set, the owner can
  ask for AI-drafted photo descriptions (`CONDITION_MODEL`, default claude-sonnet-5-5), which they edit
  before the PDF is made.
- **Summit values.** The fiscal office's value file can already be on the next tax year; the loader uses
  the latest year up to `VALUE_YEAR`, otherwise the earliest year after it (it logs which).

## Ohio: how the check works

Ohio boards decide market value, and they don't credit comparisons with neighbors' values when
those homes didn't sell. So Ohio checks (Franklin and Hamilton counties, `counties_ohio.py`) use
sales:

1. **The owner's own purchase.** A valid sale from January 2025 on, at least 5% below the county's
   value, is used as the requested value. A purchase above the county's value gets a "don't file"
   warning, because the board can raise values.
2. **Recent sales of similar homes.** Valid single-parcel sales (as flagged by the auditor) from
   July 2024 to October 2026, same neighborhood (or wider area if needed), similar size, age and
   style. Each price is adjusted to January 1, 2026 with a county-wide monthly index built from
   sale price / last year's value. A home is flagged when its value is at least 10% above the median
   sale price per square foot and the yearly saving is at least $150.

Values: Franklin's appraisal (CAMA) file already carries tax-year 2026 values. Hamilton's bulk
files are tax year 2025 until the county rolls them over, so `live.py` reads each home's 2026 value
from the auditor's website when someone checks it (cached for 3 days). When Hamilton's monthly tax
file switches to 2026, remove `live_year` from its entry in `config.py`.

Savings use the home's own current tax bill spread over the new value. Per-state settings
(deadline, steps, whether packets are on sale) are in `STATES` in `config.py`.

### Render settings for real data

- Build command: `pip install -r requirements.txt && python data.py download`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 120` (Render ignores the Procfile. One process with threads: two processes ran out of memory on the 512 MB plan)

The download runs during the build, so a failed download fails the build and the old version
stays live.

Render deploys only when a commit changes something inside `levylift/` (its Root Directory). After a
new data build publishes, redeploy with a commit that touches this folder, or use Manual Deploy.

## Load real county data

Each county loads separately: `python data.py load FILE.csv COUNTYKEY` (keys are in `COUNTIES` in
`config.py`; add a new county there first). A county appears on the site once its data is loaded.
Loading one county never touches another county's homes.

### Collin County

1. Get the residential appraisal export from the Collin Central Appraisal District's open-data page
   (it points to the Texas Open Data Portal). Download it as CSV.
2. Run `python data.py load collin.csv collin`. It prints which column it used for each field. If one says
   `None`, add your file's header name to `CANDS` in `data.py` and run it again.
3. **Spot-check 10 homes** against the district's property search: address, square feet, year built,
   appraised value. If the numbers don't match, don't launch.
4. Update `VALUE_YEAR` in `config.py` to the year of the values you loaded.

The export may split one property across several files (accounts, improvements, values). If so, join
them into one CSV first, or send me the column headers and I'll write the join.

## Payments (Stripe)

1. Create a Stripe account and a product "Evidence packet" with a one-time $49 price.
2. Set these environment variables on your host:
   - `STRIPE_SECRET_KEY` (starts with `sk_live_`, or `sk_test_` while testing)
   - `STRIPE_PRICE_ID` (starts with `price_`)
   - `BASE_URL` = `https://levylift.com`
   - `SECRET_KEY` = a long random string (signs download links; never change it after launch)
3. Optional but recommended: add a webhook in Stripe for `checkout.session.completed` pointing to
   `https://levylift.com/stripe/webhook`, and set `STRIPE_WEBHOOK_SECRET`. This records orders even if
   the buyer closes the tab before the success page loads.
4. Test with Stripe's test card 4242 4242 4242 4242 before switching to live keys.

Never set `DEMO_MODE` on the live site.

## Meta ads tracking

Set `META_PIXEL_ID`. The site sends:

| Event | When |
|---|---|
| `PageView` | every page |
| `ViewContent` | someone entered an address and saw a result (optimize for this first) |
| `CheckCompleted` | same moment, with the result and county (custom event; not sent if the check couldn't run) |
| `StrongCase` | the result is strong or possible (custom event) |
| `Lead` | reminder or waitlist signup |
| `InitiateCheckout` | clicked the buy button |
| `Purchase` | payment confirmed, with value |

`ViewContent`, `CheckCompleted` and `StrongCase` count once per home per browser tab, so answering the condition
questions, correcting the home's details or refreshing doesn't count another check.

## Deploy

Render: connect the repo, Root Directory `levylift/`, set the environment variables above. Orders and
email signups go to Postgres: set `DATABASE_URL` to a free Neon (or Render Postgres) connection string.
Without it they'd sit on Render's temporary disk and vanish on every deploy. Each order keeps its exact PDF.

Check `https://levylift.com/healthz`. Ready to take money when it shows `"ok": true`, which means:
storage `postgres`, demo `false`, Stripe key and price set, webhook secret set, and the Stripe price equal
to `PRICE`.

`ADMIN_TOKEN` (a long random string) opens `/admin?token=...`: look up a buyer by email and copy a
fresh packet link to resend, plus the latest email signups.

## Before taking real money

- [ ] Real data loaded and 10 homes spot-checked
- [ ] `tax_rate` in `config.py` replaced (better: each home's real rate)
- [ ] Deadline, form name and steps in `config.py` verified with the district for this year
- [ ] Lawyer review of `templates/terms.html`, `templates/privacy.html`, the packet wording and the
      refund guarantee
- [ ] `COMPANY_NAME` set to your LLC, `CONTACT_EMAIL` working
- [ ] Decide on the refund guarantee (`GUARANTEE` in `config.py`). It helps conversions; budget for it.
- [ ] Stripe tested end to end in test mode, including a refund

## Known limits

- Comparisons match on neighborhood, size and age only. No adjustments for condition, lot or updates.
- Savings use one flat tax rate and ignore homestead caps, so some estimates will be too high. The site
  and packet say so.
- Values checked before spring are last year's. Load new values as soon as the district publishes them.
- No email sending yet. Reminder signups land in the `leads` table (see /admin); export them to an email tool.
- Purchases are recovered by Stripe receipt plus the 120-day download link; there's no account login.
- Basic protections only: no rate limiting or CSRF tokens yet.

