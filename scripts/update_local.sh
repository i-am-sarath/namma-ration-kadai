#!/usr/bin/env bash
# Pull latest, scrape TNPDS, push data/shops.json if it changed. Run from a computer in India.
set -euo pipefail
cd "$(dirname "$0")/.."
git pull -q --ff-only
python3 scraper/fetch_tnpds.py
if ! git diff --quiet data/shops.json; then
  git add data/shops.json
  git commit -qm "data: update shops $(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')"
  git push -q
  echo "Pushed new shop data."
else
  echo "No change."
fi
