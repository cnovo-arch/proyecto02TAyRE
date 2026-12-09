#pragma once
#include "Arduino.h"
class TwoWire {
 public:
  void begin() { PL->dir_i2c = -1; }
  void begin(int a) { PL->dir_i2c = a; }
  void setWireTimeout(unsigned long, bool) {}
  void onReceive(void (*f)(int)) { PL->on_receive = f; }
  void onRequest(void (*f)()) { PL->on_request = f; }
  void beginTransmission(int a) { PL->tx.clear(); PL->tx_dir = a; }
  size_t write(uint8_t b) { if (PL->respondiendo) PL->respuesta.push_back(b); else PL->tx.push_back(b); return 1; }
  size_t write(const uint8_t* b, size_t n) { for (size_t i = 0; i < n; i++) write(b[i]); return n; }
  static Placa* buscar(int a) { for (Placa* p : PLACAS) if (p->dir_i2c == a) return p; return nullptr; }
  uint8_t endTransmission() {
    Placa* d = buscar(PL->tx_dir);
    if (!d || !d->on_receive) return 2;
    Placa* yo = PL; std::vector<uint8_t> datos = yo->tx;
    PL = d; d->rx.clear(); for (uint8_t b : datos) d->rx.push_back(b);
    d->on_receive((int)datos.size());
    d->rx.clear(); PL = yo; return 0;
  }
  uint8_t requestFrom(int a, int n) {
    PL->rx.clear();
    Placa* d = buscar(a);
    if (!d || !d->on_request) return 0;
    Placa* yo = PL; PL = d; d->respondiendo = true; d->respuesta.clear();
    d->on_request();
    d->respondiendo = false; std::vector<uint8_t> r = d->respuesta; PL = yo;
    int k = 0; for (uint8_t b : r) { if (k++ >= n) break; PL->rx.push_back(b); }
    return (uint8_t)PL->rx.size();
  }
  int available() { return (int)PL->rx.size(); }
  int read() { if (PL->rx.empty()) return -1; int b = PL->rx.front(); PL->rx.pop_front(); return b; }
};
extern TwoWire Wire;
