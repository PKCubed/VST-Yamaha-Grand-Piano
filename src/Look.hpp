// The look of this plugin: a photo of the piano fills the window, and the lower part is darkened so the controls stay easy to read. The photo is assets/photo.jpg, made by tools/make_photo.py.
// Everything else in the window (knobs, switches, keyboard, name and logo) is in UI.cpp and only takes its colours from here.
#pragma once
#include "Assets.hpp"
#include "Canvas.hpp"
struct Look {
    static constexpr float W = 900, H = 540;                      // the picture; it is scaled to the window. The keyboard begins at 479, the knobs at about 375
    static constexpr float kPedalY = 327;                         // where the row of switches is
    struct Now { const float* keys; bool softened, sustained; float glow; };   // keys: how loud each of the 128 notes sounds, 0 = silent. glow: 0 to 1, how much is being played
    // Colours of the controls
    enum { kText = 0xF7F0E2, kAccent = 0xF0C465, kInk = 0x1B1512, kDark = 0x0E0B0A, kShade = 0x0A0807, kTrack = 0x17110E,        // writing, what is switched on, marks on light things, behind the picture, shadows, the ring around a knob
           kKnobRim = 0xF3D793, kKnobRimLow = 0x9A7232, kKnobFace = 0x35302D, kKnobFaceLow = 0x171412, kKnobMark = 0xF6DFA6, kWhiteKey = 0xF6F1E6, kBlackKey = 0x171311, kLitWhiteKey = 0xEDB64B, kLitBlackKey = 0xD0912B };
    // Everything that stands still. Drawn twice, with glow 0 and 1, and blended while playing: the photo gets a little lighter
    static void background(Canvas& c, float glow) {
        static const Photo photo(tf_photo, (int)(tf_photo_end - tf_photo));
        c.photo(photo, W, H); c.box(0, 0, W, H, rgb(kShade, .16f * (1 - glow)));
        shade(c, 0, 130, .62f, 0);            // behind the name and the logo
        shade(c, 210, 400, 0, .80f); c.box(0, 400, W, H - 400, rgb(kShade, .80f));      // behind the switches and the knobs
    }
    static void shade(Canvas& c, float from, float to, float a, float b) { c.beginPath(); c.rect(0, from, W, to - from); c.fillPaint(c.linearGradient(0, from, 0, to, rgb(kShade, a), rgb(kShade, b))); c.fill(); }
    static void instrument(Canvas&, const Now&) {}               // nothing in the photo moves; the keys along the bottom light up
    // How much light falls on a spot, set by the Tone knob. tone -1: dark, 0: normal, 1: everything lit
    static Col lightAt(float, float, float tone) { const float v = std::min(1.f, .9f + (tone < 0 ? .45f : .1f) * tone); return { v, v, v, 1 }; }
};
