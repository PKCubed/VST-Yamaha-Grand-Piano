#!/bin/bash
# After build-mac.sh, on the Mac: dist/<name> for Mac.zip with an installer and the read-me.
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; python3 tools/config.py check; R=build/mac-root; Z="$NAME for Mac.zip"; D="dist/mac/$NAME"; rm -rf $R dist/mac "dist/$Z"; mkdir -p $R/VST3 $R/Components "$D"
cp -R "bin/mac/$FILE.vst3" $R/VST3/; cp -R "bin/mac/$FILE.component" $R/Components/
pkgbuild --analyze --root $R build/mac-parts.plist      # "relocatable" would make the installer chase older copies elsewhere on the disk
for i in 0 1; do plutil -replace $i.BundleIsRelocatable -bool NO build/mac-parts.plist; done
pkgbuild --root $R --component-plist build/mac-parts.plist --identifier "net.pkcubed.$SLUG" --version "$VERSION" --install-location "/Library/Audio/Plug-Ins" ${SIGN_PKG:+--sign "$SIGN_PKG"} "$D/Install $NAME.pkg"
scripts/readme.sh mac > "$D/READ ME FIRST.txt"; scripts/licenses.sh > "$D/LICENSES.txt"
(cd dist/mac; zip -qr "../$Z" "$NAME"); echo "dist/$Z"
