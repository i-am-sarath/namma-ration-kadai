# Namma Ration Kadai · நம்ம ரேஷன் கடை

Is my ration shop open, and what's in stock today? A free, zero-login community web app for Tamil Nadu ration card holders.

Not affiliated with the Tamil Nadu Civil Supplies Department. Shows public report data only.

## What's here

| File | What it does |
|---|---|
| `index.html` | The whole app (vanilla HTML/CSS/JS, ~35 KB). Shop picker with search, rolling-shutter storefront, English/தமிழ், SMS fallback, share, stale-data warning. |
| `data/shops.json` | Shop data. Ships with 3 **preview** shops (`"demo": true` shows a "Preview data" banner). |
| `manifest.json`, `sw.js`, `icons/` | Add-to-Home-Screen (PWA) + offline last-known data. |
| `scraper/fetch_tnpds.py` | Playwright scraper **scaffold**. Report URLs and selectors still need filling in. It refuses to overwrite data when unconfigured or when a run returns nothing. |
| `.github/workflows/update-shops.yml` | Runs the scraper every 30 min, 8:30 AM–6:30 PM IST, commits only on change. |

## Launch on GitHub Pages (5 minutes)

1. Create a public repo (e.g. `namma-ration-kadai`) and upload everything in this folder, keeping the folders.
2. Settings → Pages → Source: *Deploy from a branch* → `main` / root → Save.
3. Settings → Actions → General → Workflow permissions: *Read and write*.
4. Open `https://<your-username>.github.io/namma-ration-kadai/`.

## Data format

```json
{
  "lastUpdated": "2026-12-21T10:30:00+05:30",
  "shops": [
    { "id": "01PM001", "district": "Tiruvallur", "taluk": "Poonamallee",
      "name": "Chembarambakkam FPS - 1", "area": "Chembarambakkam", "isOpen": true,
      "items": { "Rice": true, "Sugar": true, "Toor Dal": false, "Palmolein Oil": true, "Wheat": false, "Kerosene": false } }
  ]
}
```

`lastUpdated` must be ISO 8601 with offset so the app can warn when data is over 4 hours old. Remove `"demo": true` once the data is real.

## Before going public

- [ ] Confirm TNPDS public reports expose per-shop open status and stock without login, and fill in `scraper/fetch_tnpds.py`.
- [ ] Check the scraper works from GitHub's US runners (Indian government sites sometimes block foreign IPs). If not, run it from a machine in India on a cron and push.
- [ ] Confirm the SMS number in `index.html` (`SMS_NUMBER`). Currently 9980904040 per a 2018 Civil Supplies notice: `PDS 101` = stock, `PDS 102` = open/close.

## Getting every shop in Tamil Nadu

Tamil Nadu has roughly 35,000+ ration shops. The picker already lists all 38 districts and builds taluk › area › shop steps from whatever is in `data/shops.json`; districts with no shops show "Coming soon".

- No open, downloadable list of all shops was found (tn.data.gov.in has a 2017 entry with no file or API). The scraper (run from India) is the realistic source.
- "Find shops near me" needs `lat`/`lng` per shop. TNPDS doesn't publish coordinates, so these need another source (e.g. crowd-sourced "I'm at my shop" pins).
- At full size, split data into one file per district (`data/districts/<name>.json`) so phones only download what they need.
