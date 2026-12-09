// Mock multiplaca de Arduino para probar supervisor.ino + periferico.ino juntos
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string.h>
#include <cstdint>
#include <cmath>
#include <string>
#include <vector>
#include <deque>
typedef uint8_t byte;
typedef bool boolean;
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define A0 14
#define A1 15
#define A2 16
#define A3 17
#define A4 18
#define A5 19
struct __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))

struct Placa {
  std::string nombre;
  int modo[20], salida[20], externo[20];
  std::string entrada;               // lo que escribe el operador en el Monitor Serie
  std::string linea;
  std::vector<std::string> log;
  int dir_i2c = -1;
  void (*on_receive)(int) = nullptr;
  void (*on_request)() = nullptr;
  std::deque<uint8_t> rx;
  std::vector<uint8_t> tx, respuesta;
  int tx_dir = -1;
  bool respondiendo = false;
  unsigned long semilla = 1;
  bool eco = false;
  Placa(const char* n) : nombre(n) { for (int i = 0; i < 20; i++) { modo[i] = INPUT; salida[i] = 0; externo[i] = -1; } }
};
extern Placa* PL;
extern std::vector<Placa*> PLACAS;
extern unsigned long T_SIM;

inline unsigned long millis() { return T_SIM; }
inline void delay(unsigned long ms) { T_SIM += ms; }
inline void pinMode(int p, int m) { PL->modo[p] = m; }
inline void digitalWrite(int p, int v) { PL->salida[p] = v ? 1 : 0; }
inline int digitalRead(int p) {
  if (PL->modo[p] == OUTPUT) return PL->salida[p];
  if (PL->externo[p] >= 0) return PL->externo[p];
  return PL->modo[p] == INPUT_PULLUP ? 1 : 0;
}
inline int analogRead(int) { return 512; }
inline void randomSeed(unsigned long s) { PL->semilla = s ? s : 1; }
inline long random(long mx) { PL->semilla = PL->semilla * 1103515245UL + 12345UL; return (long)((PL->semilla >> 8) % (unsigned long)mx); }

class SerialMock {
 public:
  void begin(long) {}
  int available() { return (int)PL->entrada.size(); }
  int read() { if (PL->entrada.empty()) return -1; char c = PL->entrada[0]; PL->entrada.erase(0, 1); return c; }
  void _s(const std::string& s) {
    for (char c : s) {
      if (c == '\n') {
        PL->log.push_back(PL->linea);
        if (PL->eco) printf("%8.2f %-4s| %s\n", T_SIM / 1000.0, PL->nombre.c_str(), PL->linea.c_str());
        PL->linea.clear();
      } else if (c != '\r') PL->linea += c;
    }
  }
  void print(const char* s) { _s(s); }
  void print(const __FlashStringHelper* s) { _s(reinterpret_cast<const char*>(s)); }
  void print(char c) { _s(std::string(1, c)); }
  void print(int v) { _s(std::to_string(v)); }
  void print(long v) { _s(std::to_string(v)); }
  void print(unsigned long v) { _s(std::to_string(v)); }
  void print(double v, int d = 2) { char b[32]; snprintf(b, 32, "%.*f", d, v); _s(b); }
  template <class T> void println(T v) { print(v); _s("\n"); }
  void println(double v, int d) { print(v, d); _s("\n"); }
  void println() { _s("\n"); }
};
extern SerialMock Serial;
