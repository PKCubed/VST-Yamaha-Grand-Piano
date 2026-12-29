// macOS half of NativeWindow.hpp. A Mac only lets a window be drawn while it asks for it, so UI.cpp asks for a redraw
// (repaint) instead of drawing at once, and show() runs inside that request.
#include "NativeWindow.hpp"
#import <Cocoa/Cocoa.h>
NativeWindow::NativeWindow(uintptr_t w) : id(w) {}
NativeWindow::~NativeWindow() {}
void NativeWindow::clientSize(int&, int&) const {}         // the framework's size is already in real (Retina) pixels
void NativeWindow::show(const uint32_t* px, int w, int h) {
    NSGraphicsContext* now = [NSGraphicsContext currentContext]; NSView* view = (NSView*)id; if (now == nil || view == nil || px == nullptr) return;
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB); if (space == nullptr) return;
    CGContextRef pic = CGBitmapContextCreate((void*)px, (size_t)w, (size_t)h, 8, (size_t)w * 4, space, (uint32_t)kCGBitmapByteOrder32Little | (uint32_t)kCGImageAlphaNoneSkipFirst);
    if (CGImageRef img = pic ? CGBitmapContextCreateImage(pic) : nullptr) {
        CGContextRef c = [now CGContext]; const CGFloat vw = [view bounds].size.width, vh = [view bounds].size.height; CGContextSaveGState(c);
        if ([now isFlipped]) { CGContextTranslateCTM(c, 0, vh); CGContextScaleCTM(c, 1, -1); }
        CGContextSetInterpolationQuality(c, kCGInterpolationNone); CGContextDrawImage(c, CGRectMake(0, 0, vw, vh), img); CGContextRestoreGState(c); CGImageRelease(img);
    }
    if (pic) CGContextRelease(pic); CGColorSpaceRelease(space);
}
void NativeWindow::openLink(const char* url) { @autoreleasepool { [[NSWorkspace sharedWorkspace] openURL:[NSURL URLWithString:[NSString stringWithUTF8String:url]]]; } }
