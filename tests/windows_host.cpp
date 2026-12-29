// Minimal VST3 host used only for testing:  wintest.exe plugin.vst3 events.txt seconds out.f32 [ui]
#include <windows.h>
#include <cstdio>
#include <vector>
#include <cstring>
#include "pluginterfaces/base/ipluginbase.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "pluginterfaces/vst/ivsthostapplication.h"
#include "pluginterfaces/gui/iplugview.h"
#include "pluginterfaces/base/ibstream.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
using namespace Steinberg; using namespace Steinberg::Vst;
#define UNK(I) tresult PLUGIN_API queryInterface(const TUID id, void** o) override { if (FUnknownPrivate::iidEqual(id, I::iid) || FUnknownPrivate::iidEqual(id, FUnknown::iid)) { *o = this; return kResultOk; } *o = nullptr; return kNoInterface; } uint32 PLUGIN_API addRef() override { return 1; } uint32 PLUGIN_API release() override { return 1; }
static HostApplication host;
struct Handler : IComponentHandler { UNK(IComponentHandler) int edits = 0; tresult PLUGIN_API beginEdit(ParamID) override { return kResultOk; } tresult PLUGIN_API performEdit(ParamID i, ParamValue v) override { printf("edit %u %.3f\n", (unsigned)i, v); ++edits; return kResultOk; } tresult PLUGIN_API endEdit(ParamID) override { return kResultOk; } tresult PLUGIN_API restartComponent(int32) override { return kResultOk; } } handler;
struct Events : IEventList { UNK(IEventList) std::vector<Event> e; int32 PLUGIN_API getEventCount() override { return (int32)e.size(); } tresult PLUGIN_API getEvent(int32 i, Event& x) override { if (i < 0 || i >= (int32)e.size()) return kResultFalse; x = e[i]; return kResultOk; } tresult PLUGIN_API addEvent(Event& x) override { e.push_back(x); return kResultOk; } };
struct Stream : IBStream { UNK(IBStream) std::vector<char> d; int64 p = 0; tresult PLUGIN_API read(void* b, int32 n, int32* r) override { int64 k = std::min<int64>(n, (int64)d.size() - p); memcpy(b, d.data() + p, k); p += k; if (r) *r = (int32)k; return kResultOk; } tresult PLUGIN_API write(void* b, int32 n, int32* r) override { d.insert(d.end(), (char*)b, (char*)b + n); p += n; if (r) *r = n; return kResultOk; } tresult PLUGIN_API seek(int64 q, int32 m, int64* r) override { p = m == 0 ? q : m == 1 ? p + q : (int64)d.size() + q; if (r) *r = p; return kResultOk; } tresult PLUGIN_API tell(int64* r) override { *r = p; return kResultOk; } };
struct Frame : IPlugFrame { UNK(IPlugFrame) HWND w = nullptr; tresult PLUGIN_API resizeView(IPlugView* v, ViewRect* r) override { SetWindowPos(w, 0, 0, 0, r->getWidth(), r->getHeight(), SWP_NOMOVE | SWP_NOZORDER); return v->onSize(r); } } frame;
namespace Steinberg { DEF_CLASS_IID(IPlugFrame) DEF_CLASS_IID(IPlugView) }
#define CK(x) do { tresult r_ = (x); printf("%-46.46s %s\n", #x, r_ == kResultOk ? "ok" : "FAIL"); } while (0)
struct E3 { double t; int a, b, c; };
int main(int argc, char** a) {
    setvbuf(stdout, 0, _IONBF, 0); const bool ui = argc > 5; HMODULE m = LoadLibraryA(a[1]); if (!m) { printf("load failed %lu\n", GetLastError()); return 1; }
    if (auto in = (bool (*)())GetProcAddress(m, "InitDll")) in(); auto* f = ((IPluginFactory * (*)()) GetProcAddress(m, "GetPluginFactory"))();
    PClassInfo ci; IComponent* c = nullptr; for (int i = 0; i < f->countClasses(); ++i) { f->getClassInfo(i, &ci); printf("class %s / %s\n", ci.name, ci.category); if (!strcmp(ci.category, kVstAudioEffectClass)) f->createInstance(ci.cid, IComponent::iid, (void**)&c); }
    CK(c->initialize(&host)); IAudioProcessor* p = nullptr; CK(c->queryInterface(IAudioProcessor::iid, (void**)&p)); IEditController* ec = nullptr; CK(c->queryInterface(IEditController::iid, (void**)&ec)); if (ec) CK(ec->setComponentHandler(&handler));
    printf("params %d  note inputs %d\n", (int)ec->getParameterCount(), (int)c->getBusCount(kEvent, kInput)); int shown = 0;
    for (int i = 0; i < ec->getParameterCount(); ++i) { ParameterInfo q; ec->getParameterInfo(i, q); if (!(q.flags & ParameterInfo::kIsHidden) && shown++ < 12) { char n[64]; int k = 0; for (; q.title[k] && k < 63; ++k) n[k] = (char)q.title[k]; n[k] = 0; printf("  %u %s = %.2f\n", (unsigned)q.id, n, ec->normalizedParamToPlain(q.id, q.defaultNormalizedValue)); } }
    const int B = 256; const double sr = 44100; ProcessSetup ps{ kRealtime, kSample32, B, sr }; CK(p->setupProcessing(ps)); SpeakerArrangement st = SpeakerArr::kStereo; CK(p->setBusArrangements(nullptr, 0, &st, 1)); c->activateBus(kAudio, kOutput, 0, true); c->activateBus(kEvent, kInput, 0, true); CK(c->setActive(true)); p->setProcessing(true);
    std::vector<E3> ev; FILE* fe = fopen(a[2], "r"); E3 q; while (fscanf(fe, "%lf %d %d %d", &q.t, &q.a, &q.b, &q.c) == 4) ev.push_back(q); fclose(fe);
    { IConnectionPoint *x = nullptr, *y = nullptr; c->queryInterface(IConnectionPoint::iid, (void**)&x); (void)y; printf("connection point %d\n", x != nullptr); }
    HWND w = nullptr; IPlugView* v = nullptr;
    if (ui) { WNDCLASSA wc = {}; wc.lpfnWndProc = DefWindowProcA; wc.lpszClassName = "t"; RegisterClassA(&wc); v = ec->createView(ViewType::kEditor); ViewRect r; CK(v->isPlatformTypeSupported(kPlatformTypeHWND)); CK(v->getSize(&r)); printf("size %dx%d resizable %d\n", r.getWidth(), r.getHeight(), v->canResize() == kResultTrue); w = CreateWindowA("t", "t", WS_POPUP | (argc > 6 ? 0 : WS_VISIBLE), 0, 0, r.getWidth(), r.getHeight(), 0, 0, 0, 0); frame.w = w; v->setFrame(&frame); CK(v->attached(w, kPlatformTypeHWND)); }
    const long N = (long)(atof(a[3]) * sr); std::vector<float> L(B), R(B); FILE* fo = fopen(a[4], "wb"); DWORD t0 = GetTickCount(); size_t j = 0;
    for (long n = 0; n < N; n += B) {
        Events in; for (; j < ev.size() && ev[j].t * sr < n + B; ++j) { Event x = {}; x.sampleOffset = std::max(0, (int)(ev[j].t * sr - n)); if (ev[j].a == 0x90) { x.type = Event::kNoteOnEvent; x.noteOn.pitch = ev[j].b; x.noteOn.velocity = ev[j].c / 127.f; x.noteOn.noteId = -1; } else { x.type = Event::kNoteOffEvent; x.noteOff.pitch = ev[j].b; x.noteOff.noteId = -1; } in.addEvent(x); }
        float* ch[2] = { L.data(), R.data() }; AudioBusBuffers ob; ob.numChannels = 2; ob.channelBuffers32 = ch; ProcessData d; d.processMode = kRealtime; d.symbolicSampleSize = kSample32; d.numSamples = B; d.numOutputs = 1; d.outputs = &ob; d.inputEvents = &in; ParameterChanges pi, po; d.inputParameterChanges = &pi; d.outputParameterChanges = &po; if (p->process(d) != kResultOk) { printf("process failed\n"); break; }
        for (int i = 0; i < B; ++i) { fwrite(&L[i], 4, 1, fo); fwrite(&R[i], 4, 1, fo); }
        if (ui && argc > 6) { static HWND top = nullptr; const int f = (int)(n / B), q = (int)(sr / B); static const int Z[5][2] = { { 1200, 560 }, { 640, 700 }, { 463, 281 }, { 1000, 600 }, { 1150, 690 } };
            if (f == q / 2) ShowWindow(w, SW_SHOW);
            for (int i = 0; i < 5; ++i) if (f == q * (2 + i)) { ViewRect r(0, 0, Z[i][0], Z[i][1]); v->checkSizeConstraint(&r); SetWindowPos(w, 0, 0, 0, r.getWidth(), r.getHeight(), SWP_NOMOVE); CK(v->onSize(&r)); printf("resized %dx%d\n", r.getWidth(), r.getHeight()); }
            if (f == q * 7) { CK(v->removed()); v->setFrame(nullptr); printf("view refs %d\n", (int)v->release()); v = ec->createView(ViewType::kEditor); v->setFrame(&frame); CK(v->attached(w, kPlatformTypeHWND)); } (void)top; }
        if (ui) { MSG g; while (PeekMessage(&g, 0, 0, 0, PM_REMOVE)) { TranslateMessage(&g); DispatchMessage(&g); } while (GetTickCount() - t0 < n / sr * 1000) Sleep(1); }
    }
    fclose(fo); Stream s; CK(c->getState(&s)); s.p = 0; CK(c->setState(&s)); for (int i = 0; i < ec->getParameterCount(); ++i) { ParameterInfo q; ec->getParameterInfo(i, q); if (!(q.flags & ParameterInfo::kIsHidden)) printf("%.3f ", ec->getParamNormalized(q.id)); } printf("\nstate bytes %d, edits %d\n", (int)s.d.size(), handler.edits);
    if (v) { CK(v->removed()); v->release(); DestroyWindow(w); } c->setActive(false); CK(c->terminate()); printf("DONE\n"); fflush(stdout); TerminateProcess(GetCurrentProcess(), 0);
}
