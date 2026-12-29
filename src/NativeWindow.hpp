// The only operating-system specific code: copy a finished picture into the plugin's window.
#pragma once
#include <cstdint>
class NativeWindow {
    uintptr_t id; void* a = nullptr; void* b = nullptr; int logs = 0;
public:
#ifdef __APPLE__
    static constexpr bool kDrawsOnRequest = true;          // show() only works while the system is asking for a redraw
#else
    static constexpr bool kDrawsOnRequest = false;
#endif
    explicit NativeWindow(uintptr_t windowId);
    ~NativeWindow();
    void clientSize(int& w, int& h) const;                 // real size; leaves w,h alone if unknown
    void show(const uint32_t* px, int w, int h);           // px = 0xAARRGGBB rows, top to bottom
    static void openLink(const char* url);                 // in the user's web browser
    void note(const char* what, int w, int h, double scale); // short support log (sizes only) in the temp folder
};
