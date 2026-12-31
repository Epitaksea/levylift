"""Second probe for the standard (PACS Legacy 8.0.x) exports: which improvement-detail codes make
up living area, and what parsed property records look like. Output: probe/<county>_pacs.txt"""
import collections, io, os, sys, zipfile, urllib.request

SRC = {"galveston": "https://galvestoncad.org/wp-content/uploads/2026/12/2026_as_of_Supp3_Export_w_Owner.zip"}
F = {"prop_id": (1, 12), "prop_type_cd": (13, 17), "yr": (18, 22), "sup": (23, 34), "geo_id": (547, 596),
     "pfx": (1040, 1049), "street": (1050, 1099), "sfx": (1100, 1109), "city": (1110, 1139), "zip": (1140, 1149),
     "hood": (1686, 1695), "appraised": (1916, 1930), "cap": (1931, 1945), "assessed": (1946, 1960),
     "hs": (2609, 2609), "ov65": (2610, 2610), "dp": (2662, 2662), "imprv_state": (2732, 2741),
     "land_state": (2742, 2751), "market": (4214, 4227), "num": (4460, 4474), "unit": (4475, 4479),
     "entities": (5202, 5341), "dvhs": (5463, 5463), "udi": (680, 691)}


def cut(line, a, b):
    return line[a - 1:b].strip()


def member(z, *keys):
    for n in z.namelist():
        u = n.upper()
        if any(u.endswith(k) for k in keys):
            return n
    raise KeyError(keys)


os.makedirs("probe", exist_ok=True)
for county, url in SRC.items():
    if len(sys.argv) > 1 and county not in sys.argv[1:]:
        continue
    path = f"/tmp/{county}.zip"
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 LevyLift"})
        with urllib.request.urlopen(req, timeout=900) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    z = zipfile.ZipFile(path)
    out = open(f"probe/{county}_pacs.txt", "w")
    states, samples, a_ids, n = collections.Counter(), [], set(), 0
    with z.open(member(z, "PROP.TXT", "APPRAISAL_INFO.TXT")) as f:
        for raw in io.TextIOWrapper(f, encoding="latin-1"):
            n += 1
            st = cut(raw, *F["imprv_state"])
            states[st] += 1
            if st in ("A1", "A") and len(a_ids) < 40000:
                a_ids.add(cut(raw, *F["prop_id"]))
                if len(samples) < 12:
                    samples.append({k: cut(raw, a, b) for k, (a, b) in F.items()} | {"len": len(raw)})
    out.write(f"{county}: {n:,} property records\nimprv_state_cd counts: {states.most_common(25)}\n\n")
    for s in samples:
        out.write(repr(s) + "\n")
    types, classes = collections.defaultdict(lambda: [0, 0.0, ""]), collections.Counter()
    per_prop = collections.defaultdict(list)
    with z.open(member(z, "IMP_DET.TXT", "IMPROVEMENT_DETAIL.TXT")) as f:
        for raw in io.TextIOWrapper(f, encoding="latin-1"):
            pid = cut(raw, 1, 12)
            if pid not in a_ids:
                continue
            t, desc, cls = cut(raw, 41, 50), cut(raw, 51, 75), cut(raw, 76, 85)
            area = float(cut(raw, 94, 108) or 0)
            v = types[t]; v[0] += 1; v[1] += area; v[2] = desc
            classes[cls] += 1
            if len(per_prop) < 15 or pid in per_prop:
                per_prop[pid].append((cut(raw, 17, 28), t, desc, cls, cut(raw, 86, 89), area))
    out.write("\nimprovement detail types for A1 homes (code, count, avg area, description):\n")
    for t, (c, a, d) in sorted(types.items(), key=lambda kv: -kv[1][0])[:60]:
        out.write(f"  {t!r:14} {c:>8,}  {a / c:>8,.0f}  {d}\n")
    out.write(f"\nclass codes: {classes.most_common(30)}\n\nsample homes' details:\n")
    for pid, rows in list(per_prop.items())[:15]:
        out.write(f"  {pid}: {rows}\n")
    imp = collections.Counter()
    with z.open(member(z, "IMP_INFO.TXT", "IMPROVEMENT_INFO.TXT")) as f:
        for raw in io.TextIOWrapper(f, encoding="latin-1"):
            if cut(raw, 1, 12) in a_ids:
                imp[(cut(raw, 29, 38), cut(raw, 39, 63), cut(raw, 69, 69))] += 1
    out.write(f"\nimprovement types for A1 homes: {imp.most_common(25)}\n")
    out.close()
    print(open(f"probe/{county}_pacs.txt").read()[:4000])

import glob, shutil
with open("probe/explore.txt", "w") as o:
    for f in glob.glob("probe/*_pacs.txt"):
        o.write(open(f).read())
