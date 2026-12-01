#pragma once
#include "OneWire.h"
struct DallasTemperature {
  DallasTemperature(OneWire*) {}
  void begin() {}
  void setWaitForConversion(bool) {}
  void requestTemperatures() {}
  float getTempCByIndex(int) { return 24.0f; }
};
