#!/bin/bash
# Run the Windows plugin under Wine in a small test host. Prints ok/FAIL lines and writes build/win-test.f32 (44.1 kHz stereo float).
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; S=build/vst3sdk; mkdir -p build
[ -d $S ] || { git clone -q --depth 1 https://github.com/steinbergmedia/vst3sdk $S; git -C $S submodule update -q --init --depth 1 base pluginterfaces public.sdk; }
scripts/build-windows.sh >/dev/null; H=$S/public.sdk/source/vst
x86_64-w64-mingw32-g++-posix -static -O2 -std=gnu++17 -DRELEASE=1 -I$S tests/windows_host.cpp $S/pluginterfaces/base/{funknown,coreiids,ustring}.cpp $H/vstinitiids.cpp $H/hosting/{hostclasses,parameterchanges,pluginterfacesupport}.cpp $H/utility/stringconvert.cpp $S/public.sdk/source/common/commonstringconvert.cpp -o build/host.exe -lole32 -luuid -luser32
W=$(command -v wine64 || echo /usr/lib/wine/wine64)
env -i HOME="$HOME" PATH=/usr/bin:/bin DISPLAY="$DISPLAY" WINEDEBUG=-all "$W" build/host.exe "bin/win/$FILE.vst3/Contents/x86_64-win/$FILE.vst3" tests/song.txt 12 build/win-test.f32 $1
