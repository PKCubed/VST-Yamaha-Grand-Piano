#!/bin/bash
# Sound checks, then the VST3 in a host. Add --live to also check real-time MIDI and audio (opens the window for a few seconds).
set -e; cd "$(dirname "$0")/.."; P=.venv/bin/python; [ -x $P ] || P=python3
$P tests/engine_test.py; $P tests/vst3_test.py 2>&1 | grep -v '^\[dpf\]'
if [ "$1" = --live ]; then pw-jack $P tests/live_test.py; fi
