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
tar -czf dist/app.tar.gz -C dist/pack helper site pyproject.toml
rm -rf dist/pack
