// The knobs and switches. After the first release never reorder or rename symbols: saved songs depend on them. Add new ones before kParamCount.
#pragma once
#include "InstrumentConfig.hpp"
enum Param { kKnock, kTone, kSoften, kRelease, kDrift, kTuning, kRoom, kVolume, kSoft, kTaps, kSustain, kSostenuto, kHammers, kPedals, kRing, kParamCount };
struct ParamInfo { const char *name, *symbol, *unit; float min, max, def; };
static const ParamInfo kParams[kParamCount] = {
    { "Knock",   "knock",   "%",  0.f,   100.f, 0.f  },
    { "Tone",    "tone",    "",  -100.f, 100.f, 0.f  },
    { "Soften",  "soften",  "ms", 0.f,   600.f, 0.f  },
    { "Release", "release", "s",  0.1f,  6.f,   0.7f },
    { "Drift",   "drift",   "%",  0.f,   100.f, 0.f  },
    { "Tuning",  "tuning",  "%",  0.f,   100.f, 0.f  },  // 0 = in tune with everything else, 100 = the piano as it really is
    { "Room",    "room",    "%",  0.f,   100.f, 10.f },
    { "Volume",  "volume",  "dB", -36.f, 12.f,  0.f  },
    { "Soft pedal", "soft_pedal", "", 0.f, 1.f, 0.f  },  // the three pedals as switches, for programs that do not pass the real ones on. Left: the next notes softer and mellower
    { "Key taps", "key_taps", "%", 0.f, 100.f, 40.f },    // the piano's own small noises, 100 = about as loud as on the real one. Keys landing at the bottom
    { "Sustain pedal", "sustain", "", 0.f, 1.f, 0.f  },  // right: all dampers up. Halfway is halfway
    { "Sostenuto pedal", "sostenuto", "", 0.f, 1.f, 0.f },  // middle: keeps only the notes that sound when it goes down
    { "Hammers", "hammers", "%",  0.f, 100.f, 60.f },     // keys let go: hammers and dampers falling back
    { "Pedals",  "pedals",  "%",  0.f, 100.f, 60.f },     // the sustain and the soft pedal going down and coming up
    { "Resonance", "resonance", "%", 0.f, 100.f, 50.f }, // what rings along in the piano itself: after the dampers are down, and in the other strings while the pedal is held. 50 = as recorded
};
// The knobs in the window from left to right: first the small ones for the piano's own noises, then up to nine big ones
static constexpr int kRow[] = { kTaps, kHammers, kPedals, kKnock, kTone, kSoften, kRelease, kRing, kDrift, kTuning, kRoom, kVolume };
static constexpr bool isSmall(int i) { return i == kTaps || i == kHammers || i == kPedals; }
static constexpr int kKnobs = sizeof kRow / sizeof *kRow;
// What the sounds in plugin.conf have no use for is hidden from music programs too
static constexpr bool isUsed(int i) { return !isSmall(i) || kHasNoises; }
