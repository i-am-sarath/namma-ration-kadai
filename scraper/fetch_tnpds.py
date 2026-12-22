"""
Namma Ration Kadai scraper: builds data/shops.json from public TNPDS report pages.

STATUS: scaffold. The report URLs and table selectors below are placeholders
and MUST be filled in after inspecting the live "PDS Reports" pages on
tnpds.gov.in from a browser in India. Until then the script exits without
touching data/shops.json, so the site keeps showing its preview data.

Safety rules baked in:
  * Never overwrite shops.json with an empty or partial result.
  * Be polite: one browser, sequential requests, small delay between pages.
  * Only read public report pages; no login, no OTP, no ration card data.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "shops.json"
IST = timezone(timedelta(hours=5, minutes=30))

# Pilot scope from the PRD.
PILOT = [{"district": "Tiruvallur", "taluk": "Poonamallee"}]

# ---- Fill these in after inspecting the site --------------------------------
REPORTS_URL = ""          # e.g. the "PDS Reports" landing page
SHOP_STATUS_REPORT = ""   # report listing each FPS with open/close (PoS active) status
STOCK_REPORT = ""         # report listing closing stock per commodity per FPS
SEL = {
    "district": "",       # district <select> / PrimeFaces dropdown
    "taluk": "",
    "submit": "",
    "rows": "",           # result table rows
}
# Map the report's commodity column headers to the app's item names.
COMMODITY_MAP = {
    "Rice": "Rice", "Sugar": "Sugar", "Toor Dhall": "Toor Dal", "Toor Dal": "Toor Dal",
    "Palmolein": "Palmolein Oil", "Palmolein Oil": "Palmolein Oil",
    "Wheat": "Wheat", "Kerosene": "Kerosene",
}
ITEMS = ["Rice", "Sugar", "Toor Dal", "Palmolein Oil", "Wheat", "Kerosene"]
# -----------------------------------------------------------------------------


def to_number(text: str) -> float:
    try:
        return float(text.replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def scrape_area(page, district: str, taluk: str) -> list[dict]:
    """Return shops for one taluk. Implement once selectors are known."""
    shops: dict[str, dict] = {}

    # 1) Open/close status (PoS online) per shop
    page.goto(SHOP_STATUS_REPORT, wait_until="networkidle")
    page.select_option(SEL["district"], label=district)
    page.wait_for_load_state("networkidle")   # JSF/PrimeFaces re-renders taluk list via AJAX
    page.select_option(SEL["taluk"], label=taluk)
    page.click(SEL["submit"])
    page.wait_for_selector(SEL["rows"])
    for row in page.query_selector_all(SEL["rows"]):
        cells = [c.inner_text().strip() for c in row.query_selector_all("td")]
        if len(cells) < 3:
            continue
        # TODO: adjust column indexes to the real table
        shop_id, name, status = cells[0], cells[1], cells[2]
        shops[shop_id] = {
            "id": shop_id, "district": district, "taluk": taluk, "name": name, "area": "",
            "isOpen": status.lower() in ("open", "active", "online", "yes"),
            "items": {k: False for k in ITEMS},
        }
    time.sleep(1.5)

    # 2) Closing stock per commodity per shop
    page.goto(STOCK_REPORT, wait_until="networkidle")
    page.select_option(SEL["district"], label=district)
    page.wait_for_load_state("networkidle")
    page.select_option(SEL["taluk"], label=taluk)
    page.click(SEL["submit"])
    page.wait_for_selector(SEL["rows"])
    headers = [h.inner_text().strip() for h in page.query_selector_all("thead th")]
    for row in page.query_selector_all(SEL["rows"]):
        cells = [c.inner_text().strip() for c in row.query_selector_all("td")]
        if not cells or cells[0] not in shops:
            continue
        for header, value in zip(headers, cells):
            item = COMMODITY_MAP.get(header)
            if item:
                shops[cells[0]]["items"][item] = to_number(value) > 0
    return list(shops.values())


def main() -> int:
    if not (SHOP_STATUS_REPORT and STOCK_REPORT and all(SEL.values())):
        print("Scraper not configured yet (see TODOs). Leaving data/shops.json unchanged.")
        return 0

    all_shops: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(user_agent="NammaRationKadai/1.0 (community, non-commercial)")
        page.set_default_timeout(45_000)
        for area in PILOT:
            try:
                all_shops += scrape_area(page, area["district"], area["taluk"])
            except PWTimeout as e:
                print(f"Timed out on {area}: {e}", file=sys.stderr)
        browser.close()

    if not all_shops:
        print("No shops scraped. Keeping the previous data.", file=sys.stderr)
        return 1

    payload = {
        "lastUpdated": datetime.now(IST).isoformat(timespec="minutes"),
        "source": "tnpds.gov.in public reports",
        "shops": sorted(all_shops, key=lambda s: s["id"]),
    }
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if old.get("shops") == payload["shops"] and not old.get("demo"):
        print("No change in shop data.")
        return 0
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {len(all_shops)} shops to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
