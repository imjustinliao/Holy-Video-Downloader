#!/bin/sh
# Puts together what GitHub Pages serves: the site, plus the pack the start scripts fetch.
# With SITE_URL set, the address in the files becomes that one, so a fork installs itself.
set -eu
cd "$(dirname "$0")"
HERE=https://imjustinliao.github.io/Holy-Video-Downloader
SITE_URL="${SITE_URL:-$HERE}"
SITE_URL="${SITE_URL%/}"

rm -rf dist
mkdir -p dist/pack/helper
cp helper/*.py dist/pack/helper/
cp pyproject.toml dist/pack/
cp -R site dist/pack/site
(cd site && find . -name "*.html" -o -name "*.xml" -o -name "*.txt" -o -name app.js -o -name "start.*") | while read -r file; do
  sed "s|$HERE|$SITE_URL|g" "site/$file" > "dist/pack/site/$file"
done
# This tag says who owns the site in Google Search Console, so a fork must not carry it.
if [ "$SITE_URL" != "$HERE" ]; then
  grep -v google-site-verification site/index.html | sed "s|$HERE|$SITE_URL|g" > dist/pack/site/index.html
fi
cp -R dist/pack/site/. dist/

# The browser extension: one zip for Chrome, Edge and Brave, one for Firefox.
PY=$(command -v python3 || command -v python)
for browser in chrome firefox; do
  mkdir -p "dist/pack/ext-$browser/holy-extension"
  cp -R extension/. "dist/pack/ext-$browser/holy-extension/"
  sed "s|$HERE|$SITE_URL|g" extension/popup.html > "dist/pack/ext-$browser/holy-extension/popup.html"
done
"$PY" - <<'PYTHON'
import json
path = "dist/pack/ext-firefox/holy-extension/manifest.json"
with open(path) as file:
    manifest = json.load(file)
del manifest["key"]
manifest["background"] = {"scripts": ["background.js"]}
manifest["browser_specific_settings"] = {"gecko": {"id": "holy@imjustinliao", "strict_min_version": "121.0"}}
with open(path, "w") as file:
    json.dump(manifest, file, indent=2)
PYTHON
(cd dist/pack/ext-chrome && "$PY" -m zipfile -c ../../holy-extension.zip holy-extension)
(cd dist/pack/ext-firefox/holy-extension && "$PY" -m zipfile -c ../../../holy-extension-firefox.zip ./*)
rm -rf dist/pack/site/film  # the film is for visitors; installs stay small
tar -czf dist/app.tar.gz -C dist/pack helper site pyproject.toml
rm -rf dist/pack
