#include "Plugin.hpp"
START_NAMESPACE_DISTRHO
Plugin* createPlugin() { return new SamplerPlugin(); }
END_NAMESPACE_DISTRHO
