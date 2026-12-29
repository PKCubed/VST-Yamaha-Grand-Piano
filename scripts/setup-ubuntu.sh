#!/bin/bash
# One-time setup on Ubuntu 24.04 or newer. Asks for your password to install packages.
set -e; cd "$(dirname "$0")/.."
sudo apt-get update
sudo apt-get install -y build-essential pkg-config git zip unzip ffmpeg python3-venv \
  libx11-dev libxext-dev libxrandr-dev libxcursor-dev libgl1-mesa-dev libjack-jackd2-dev \
  pipewire-jack pipewire-alsa wireplumber alsa-utils mingw-w64 cpio rsync flac imagemagick xdotool xvfb
python3 -m venv .venv
.venv/bin/pip install -q numpy scipy soundfile matplotlib JACK-Client pedalboard mido
scripts/build-linux.sh; scripts/test.sh
echo; echo "Ready. Play it with:  scripts/run.sh"
