// The sampler engine. No framework code in here.
#pragma once
#include "Bank.hpp"
#include "Params.hpp"
#include "Strings.hpp"
#include "Dampers.hpp"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <memory>

struct Smooth { float v = 0, t = 0, k = 1; void set(float x) { t = x; } void jump(float x) { v = t = x; } float next() { return v += (t - v) * k; } };

class Reverb {                                   // 8-line feedback delay network, Householder mixing
    std::vector<float> buf[8]; int pos[8] = {}, len[8] = {}; float lp[8] = {}, g[8] = {}; std::vector<float> pre; int pp = 0; float hp[2] = {}, hc = 0, dc = 0;
public:
    void init(double sr) {
        static const float ms[8] = { 23.1f, 29.7f, 34.3f, 41.9f, 48.7f, 56.3f, 63.1f, 71.9f };
        for (int i = 0; i < 8; ++i) { len[i] = (int)(ms[i] * sr / 1000) | 1; buf[i].assign(len[i], 0.f); pos[i] = 0; lp[i] = 0; g[i] = std::pow(10.f, -3.f * ms[i] / 1000 / 1.9f); }
        pre.assign((size_t)(sr * .012) + 1, 0.f); pp = 0; hp[0] = hp[1] = 0;
        hc = 1 - std::exp(-2 * (float)M_PI * 140 / (float)sr); dc = 1 - std::exp(-2 * (float)M_PI * 3200 / (float)sr);
    }
    void run(float l, float r, float& ol, float& orr) {
        float d[8], s = 0; const float m = pre[pp]; pre[pp] = (l + r) * .5f; if (++pp == (int)pre.size()) pp = 0;
        for (int i = 0; i < 8; ++i) { d[i] = buf[i][pos[i]]; lp[i] += (d[i] - lp[i]) * dc; d[i] = lp[i]; s += d[i]; }
        s *= .25f; const float side = (l - r) * .5f;
        for (int i = 0; i < 8; ++i) { buf[i][pos[i]] = (d[i] - s) * g[i] + m * .5f + ((i & 1) ? -side : side) * .35f + 1e-18f; if (++pos[i] == len[i]) pos[i] = 0; }
        float a = d[0] - d[2] + d[4] - d[6], b = d[1] - d[3] + d[5] - d[7];
        hp[0] += (a - hp[0]) * hc; hp[1] += (b - hp[1]) * hc; ol = (a - hp[0]) * .6f; orr = (b - hp[1]) * .6f;
    }
};

// The Tone knob: three shelves whose heights grow with the knob, so flat (0) changes nothing at all.
// Darker: more bass, and the upper middle and highs fall away steeply. Brighter: less bass, a modest lift of the upper middle, and most of the lift above 5 kHz.
class ToneEq {
    struct Shelf { float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, s[2][2] = {}; } q[3]; double sr = 48000; float now = 99;
    void shelf(Shelf& x, double f, double db, bool high, double slope) {      // the usual cookbook shelf
        const double A = std::pow(10., db / 40), o = 2 * M_PI * std::min(f, sr * .45) / sr, c = std::cos(o), k = std::sqrt(A) * std::sin(o) * std::sqrt((A + 1 / A) * (1 / slope - 1) + 2), s = high ? -1 : 1, d = 1 / ((A + 1) + s * (A - 1) * c + k);
        x.b0 = (float)(A * ((A + 1) - s * (A - 1) * c + k) * d); x.b1 = (float)(s * 2 * A * ((A - 1) - s * (A + 1) * c) * d); x.b2 = (float)(A * ((A + 1) - s * (A - 1) * c - k) * d);
        x.a1 = (float)(-s * 2 * ((A - 1) + s * (A + 1) * c) * d); x.a2 = (float)(((A + 1) + s * (A - 1) * c - k) * d);
    }
public:
    void init(double rate) { sr = rate; now = 99; for (auto& x : q) x = Shelf(); }
    void set(float t) {
        if (t == now) return; now = t; const bool d = t < 0; const double a = std::fabs(t);
        shelf(q[0], d ? 300 : 400, (d ? 9 : -2) * a, false, d ? .7 : .8); shelf(q[1], d ? 1700 : 1300, (d ? -23 : 3.8) * a, true, d ? .8 : 1); shelf(q[2], 7500, (d ? 0 : 16) * a, true, .9);
    }
    float run(int c, float x) { for (auto& f : q) { const float y = f.b0 * x + f.s[c][0] + 1e-18f; f.s[c][0] = f.b1 * x - f.a1 * y + f.s[c][1]; f.s[c][1] = f.b2 * x - f.a2 * y; x = y; } return x; }
};

// Keeps loud passages under the ceiling by turning them down smoothly, just before the peak arrives (the sound is 2 ms late for that),
// instead of cutting the tops off the wave, which clicks. Below the ceiling it changes nothing. Both sides move together.
class Limiter {
    std::vector<float> dl, dr, box; int n = 1, at = 0, hold = 0; float low = 1, up = 0; double sum = 0;
public:
    void init(double sr) { n = std::max(8, (int)(sr * .002)); dl.assign(n, 0.f); dr.assign(n, 0.f); box.assign(n, 1.f); sum = n; at = 0; hold = 0; low = 1; up = 1 - std::exp(-1 / (.12f * (float)sr)); }
    void run(float& l, float& r) {
        static constexpr float top = .94f; const float pk = std::max(std::fabs(l), std::fabs(r)), need = pk > top ? top / pk : 1.f;
        if (need <= low) { low = need; hold = n; } else if (hold > 0) --hold; else low = std::min(need, low + (1.0001f - low) * up);
        sum += low - box[at]; box[at] = low; std::swap(l, dl[at]); std::swap(r, dr[at]); if (++at == n) { at = 0; sum = 0; for (float q : box) sum += q; }
        const float g = (float)(sum / n); if (g < 1) { l *= g; r *= g; } l = std::max(-1.f, std::min(1.f, l)); r = std::max(-1.f, std::min(1.f, r));
    }
};

class Engine {
    static constexpr int kVoices = 128, kSounding = 96;      // the spare ones are for notes on their way out
    struct Voice {
        const Region* r = nullptr; double pos = 0; float inc = 1, gain = 0, env = 0, envInc = 1, rel = 1, relMul = 1, lpL = 0, lpR = 0, lpK = 1, drift = 0, phase = 0, rate = 0; int key = -1; bool held = false, note = false, open = false; uint32_t age = 0, let = 0; float relWas = 1, heal = 0, toL = 1, toR = 1, hold = 1, pow = 0, wait = 0, t = 0, tWas = 0, sink = 0, g[3] = {1, 1, 1}, lo[2] = {}, mi[2] = {}; const unsigned char (*curve)[kDampSteps] = nullptr; bool going = false;
    } v[kVoices];
    std::unique_ptr<Stream[]> streams{ new Stream[kVoices] };      // one for each voice: the part of its recording that is unpacked right now
    Stream& stream(const Voice& x) { return streams[&x - v]; }
    const Bank& bank; double sr = 48000; float p[kParamCount]; Smooth tone, room, vol, bend; ToneEq eq; Reverb rev; Resonator strings; Limiter limit; bool pedal = false; float lift = 0; uint32_t clock = 0, seed = 7; int rr = 0; uint32_t turns[kNoises] = {}, when[kNoises] = {}; int crowd[kNoises] = {}; float foot = 0, softFoot = 0; bool midFoot = false, mid = false, thump = false, shift = false; uint8_t hit[128] = {}; bool sost[128] = {}; uint8_t turn[128] = {}; bool down[128] = {}; float tuneNow = 0; std::vector<float> small[2];     // small: the piano's own noises, kept apart so that Tone does not touch them
    float rnd() { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.f * 2 - 1; }
    static float settled(float hold) { return std::min(1.f, std::max(0.f, std::log(std::max(hold, .01f) * 4) / std::log(4.f))); }      // 0 up to a quarter of a second, 1 from one second on
    // The damper touches the string. The note itself sinks as it does on the piano, by the curves in Dampers.hpp, and by the time it is nearly gone, what rings on in the piano is heard instead:
    // two recordings, one of the string's own remains and one of the wood, the frame and the loose strings. They are as loud as the note is at this moment asks for.
    void damp(Voice& x) {
        x.wait = 0; if (x.key >= kUndampedFrom) { x.relMul = std::pow(10.f, -3.f / (30.f * (float)sr)); return; }      // top strings have no dampers: letting go changes nothing
        const float s = settled(x.hold), k = p[kRing] / 50, heard = std::sqrt(x.pow) * x.rel, ring = heard / kTail * k * k * std::pow(10.f, kLong * s / 20) * (1 - lift); x.curve = kDamp[std::max(0, x.key - kDampFirst)]; pace(x); if (ring * kTail < 2e-5f) return;
        const int key = x.key; const float hold = x.hold; for (const auto& q : bank.noises[0][kRinging]) if (q.root == key) {
            Voice& y = alloc(); y = Voice(); y.r = &q; stream(y).start(&q); y.key = key; y.age = clock; y.gain = ring; y.env = 1; y.inc = (float)(q.rate / sr * std::pow(2., -q.cents * (1 - p[kTuning] / 100) / 1200.));
            y.lpK = 1 - std::exp(-2 * (float)M_PI * std::min(.45f * (float)sr, 9000 * std::pow(std::max(hold, .25f) * 4, -kDull) * std::pow(2.f, std::min(0.f, (hit[key] - 105) / 25.f))) / (float)sr);
        }
    }
    void pace(Voice& x) { x.sink = 1 / (fading() / kParams[kRelease].def * (1 + kSlow * settled(x.hold)) * (float)sr); }      // how fast the damper works: Release, the pedal, and how long the note has sounded
    void lifted(Voice& x) { x.held = true; x.wait = x.heal = 0; }      // the damper leaves the string again (the pedal, or the same key): what is left of the note by now rings on
    // How much of the note is left in each range of pitch, `t` seconds after its damper touched
    static float left(const Voice& x, int band) {
        if (!x.curve || x.t <= 0) return 1; const float at = x.t / kDampStep; const int i = (int)at; if (i >= kDampSteps - 1) return 0; const float a = x.curve[band][i], b = x.curve[band][i + 1]; return std::pow(10.f, -(a + (b - a) * (at - i)) / 40);
    }
    static float most(const Voice& x) { return x.curve ? std::max(x.g[0], std::max(x.g[1], x.g[2])) : 1.f; }
    static constexpr float kTail = .12f, kLong = 9, kDull = 1, kSlow = .1f;      // the ring's own loudness (REF in tools/make_noises.py); after a long note: how much louder, in dB, and duller what rings on is, and how much slower the damper
    // However quickly a key is tapped, its damper needs this long to come back: so long after the hit the string is still free (measured on the quickest taps; less when the hit was not a hard one).
    float soonest(int key) const { return (key < 40 ? .16f : .085f) * (.5f + .5f * std::min(1.f, std::max(0.f, (hit[key] - 100) / 15.f))); }
    // The piano's own small noises, one recorded one after another, a little different each time. Many at once (a chord) share the loudness instead of adding up.
    // gain: at 100 on its knob, which is about as loud as on the real piano.
    void noise(Noise kind, int key, float gain) {
        static constexpr int knob[kNoises] = { kHammers, kPedals, kPedals, kTaps, kPedals, kPedals, kRing, kRing }; const float m = p[knob[kind]] * p[knob[kind]] / 10000; const auto& all = bank.noises[0][kind]; if (m < .0001f || all.empty()) return;
        crowd[kind] = clock - when[kind] < (uint32_t)(sr * .02) ? crowd[kind] + 1 : 1; when[kind] = clock; const Region* r = &all[++turns[kind] % all.size()];
        if (kind == kTap) {      // each was recorded somewhere on the keyboard: take one of the three nearest, in turn
            const uint32_t nth = turns[kind] % std::min<size_t>(3, all.size()); const auto far = [&](const Region& q) { return std::abs(q.root - key); };
            for (const auto& q : all) { uint32_t nearer = 0; for (const auto& o : all) nearer += far(o) < far(q) || (far(o) == far(q) && &o < &q); if (nearer == nth) r = &q; }
        }
        Voice& x = alloc(); x = Voice(); x.r = r; stream(x).start(r); x.key = -1; x.age = clock; x.env = 1; x.inc = (float)(r->rate / sr * std::pow(2., rnd() * .02));
        x.gain = gain * m * std::pow(10.f, rnd() * .06f) / crowd[kind];
        if (kind == kLift) { const float side = std::min(1.f, std::max(-1.f, (key - 64) / 44.f)); x.toL = std::pow(10.f, -side * .1f); x.toR = 1 / x.toL; }      // low keys on the left, as the player hears them and as the taps were recorded
    }
    // The three pedals follow the host (CC 64, 66, 67) or the switches in the window, whichever is further down.
    // Sustain, `lift` 0 to 1: from 64 up the dampers are clear of the strings, from 24 down they rest on them, in between they only touch and the notes die away more slowly the higher they are.
    void pedals() {
        const float pos = std::max(foot, std::min(1.f, p[kSustain])), up = std::min(1.f, std::max(0.f, (pos * 127 - 24) / 40));
        if (pos > .5f && !thump) { thump = true; noise(kPedalDown, 72, .009f); } else if (pos < .15f && thump) { thump = false; noise(kPedalUp, 72, .009f); }     // a foot that hovers in the middle does not rattle
        if (soft() > .5f && !shift) { shift = true; noise(kLeftDown, 72, .009f); } else if (soft() < .15f && shift) { shift = false; noise(kLeftUp, 72, .008f); }
        softened = soft() > .2f; const bool m = midFoot || p[kSostenuto] > .5f; if (m != mid) {      // sostenuto: keeps up the dampers that are up at this moment, and no others
            mid = kept = m; if (m) { for (int i = 0; i < 128; ++i) sost[i] = down[i] || pedal; }
            else { std::memset(sost, 0, sizeof sost); if (!pedal) for (auto& x : v) if (x.r && x.note && x.held && !down[x.key]) letGo(x); }
        }
        if (up == lift) return; lift = up; pedal = up >= 1; sustained = up > 0;
        for (auto& x : v) if (x.r && x.note && !x.going && !free(x.key)) { if (x.held) letGo(x); else if (x.wait <= 0) pace(x); }
            else if (x.r && x.note && !x.going && !x.held && x.rel * most(x) > .001f) lifted(x);     // the dampers leave the strings before they are quite still: what is left rings on
    }
    bool free(int key) const { return pedal || down[key] || sost[key]; }     // no damper on this string
    float fading() const { return p[kRelease] * std::pow(80.f, lift); }      // Release, and up to many times slower just before the dampers are clear of the strings
    float soft() const { return std::max(softFoot, p[kSoft]); }
    // Key strength to loudness, in dB, from CURVE in plugin.conf. tools/make_close.py uses the same table to give each
    // recorded press its velocity, so played at that velocity it comes out exactly as loud as it was.
    static float strength(int vel) {
        static constexpr int last = (int)(sizeof kCurve / sizeof *kCurve) - 2; const auto& at = kCurve; int i = 0; while (i < last && vel > at[i + 1][0]) ++i;
        const float db = at[i][1] + (at[i + 1][1] - at[i][1]) * (vel - at[i][0]) / (at[i + 1][0] - at[i][0]); return .50f * std::pow(10.f, db / 20);
    }
    void fadeOut(Voice& x, float t60) { x.note = x.going = true; x.held = x.open = false; x.heal = 0; x.key = -1; x.relMul = std::pow(10.f, -3.f / (t60 * (float)sr)); }
    // Too many notes: the least audible one fades out quickly in a spare place. Stopping it dead would click.
    Voice& alloc() {      // (a note struck this very moment has not faded in yet, but counts as a loud one: otherwise the next note of the same chord would throw it out)
        const auto heard = [&](const Voice& x) { return std::max(x.env, .5f) * x.rel * most(x) * x.gain * (x.held ? 4.f : 1.f) / (1.f + (clock - x.age) / (float)sr); };
        Voice *best = nullptr, *any = nullptr, *free = nullptr; float low = 1e9f, lowAny = 1e9f; int n = 0;
        for (auto& x : v) { if (!x.r) { free = &x; continue; } const float q = heard(x); if (q < lowAny) { lowAny = q; any = &x; } if (x.going) continue; ++n; if (q < low) { low = q; best = &x; } }
        if (n >= kSounding && best) fadeOut(*best, .06f);
        return free ? *free : *any;
    }
    // Per-key voicing trims (dB), measured across all 88 keys at vel 60/85/105 against a smooth acoustic contour
    // (evens out the -12 dB D#6/E6 dip, B2-E3 seesaw, and C6-D6 hot spot while preserving the natural slope).
    static float keyVoicing(int key) {
        static constexpr float kKeyGainDb[128] = {
            +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f,
            +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f,
            +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, -0.09f, -0.08f, +0.23f,
            +0.20f, -0.23f, -0.20f, -0.51f, -0.48f, +0.52f, +0.53f, -0.94f,
            -0.91f, +0.34f, +0.33f, +0.44f, +0.43f, -1.14f, -1.20f, -1.27f,
            +0.14f, +0.02f, -0.09f, -0.51f, -0.64f, -0.74f, +2.40f, +2.43f,
            +2.50f, -1.56f, -1.43f, +2.58f, +2.74f, -0.43f, -0.21f, +0.03f,
            -0.88f, -0.62f, -0.37f, -0.42f, -0.14f, -0.81f, -0.54f, +0.92f,
            +1.14f, -0.44f, -0.13f, +0.69f, +1.07f, +0.92f, +1.29f, -1.47f,
            -1.07f, +1.06f, +1.41f, -0.80f, -0.47f, -1.71f, -1.43f, -1.60f,
            -1.48f, -1.67f, -1.83f, -3.05f, -3.47f, -2.48f, -3.09f, +13.26f,
            +12.65f, +1.32f, +0.89f, +0.41f, +0.10f, -0.52f, -0.71f, -0.81f,
            -0.90f, -1.56f, -1.63f, +2.78f, +2.75f, +1.95f, +1.97f, -0.75f,
            -0.66f, -0.12f, +0.02f, +1.19f, +1.36f, +0.00f, +0.00f, +0.00f,
            +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f,
            +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f, +0.00f,
        };
        const float db = (key >= 0 && key < 128) ? kKeyGainDb[key] : 0.f;
        return db != 0.f ? std::pow(10.f, db / 20.f) : 1.f;
    }
    void knock(int key, float amount) {
        if (amount < .0001f || bank.knocks.empty()) return;
        Voice& x = alloc(); x = Voice(); x.r = &bank.knocks[rr++ % bank.knocks.size()]; stream(x).start(x.r); x.key = key; x.age = clock;
        x.inc = (float)(x.r->rate / sr * std::pow(2., (key - 72) / 60. + rnd() * .04)); x.gain = amount; x.env = 1; 
    }
public:
    std::atomic<float> level[128]; std::atomic<bool> sustained, kept, softened;     // for the lights in the window: the three pedals
    Engine() : bank(sharedBank()) { for (int i = 0; i < 128; ++i) { level[i] = 0; } for (int i = 0; i < kParamCount; ++i) p[i] = kParams[i].def; prepare(48000); }
    void prepare(double s) {
        sr = s; for (auto& q : small) q.assign(8192, 0.f); rev.init(s); strings.init(bank, kOpen, s); limit.init(s); for (auto& x : v) x = Voice(); eq.init(s); pedal = midFoot = mid = thump = shift = false; foot = softFoot = lift = 0; sustained = kept = softened = false; std::memset(sost, 0, sizeof sost); std::memset(down, 0, sizeof down); std::memset(turn, 0, sizeof turn);
        const float k = 1 - std::exp(-1.f / (.02f * (float)s)); tone.k = room.k = vol.k = bend.k = k; for (int i = 0; i < kParamCount; ++i) set(i, p[i]);
        tone.jump(tone.t); room.jump(room.t); vol.jump(vol.t); bend.jump(1);
    }
    float get(int i) const { return p[i]; }
    void set(int i, float x) {
        p[i] = std::min(kParams[i].max, std::max(kParams[i].min, x));
        if (i == kTone) tone.set(p[i] / 100); if (i == kRoom) room.set(p[i] * .0125f); if (i == kVolume) vol.set(p[i] <= -36 ? 0.f : std::pow(10.f, (p[i] + 1) / 20));
    }
    void on(int key, int vel) {
        const Region *fit[8], *r; int n = 0; const float una = soft(); const int group = bank.pick[0][key][std::max(1, (int)(vel * (1 - .15f * una) + .5f))]; for (auto& q : bank.notes) if (q.group == group && n < 8) fit[n++] = &q;
        if (!n) return; r = fit[turn[key]++ % n];   // repeated notes alternate between takes
        const float a = vel / 127.f;
        // The same key again: striking it lifts the damper, so whatever still sounds on that string rings on under the new hit.
        // `open` = the host has not closed that note yet. `held` = the damper is up. FL Studio normally handles the pedal itself and never tells us;
        // it may close the old note just as the new one starts, and then the damper never really came down: undo the instant of fading.
        for (auto& x : v) if (x.r && x.note && x.key == key && !x.held) { lifted(x); if (clock - x.let <= instant()) { x.heal = x.relWas; x.t = x.tWas; } }   // back up over a few milliseconds: a jump would click
        for (auto& x : v) if (x.r && x.r->kind == 2 + kRinging && !x.going && x.key == key && clock - x.age <= instant()) fadeOut(x, .03f);      // and it did not ring on either
        for (;;) {      // at most eight hits on one string; the quietest bows out, never simply the oldest, which may be the loud one
            Voice* least = nullptr; float low = 1e9f; int ringing = 0;
            for (auto& x : v) if (x.r && x.note && x.held && x.key == key) { ++ringing; const float q = x.gain * x.rel * most(x) / (1 + (clock - x.age) / (float)sr); if (q < low) { low = q; least = &x; } }
            if (ringing < 8) break; fadeOut(*least, 1.5f);
        }
        Voice& x = alloc(); x = Voice(); x.r = r; stream(x).start(r); x.key = key; x.note = x.held = x.open = true; x.age = clock;
        const float cents = (key - r->root) * 100.f - r->cents * (1 - p[kTuning] / 100) + rnd() * 14.f * p[kDrift] / 100;
        x.inc = (float)(r->rate / sr * std::pow(2., cents / 1200.)); x.gain = strength(vel) * std::pow(10.f, -.125f * una) * keyVoicing(key);      // the left pedal: a gentler recording, 2.5 dB down, a little duller
        const float at = p[kSoften] / 1000 * (float)sr; x.envInc = at < 1 ? 1.f : 1.f / at;
        // Played softer than it was recorded: a little darker, as a real string would be.
        const float open = 1 - std::max(0, r->vel - vel) * .0115f - .4f * una;
        const float fc = std::min((float)sr * .45f, 440.f * std::pow(2.f, (key - 69) / 12.f) * 1.5f + 500.f * std::pow(2.f, open * 5.2f)); x.lpK = 1 - std::exp(-2 * (float)M_PI * fc / (float)sr);
        x.rate = (.35f + .25f * std::fabs(rnd())) * 2 * (float)M_PI / (float)sr; x.phase = rnd() * (float)M_PI;
        down[key] = true; hit[key] = (uint8_t)vel;
        const float k = p[kKnock] / 1000;
        knock(key, k * (.25f + .75f * a)); noise(kTap, key, .021f * std::sqrt(strength(vel)));
    }
    // Unpack a little in every call, the most urgent notes first, so the notes of a chord do not all need it in the same instant.
    // Whatever is still missing when it is needed gets unpacked on the spot, so this only spreads the work and never changes the sound.
    void unpackAhead(uint32_t n) {
        int playing = 0; for (auto& x : v) if (x.r && !stream(x).ends()) ++playing;
        for (int todo = playing ? 1 + (int)(playing * std::min(n, 4096u) * 2 / Stream::kBlock) : 0; todo > 0; --todo) {
            Voice* next = nullptr; float soon = 1e9f; for (auto& x : v) if (x.r && stream(x).space((uint32_t)x.pos)) { const float t = stream(x).left((uint32_t)x.pos) / x.inc; if (t < soon) { soon = t; next = &x; } }
            if (!next) break; stream(*next).step((uint32_t)next->pos);
        }
    }
    uint32_t instant() const { return (uint32_t)(sr * .05); }   // quicker than any finger can lift and strike again
    void letGo(Voice& x) { x.held = x.open = false; x.let = clock; x.relWas = x.heal > 0 ? x.heal : x.rel; x.tWas = x.t; x.relMul = 1; x.heal = 0; x.hold = (clock - x.age) / (float)sr; x.wait = std::max(0.f, soonest(x.key) - x.hold) * (float)sr; x.hold = std::max(x.hold, soonest(x.key)); if (x.wait <= 0) damp(x); }
    void fallBack(int key) { noise(kLift, key, .024f * (.6f + .4f * hit[key] / 127.f)); }      // a key let go: its hammer falls back, more quietly after a gentle press
    void off(int key) {
        if (!down[key]) return;
        // Close one note. The damper only falls when the key's last open note is closed, so a short tap cannot silence what rang before it.
        Voice *newest = nullptr, *other = nullptr; for (auto& x : v) if (x.r && x.note && x.open && x.key == key) { if (!newest || clock - x.age < clock - newest->age) { other = newest; newest = &x; } else other = &x; }
        if (newest && other) { const bool swap = clock - newest->age <= instant(); (swap ? other : newest)->open = false; if (!swap) fallBack(key); return; }   // right behind a new hit, it belongs to an earlier one
        if (newest) newest->open = false;
        down[key] = false; knock(key, p[kKnock] / 1000 * .22f); fallBack(key);
        if (!free(key)) for (auto& x : v) if (x.r && x.note && x.held && x.key == key) letGo(x);
    }
    void midi(const uint8_t* d, uint32_t n) {
        if (n < 3) return; pedals(); const int st = d[0] & 0xF0, a = d[1] & 127, b = d[2] & 127;
        if (st == 0x90 && b) on(a, b); else if (st == 0x80 || st == 0x90) off(a);
        else if (st == 0xE0) bend.set(std::pow(2.f, ((b * 128 + a) - 8192) / 8192.f * 2 / 12));
        else if (st == 0xB0 && a == 64) { foot = b / 127.f; pedals(); }
        else if (st == 0xB0 && a == 66) { midFoot = b >= 64; pedals(); }
        else if (st == 0xB0 && a == 67) softFoot = b / 127.f;
        else if (st == 0xB0 && a == 121) { foot = softFoot = 0; midFoot = false; pedals(); }
        else if (st == 0xB0 && (a == 120 || a == 123)) { foot = 0; midFoot = false; std::memset(down, 0, sizeof down); std::memset(sost, 0, sizeof sost); pedals(); for (auto& x : v) if (x.r && a == 120) fadeOut(x, .015f); else if (x.r && x.note && x.held) letGo(x); }
    }
    void render(float* L, float* R, uint32_t n) {
        pedals(); unpackAhead(n);
        const float pk = 1 - std::exp(-1 / (.025f * (float)sr)), hk = 1 - std::exp(-1 / (.004f * (float)sr)), gk = 1 - std::exp(-1 / (.002f * (float)sr)), k1 = 1 - std::exp(-2 * (float)M_PI * 300 / (float)sr), k2 = 1 - std::exp(-2 * (float)M_PI * 2000 / (float)sr), dr = p[kDrift] / 100 * .011f;
        for (uint32_t i = 0; i < n; ++i) { L[i] = R[i] = 0; }
        if (small[0].size() < n) for (auto& q : small) q.resize(n); float *mL = small[0].data(), *mR = small[1].data(); std::fill_n(mL, n, 0.f); std::fill_n(mR, n, 0.f);
        for (auto& x : v) if (x.r && x.wait > 0 && (x.wait -= n) <= 0) damp(x);
        const float b0 = bend.v; for (uint32_t i = 0; i < n; ++i) bend.next(); const float bs = n ? (bend.v - b0) / n : 0;
        for (auto& x : v) {
            if (!x.r) continue; Stream& s = stream(x); const double end = x.r->frames; const bool own = x.r->kind >= 2 && x.r->kind != 2 + kRinging; float *oL = own ? mL : L, *oR = own ? mR : R; float to[3] = {x.g[0], x.g[1], x.g[2]};
            for (uint32_t i = 0; i < n; ++i) {
                if (x.pos >= end || x.rel < 1e-5f || (x.curve && !x.held && most(x) < 3e-5f)) { x.r = nullptr; break; }
                const uint32_t k = (uint32_t)x.pos; const float f = (float)(x.pos - k); while (!s.ready(k)) s.step(k); const int16_t* q = s.at(k); float o[2];
                for (int c = 0; c < 2; ++c) { const float a = k ? q[c - 2] : 0.f, b = q[c], d = q[c + 2], e = q[c + 4]; const float c1 = .5f * (d - a), c2 = a - 2.5f * b + 2 * d - .5f * e, c3 = .5f * (e - a) + 1.5f * (b - d); o[c] = (((c3 * f + c2) * f + c1) * f + b) * (1 / 32768.f); }
                if (!x.held && x.note) x.rel *= x.relMul; else if (x.heal > 0) { x.rel += (x.heal - x.rel) * hk; if (x.heal - x.rel < 1e-4f) { x.rel = x.heal; x.heal = 0; } }
                const float en = x.env >= 1 ? 1.f : x.env * x.env * (3 - 2 * x.env); if (x.env < 1) x.env = std::min(1.f, x.env + x.envInc);
                x.lpL += (o[0] - x.lpL) * x.lpK; x.lpR += (o[1] - x.lpR) * x.lpK; const float g = x.gain * x.rel * en; float wl = x.lpL, wr = x.lpR;
                if (x.curve) {      // the damper is, or was, on the string: three ranges of pitch, each as far down as the curve says
                    if (!x.held) x.t += x.sink; if (!(i & 15)) for (int c = 0; c < 3; ++c) to[c] = left(x, c);
                    for (int c = 0; c < 3; ++c) x.g[c] += (to[c] - x.g[c]) * gk; x.lo[0] += (wl - x.lo[0]) * k1; x.lo[1] += (wr - x.lo[1]) * k1; x.mi[0] += (wl - x.mi[0]) * k2; x.mi[1] += (wr - x.mi[1]) * k2;
                    wl = x.lo[0] * x.g[0] + (x.mi[0] - x.lo[0]) * x.g[1] + (wl - x.mi[0]) * x.g[2]; wr = x.lo[1] * x.g[0] + (x.mi[1] - x.lo[1]) * x.g[1] + (wr - x.mi[1]) * x.g[2];
                }
                x.pow += ((wl * wl + wr * wr) * .5f * x.gain * x.gain * en * en - x.pow) * pk; oL[i] += wl * g * x.toL; oR[i] += wr * g * x.toR;
                float w = 0; if (dr > 0 && x.note) { x.phase += x.rate; w = std::sin(x.phase) * dr; }
                x.pos += x.inc * (b0 + bs * i) * (1 + w);
            }
        }
        const float along = p[kRing] * p[kRing] / 2500;
        for (uint32_t i = 0; i < n; ++i) {
            float l = L[i], r = R[i], a, b; const float in = (l + r) * .5f; strings.run(in, lift, a, b); l += a * along; r += b * along; const float t = tone.next(); if (!(i & 31)) eq.set(std::fabs(t - tone.t) < 1e-4f ? tone.t : t);
            l = eq.run(0, l) + mL[i]; r = eq.run(1, r) + mR[i];
            rev.run(l, r, a, b); const float w = room.next(), g = vol.next(); L[i] = (l + a * w) * g; R[i] = (r + b * w) * g; limit.run(L[i], R[i]);
        }
        clock += n; float lv[128] = {}; for (auto& x : v) if (x.r && x.note && x.key >= 0) lv[x.key] = std::max(lv[x.key], x.gain * x.rel * most(x) * std::exp(-(float)(clock - x.age) / (float)sr * .5f)); for (int i = 0; i < 128; ++i) level[i].store(lv[i], std::memory_order_relaxed);
    }
};
