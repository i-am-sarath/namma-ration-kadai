@echo off
REM Pull latest, scrape TNPDS, push data\shops.json if it changed. Run from a computer in India.
cd /d "%~dp0\.."
git pull -q --ff-only || exit /b 1
python scraper\fetch_tnpds.py || exit /b 1
git diff --quiet data\shops.json
if %errorlevel%==0 (echo No change. & exit /b 0)
git add data\shops.json
git commit -qm "data: update shops"
git push -q
echo Pushed new shop data.
