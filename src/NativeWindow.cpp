#include "NativeWindow.hpp"
#include "PluginConfig.h"
#include <cstdio>
#include <cstring>
#include <string>
#ifdef _WIN32
# define WIN32_LEAN_AND_MEAN
# define NOMINMAX
# include <windows.h>
# include <shellapi.h>
NativeWindow::NativeWindow(uintptr_t w) : id(w) {}
NativeWindow::~NativeWindow() {}
void NativeWindow::clientSize(int& w, int& h) const { RECT r; if (GetClientRect((HWND)id, &r) && r.right > 1 && r.bottom > 1) { w = r.right; h = r.bottom; } }
void NativeWindow::show(const uint32_t* px, int w, int h) {
    const HWND me = (HWND)id; const HDC dc = me ? GetDC(me) : nullptr; if (!dc) return;
    BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof(bi.bmiHeader); bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; bi.bmiHeader.biCompression = BI_RGB;
    SetDIBitsToDevice(dc, 0, 0, w, h, 0, 0, 0, h, px, &bi, DIB_RGB_COLORS); GdiFlush(); ReleaseDC(me, dc);
}
void NativeWindow::openLink(const char* url) { ShellExecuteA(nullptr, "open", url, nullptr, nullptr, SW_SHOWNORMAL); }
static std::string logPath() { char p[MAX_PATH + 1]; const DWORD n = GetTempPathA(MAX_PATH, p); return n && n < MAX_PATH ? std::string(p, n) + PLUGIN_FILE ".log" : std::string(); }
#elif defined(__APPLE__)      // the rest is in NativeWindowMac.mm
# include <cstdlib>
static std::string logPath() { const char* t = std::getenv("TMPDIR"); return std::string(t ? t : "/tmp") + "/" PLUGIN_FILE ".log"; }
#else
# include <X11/Xlib.h>
# include <X11/Xutil.h>
# include <cstdlib>
# include <sys/wait.h>
# include <unistd.h>
NativeWindow::NativeWindow(uintptr_t w) : id(w) { if (Display* d = XOpenDisplay(nullptr)) { a = d; b = XCreateGC(d, (Window)w, 0, nullptr); } }
NativeWindow::~NativeWindow() { if (a) { XFreeGC((Display*)a, (GC)b); XCloseDisplay((Display*)a); } }
void NativeWindow::clientSize(int&, int&) const {}         // X11: the framework's size is already the real one
void NativeWindow::show(const uint32_t* px, int w, int h) {
    Display* d = (Display*)a; if (!d) return; XWindowAttributes at; if (!XGetWindowAttributes(d, (Window)id, &at)) return;
    XImage* i = XCreateImage(d, at.visual, at.depth, ZPixmap, 0, (char*)px, w, h, 32, w * 4); if (!i) return;
    XPutImage(d, (Window)id, (GC)b, i, 0, 0, 0, 0, w, h); i->data = nullptr; XDestroyImage(i); XFlush(d);
}
void NativeWindow::openLink(const char* url) {               // twice removed, so the browser never becomes the music program's child
    const pid_t p = fork(); if (p == 0) { if (fork() == 0) { setsid(); execlp("xdg-open", "xdg-open", url, (char*)nullptr); } _exit(0); } if (p > 0) waitpid(p, nullptr, 0);
}
static std::string logPath() { const char* t = std::getenv("TMPDIR"); return std::string(t ? t : "/tmp") + "/" PLUGIN_FILE ".log"; }
#endif
void NativeWindow::note(const char* what, int w, int h, double scale) {
    if (logs++ > 40) return; const std::string p = logPath(); if (p.empty()) return;
    if (FILE* f = std::fopen(p.c_str(), logs == 1 ? "w" : "a")) { std::fprintf(f, "%s: window %dx%d, scale %.2f\n", what, w, h, scale); std::fclose(f); }
}
