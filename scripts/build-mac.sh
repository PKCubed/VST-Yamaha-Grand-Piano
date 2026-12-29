#!/bin/bash
# On a Mac (Apple chip, with Xcode's command line tools): the VST3 and the Audio Unit (.component) in bin/mac, each for Intel and Apple chips.
# The sounds sit once in Contents/Resources instead of inside the code. Signed "ad hoc" unless SIGN_APP names a Developer ID certificate.
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; [ -f assets/bank.bin ] || scripts/make-bank.sh
A="-arch arm64 -arch x86_64 -mmacosx-version-min=10.13"
CFLAGS="$A" CXXFLAGS="$A" LDFLAGS="$A" make -C src -j"$(sysctl -n hw.ncpu)" OUT=mac BUNDLE_BANK=1 vst3 au
for b in vst3 component; do
  D=bin/mac/$FILE.$b; P=$D/Contents/Info.plist; mkdir -p $D/Contents/Resources; cp assets/bank.bin $D/Contents/Resources/
  plutil -replace CFBundleIdentifier -string "net.pkcubed.$SLUG.$b" $P; plutil -replace CFBundleVersion -string "$VERSION" $P; plutil -replace CFBundleShortVersionString -string "$VERSION" $P; plutil -lint $P
  if [ -n "$SIGN_APP" ]; then codesign --force --options runtime --timestamp -s "$SIGN_APP" $D; else codesign --force -s - $D; fi
  codesign --verify --strict $D; lipo -info $D/Contents/MacOS/$FILE
done
