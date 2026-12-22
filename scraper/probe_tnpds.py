"""
One-time probe: run from a computer in India to see how tnpds.gov.in's public
report pages are built, so the scraper's URLs and selectors can be filled in.

Saves everything to scraper/probe_out/ (HTML, screenshots, a links list).
Reads public pages only. No login, no OTP.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "probe_out"
OUT.mkdir(exist_ok=True)
START = "https://www.tnpds.gov.in/"
KEYWORDS = ("report", "fps", "shop", "stock", "pos", "transaction", "status", "kadai")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(45_000)
    resp = page.goto(START, wait_until="networkidle")
    print("Home status:", resp.status if resp else "no response")
    (OUT / "home.html").write_text(page.content(), encoding="utf-8")
    page.screenshot(path=str(OUT / "home.png"), full_page=True)

    links = page.eval_on_selector_all("a[href]", "els => els.map(e => [e.innerText.trim(), e.href])")
    hits = [(t, h) for t, h in links if any(k in (t + h).lower() for k in KEYWORDS)]
    with open(OUT / "links.txt", "w", encoding="utf-8") as f:
        for t, h in links:
            f.write(f"{'*' if (t, h) in hits else ' '} {t[:80]!r} -> {h}\n")
    print(f"{len(links)} links, {len(hits)} look report-related (marked * in links.txt)")

    for i, (t, h) in enumerate(hits[:15]):
        try:
            r = page.goto(h, wait_until="networkidle")
            name = f"report_{i:02d}"
            (OUT / f"{name}.html").write_text(page.content(), encoding="utf-8")
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
            print(f"  saved {name}: {t[:50]!r} ({r.status if r else '?'})")
        except Exception as e:
            print(f"  failed {t[:50]!r}: {e}")
    browser.close()
print("Done. Output in", OUT)
