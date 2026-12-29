#!/bin/sh
# Build the Windows plugin and zip it: dist/<name> for Windows.zip
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; python3 tools/config.py check; scripts/build-windows.sh; Z="$NAME for Windows.zip"; D="dist/windows/$NAME"; rm -rf dist/windows "dist/$Z"; mkdir -p "$D"
cp -r "bin/win/$FILE.vst3" "$D/"; scripts/readme.sh windows | sed 's/$/\r/' > "$D/READ ME FIRST.txt"; scripts/licenses.sh > "$D/LICENSES.txt"; (cd dist/windows; zip -qr "../$Z" "$NAME"); echo "dist/$Z"
