"""
Match the shop list's villages to GeoNames places, so the app can offer "Find shops near me".

Usage: python scripts/build_places.py path/to/IN.txt [data folder]
IN.txt is inside https://download.geonames.org/export/dump/IN.zip (CC BY 4.0, credit required).
Run scripts/build_shops.py first. Standard library only.

  out: data/near.json       one box and match count per district
       data/g/<slug>.json   [[taluk, village, lat, lng], ...], matched villages only

A match is the village's position, never the shop's door. A village is left out when its name
is missing or could be two different places. It is never placed at its taluk town instead,
because that could be 20 km wrong.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TN = "25"                  # GeoNames admin1 code for Tamil Nadu
TALUK_KM, VILLAGE_KM = 90, 35
SAME_PLACE_KM = 4          # candidates closer together than this count as one place

# Main town of each 2017 district, where it differs from the district's name.
HQ = {"Kanniyakumari": "Nagercoil", "Nilgiris": "Udagamandalam"}
# Taluk spellings too far from today's names for the fuzzy match.
OTHER_NAMES = {"Uthagamandalam": "Udagamandalam", "Tuticorin": "Thoothukudi", "Pudhukkottai": "Pudukkottai",
               "Palacode": "Palakkodu", "Denkanikottah": "Denkanikottai", "Thiruvandanai": "Tiruvadanai",
               "Chidambaranar": "George Town", "R K Nagar": "Tondiarpet", "St.Thomas Mount": "Saint Thomas Mount",
               "Thiruvottriyur": "Tiruvottiyur"}


def key(text: str) -> str:
    """Forgiving spelling: Thiruvallur, Tiruvallur and THIRUVALLOOR all give the same key."""
    s = re.sub(r"\([^)]*\)", " ", text.lower())
    s = re.sub(r"\b(tk|taluk|town|village|panchayat|post|part|north|south|east|west|central)\b", " ", s)
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("zh", "l"), ("ch", "s"), ("sh", "s"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("ph", "p"),
                 ("gh", "g"), ("kh", "k"), ("ck", "k"), ("oo", "u"), ("ou", "u"), ("ee", "i"), ("ea", "i"),
                 ("aa", "a"), ("ai", "a"), ("ei", "a"), ("w", "v"), ("y", "i"), ("d", "t"), ("b", "p"),
                 ("g", "k"), ("j", "s"), ("m", "n")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def bones(k: str) -> str:
    return k[:1] + re.sub(r"[aeiou]", "", k[1:])


def km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


class Places:
    def __init__(self, path: Path):
        self.exact, self.loose, self.towns = defaultdict(list), defaultdict(list), {}
        self.grid = defaultdict(list)      # 0.1 degree squares, for close misspellings nearby
        with open(path, encoding="utf-8", newline="") as f:
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) < 15 or c[10] != TN or c[6] not in ("P", "A"):
                    continue
                spot = (float(c[4]), float(c[5]), c[6] == "P", int(c[14] or 0))
                for n in (c[1].lower(), c[2].lower()):
                    if spot[2] and spot[3] >= self.towns.get(n, spot)[3]:
                        self.towns[n] = spot
                names = {c[1], c[2], *(n for n in c[3].split(",") if n.isascii())}
                for k in {key(n) for n in names} - {""}:
                    self.exact[k].append(spot)
                    self.loose[bones(k)].append((k, spot))
                    if spot[2]:
                        self.grid[(int(spot[0] * 10), int(spot[1] * 10))].append((k, spot))

    def main_town(self, name: str):
        """Exact spelling only: Tiruvarur is also written Tiruvalur, which is not Tiruvallur."""
        for n in (name, name.replace("Tiru", "Thiru"), name.replace("Kanch", "Kanc")):
            if n.lower() in self.towns:
                return self.towns[n.lower()][:2]
        return self.taluk_town(name, None, 0, [])

    def options(self, name: str):
        """Candidate lists, best kind of match first."""
        k = key(name)
        if len(k) < 3:
            return
        yield self.exact.get(k, [])
        yield [s for other, s in self.loose.get(bones(k), [])
               if len(bones(k)) >= 3 and SequenceMatcher(None, k, other).ratio() >= 0.87]

    def taluk_town(self, name: str, hq, radius: float, villages: list[str]):
        """Same-named towns are common, so pick the one with most of the taluk's villages around it."""
        for pool in self.options(name):
            pool = [s for s in pool if hq is None or km(s, hq) <= radius]
            if pool:
                spots = [self.exact.get(key(v), []) for v in villages]
                return max(pool, key=lambda s: (sum(any(km(s, x) <= 20 for x in xs) for xs in spots), s[2], s[3]))[:2]
        return None

    def village(self, name: str, near, radius: float):
        """(lat, lng), or None if there's no match or it's ambiguous."""
        def only(pool):
            pool = [s for s in pool if km(s, near) <= radius]
            pool = [s for s in pool if s[2]] or pool      # a village point beats an area's centre
            if not pool:
                return None
            return pool[0][:2] if all(km(pool[0], s) <= SAME_PLACE_KM for s in pool) else False
        for pool in self.options(name):
            hit = only(pool)
            if hit is not None:
                return hit or None
        k = key(name)
        if len(k) < 7 or radius > VILLAGE_KM:
            return None
        la, lo = int(near[0] * 10), int(near[1] * 10)
        close = [s for i in range(-3, 4) for j in range(-3, 4) for other, s in self.grid.get((la + i, lo + j), [])
                 if other[:2] == k[:2] and abs(len(other) - len(k)) <= 2
                 and SequenceMatcher(None, k, other).ratio() >= 0.9]
        return only(close) or None


def main() -> int:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    places = Places(Path(sys.argv[1]))
    data = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data"
    index = json.loads((data / "index.json").read_text(encoding="utf-8"))
    (data / "g").mkdir(exist_ok=True)
    out, lost_taluks, totals = [], [], [0, 0, 0, 0]

    for d in index["districts"]:
        shops = json.loads((data / "d" / f"{d['slug']}.json").read_text(encoding="utf-8"))
        hq = places.main_town(HQ.get(d["name"], d["name"]))
        if hq is None:
            sys.exit(f"No GeoNames match for the main town of {d['name']}")
        centre = {}
        for t in d["taluks"]:
            name = OTHER_NAMES.get(t["name"], t["name"])
            centre[t["name"]] = places.taluk_town(name, hq, TALUK_KM, sorted({s["area"] for s in shops if s["taluk"] == t["name"]}))
            if centre[t["name"]] is None:
                lost_taluks.append(f"{t['name']} ({d['name']})")
        villages = defaultdict(int)
        for s in shops:
            villages[(s["taluk"], s["area"])] += 1
        rows, placed = [], 0
        for (taluk, area), n in sorted(villages.items()):
            c = centre[taluk]
            spot = places.village(area, c or hq, VILLAGE_KM if c else TALUK_KM)
            if spot:
                rows.append([taluk, area, round(spot[0], 4), round(spot[1], 4)])
                placed += n
        (data / "g" / f"{d['slug']}.json").write_text(
            json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if rows:
            la, lo = [r[2] for r in rows], [r[3] for r in rows]
            out.append({"slug": d["slug"], "box": [min(la), min(lo), max(la), max(lo)],
                        "shops": len(shops), "placed": placed})
        for i, v in enumerate((len(shops), placed, len(villages), len(rows))):
            totals[i] += v
        print(f"  {d['name']:<17} shops {placed:>5}/{len(shops):<5} {placed / len(shops):>4.0%}"
              f"   villages {len(rows):>4}/{len(villages)}")

    (data / "near.json").write_text(json.dumps(
        {"source": "GeoNames", "sourceUrl": "https://www.geonames.org/", "license": "CC BY 4.0",
         "districts": out}, separators=(",", ":")), encoding="utf-8")
    print(f"Shops placed: {totals[1]} of {totals[0]}. Villages placed: {totals[3]} of {totals[2]}.")
    print("Taluk towns not found (district used instead):", lost_taluks or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
