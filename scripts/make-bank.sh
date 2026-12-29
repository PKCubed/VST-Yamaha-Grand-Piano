#!/bin/sh
# The sample folders named in plugin.conf -> assets/bank.bin, the file the plugin's sounds are in. A full one is over GitHub's 100 MB limit, so it is made here and not kept in the repository.
set -e; cd "$(dirname "$0")/.."; . ./plugin.conf; P=.venv/bin/python; [ -x $P ] || P=python3
$P tools/make_bank.py assets/bank.bin "$NOISES" $(python3 tools/config.py sets)
