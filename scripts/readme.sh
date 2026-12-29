#!/bin/sh
# readme.sh windows|linux|mac: the read-me for one system = its install steps + packaging/manual.txt, with the values from plugin.conf filled in
cd "$(dirname "$0")/.."; cat "packaging/install-$1.txt" packaging/manual.txt | python3 tools/config.py fill
