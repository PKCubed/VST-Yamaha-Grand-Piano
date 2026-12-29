#!/bin/sh
# Prints LICENSES.txt for the downloads: this plugin's own licenses, then those of the work it uses
cd "$(dirname "$0")/.."
{ printf '@NAME@\nThe code is under the MIT License. The recordings (@CREDIT@) are under Creative Commons Attribution 4.0 (CC BY 4.0).\n\n\n======== The code ========\n\n'; cat LICENSE
printf '\n\n======== The recordings ========\n\n'; cat samples/LICENSE.txt; printf '\n'; cat LICENSE-CC-BY-4.0; printf '\n\n'; cat packaging/third-party-licenses.txt; } | python3 tools/config.py fill
