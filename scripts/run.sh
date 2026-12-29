#!/bin/bash
# Play the plugin without a DAW: starts the standalone app, then keeps every MIDI keyboard and the speakers connected to it.
cd "$(dirname "$0")/.."; . ./plugin.conf; [ -x "bin/linux/$FILE" ] || scripts/build-linux.sh
PIPEWIRE_LATENCY="${PIPEWIRE_LATENCY:-128/48000}" pw-jack "bin/linux/$FILE" & app=$!; trap 'kill $app 2>/dev/null' EXIT INT TERM
said=""
while kill -0 $app 2>/dev/null; do
  while IFS= read -r m; do pw-link "$m" "$NAME:events-in" 2>/dev/null && echo "MIDI: $m"; done < <(pw-link -o 2>/dev/null | sed 's/^ *//' | grep -E '^Midi-Bridge:' | grep -vi 'midi through')
  if ! pw-link -l 2>/dev/null | grep -A1 "^$NAME:audio_out_1" | grep -q '|->'; then
    sink=$(wpctl inspect @DEFAULT_AUDIO_SINK@ 2>/dev/null | sed -n 's/.*node.name = "\(.*\)"/\1/p' | head -1)
    [ -n "$sink" ] || sink=$(pw-link -i 2>/dev/null | sed -n 's/^ *\(.*\):playback_FL$/\1/p' | head -1)   # no default set: first speakers found
    [ -n "$sink" ] && pw-link "$NAME:audio_out_1" "$sink:playback_FL" 2>/dev/null && pw-link "$NAME:audio_out_2" "$sink:playback_FR" 2>/dev/null && echo "Audio: $sink"
  fi
  sleep 1
done
