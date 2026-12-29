# plugin.conf in the main folder says what this plugin is; tools/config.py turns it into the headers in build/config
NAME := $(shell . ../plugin.conf && echo $$FILE)
CONFIG := $(abspath ../build/config)
ifneq ($(shell python3 ../tools/config.py headers "$(CONFIG)"),ok)
$(error plugin.conf has a mistake, see above)
endif
FILES_DSP = Plugin.cpp Bank.cpp
FILES_UI = UI.cpp NativeWindow.cpp $(notdir $(wildcard plutovg/*.c))
MAC := $(filter Darwin,$(shell uname -s))
ifneq ($(MAC),)
FILES_UI += NativeWindowMac.mm
else ifneq ($(WINDOWS),true)
FILES_DSP += OldLinux.c
endif
UI_TYPE = external
vpath %.c plutovg
DPF_PATH ?= ../third_party/DPF
DPF_BUILD_DIR = ../build/$(or $(OUT),linux)
DPF_TARGET_DIR = ../bin/$(or $(OUT),linux)
include $(DPF_PATH)/Makefile.plugins.mk
BUILD_CXX_FLAGS += -I'$(CONFIG)' -DASSET_DIR='"$(abspath ../assets)"' -std=gnu++17 -O3
BUILD_C_FLAGS += -I'$(CONFIG)' -O3 -DPLUTOVG_BUILD -DPLUTOVG_BUILD_STATIC
BUILD_CXX_FLAGS += -DPLUTOVG_BUILD_STATIC
# The app that opens on its own plays through ALSA, which reaches PipeWire, PulseAudio and plain sound cards alike
BUILD_CXX_FLAGS += -DDPF_JACK_STANDALONE_SKIP_PULSEAUDIO_FALLBACK
TARGETS = vst3 $(EXTRA)
ifneq ($(BUNDLE_BANK),)
BUILD_CXX_FLAGS += -DBANK_IN_BUNDLE
endif
ifneq ($(MAC),)
LINK_FLAGS += -framework Cocoa
else ifneq ($(WINDOWS),true)
# Carries its own C++ runtime and avoids the newest C library names, so it also loads on Linux systems back to 2022
LINK_FLAGS += $(shell pkg-config --libs x11) -static-libstdc++ -static-libgcc
endif
all: $(TARGETS)
# The sounds and the photo are taken in while Bank.cpp is compiled, so new ones need it compiled again
$(BUILD_DIR)/Bank.cpp.o: ../assets/bank.bin ../assets/photo.jpg
