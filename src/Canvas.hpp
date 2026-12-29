// Small drawing layer: everything is drawn in memory by the processor, then copied to the window. No graphics driver involved.
#pragma once
#include "plutovg/plutovg.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
struct Col { float r, g, b, a; };
inline Col rgb(int hex, float a = 1) { return { ((hex >> 16) & 255) / 255.f, ((hex >> 8) & 255) / 255.f, (hex & 255) / 255.f, a }; }
inline bool isBlack(int key) { const int n = key % 12; return n == 1 || n == 3 || n == 6 || n == 8 || n == 10; }
// A picture (JPEG or PNG) that is part of the plugin
struct Photo {
    std::vector<uint32_t> px; int w = 0, h = 0;
    Photo(const void* data, int size) {
        plutovg_surface_t* s = plutovg_surface_load_from_image_data(data, size); if (!s) return; w = plutovg_surface_get_width(s); h = plutovg_surface_get_height(s); px.resize((size_t)w * h);
        const unsigned char* d = plutovg_surface_get_data(s); const int row = plutovg_surface_get_stride(s); for (int y = 0; y < h; ++y) std::copy_n((const uint32_t*)(d + (size_t)y * row), w, &px[(size_t)y * w]); plutovg_surface_destroy(s);
    }
};
struct Grad { bool radial; float x0, y0, x1, y1; Col a, b; };
class Canvas {
    plutovg_surface_t* s = nullptr; plutovg_canvas_t* c = nullptr; plutovg_font_face_t* face = nullptr; float size = 12, sw = 1; bool centre = false; Col sc{}, fc{}; Grad fg{}; bool useGrad = false; float atX = 0, atY = 0, by = 1;
    static plutovg_color_t C(const Col& k) { plutovg_color_t o; plutovg_color_init_rgba(&o, k.r, k.g, k.b, k.a); return o; }
public:
    std::vector<uint32_t> px; int w = 0, h = 0;
    ~Canvas() { drop(); }
    void drop() { if (c) plutovg_canvas_destroy(c); if (s) plutovg_surface_destroy(s); c = nullptr; s = nullptr; }
    void resize(int W, int H) { drop(); w = W; h = H; px.assign((size_t)W * H, 0xFF000000u); s = plutovg_surface_create_for_data((unsigned char*)px.data(), W, H, W * 4); c = plutovg_canvas_create(s); }
    void clear() { std::fill(px.begin(), px.end(), 0u); }     // see-through
    void begin(float ox, float oy, float k) { atX = ox; atY = oy; by = k; plutovg_canvas_reset_matrix(c); plutovg_canvas_translate(c, ox, oy); plutovg_canvas_scale(c, k, k); }
    void save() { plutovg_canvas_save(c); } void restore() { plutovg_canvas_restore(c); }
    void clip(float x, float y, float W, float H) { plutovg_canvas_clip_rect(c, x, y, W, H); }
    void translate(float x, float y) { plutovg_canvas_translate(c, x, y); } void scale(float x, float y) { plutovg_canvas_scale(c, x, y); }
    void beginPath() { plutovg_canvas_new_path(c); } void closePath() { plutovg_canvas_close_path(c); }
    void moveTo(float x, float y) { plutovg_canvas_move_to(c, x, y); } void lineTo(float x, float y) { plutovg_canvas_line_to(c, x, y); }
    void rect(float x, float y, float W, float H) { plutovg_canvas_rect(c, x, y, W, H); } void roundedRect(float x, float y, float W, float H, float r) { plutovg_canvas_round_rect(c, x, y, W, H, r, r); }
    void ellipse(float x, float y, float a, float b) { plutovg_canvas_ellipse(c, x, y, a, b); } void circle(float x, float y, float r) { plutovg_canvas_circle(c, x, y, r); }
    void arc(float x, float y, float r, float a, float b) { plutovg_canvas_arc(c, x, y, r, a, b, false); }
    void fillColor(const Col& k) { fc = k; useGrad = false; } void fillPaint(const Grad& g) { fg = g; useGrad = true; }
    void fill() {
        if (useGrad) { plutovg_gradient_stop_t st[2]; st[0].offset = 0; st[0].color = C(fg.a); st[1].offset = 1; st[1].color = C(fg.b);
            if (fg.radial) plutovg_canvas_set_radial_gradient(c, fg.x0, fg.y0, fg.y1, fg.x0, fg.y0, fg.x1, PLUTOVG_SPREAD_METHOD_PAD, st, 2, nullptr); else plutovg_canvas_set_linear_gradient(c, fg.x0, fg.y0, fg.x1, fg.y1, PLUTOVG_SPREAD_METHOD_PAD, st, 2, nullptr); }
        else plutovg_canvas_set_rgba(c, fc.r, fc.g, fc.b, fc.a);
        plutovg_canvas_fill_preserve(c);
    }
    void strokeColor(const Col& k) { sc = k; } void strokeWidth(float x) { sw = x; } void roundCaps(bool on) { plutovg_canvas_set_line_cap(c, on ? PLUTOVG_LINE_CAP_ROUND : PLUTOVG_LINE_CAP_BUTT); }
    void stroke() { plutovg_canvas_set_rgba(c, sc.r, sc.g, sc.b, sc.a); plutovg_canvas_set_line_width(c, sw); plutovg_canvas_stroke_preserve(c); }
    void box(float x, float y, float W, float H, const Col& q) { beginPath(); rect(x, y, W, H); fillColor(q); fill(); }
    static Grad linearGradient(float x0, float y0, float x1, float y1, const Col& a, const Col& b) { return { false, x0, y0, x1, y1, a, b }; }
    static Grad radialGradient(float x, float y, float r0, float r1, const Col& a, const Col& b) { return { true, x, y, r0, r1, a, b }; }
    // The photo over the area W x H from the top left corner. Each pixel is the average of the part of the photo it covers (or blends its neighbours when enlarged), so it stays clean at every size.
    void photo(const Photo& p, float W, float H) {
        if (!p.w || !p.h) return; struct Span { int from; std::vector<float> f; };
        const auto spans = [](int out, float at, float len, int in) {
            std::vector<Span> r(out); const float step = in / len, wide = std::max(1.f, step);
            for (int i = 0; i < out; ++i) { const float mid = (i + .5f - at) * step, a = mid - wide, b = mid + wide; Span& s = r[i]; s.from = std::max(0, std::min(in - 1, (int)std::floor(a))); const int to = std::max(s.from, std::min(in - 1, (int)std::ceil(b))); float sum = 0;
                for (int q = s.from; q <= to; ++q) { const float v = std::max(0.f, 1 - std::fabs(q + .5f - mid) / wide); s.f.push_back(v); sum += v; } if (sum <= 0) { s.f.assign(1, 1.f); sum = 1; } for (float& v : s.f) v /= sum; }
            return r;
        };
        const int x0 = std::max(0, (int)std::floor(atX)), x1 = std::min(w, (int)std::ceil(atX + W * by)), y0 = std::max(0, (int)std::floor(atY)), y1 = std::min(h, (int)std::ceil(atY + H * by));
        const std::vector<Span> sx = spans(w, atX, W * by, p.w), sy = spans(h, atY, H * by, p.h); std::vector<float> line((size_t)p.w * 3);
        for (int y = y0; y < y1; ++y) {
            std::fill(line.begin(), line.end(), 0.f); const Span& v = sy[y];
            for (size_t j = 0; j < v.f.size(); ++j) { const uint32_t* s = &p.px[(size_t)(v.from + (int)j) * p.w]; for (int x = 0; x < p.w; ++x) { line[x * 3] += ((s[x] >> 16) & 255) * v.f[j]; line[x * 3 + 1] += ((s[x] >> 8) & 255) * v.f[j]; line[x * 3 + 2] += (s[x] & 255) * v.f[j]; } }
            for (int x = x0; x < x1; ++x) { const Span& u = sx[x]; float q[3] = { .5f, .5f, .5f }; for (size_t j = 0; j < u.f.size(); ++j) for (int n = 0; n < 3; ++n) q[n] += line[(u.from + j) * 3 + n] * u.f[j]; px[(size_t)y * w + x] = 0xFF000000u | ((uint32_t)std::min(255.f, q[0]) << 16) | ((uint32_t)std::min(255.f, q[1]) << 8) | (uint32_t)std::min(255.f, q[2]); }
        }
    }
    void font(plutovg_font_face_t* f, float z, bool mid) { face = f; size = z; centre = mid; }
    float width(const char* t) const { return face ? plutovg_font_face_text_extents(face, size, t, -1, PLUTOVG_TEXT_ENCODING_UTF8, nullptr) : 0; }
    void text(float x, float y, const char* t) { if (!face) return; if (centre) x -= plutovg_font_face_text_extents(face, size, t, -1, PLUTOVG_TEXT_ENCODING_UTF8, nullptr) / 2; plutovg_canvas_set_rgba(c, fc.r, fc.g, fc.b, fc.a); plutovg_canvas_set_font(c, face, size); plutovg_canvas_fill_text(c, t, -1, PLUTOVG_TEXT_ENCODING_UTF8, x, y); }
};
