#!/bin/sh
# Puts together what GitHub Pages serves: the site, plus the pack the start scripts fetch.
set -eu
cd "$(dirname "$0")"
rm -rf dist
cp -R site dist
tar -czf dist/app.tar.gz helper/helper.py site
