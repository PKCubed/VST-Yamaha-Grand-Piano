#include "DistrhoUI.hpp"
#include "DistrhoStandaloneUtils.hpp"
#include "Window.hpp"
#include "Plugin.hpp"
#include "Assets.hpp"
#include <cstdio>
#include <ctime>
#include <chrono>
#include "Canvas.hpp"
#include "Look.hpp"
#include "NativeWindow.hpp"
// The window: knobs, switches, keyboard, mouse and painting. What makes one plugin look different from another is in Look.hpp.
START_NAMESPACE_DISTRHO

static constexpr float W = 900, H = 540, kKnobY = 408, kKeysY = 484;
static const char* const kLinks[2] = { PLUGIN_LINK_NAME, PLUGIN_LINK_BRAND };
static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

class SamplerUI : public UI {
    float val[kParamCount]; Engine& engine; Canvas cv, dim, lit, strip; plutovg_font_face_t *title, *label; float k = 1, ox = 0, oy = 0; double lastPaint = 0; NativeWindow native; int hot = -1, drag = -1, mouseKey = -1, shownKnob = -1; double lastY = 0, lastClick = 0; int lastKnob = -1; float glow = 0; bool dirty = true;
    std::vector<uint32_t> light; float litFor = 99; int link = -1, hotLink = -1; int hotPedal = -1; bool lit3[3] = {}; float lv[128] = {};
    // Fit the 900 x 540 picture into whatever size the window really is
    void clientSize(int& w, int& h) const { w = (int)getWidth(); h = (int)getHeight(); native.clientSize(w, h); }
    static constexpr int kSmall = isSmall(kRow[0]) + isSmall(kRow[1]) + isSmall(kRow[2]) + isSmall(kRow[3]); static constexpr float kSmallW = 57, kBigW = 70, kGap = 14, kLeft = (W - kSmall * kSmallW - kGap - (kKnobs - kSmall) * kBigW) / 2;
    static float knobX(int param) { int at = 0; while (at < kKnobs - 1 && kRow[at] != param) ++at; return at < kSmall ? kLeft + (at + .5f) * kSmallW : kLeft + kSmall * kSmallW + kGap + (at - kSmall + .5f) * kBigW; }
    static float knobY(int param) { return isSmall(param) ? kKnobY + 7 : kKnobY; }
    static float norm(int i, float v) { float n = (v - kParams[i].min) / (kParams[i].max - kParams[i].min); return (i == kRelease || i == kSoften) ? std::sqrt(n) : n; }
    static float denorm(int i, float n) { n = std::min(1.f, std::max(0.f, n)); if (i == kRelease || i == kSoften) n *= n; return kParams[i].min + n * (kParams[i].max - kParams[i].min); }
    static void format(int i, float v, char* b, size_t n) {
        if (i == kTone) { if (std::fabs(v) < 1) snprintf(b, n, "Flat"); else snprintf(b, n, "%s %.0f", v < 0 ? "Darker" : "Brighter", std::fabs(v)); }
        else if (i == kRelease) snprintf(b, n, "%.1f s", v); else if (i == kVolume) { if (v <= -36) snprintf(b, n, "Off"); else snprintf(b, n, "%+.1f dB", v); }
        else if (i == kTuning) { if (v < 1) snprintf(b, n, "In tune"); else if (v > 99) snprintf(b, n, "As recorded"); else snprintf(b, n, "%.0f%% natural", v); }
        else snprintf(b, n, i == kSoften ? "%.0f ms" : "%.0f%%", v);
    }
    // 88 keys
    static float whiteX(int key) { int w = 0; for (int k = 21; k < key; ++k) w += !isBlack(k); return w * (W / 52); }
    static int keyAt(float x, float y) {
        if (y < kKeysY || y >= H || x < 0 || x >= W) return -1; const float w = W / 52;
        if (y < kKeysY + 34) for (int k = 21; k <= 108; ++k) if (isBlack(k)) { const float c = whiteX(k); if (x >= c - w * .3f && x < c + w * .3f) return k; }
        for (int k = 21; k <= 108; ++k) if (!isBlack(k) && x >= whiteX(k) && x < whiteX(k) + w) return k; return -1;
    }
    int knobAt(float x, float y) const { for (int i : kRow) if (std::fabs(x - knobX(i)) < (isSmall(i) ? kSmallW : kBigW) / 2 && y > kKnobY - 40 && y < kKnobY + 58) return i; return -1; }
    void change(int i, float v) { val[i] = v; setParameterValue(i, v); dirty = true; }
    void releaseKey() { if (mouseKey >= 0) { sendNote(0, mouseKey, 0); mouseKey = -1; } }
    void pressKey(int k, float y) { if (k == mouseKey) return; releaseKey(); if (k >= 0) { sendNote(0, k, (uint8_t)(45 + 75 * std::min(1.f, (y - kKeysY) / 50))); mouseKey = k; } }
public:
    SamplerUI() : UI(DISTRHO_UI_DEFAULT_WIDTH, DISTRHO_UI_DEFAULT_HEIGHT), engine(static_cast<SamplerPlugin*>(getPluginInstancePointer())->engine), native(getWindow().getNativeWindowHandle()) {
        if (supportsMIDI() && !isMIDIEnabled()) requestMIDI();      // opened on its own, without a music program: listen to every MIDI keyboard that is plugged in
        for (int i = 0; i < kParamCount; ++i) val[i] = kParams[i].def;
        title = plutovg_font_face_load_from_data(tf_font_title, (unsigned)(tf_font_title_end - tf_font_title), 0, nullptr, nullptr); label = plutovg_font_face_load_from_data(tf_font_label, (unsigned)(tf_font_label_end - tf_font_label), 0, nullptr, nullptr);
        setGeometryConstraints(450, 270, false);
    }
    ~SamplerUI() override { plutovg_font_face_destroy(title); plutovg_font_face_destroy(label); }
protected:
    void parameterChanged(uint32_t i, float v) override { if (i < kParamCount) { val[i] = v; dirty = true; } }
    void uiIdle() override {
        const double t = now(); float sum = 0; bool move = false;
        for (int i = 0; i < 128; ++i) {
            const float l = engine.level[i]; if (std::fabs(l - lv[i]) > .004f || (l == 0) != (lv[i] == 0)) move = true; lv[i] = l; sum += l;
        }
        const float g = 1 - std::exp(-sum * .9f), d = g - glow; glow += d * (d > 0 ? .4f : .08f); if (std::fabs(d) > .003f) move = true;
        if (move) dirty = true;
        const bool now3[3] = { engine.softened || val[kSoft] > .5f, engine.kept || val[kSostenuto] > .5f, engine.sustained || val[kSustain] > .5f }; for (int i = 0; i < 3; ++i) if (now3[i] != lit3[i]) { lit3[i] = now3[i]; dirty = true; }
        int w, h; clientSize(w, h); if (w != cv.w || h != cv.h) dirty = true;
        if (dirty && t - lastPaint > .012) { lastPaint = t; dirty = false; paint(); if (NativeWindow::kDrawsOnRequest) repaint(); else show(); }
    }
    bool onMouse(const MouseEvent& e) override {
        if (e.button != 1) return false; const float x = (e.pos.getX() - ox) / k, y = (e.pos.getY() - oy) / k;
        if (!e.press) { if (drag >= 0) { editParameter(drag, false); drag = -1; } releaseKey(); if (link >= 0 && link == linkAt(x, y)) NativeWindow::openLink(kLinks[link]); link = -1; dirty = true; return true; }
        link = linkAt(x, y); if (link >= 0) return true;
        const int q = pedalAt(x, y); const auto flip = [&](int i, float to) { if (val[i] == to) return; editParameter(i, true); change(i, to); editParameter(i, false); };
        if (q >= 0) { flip(q, val[q] > .5f ? 0.f : 1.f); return true; }
        const int k = knobAt(x, y); if (k >= 0) {
            const double t = now(); editParameter(k, true); if ((k == lastKnob && t - lastClick < .35) || (e.mod & kModifierControl)) { change(k, kParams[k].def); editParameter(k, false); lastKnob = -1; return true; }
            lastKnob = k; lastClick = t; drag = k; lastY = e.pos.getY(); dirty = true; return true;
        }
        const int key = keyAt(x, y); if (key >= 0) { pressKey(key, y); return true; } return false;
    }
    bool onMotion(const MotionEvent& e) override {
        const float x = (e.pos.getX() - ox) / k, y = (e.pos.getY() - oy) / k;
        if (drag >= 0) { const double dy = lastY - e.pos.getY(); lastY = e.pos.getY(); change(drag, denorm(drag, norm(drag, val[drag]) + (float)dy / k / ((e.mod & kModifierShift) ? 900.f : 180.f))); return true; }
        if (mouseKey >= 0) { const int k = keyAt(x, y); if (k >= 0) pressKey(k, y); return true; }
        const int l = linkAt(x, y); const int q = pedalAt(x, y); if (l != hotLink || q != hotPedal) { hotLink = l; hotPedal = q; dirty = true; getWindow().setCursor(l >= 0 || q >= 0 ? kMouseCursorHand : kMouseCursorArrow); }
        const int h = knobAt(x, y); if (h != hot) { hot = h; dirty = true; } return false;
    }
    bool onScroll(const ScrollEvent& e) override {
        const int k = knobAt((float)(e.pos.getX() - ox) / this->k, (float)(e.pos.getY() - oy) / this->k); if (k < 0) return false; editParameter(k, true); change(k, denorm(k, norm(k, val[k]) + (float)e.delta.getY() * .03f)); editParameter(k, false); return true;
    }
    void onDisplay() override { int w, h; clientSize(w, h); if (w != cv.w || h != cv.h) paint(); show(); }
    void show() { if (cv.w) native.show(cv.px.data(), cv.w, cv.h); }
    // PKCubed: PK with a raised 3, right edge at x, sitting on the line y
    void logo(Canvas& c, float x, float y, float size) {
        c.font(title, size * .62f, false); const float w3 = c.width("3"); c.text(x - w3, y - size * .40f, "3");
        c.font(title, size, false); c.text(x - w3 - size * .03f - c.width("PK"), y, "PK");
    }
    // The two signs on the wall are links: 0 = the name, 1 = the logo
    float nameW = 200; int linkAt(float x, float y) const { if (y < 38 || y > 88) return -1; return x >= 32 && x <= 44 + nameW ? 0 : x >= W - 112 && x <= W - 30 ? 1 : -1; }
    // One row: the three pedals in the order of the real ones. A pedal also lights up while the host sends it.
    static constexpr float kPedalY = Look::kPedalY;
    static constexpr int kPedals[3] = { kSoft, kSostenuto, kSustain }; float pedalX[3] = {}, pedalW[3] = {};
    void layOut() {
        cv.font(title, 34, false); nameW = cv.width(PLUGIN_NAME); cv.font(label, 12.5f, false); float all = 0; for (int i = 0; i < 3; ++i) { pedalW[i] = 43 + cv.width(kParams[kPedals[i]].name); all += pedalW[i] + (i ? 26 : 0); }
        float x = W / 2 - all / 2; for (int i = 0; i < 3; ++i) { pedalX[i] = x; x += pedalW[i] + 26; }
    }
    int pedalAt(float x, float y) const {
        if (y < kPedalY - 7 || y > kPedalY + 25) return -1;
        for (int i = 0; i < 3; ++i) if (x >= pedalX[i] - 7 && x < pedalX[i] + pedalW[i] + 5) return kPedals[i];
        return -1;
    }
    void pedalSwitch(Canvas& c, float x, int param, bool on) {
        const float y = kPedalY, w = 34, h = 18; const bool warm = on || hotPedal == param;
        c.beginPath(); c.roundedRect(x, y, w, h, h / 2); c.fillColor(on ? rgb(Look::kAccent) : rgb(Look::kShade, .8f)); c.fill(); c.strokeWidth(1.4f); c.strokeColor(warm ? rgb(Look::kAccent) : rgb(Look::kText, .55f)); c.stroke();
        c.beginPath(); c.circle(on ? x + w - h / 2 : x + h / 2, y + h / 2, h / 2 - 3.5f); c.fillColor(on ? rgb(Look::kInk) : rgb(Look::kText)); c.fill();
        c.font(label, 12.5f, false); c.fillColor(warm ? rgb(Look::kAccent) : rgb(Look::kText)); c.text(x + w + 9, y + 13.5f, kParams[param].name);
    }
    void signs(Canvas& c) {
        c.fillColor(rgb(hotLink == 0 ? Look::kAccent : Look::kText)); c.font(title, 34, false); c.text(38, 74, PLUGIN_NAME);
        c.fillColor(rgb(hotLink == 1 ? Look::kAccent : Look::kText)); logo(c, W - 38, 74, 40);
    }
    int rows() const { return std::min(cv.h, std::max(0, (int)(oy + (kKeysY - 5) * k))); }      // the room ends where the keyboard begins
    void relight(float tone) {                                   // the light changes slowly over the picture: work it out every 8 pixels and fill in between
        litFor = tone; const int w = cv.w, h = rows(), gw = w / 8 + 2; std::vector<Col> up(gw), lo(gw); light.resize((size_t)w * cv.h);
        const auto line = [&](std::vector<Col>& g, int y) { for (int i = 0; i < gw; ++i) g[i] = Look::lightAt((i * 8 - ox) / k, (y - oy) / k, tone); };
        line(lo, 0);
        for (int y0 = 0; y0 < h; y0 += 8) {
            std::swap(up, lo); line(lo, y0 + 8);
            for (int y = y0; y < std::min(h, y0 + 8); ++y) {
                const float v = (y - y0) / 8.f; uint32_t* o = &light[(size_t)y * w];
                for (int i = 0; i * 8 < w; ++i) {
                    const auto mix = [&](float Col::*m, int q) { return (up[q].*m) + ((lo[q].*m) - (up[q].*m)) * v; };
                    const float r0 = mix(&Col::r, i) * 256, g0 = mix(&Col::g, i) * 256, b0 = mix(&Col::b, i) * 256, dr = (mix(&Col::r, i + 1) * 256 - r0) / 8, dg = (mix(&Col::g, i + 1) * 256 - g0) / 8, db = (mix(&Col::b, i + 1) * 256 - b0) / 8;
                    for (int x = 0; x < 8 && i * 8 + x < w; ++x) o[i * 8 + x] = ((uint32_t)std::min(255.f, r0 + dr * x) << 16) | ((uint32_t)std::min(255.f, g0 + dg * x) << 8) | (uint32_t)std::min(255.f, b0 + db * x);
                }
            }
        }
    }
    void paint() {
        int w, h; clientSize(w, h); if (w < 2 || h < 2) return;
        if (w != cv.w || h != cv.h) {
            k = std::min(w / W, h / H); ox = (w - W * k) / 2; oy = (h - H * k) / 2; native.note("size", w, h, getScaleFactor());
            for (Canvas* c : { &cv, &dim, &lit, &strip }) { c->resize(w, h); c->begin(0, 0, 1); c->box(0, 0, (float)w, (float)h, rgb(Look::kDark)); c->begin(ox, oy, k); }
            layOut(); Look::background(dim, 0); Look::background(lit, 1); keys(strip); litFor = 99;
        }
        const float tone = val[kTone] / 100; if (tone != litFor) relight(tone);
        // the room, blended between lamp low and lamp bright
        const uint32_t g = (uint32_t)(std::min(1.f, std::max(0.f, glow)) * 256), n = 256 - g; const uint32_t *a = dim.px.data(), *b = lit.px.data(); uint32_t* o = cv.px.data();
        for (size_t i = 0, e = cv.px.size(); i < e; ++i) { const uint32_t p = a[i], q = b[i]; o[i] = ((((p & 0xFF00FF) * n + (q & 0xFF00FF) * g) >> 8) & 0xFF00FF) | ((((p >> 8) & 0xFF00FF) * n + ((q >> 8) & 0xFF00FF) * g) & 0xFF00FF00); }
        cv.begin(ox, oy, k); Look::instrument(cv, { lv, lit3[0], lit3[2], glow });
        // the light on it, set by Tone. What shines by itself comes after: the signs, the knobs
        const uint32_t* s = light.data(); if (tone < 1) for (size_t i = 0, e = (size_t)rows() * w; i < e; ++i) { const uint32_t p = o[i], q = s[i]; o[i] = 0xFF000000u | ((((p >> 16) & 255) * (((q >> 16) & 255) + 1) >> 8) << 16) | ((((p >> 8) & 255) * (((q >> 8) & 255) + 1) >> 8) << 8) | ((p & 255) * ((q & 255) + 1) >> 8); }
        signs(cv); for (int i = 0; i < 3; ++i) pedalSwitch(cv, pedalX[i], kPedals[i], lit3[i]); smallHeading(cv); for (int i : kRow) knob(cv, i);
        const int y0 = std::max(0, (int)(oy + (kKeysY - 5) * k)); std::copy(strip.px.begin() + (size_t)y0 * w, strip.px.end(), cv.px.begin() + (size_t)y0 * w); litKeys(cv);
    }
    void smallHeading(Canvas& c) {      // what the small knobs have in common
        const float a = kLeft + 8, b = kLeft + kSmall * kSmallW - 8, m = (a + b) / 2, y = kKnobY - 30; c.font(label, 12.5f, true); c.fillColor(rgb(Look::kText, .8f)); const float w = c.width("Mechanics") / 2 + 9; c.text(m, y + 4, "Mechanics");
        c.box(a, y, m - w - a, 1, rgb(Look::kText, .35f)); c.box(m + w, y, b - m - w, 1, rgb(Look::kText, .35f));
    }
    void knob(Canvas& c, int i) {
        const float x = knobX(i), y = knobY(i), r = isSmall(i) ? 17 : 25, n = norm(i, val[i]), a0 = (float)M_PI * .75f, a = a0 + n * (float)M_PI * 1.5f; const bool on = hot == i || drag == i;
        c.beginPath(); c.circle(x, y + 5, r + 5); c.fillPaint(c.radialGradient(x, y + 5, r * .7f, r + 6, rgb(Look::kShade, .55f), rgb(Look::kShade, 0))); c.fill();
        c.roundCaps(true); c.strokeWidth(3); c.beginPath(); c.arc(x, y, r + 7, a0, a0 + (float)M_PI * 1.5f); c.strokeColor(rgb(Look::kTrack, .75f)); c.stroke();
        const float from = kParams[i].min < 0 && i == kTone ? a0 + (float)M_PI * .75f : a0;
        if (std::fabs(a - from) > .02f) { c.beginPath(); c.arc(x, y, r + 7, std::min(a, from), std::max(a, from)); c.strokeColor(rgb(Look::kAccent)); c.stroke(); }
        c.beginPath(); c.circle(x, y, r); c.fillPaint(c.linearGradient(x, y - r, x, y + r, rgb(Look::kKnobRim), rgb(Look::kKnobRimLow))); c.fill(); c.beginPath(); c.circle(x, y, r - 5); c.fillPaint(c.linearGradient(x, y - r, x, y + r, rgb(Look::kKnobFace), rgb(Look::kKnobFaceLow))); c.fill();
        c.beginPath(); c.moveTo(x + std::cos(a) * r * .36f, y + std::sin(a) * r * .36f); c.lineTo(x + std::cos(a) * (r - 4), y + std::sin(a) * (r - 4)); c.strokeWidth(3.2f); c.strokeColor(rgb(Look::kKnobMark)); c.stroke(); c.roundCaps(false);
        char b[40]; if (on) format(i, val[i], b, sizeof b); c.font(label, 12.5f, true); c.fillColor(on ? rgb(Look::kAccent) : rgb(Look::kText)); c.text(x, kKnobY + 53, on ? b : kParams[i].name);
    }
    void keys(Canvas& c) {
        const float w = W / 52, h = H - kKeysY; c.box(0, kKeysY - 5, W, h + 5, rgb(Look::kDark));
        for (int q = 21; q <= 108; ++q) if (!isBlack(q)) { c.beginPath(); c.roundedRect(whiteX(q) + .6f, kKeysY - 4, w - 1.2f, h + 1, 2.5f); c.fillColor(rgb(Look::kWhiteKey)); c.fill(); }
        c.box(0, kKeysY - 5, W, 5, rgb(Look::kDark));
        for (int q = 21; q <= 108; ++q) if (isBlack(q)) { c.beginPath(); c.roundedRect(whiteX(q) - w * .3f, kKeysY - 3, w * .6f, 37, 2); c.fillColor(rgb(Look::kBlackKey)); c.fill(); }
    }
    void litKeys(Canvas& c) {
        const float w = W / 52, h = H - kKeysY; auto black = [&](int q) { c.beginPath(); c.roundedRect(whiteX(q) - w * .3f, kKeysY - 3, w * .6f, 37, 2); c.fillColor(rgb(Look::kBlackKey)); c.fill(); if (lv[q] > .01f) { c.fillColor(rgb(Look::kLitBlackKey, std::min(1.f, .3f + lv[q]))); c.fill(); } };
        for (int q = 21; q <= 108; ++q) if (!isBlack(q) && lv[q] > .01f) { c.beginPath(); c.roundedRect(whiteX(q) + .6f, kKeysY, w - 1.2f, h - 3, 2.5f); c.fillColor(rgb(Look::kLitWhiteKey, std::min(1.f, .3f + lv[q]))); c.fill(); if (q > 21 && isBlack(q - 1)) black(q - 1); if (q < 108 && isBlack(q + 1)) black(q + 1); }
        for (int q = 21; q <= 108; ++q) if (isBlack(q) && lv[q] > .01f) black(q);
    }
    DISTRHO_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(SamplerUI)
};
UI* createUI() { return new SamplerUI(); }
END_NAMESPACE_DISTRHO
