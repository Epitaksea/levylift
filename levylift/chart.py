"""The strip chart: each similar home is a dot placed by appraised value per square foot."""
from xml.sax.saxutils import escape


def _place(xs, cy, r, avoid=()):
    """Stack dots vertically so they don't overlap (a simple beeswarm)."""
    placed, out = list(avoid), []
    for x in xs:
        for off in (0, -13, 13, -26, 26, -39, 39, -52, 52):
            y = cy + off
            if all((x - px) ** 2 + (y - py) ** 2 >= (r + pr + 1) ** 2 for px, py, pr in placed):
                break
        placed.append((x, y, r))
        out.append((x, y))
    return out


def strip_svg(comp_psfs, you_psf, median_psf=None, width=520, title="Appraised value per square foot",
              med_label="Median of similar homes", you_label="Your home", paid_psf=None):
    vals = list(comp_psfs) + [you_psf] + ([paid_psf] if paid_psf else [])
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or 5
    lo, hi = lo - pad, hi + pad
    left, right, cy, h = 20, width - 20, 86, 162

    def X(v):
        return left + (v - lo) / (hi - lo) * (right - left)

    def anchor(x):
        return "start" if x < width * 0.25 else "end" if x > width * 0.75 else "middle"

    yx = X(you_psf)
    dots = _place(sorted(X(v) for v in comp_psfs), cy, 6, avoid=[(yx, cy, 10)])
    p = [f'<svg class="strip" viewBox="0 0 {width} {h}" role="img" aria-label="{escape(title)}: '
         f'your home ${you_psf:,.0f}'
         + (f', median of similar homes ${median_psf:,.0f}' if median_psf else "") + '">',
         f'<line class="c-axis" x1="{left}" y1="{cy}" x2="{right}" y2="{cy}"/>']
    if median_psf:
        mx = X(median_psf)
        p.append(f'<line class="c-med" x1="{mx:.1f}" y1="34" x2="{mx:.1f}" y2="132"/>')
        p.append(f'<text class="c-lbl c-lbl-med" x="{mx:.1f}" y="156" text-anchor="{anchor(mx)}">'
                 f'{escape(med_label)} ${median_psf:,.0f}/sq ft</text>')
    if paid_psf:  # the owner's own purchase price, for homes flagged on what they paid
        px = X(paid_psf)
        ly = 156 if not median_psf or abs(px - X(median_psf)) > 170 else 142
        if median_psf and ly == 142:
            p[-1] = p[-1].replace('y="156"', 'y="158"')
        p.append(f'<line class="c-paid" x1="{px:.1f}" y1="34" x2="{px:.1f}" y2="126"/>')
        p.append(f'<text class="c-lbl c-lbl-paid" x="{px:.1f}" y="{ly}" text-anchor="{anchor(px)}">'
                 f'You paid ${paid_psf:,.0f}/sq ft</text>')
    for x, y in dots:
        p.append(f'<circle class="c-dot" cx="{x:.1f}" cy="{y:.1f}" r="6"/>')
    p.append(f'<circle class="c-you" cx="{yx:.1f}" cy="{cy}" r="10"/>')
    p.append(f'<text class="c-lbl c-lbl-you" x="{yx:.1f}" y="20" text-anchor="{anchor(yx)}">'
             f'{escape(you_label)} ${you_psf:,.0f}/sq ft</text>')
    p.append("</svg>")
    return "".join(p)


def for_analysis(a):
    if a.get("basis") in ("sales", "own_sale"):
        own = a.get("own_sale") if a.get("basis") == "own_sale" else None
        paid = own["price"] / a["subject"]["sqft"] if own and a["subject"].get("sqft") else None
        return strip_svg([r["psf"] for r in a["comps"]], a["subject"]["psf"], a.get("median_psf"),
                         title="Recent sale prices of similar homes per square foot",
                         med_label="Median sale",
                         you_label="Your SDAT value" if a["state"]["code"] == "MD" else "Your county value",
                         paid_psf=paid)
    return strip_svg([r["psf"] for r in a["comps"]], a["subject"]["psf"], a.get("median_psf"))


def example(sales=False):
    comps = [171, 174, 176, 177, 178, 179, 180, 181, 182, 184, 186, 189]
    if sales:
        return strip_svg(comps, 205, 179.5, title="Recent sale prices of similar homes per square foot",
                         med_label="Median sale", you_label="Your county value")
    return strip_svg(comps, 205, 179.5)


def street_svg():
    """Hero illustration: a row of homes with one sitting higher than its neighbors."""
    B, W = 132, 1290
    widths = [74, 62, 88, 70, 80, 66, 92, 72, 84, 64, 78, 70, 86, 68, 76]
    heights = [46, 40, 52, 44, 50, 42, 56, 46, 52, 40, 48, 44, 54, 42, 48]
    lifted = 7
    p = [f'<svg class="street" viewBox="0 0 {W} 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true">',
         f'<line x1="0" y1="{B}" x2="{W}" y2="{B}" class="st-ground"/>']
    x = 10
    for i, (w, h) in enumerate(zip(widths, heights)):
        roof = w * 0.42
        up = 36 if i == lifted else 0
        b = B - up
        path = f"M{x} {b} V{b - h} L{x + w / 2:.1f} {b - h - roof:.1f} L{x + w} {b - h} V{b} Z"
        cls = "st-you" if i == lifted else "st-home"
        if i == lifted:
            p.append(f'<ellipse cx="{x + w / 2:.1f}" cy="{B + 1}" rx="{w * 0.42:.1f}" ry="4" class="st-shadow"/>')
            p.append(f'<line x1="{x + w + 12}" y1="{B}" x2="{x + w + 12}" y2="{b}" class="st-measure"/>')
            p.append(f'<path d="M{x + w + 7} {b + 5} L{x + w + 12} {b} L{x + w + 17} {b + 5}" class="st-measure"/>')
        p.append(f'<path d="{path}" class="{cls}"/>')
        dw = 10
        p.append(f'<rect x="{x + w / 2 - dw / 2:.1f}" y="{b - 18}" width="{dw}" height="18" class="{cls}-door"/>')
        p.append(f'<rect x="{x + 10}" y="{b - h + 10}" width="12" height="11" class="{cls}-win"/>')
        p.append(f'<rect x="{x + w - 22}" y="{b - h + 10}" width="12" height="11" class="{cls}-win"/>')
        x += w + 12
    p.append("</svg>")
    return "".join(p)
