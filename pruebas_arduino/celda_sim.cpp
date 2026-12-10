// Simulador de la celda: supervisor.ino + periferico.ino (código real, sin
// cambios) conectados por un I2C simulado, con un robot Ned2 simulado que
// sigue el mismo protocolo DI/DO que robot_ned2_io.py y un "mundo" con piezas.
// Uso: ./celda_sim <escenario> [eco]     escenarios: produccion, fallo, stop, modulos
#include "Arduino.h"
#include "Wire.h"
#include <functional>
#include <map>

Placa* PL = nullptr;
std::vector<Placa*> PLACAS;
unsigned long T_SIM = 0;
SerialMock Serial;
TwoWire Wire;

namespace SUP {
#include "../arduino/supervisor/supervisor.ino"
}
namespace PER {
#include "../arduino/periferico/periferico.ino"
}

Placa sup("SUP"), per("PER");
int FALLOS = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FALLO: %s  (t=%.1f s)\n", msg, T_SIM / 1000.0); FALLOS++; } } while (0)

// ------------------------------- MUNDO -------------------------------------
struct Pieza { int id; bool metal; };
std::deque<Pieza> bandeja;
bool plat_ok = false; Pieza plat;
bool insp_ok[2] = {false, false}; Pieza insp[2];
std::vector<Pieza> pallet; std::vector<std::vector<Pieza>> pallets_llenos; std::vector<Pieza> cubo;
bool hay_pallet = true, cinta = false; unsigned long fin_cinta = 0, t_reponer = 0;
bool en_mano = false; Pieza mano;
int colocadas_sin_pallet = 0;

void mundo() {
  if (!plat_ok && !bandeja.empty() && T_SIM >= t_reponer) { plat = bandeja.front(); bandeja.pop_front(); plat_ok = true; }
  if (cinta && T_SIM >= fin_cinta) { cinta = false; pallets_llenos.push_back(pallet); pallet.clear(); hay_pallet = false; }
  sup.externo[4] = plat_ok ? 1 : 0;                               // DO3 del Ned2: HIGH = pieza
  for (int k = 0; k < 2; k++) per.externo[2 + k] = (insp_ok[k] && insp[k].metal) ? 0 : 1;   // NPN: LOW = metal
}

// ------------------------------ ROBOT --------------------------------------
// Igual que robot_ned2_io.py: estado en DO2 DO1 (pines 3, 2 del supervisor),
// orden en DI3 DI2 DI1 (pines 10, 12, 11 del supervisor).
int rob = 0;                       // 0 INICIANDO 1 DISPONIBLE 2 OCUPADO 3 ERROR
int fase = 0;                      // 0 esperando orden, 1 ejecutando, 2 esperando 000
int orden = 0, lectura_ant = -1, hueco = 0, n_ordenes_m = 0, fallar_en_m = -1;
unsigned long t0 = 0, t_ult = 0;
std::vector<std::pair<unsigned long, std::function<void()>>> pasos;
size_t paso_i = 0;
std::map<int, int> ordenes_ejecutadas;
const unsigned long TM = 1500;     // ms por pick o place

int leer_orden() { return (sup.salida[10] << 2) | (sup.salida[12] << 1) | sup.salida[11]; }
int pendiente_bits = -1; unsigned long t_bits = 0;
void poner_estado(int e) {                 // como robot_ned2_io.py: primero baja bits, 400 ms después sube
  rob = e;
  if ((e & 1) == 0) sup.externo[2] = 0;
  if ((e & 2) == 0) sup.externo[3] = 0;
  pendiente_bits = e; t_bits = T_SIM + 400;   // el Ned2 tarda en cada digital_write
}
void aplicar_bits() {
  if (pendiente_bits >= 0 && T_SIM >= t_bits) {
    sup.externo[2] = pendiente_bits & 1; sup.externo[3] = (pendiente_bits >> 1) & 1; pendiente_bits = -1;
  }
}

void coger_plat() {
  n_ordenes_m++;
  if (n_ordenes_m == fallar_en_m) { poner_estado(3); fase = 0; return; }
  CHECK(plat_ok, "el robot va a coger y no hay pieza en la plataforma");
  mano = plat; en_mano = true; plat_ok = false; t_reponer = T_SIM + 1000;
}
void dejar_insp(int k) { CHECK(!insp_ok[k], "puesto ocupado al dejar"); insp[k] = mano; insp_ok[k] = true; en_mano = false; }
void coger_insp(int k) { CHECK(insp_ok[k], "no hay pieza en el puesto al cogerla"); mano = insp[k]; insp_ok[k] = false; en_mano = true; }
void dejar_pallet() {
  if (!hay_pallet) colocadas_sin_pallet++;
  CHECK(!mano.metal, "una pieza con METAL ha ido al pallet");
  pallet.push_back(mano); en_mano = false; hueco++;
  if (hueco == 3) { hueco = 0; cinta = true; fin_cinta = T_SIM + 12000; }
}
void dejar_cubo() { cubo.push_back(mano); en_mano = false; }

void empezar(int o) {
  ordenes_ejecutadas[o]++;
  t0 = T_SIM; paso_i = 0; pasos.clear();
  switch (o) {
    case 7: pasos = {{3000, [] {}}}; break;
    case 1: pasos = {{TM, [] { coger_plat(); }}, {2 * TM, [] { dejar_insp(0); }}, {2 * TM + 700, [] {}}}; break;
    case 2: pasos = {{TM, [] { coger_plat(); }}, {2 * TM, [] { dejar_insp(1); }}, {2 * TM + 700, [] {}}}; break;
    case 3: pasos = {{TM, [] { coger_insp(0); }}, {2 * TM, [] { dejar_pallet(); }}}; break;
    case 4: pasos = {{TM, [] { coger_insp(0); }}, {2 * TM, [] { dejar_cubo(); }}, {2 * TM + 700, [] {}}}; break;
    case 5: pasos = {{TM, [] { coger_insp(1); }}, {2 * TM, [] { dejar_pallet(); }}}; break;
    case 6: pasos = {{TM, [] { coger_insp(1); }}, {2 * TM, [] { dejar_cubo(); }}, {2 * TM + 700, [] {}}}; break;
  }
}

void robot() {
  if (T_SIM - t_ult < 50) return;                 // el programa Python mira cada 50 ms
  t_ult = T_SIM;
  int c = leer_orden();
  bool estable = (c == lectura_ant);
  lectura_ant = c;
  if (fase == 0) {
    if (!estable || c == 0) return;
    if ((rob == 0 || rob == 3) && c != 7) return;  // sin calibrar o en ERROR solo admite INICIAR
    orden = c; poner_estado(2); fase = 1; empezar(c);
  } else if (fase == 1) {
    while (paso_i < pasos.size() && T_SIM - t0 >= pasos[paso_i].first) {
      pasos[paso_i].second();
      paso_i++;
      if (rob == 3) return;                        // fallo dentro del paso
    }
    if (paso_i >= pasos.size()) fase = 2;
  } else if (fase == 2) {
    if (c == 0 && estable) { poner_estado(1); fase = 0; }
  }
}

// ------------------------------ OPERADOR -----------------------------------
size_t log_visto = 0;
unsigned long t_poner_pallet = 0;
bool objetivo = false;
std::vector<std::string> eventos;

void operador() {
  for (; log_visto < sup.log.size(); log_visto++) {
    const std::string& l = sup.log[log_visto];
    if (l.find("Ponga un pallet VACIO") != std::string::npos) t_poner_pallet = T_SIM + 2000;
    if (l.find("OBJETIVO CUMPLIDO") != std::string::npos) objetivo = true;
    if (l.size() > 3 && l[0] == '[') { size_t p = l.find("] "); if (p != std::string::npos) eventos.push_back(l.substr(p + 2, 1)); }
  }
  if (t_poner_pallet && T_SIM >= t_poner_pallet) { t_poner_pallet = 0; hay_pallet = true; sup.entrada += "C"; }
}

void paso() {
  mundo();
  aplicar_bits();
  robot();
  operador();
  PL = &sup; SUP::loop();
  PL = &per; PER::loop();
  T_SIM += 1;
}
void correr_hasta(std::function<bool()> cond, unsigned long tmax, const char* que) {
  unsigned long fin = T_SIM + tmax;
  while (!cond() && T_SIM < fin) paso();
  CHECK(cond(), que);
}
bool contiene(const char* s) { for (auto& l : sup.log) if (l.find(s) != std::string::npos) return true; return false; }
int cuenta(const char* s) { int n = 0; for (auto& l : sup.log) if (l.find(s) != std::string::npos) n++; return n; }
bool ocioso() { return SUP::Estado[SUP::C_] == 2 && SUP::Estado[SUP::R_] == 2 && SUP::Estado[SUP::I1_] == 0 && SUP::Estado[SUP::I2_] == 0 && rob == 1 && !plat_ok && bandeja.empty(); }

int main(int argc, char** argv) {
  std::string esc = argc > 1 ? argv[1] : "produccion";
  bool eco = argc > 2;
  sup.eco = per.eco = eco;
  PLACAS = {&sup, &per};
  sup.externo[7] = 0;            // pulsador PALLET cableado con resistencia a GND: reposo LOW, pulsado HIGH
  PL = &sup; SUP::setup();
  PL = &per; PER::setup();
  poner_estado(0);
  for (int i = 0; i < 200; i++) paso();
  CHECK(SUP::Estado[SUP::C_] == 0, "arranca en C0");

  if (esc == "modulos") {
    // Periférico solo (Monitor Serie): L, m, q con metal en INSP1 -> RECHAZADA (METAL), sin enviarlo al Supervisor
    insp[0] = {99, true}; insp_ok[0] = true;
    per.entrada += "Lmq";
    for (int i = 0; i < 9000; i++) paso();
    bool vio = false, rech = false;
    for (auto& l : per.log) { vio |= l.find("Sensor INSP1: METAL") != std::string::npos; rech |= l.find("INSP1 -> RECHAZADA (METAL)") != std::string::npos; }
    CHECK(vio && rech, "periferico por el Monitor Serie: aviso del sensor y medida");
    CHECK(!contiene("ignorado") && SUP::Estado[SUP::I1_] == 0, "las pruebas del periferico no llegan al Supervisor");
    per.entrada += "b?";
    for (int i = 0; i < 200; i++) paso();
    insp_ok[0] = false;
    // Supervisor: prueba de cables y aviso del sensor IR
    sup.entrada += "T";
    for (int i = 0; i < 200; i++) paso();
    CHECK(contiene("-> DI1") && contiene("-> DI2") && contiene("-> DI3") && leer_orden() == 0, "prueba de cables T");
    bandeja.push_back({1, false});
    for (int i = 0; i < 300; i++) paso();
    CHECK(contiene("IR plataforma: PIEZA") && SUP::Estado[SUP::A_] == 1, "aviso del sensor IR y evento d");
    CHECK(rob == 0 && ordenes_ejecutadas.empty(), "en REPOSO no se da ninguna orden");
    // Pulsadores: reposo leído al arrancar; prueba B; PALLET con reposo LOW; START con reposo HIGH
    CHECK(contiene("Pulsadores (reposo): D5=HIGH D6=HIGH D7=LOW"), "lee el reposo de los pulsadores");
    sup.entrada += "B";
    for (int i = 0; i < 20; i++) paso();
    sup.externo[6] = 0; for (int i = 0; i < 20; i++) paso();
    sup.externo[6] = 1; for (int i = 0; i < 20; i++) paso();
    CHECK(contiene("D6 STOP   -> LOW   PULSADO") && contiene("D6 STOP   -> HIGH  suelto"), "prueba B muestra los cambios");
    CHECK(SUP::Estado[SUP::C_] == 0 && !contiene("(no se admite ahora)"), "en la prueba B los pulsadores no actuan");
    for (int i = 0; i < 3000; i++) paso();
    CHECK(contiene("Fin de la prueba de pulsadores"), "la prueba B termina sola");
    sup.externo[7] = 1; for (int i = 0; i < 20; i++) paso();
    sup.externo[7] = 0; for (int i = 0; i < 20; i++) paso();
    CHECK(contiene("PALLET: solo cuando"), "pulsador con resistencia a GND (reposo LOW) funciona");
    sup.externo[5] = 0; for (int i = 0; i < 20; i++) paso();      // START por pulsador
    sup.externo[5] = 1;
  } else {
    sup.entrada += "S";
  }
  correr_hasta([] { return SUP::Estado[SUP::C_] == 2 && rob == 1; }, 10000, "START -> calibrar -> MARCHA");
  if (esc == "modulos") correr_hasta([] { return pallet.size() == 1 && ocioso(); }, 30000, "la pieza puesta en REPOSO se procesa al dar START");

  if (esc == "produccion") {
    // 1) una sola pieza: el robot NO espera a otra
    bandeja.push_back({1, false});
    correr_hasta([] { return (int)pallet.size() + (int)cubo.size() == 1 && ocioso(); }, 30000, "1 pieza sola");
    // 2) dos piezas seguidas: la 2ª va a INSP2 mientras INSP1 mide
    bandeja.push_back({2, false}); bandeja.push_back({3, true});
    correr_hasta([] { return (int)(pallet.size() + cubo.size()) + 3 * (int)pallets_llenos.size() == 3 && ocioso(); }, 60000, "2 piezas en paralelo");
    std::string ev; for (auto& e : eventos) ev += e;
    size_t pn = ev.find('n', ev.find("pq") + 2);
    CHECK(pn != std::string::npos && pn < ev.find_first_of("yz", ev.rfind('q', pn)), "INSP2 se carga mientras INSP1 mide");
    // 3) producción hasta 2 pallets
    int id = 4;
    for (int i = 0; i < 14; i++) bandeja.push_back({id++, (i % 5 == 2)});
    correr_hasta([] { return objetivo; }, 400000, "OBJETIVO CUMPLIDO (2 pallets)");
    bandeja.clear();                                 // objetivo cumplido: no se ponen más piezas
    correr_hasta([] { return ocioso() && SUP::Estado[SUP::P_] <= 2 && !cinta && hay_pallet; }, 120000, "fin de la producción");
    sup.entrada += "X";
    correr_hasta([] { return SUP::Estado[SUP::C_] == 3; }, 2000, "STOP");
    CHECK(pallets_llenos.size() == 2 && SUP::Pallets == 2, "2 pallets llenos fuera de la celda");
    for (auto& p : pallets_llenos) for (auto& q : p) CHECK(!q.metal, "pieza con metal en un pallet");
    int metal_total = 0; for (auto& q : cubo) metal_total += q.metal;
    CHECK(metal_total == SUP::DescMetal, "descartes por metal = piezas con metal en el cubo");
    CHECK(!contiene("ignorado"), "ningún evento ignorado");
    CHECK(colocadas_sin_pallet == 0, "nunca se deja una pieza sin pallet");
    CHECK(SUP::Pallets == 2 && SUP::Estado[SUP::L_] == 2, "lotes L2");
    printf("empacadas=%d descartadas=%d (metal %d, calidad %d) pallets=%d  ordenes robot: m=%d n=%d j=%d b=%d g=%d f=%d\n",
           SUP::Empacadas, SUP::Descartadas, SUP::DescMetal, SUP::DescCalidad, SUP::Pallets,
           ordenes_ejecutadas[1], ordenes_ejecutadas[2], ordenes_ejecutadas[3], ordenes_ejecutadas[4],
           ordenes_ejecutadas[5], ordenes_ejecutadas[6]);
  } else if (esc == "fallo") {
    fallar_en_m = 2;                                 // el robot falla al coger la 2ª pieza
    bandeja.push_back({1, false}); bandeja.push_back({2, false});
    correr_hasta([] { return SUP::Estado[SUP::C_] == 4; }, 30000, "FALLO del robot");
    CHECK(rob == 3 && SUP::Estado[SUP::R_] == 11, "robot en ERROR (R11)");
    for (int i = 0; i < 3000; i++) paso();
    CHECK(SUP::OrdenEnCurso == 0, "no se dan ordenes en FALLO");
    // rearme: el operador retira la pieza de INSP1 (el rearme vacía los puestos)
    insp_ok[0] = insp_ok[1] = false;
    sup.entrada += "S";
    correr_hasta([] { return pallet.size() == 1 && ocioso(); }, 60000, "rearme y la pieza 2 sigue");
    CHECK(!contiene("ignorado"), "ningún evento ignorado");
  } else if (esc == "stop") {
    bandeja.push_back({1, false});
    correr_hasta([] { return rob == 2 && SUP::Estado[SUP::R_] == 3; }, 10000, "robot cogiendo");
    sup.entrada += "X";
    correr_hasta([] { return SUP::Estado[SUP::C_] == 3; }, 1000, "PARADA");
    correr_hasta([] { return SUP::Estado[SUP::I1_] == 3 || SUP::Estado[SUP::I1_] == 4; }, 20000, "la pieza se mide con la celda parada");
    for (int i = 0; i < 3000; i++) paso();
    CHECK(rob == 1 && SUP::OrdenEnCurso == 0 && insp_ok[0], "parada: el robot no recibe más órdenes");
    sup.entrada += "S";
    correr_hasta([] { return pallet.size() + cubo.size() == 1 && ocioso(); }, 20000, "reanudar tras STOP");
  }
  FILE* f = fopen(("traza_" + esc + ".txt").c_str(), "w");
  for (auto& l : sup.log) fprintf(f, "%s\n", l.c_str());
  fclose(f);
  printf("%s: %s (t simulado %.0f s, %d lineas del supervisor)\n", esc.c_str(), FALLOS ? "FALLOS" : "OK", T_SIM / 1000.0, (int)sup.log.size());
  return FALLOS ? 1 : 0;
}
