// Faux Arduino.h pour compiler et executer le sketch sur PC (verification de syntaxe et de logique).
// NE reproduit PAS le materiel ESP32 : il ne valide ni les broches, ni l'ADC reel, ni le PWM reel.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cstdlib>
#include <cmath>
#include <string>
#include <deque>
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define SERIAL_8N1 0
#define ESP_ARDUINO_VERSION_MAJOR 3
extern uint32_t g_millis;
extern int g_adc[48];
extern int g_pin[48];
extern int g_duty[48];
inline uint32_t millis() { return g_millis; }
inline void delay(uint32_t ms) { g_millis += ms; }
inline void pinMode(int, int) {}
inline int digitalRead(int p) { return g_pin[p]; }
inline void digitalWrite(int p, int v) { g_pin[p] = v; }
inline int analogRead(int p) { return g_adc[p]; }
inline void ledcAttach(int, int, int) {}
inline void ledcWrite(int p, uint32_t d) { g_duty[p] = (int)d; }
struct HardwareSerial {
  std::string out; std::deque<char> rx; bool loop = false;
  void begin(long) {}
  void begin(long, int, int, int) { loop = true; }
  void print(const char* s) { if (loop) { for (; *s; ++s) rx.push_back(*s); } else out += s; }
  void println(const char* s) { print(s); print("\n"); }
  void println() { print("\n"); }
  int available() { return (int)rx.size(); }
  int read() { if (rx.empty()) return -1; char c = rx.front(); rx.pop_front(); return c; }
};
extern HardwareSerial Serial, Serial2;
