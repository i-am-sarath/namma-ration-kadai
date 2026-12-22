"""
Turn the official shop list CSV into the small JSON files the app loads.

  in : data/source/tn_fps_2017.csv   (tn.data.gov.in, "PDS Fair Price Shops in Tamil Nadu")
  out: data/index.json               districts, taluks and counts
       data/d/<slug>.json            shops in one district

Usage: python scripts/build_shops.py [csv] [output data folder]
Standard library only.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "source" / "tn_fps_2017.csv"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data"
EXPECTED = 34773
NOT_LISTED = "Not listed"

# The app's spellings (same list as DISTRICTS in index.html).
APP_DISTRICTS = """Ariyalur Chengalpattu Chennai Coimbatore Cuddalore Dharmapuri Dindigul Erode
Kallakurichi Kancheepuram Kanniyakumari Karur Krishnagiri Madurai Mayiladuthurai Nagapattinam
Namakkal Nilgiris Perambalur Pudukkottai Ramanathapuram Ranipet Salem Sivaganga Tenkasi Thanjavur
Theni Thoothukudi Tiruchirappalli Tirunelveli Tirupathur Tiruppur Tiruvallur Tiruvannamalai
Tiruvarur Vellore Viluppuram Virudhunagar""".split()

# Other spellings, compared as lowercase letters only.
ALIASES = {
    "kanyakumari": "Kanniyakumari", "kanniyakumari": "Kanniyakumari",
    "tuticorin": "Thoothukudi", "thoothukkudi": "Thoothukudi", "toothukudi": "Thoothukudi",
    "trichy": "Tiruchirappalli", "tiruchy": "Tiruchirappalli", "thiruchirappalli": "Tiruchirappalli",
    "thiruchirapalli": "Tiruchirappalli", "tiruchirapalli": "Tiruchirappalli", "tiruchirapali": "Tiruchirappalli",
    "kancheepuram": "Kancheepuram", "kanchipuram": "Kancheepuram",
    "thiruvallur": "Tiruvallur", "tiruvallur": "Tiruvallur",
    "thiruvannamalai": "Tiruvannamalai", "thiruvarur": "Tiruvarur",
    "thirunelveli": "Tirunelveli", "nellai": "Tirunelveli",
    "tirupur": "Tiruppur", "thiruppur": "Tiruppur", "thirupur": "Tiruppur",
    "villupuram": "Viluppuram", "vilupuram": "Viluppuram",
    "nilgiri": "Nilgiris", "thenilgiris": "Nilgiris", "thenilgiri": "Nilgiris",
    "sivagangai": "Sivaganga", "pudukottai": "Pudukkottai", "ramnad": "Ramanathapuram",
    "virudunagar": "Virudhunagar", "nagappattinam": "Nagapattinam", "nagapatinam": "Nagapattinam",
    "tanjore": "Thanjavur", "thanjavoor": "Thanjavur", "madras": "Chennai", "kovai": "Coimbatore",
}
ALIASES.update({d.lower(): d for d in APP_DISTRICTS})


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def title(text: str) -> str:
    """Tidy ALL-CAPS or all-lower words. Leaves initials, roman numerals and mixed case alone."""
    def fix(m: re.Match) -> str:
        w = m.group(0)
        if re.fullmatch(r"[IVX]+", w) or (w.isupper() and len(w) < 4):
            return w
        return w.capitalize() if w.isupper() or w.islower() else w
    return re.sub(r"[A-Za-z]+", fix, text)


def place(text: str) -> str:
    """Place names have no initials, so short words are tidied too."""
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize() if m.group(0).isupper()
                  or m.group(0).islower() else m.group(0), text)


def taluk_name(text: str) -> str:
    """Drop office suffixes, (Tk) for taluk and (Z) for zone, and split joined words (DindigulEast)."""
    text = re.sub(r"\s*\((?:T\.?K\.?|Z)\)\s*$", "", text, flags=re.I)
    text = re.sub(r"(?<=[a-z])TK$", "", text)
    text = re.sub(r"(?<=[a-z])(?=(?:North|South|East|West|Central)$)", " ", text)
    text = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", text))
    return re.sub(r"(?<=\w)\(", " (", text)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def read_rows(path: Path) -> list[dict]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
        print("Note: file is not UTF-8; read as cp1252")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    keys = {re.sub(r"[^a-z]", "", (h or "").lower()): h for h in reader.fieldnames or []}
    cols = {}
    for field, header in (("district", "districtname"), ("taluk", "talukname"),
                          ("area", "villagename"), ("id", "shopcode"), ("name", "shopname")):
        if header not in keys:
            sys.exit(f"Column {header!r} not found. Columns are: {reader.fieldnames}")
        cols[field] = keys[header]
    return [{f: clean(r.get(h)) for f, h in cols.items()} for r in reader]


def main() -> int:
    if not SRC.exists():
        sys.exit(f"Missing {SRC}. Download the CSV from "
                 "https://tn.data.gov.in/resource/pds-fair-price-shops-tamil-nadu first.")
    rows = read_rows(SRC)
    odd: Counter = Counter()
    unmatched: Counter = Counter()
    renamed: dict[str, str] = {}
    seen: set[tuple] = set()
    by_district: dict[str, list[dict]] = defaultdict(list)

    # One spelling per taluk/village inside a district: "ARIYALUR" and "Ariyalur" are the same place.
    spelling: dict[tuple, Counter] = defaultdict(Counter)
    kept = []
    for r in rows:
        if not r["id"] or not r["district"]:
            odd["rows without a shop code or district (skipped)"] += 1
            continue
        key = re.sub(r"[^a-z]", "", r["district"].lower())
        name = ALIASES.get(key)
        if name is None:
            name = place(r["district"])
            unmatched[name] += 1
        elif name != r["district"]:
            renamed[r["district"]] = name
        r["district"] = name
        r["id"] = re.sub(r"\s+", "", r["id"]).upper()
        if not r["taluk"]:
            odd["blank taluk"] += 1
        if not r["area"]:
            odd["blank village"] += 1
        if not r["name"]:
            odd["blank shop name (code shown instead)"] += 1
        r["taluk"] = place(taluk_name(r["taluk"])) or NOT_LISTED
        r["area"] = place(r["area"])
        r["name"] = title(r["name"]) or r["id"]
        row_key = tuple(r.values())
        if row_key in seen:
            odd["exact duplicate rows (skipped)"] += 1
            continue
        seen.add(row_key)
        spelling[(name, "t", r["taluk"].lower())][r["taluk"]] += 1
        spelling[(name, "a", r["area"].lower())][r["area"]] += 1
        kept.append(r)

    for r in kept:
        d = r["district"]
        by_district[d].append({
            "id": r["id"],
            "taluk": spelling[(d, "t", r["taluk"].lower())].most_common(1)[0][0],
            "area": spelling[(d, "a", r["area"].lower())].most_common(1)[0][0],
            "name": r["name"],
        })

    codes = Counter(r["id"] for r in kept)
    repeated = {c: n for c, n in codes.items() if n > 1}

    folder = OUT / "d"
    folder.mkdir(parents=True, exist_ok=True)
    districts = []
    for name in sorted(by_district):
        shops = sorted(by_district[name], key=lambda s: (s["taluk"], s["area"], s["id"]))
        slug = slugify(name)
        (folder / f"{slug}.json").write_text(
            json.dumps(shops, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        taluks = Counter(s["taluk"] for s in shops)
        districts.append({
            "name": name, "slug": slug, "count": len(shops),
            "taluks": [{"name": t, "count": n} for t, n in sorted(taluks.items())],
            "codePrefixes": sorted({s["id"][:2] for s in shops}),
        })
    wanted = {f"{d['slug']}.json" for d in districts}
    for old in folder.glob("*.json"):
        if old.name not in wanted:
            print("Note: leftover file from an earlier build:", old)

    index = {
        "source": "tn.data.gov.in – PDS Fair Price Shops in Tamil Nadu",
        "sourceUrl": "https://tn.data.gov.in/resource/pds-fair-price-shops-tamil-nadu",
        "sourceDate": "2017",
        "license": "Government Open Data License - India",
        "licenseUrl": "https://tn.data.gov.in/Godl",
        "live": False,
        "districts": districts,
    }
    (OUT / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    total = sum(d["count"] for d in districts)
    print(f"Rows read: {len(rows)} (portal says {EXPECTED})")
    print(f"Shops written: {total} in {len(districts)} districts, "
          f"{sum(len(d['taluks']) for d in districts)} taluks")
    for d in districts:
        print(f"  {d['name']:<18}{d['count']:>6}  {len(d['taluks']):>3} taluks  codes {','.join(d['codePrefixes'])}")
    print("Renamed districts:", renamed or "none")
    print("Districts not in the app's list:", dict(unmatched) or "none")
    print("App districts with no shops:", [d for d in APP_DISTRICTS if d not in by_district] or "none")
    for what, n in odd.items():
        print(f"Odd: {what}: {n}")
    print(f"Odd: shop codes used more than once: {len(repeated)}", list(repeated.items())[:10])
    return 0


if __name__ == "__main__":
    sys.exit(main())
