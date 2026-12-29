#!/bin/sh
# Native build: the VST3 and the standalone app in bin/linux
set -e; cd "$(dirname "$0")/.."; [ -f assets/bank.bin ] || scripts/make-bank.sh; cd src; make -j"$(nproc)" OUT=linux EXTRA=jack "$@"
