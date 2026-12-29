#!/bin/sh
# Copy the Linux VST3 to the folder that DAWs such as REAPER, Bitwig and Ardour scan
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; mkdir -p ~/.vst3; rm -rf ~/.vst3/"${FILE:?}.vst3"; cp -r "bin/linux/$FILE.vst3" ~/.vst3/; echo "Installed to ~/.vst3"
