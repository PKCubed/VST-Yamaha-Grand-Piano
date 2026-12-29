/* Linux only. New compilers turn strtol into a C23 version that exists only in glibc 2.38 (late 2023).
   Supplying it here, on top of the classic one, lets the plugin load on systems back to glibc 2.35 (Ubuntu 22.04). */
extern long classic_strtol(const char* s, char** end, int base) __asm__("strtol");
long __isoc23_strtol(const char* s, char** end, int base);
long __isoc23_strtol(const char* s, char** end, int base) { return classic_strtol(s, end, base); }
extern unsigned long classic_strtoul(const char* s, char** end, int base) __asm__("strtoul");
unsigned long __isoc23_strtoul(const char* s, char** end, int base);
unsigned long __isoc23_strtoul(const char* s, char** end, int base) { return classic_strtoul(s, end, base); }
