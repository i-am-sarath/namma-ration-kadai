# Namma Ration Kadai · நம்ம ரேஷன் கடை

Find your Tamil Nadu ration shop, see its official hours and check stock by SMS. A free, zero-login community web app.

Not affiliated with the Tamil Nadu Civil Supplies Department.

## What's here

| File | What it does |
|---|---|
| `index.html` | The whole app (vanilla HTML/CSS/JS). Tap-through picker, search, rolling-shutter storefront, English/தமிழ், SMS check, share. |
| `data/source/tn_fps_2017.csv` | The official shop list, as downloaded. |
| `scripts/build_shops.py` | Turns that CSV into `data/index.json` and `data/d/<district>.json`. |
| `data/index.json`, `data/d/` | What the app loads: the index first, then one district at a time. |
| `manifest.json`, `sw.js`, `icons/` | Add-to-Home-Screen (PWA). Visited districts work offline. |
| `scraper/`, `data/shops.json` | Old scraper scaffold and sample data. **Not used by the app.** tnpds.gov.in blocks automated visits with a CAPTCHA, from India too. |

## Launch on GitHub Pages (5 minutes)

1. Create a public repo (e.g. `namma-ration-kadai`) and upload everything in this folder, keeping the folders.
2. Settings → Pages → Source: *Deploy from a branch* → `main` / root → Save.
3. Settings → Actions → General → Workflow permissions: *Read and write*.
4. Open `https://<your-username>.github.io/namma-ration-kadai/`.

## Shop data

Source: [PDS Fair Price Shops in Tamil Nadu](https://tn.data.gov.in/resource/pds-fair-price-shops-tamil-nadu), Civil Supplies and Consumer Protection Commissionerate, published 06/12/2017 under the [Government Open Data License - India](https://tn.data.gov.in/Godl). Attribution is required and is in the app footer.

To rebuild: download the CSV in a browser (the portal asks for a CAPTCHA), save it as `data/source/tn_fps_2017.csv`, then run `python scripts/build_shops.py`.

- The list is from 2017. Districts created later (Chengalpattu, Kallakurichi, Mayiladuthurai, Ranipet, Tenkasi, Tirupathur) point to the district they were part of.
- There is no live open/closed status or stock. The app shows official hours only, and never says "open now".
- There are no coordinates. "Find shops near me" uses village positions matched from [GeoNames](https://www.geonames.org/) (CC BY 4.0, credited in the footer) by `scripts/build_places.py`, so distances are approximate. Shops whose village couldn't be placed are only in the picker.

## Still to confirm

- [ ] The SMS number in `index.html` (`SMS_NUMBER`). Currently 9980904040 per a 2018 Civil Supplies notice: `PDS 101` = stock, `PDS 102` = open/close. Some websites list a different number.
- [ ] Live data: ask the Civil Supplies department for access.

## Community "open / closed" reports

People at a shop can tap **It's open** or **It's closed**. Reports count for 2 hours; the app shows the majority (ties go to the latest). Outside official hours the app always shows closed and the buttons are off.

- Server: `worker/reports.js`, a Cloudflare Worker with a D1 database (`namma-ration-reports`, binding `DB`), at `https://namma-ration-reports.sarathramesh-labs.workers.dev`.
- `GET /status?shops=ID1,ID2` and `POST /report {shop, status, device}`.
- No IP addresses are stored: only a salted daily hash, used for spam limits (one report per person per shop per 10 minutes, 20 per hour). Reports older than 7 days are deleted.
