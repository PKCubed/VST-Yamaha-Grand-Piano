// offline render: render_test events.txt seconds out.f32 [param=value ...]   event: time b0 b1 b2. b0 = 1: set parameter b1 to b2
#include "../src/Engine.hpp"
#include <cstdio>
#include <cstdlib>
#include <chrono>
int main(int c, char** a) {
    Engine* e = new Engine; const double sr = 44100; e->prepare(sr); for (int i = 4; i < c; ++i) { int k; float x; if (sscanf(a[i], "%d=%f", &k, &x) == 2) e->set(k, x); }
    e->prepare(sr); struct Ev { double t; int d[3]; }; std::vector<Ev> ev; FILE* f = fopen(a[1], "r"); Ev q; while (fscanf(f, "%lf %d %d %d", &q.t, q.d, q.d + 1, q.d + 2) == 4) ev.push_back(q);
    std::stable_sort(ev.begin(), ev.end(), [](const Ev& x, const Ev& y) { return x.t < y.t; });
    FILE* o = fopen(a[3], "wb"); size_t j = 0; const long N = (long)(atof(a[2]) * sr); float L[64], R[64]; auto t0 = std::chrono::steady_clock::now();
    for (long n = 0; n < N; n += 64) { while (j < ev.size() && ev[j].t * sr < n + 64) { uint8_t d[3] = { (uint8_t)ev[j].d[0], (uint8_t)ev[j].d[1], (uint8_t)ev[j].d[2] }; if (d[0] == 1) e->set(d[1], d[2]); else e->midi(d, 3); ++j; }
        e->render(L, R, 64); for (int i = 0; i < 64; ++i) { fwrite(L + i, 4, 1, o); fwrite(R + i, 4, 1, o); } }
    printf("cpu %.2f%% of realtime\n", 100 * std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() / atof(a[2]));
}
