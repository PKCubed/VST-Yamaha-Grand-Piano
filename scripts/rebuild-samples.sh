#!/bin/bash
# Recordings -> cleaned notes in samples/ -> the bank that is embedded in the plugin. Then build again.
# This is the recipe for this plugin's own recordings. Each line needs a list of takes; the ones without a list yet are skipped.
# (A big recording is stored in parts; tools/recording.py reads "X (part 1 of 3).flac" and so on when "X.flac" is asked for)
set -e -o pipefail; cd "$(dirname "$0")/.."; P=.venv/bin/python; [ -x $P ] || P=python3
cut() { if [ -f "$2" ]; then echo "== $1"; $P tools/make_close.py "$@"; else echo "== $2 is not there yet: $1 skipped"; fi; }
# Inside the piano, cover closed: the soft, medium and hard passes together. gains.json undoes the recorder's different settings. Prints the BALANCE_DB it measured; put that into plugin.conf and run this once more
cut recordings takes-closed.json samples/closed gains=gains.json firm=115 faintest=20
$P tools/make_noises.py recordings takes-noises.json samples/noises
scripts/make-bank.sh
