#!/bin/sh
# Build the Linux plugin and zip it: dist/<name> for Linux.zip
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; python3 tools/config.py check; scripts/build-linux.sh; Z="$NAME for Linux.zip"; D="dist/linux/$NAME"; rm -rf dist/linux "dist/$Z"; mkdir -p "$D"
cp -r "bin/linux/$FILE.vst3" "$D/"; scripts/readme.sh linux > "$D/READ ME FIRST.txt"; scripts/licenses.sh > "$D/LICENSES.txt"; (cd dist/linux; zip -qr "../$Z" "$NAME"); echo "dist/$Z"
