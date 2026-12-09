//==============================================================================
// Asignatura: TAyRE
// Programa  : periferico.ino          (ARDUINO PERIFÉRICO - esclavo I2C, dirección 8)
// Proyecto  : Celda robotizada OCEANIX S.A. "Inspección y empaque"
// Realizado por: Laura Alonso, Carlos Novo, Teo Losada y Álvaro Martínez
//
// Zona de inspección con DOS PUESTOS (INSP1 e INSP2), cada uno con su sensor
// inductivo de metal (salida NPN, como en P03E03 y P04E01). Igual que el
// Periférico de P04E01: recibe la orden del Supervisor por I2C, hace su ciclo
// de 7 s vigilando el sensor y devuelve el resultado cuando le preguntan.
//
// MODELO DES: dos autómatas iguales (jflap/3_inspeccion1.jff y 4_inspeccion2.jff)
//   X = { L LIBRE, R RESERVADO, M MIDIENDO, V VALIDA, X RECHAZADA }   x0 = L
//                      INSP1   INSP2
//   reservar  (llega)    m       n     el robot trae una pieza           L -> R
//   dejada    (llega)    q       a     empiezan los 7 s de medida         R -> M
//   fin 7 s   (tiempo)   -       -     sin metal y sorteo OK -> V (envía y / k)
//                                      metal o fallo de calidad -> X (envía z / v)
//   a pallet  (llega)    j       g     el robot se la lleva               V -> L
//   a cubo    (llega)    b       f     el robot se la lleva               X -> L
//   i         (llega)                  iniciar / rearme: los dos a L
//
// I2C (como en P03E04): las rutinas Recibe_Orden y Envia_Resultado son
// interrupciones; solo guardan datos en variables volatile y loop() hace el
// resto (y escribe en el Monitor Serie).
//   Supervisor -> Periférico: 1 byte con el evento, o 'P' + <0..100> (% calidad)
//   Supervisor <- Periférico: 2 bytes [y|z|k|v|'0'] [causa 'M' metal, 'C' calidad, '-']
//
// PRUEBA SIN SUPERVISOR (Monitor Serie a 9600):
//   L         -> activa / desactiva el aviso de cada cambio de los sensores
//   ?         -> estado de los dos puestos y lectura de los sensores
//   m q ...   -> las mismas letras que manda el Supervisor (m, q = medir INSP1;
//                n, a = medir INSP2; j / b y g / f = vaciar el puesto; i = vaciar todo).
//                Los resultados de estas pruebas NO se envían al Supervisor.
//
// CONEXIONADO
//   D2  cable NEGRO (señal) del sensor de INSP1
//   D3  cable NEGRO (señal) del sensor de INSP2
//   A4 (SDA), A5 (SCL) y GND -> A4, A5 y GND del Supervisor
//   Marrón (+) de los sensores a la pila de 9 V (+); azul (-) y (-) de la pila al GND común
//==============================================================================

// BIBLIOTECAS
#include <Wire.h>
#include <string.h>                             // strchr

// CONSTANTES
const byte Mi_Dir = 8;                              // dirección I2C
const int  Pin_Sensor[2] = {2, 3};                  // sensor de INSP1 y de INSP2
const bool SENSOR_ACTIVO_BAJO[2] = {true, true};    // NPN: LOW = metal detectado
const unsigned long T_MEDIDA   = 7000UL;            // ms de medida (el enunciado exige >= 7 s)
const unsigned long T_MUESTREO = 50UL;              // ms entre lecturas del sensor
const int MUESTRAS_METAL = 3;                       // lecturas con metal para dar "con metal"

// Letras de cada puesto
const char EV_RESERVAR[2] = {'m', 'n'};
const char EV_DEJADA[2]   = {'q', 'a'};
const char EV_VALIDA[2]   = {'y', 'k'};
const char EV_RECHAZO[2]  = {'z', 'v'};
const char EV_PALLET[2]   = {'j', 'g'};
const char EV_CUBO[2]     = {'b', 'f'};

// VARIABLES
char Estado[2] = {'L', 'L'};                        // estado de INSP1 e INSP2
unsigned long T_Inicio[2];                          // inicio de la medida
int  Muestras[2];                                   // lecturas con metal
char Causa[2] = {'-', '-'};                         // causa del rechazo
int  ProbFallo = 20;                                // % de fallos de calidad
unsigned long T_Ultima_Muestra = 0;
bool ModoPrueba = false;                            // la última orden llegó por el Monitor Serie
bool MonitorSensores = false;                       // tecla L: avisar de cada cambio de los sensores
int  SensorAnt[2] = {-1, -1};

volatile char ColaRx[16];                           // eventos recibidos (los guarda la interrupción)
volatile byte RxIni = 0, RxFin = 0;
volatile char ColaResEv[4], ColaResCausa[4];        // resultados pendientes de enviar
volatile byte ResIni = 0, ResFin = 0;
volatile int  ProbRecibida = -1;

// PROTOTIPOS DE RUTINAS
void Recibe_Orden(int);
void Envia_Resultado();
char Captura_Evento();
char Captura_Serie();
void Vigilar_Sensores();
void Muestra_Sensores();
char F_Transicion(int, char, char, bool);
void Acciones_Estado(int);
void Encolar_Resultado(char, char);
bool Lee_Metal(int);
void Muestra_Estado(int);

// BLOQUE DE INICIALIZACIÓN
void setup()
{
  pinMode(Pin_Sensor[0], INPUT_PULLUP);             // NPN: sin metal la resistencia interna da HIGH
  pinMode(Pin_Sensor[1], INPUT_PULLUP);
  Wire.begin(Mi_Dir);                               // con dirección: ESCLAVO 8
  Wire.onReceive(Recibe_Orden);
  Wire.onRequest(Envia_Resultado);
  Serial.begin(9600);
  randomSeed(analogRead(A0));                       // A0 al aire: semilla aleatoria
  Serial.println(F("=== PERIFERICO (INSP1 + INSP2) preparado, direccion I2C 8 ==="));
}

// BLOQUE DE EJECUCIÓN
void loop()
{
  if (ProbRecibida >= 0) {                          // orden PROB recibida por I2C
    ProbFallo = ProbRecibida;
    ProbRecibida = -1;
    Serial.print(F("Fallos de calidad: ")); Serial.print(ProbFallo); Serial.println(F(" %"));
  }
  char Evento = Captura_Evento();                   // '0' si no ha llegado nada por I2C
  if (Evento != '0') ModoPrueba = false;            // orden real del Supervisor
  else Evento = Captura_Serie();                    // prueba desde el Monitor Serie
  Vigilar_Sensores();
  unsigned long Ahora = millis();
  bool Muestrear = (Ahora - T_Ultima_Muestra >= T_MUESTREO);
  if (Muestrear) T_Ultima_Muestra = Ahora;
  for (int k = 0; k < 2; k++) {
    if (Muestrear && Estado[k] == 'M' && Lee_Metal(k)) Muestras[k]++;
    bool FinMedida = (Estado[k] == 'M' && Ahora - T_Inicio[k] >= T_MEDIDA);   // evento de tiempo
    char Nuevo = F_Transicion(k, Estado[k], Evento, FinMedida);
    if (Nuevo != Estado[k]) {
      Estado[k] = Nuevo;
      Acciones_Estado(k);
      Muestra_Estado(k);
    }
  }
}

// DECLARACIONES DE RUTINAS

// Rutina: Recibe_Orden - interrupción onReceive: el Supervisor envía datos
void Recibe_Orden(int n)
{
  while (Wire.available() > 0) {
    char c = Wire.read();
    if (c == 'P') {                                 // 'P' + porcentaje de fallos de calidad
      if (Wire.available() > 0) ProbRecibida = Wire.read();
      continue;
    }
    byte Sig = (RxFin + 1) % 16;
    if (Sig != RxIni) {                             // si la cola no está llena
      ColaRx[RxFin] = c;
      RxFin = Sig;
    }
  }
}

// Rutina: Envia_Resultado - interrupción onRequest: el Supervisor pide 2 bytes
void Envia_Resultado()
{
  byte Resp[2] = {'0', '-'};                        // '0' = no hay resultado nuevo
  if (ResIni != ResFin) {
    Resp[0] = ColaResEv[ResIni];
    Resp[1] = ColaResCausa[ResIni];
    ResIni = (ResIni + 1) % 4;
  }
  Wire.write(Resp, 2);
}

// Rutina: Captura_Evento - saca el siguiente evento recibido ('0' si no hay)
char Captura_Evento()
{
  if (RxIni == RxFin) return '0';
  char c = ColaRx[RxIni];
  RxIni = (RxIni + 1) % 16;
  return c;
}

// Rutina: F_Transicion - función de transición del puesto k
char F_Transicion(int k, char E, char Evento, bool FinMedida)
{
  if (Evento == 'i') return 'L';                    // iniciar / rearme
  if (E == 'L' && Evento == EV_RESERVAR[k]) return 'R';
  if (E == 'R' && Evento == EV_DEJADA[k]) return 'M';
  if (E == 'M' && FinMedida) {
    if (Muestras[k] >= MUESTRAS_METAL) { Causa[k] = 'M'; return 'X'; }        // metal
    if (random(100) < ProbFallo)       { Causa[k] = 'C'; return 'X'; }        // fallo aleatorio
    Causa[k] = '-';
    return 'V';
  }
  if (E == 'V' && Evento == EV_PALLET[k]) return 'L';
  if (E == 'X' && Evento == EV_CUBO[k]) return 'L';
  return E;                                         // evento no definido: se ignora
}

// Rutina: Acciones_Estado - acciones al entrar en cada estado
void Acciones_Estado(int k)
{
  if (Estado[k] == 'M') {                           // empiezan los 7 s
    T_Inicio[k] = millis();
    Muestras[k] = 0;
  } else if (Estado[k] == 'V') {
    Encolar_Resultado(EV_VALIDA[k], '-');
  } else if (Estado[k] == 'X') {
    Encolar_Resultado(EV_RECHAZO[k], Causa[k]);
  }
}

// Rutina: Encolar_Resultado - deja el resultado listo para la próxima consulta
void Encolar_Resultado(char Ev, char Ca)
{
  if (ModoPrueba) return;                           // las pruebas por el Monitor Serie no se envían
  byte Sig = (ResFin + 1) % 4;
  if (Sig == ResIni) return;                        // cola llena (no debería pasar)
  ColaResEv[ResFin] = Ev;
  ColaResCausa[ResFin] = Ca;
  ResFin = Sig;
}

// Rutina: Captura_Serie - órdenes de prueba escritas en el Monitor Serie
char Captura_Serie()
{
  if (Serial.available() == 0) return '0';
  char c = Serial.read();
  if (c == 'L' || c == 'l') {
    MonitorSensores = !MonitorSensores;
    Serial.println(MonitorSensores ? F("Aviso de los sensores: ACTIVADO (acercad metal a cada sensor)")
                                   : F("Aviso de los sensores: desactivado"));
    SensorAnt[0] = SensorAnt[1] = -1;
    return '0';
  }
  if (c == '?') {
    Muestra_Sensores();
    return '0';
  }
  if (c != 0 && strchr("imnqajbgf", c) != NULL) {
    ModoPrueba = true;
    Serial.print(F("(prueba) evento ")); Serial.println(c);
    return c;
  }
  return '0';
}

// Rutina: Vigilar_Sensores - con la tecla L, escribe cada cambio de los sensores
void Vigilar_Sensores()
{
  if (!MonitorSensores) return;
  for (int k = 0; k < 2; k++) {
    int v = Lee_Metal(k) ? 1 : 0;
    if (v != SensorAnt[k]) {
      SensorAnt[k] = v;
      Serial.print(F("Sensor INSP")); Serial.print(k + 1);
      Serial.println(v ? F(": METAL") : F(": sin metal"));
    }
  }
}

// Rutina: Muestra_Sensores - estado de los puestos y lectura de los sensores
void Muestra_Sensores()
{
  for (int k = 0; k < 2; k++) {
    Serial.print(F("INSP")); Serial.print(k + 1);
    Serial.print(F(": estado ")); Serial.print(Estado[k]);
    Serial.print(F(" | pin D")); Serial.print(Pin_Sensor[k]);
    Serial.print(F(" = ")); Serial.print(digitalRead(Pin_Sensor[k]) == HIGH ? F("HIGH") : F("LOW"));
    Serial.println(Lee_Metal(k) ? F(" -> METAL") : F(" -> sin metal"));
  }
}

// Rutina: Lee_Metal - lectura instantánea del sensor del puesto k
bool Lee_Metal(int k)
{
  int v = digitalRead(Pin_Sensor[k]);
  return SENSOR_ACTIVO_BAJO[k] ? (v == LOW) : (v == HIGH);
}

// Rutina: Muestra_Estado - escribe el cambio de estado en el Monitor Serie
void Muestra_Estado(int k)
{
  Serial.print(F("INSP")); Serial.print(k + 1); Serial.print(F(" -> "));
  switch (Estado[k]) {
    case 'L': Serial.println(F("LIBRE")); break;
    case 'R': Serial.println(F("RESERVADO (el robot trae una pieza)")); break;
    case 'M': Serial.println(F("MIDIENDO 7 s")); break;
    case 'V': Serial.println(F("VALIDA")); break;
    default:  Serial.println(Causa[k] == 'M' ? F("RECHAZADA (METAL)") : F("RECHAZADA (CALIDAD)")); break;
  }
}
