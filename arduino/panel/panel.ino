//==============================================================================
// Programa : panel.ino           (ARDUINO 2 - PANEL, BALIZA Y SENSOR DE LA PLATAFORMA)
// Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
//
// - Lee los pulsadores START / STOP / PALLET y los envía al PC como los
//   eventos s / x / c.
// - Lee el sensor IR de la PLATAFORMA de alimentación y envía d,1 / d,0
//   (al cambiar y, por seguridad, cada segundo).
// - Gobierna la BALIZA con un autómata como el del semáforo, cuyo estado es
//   el modo que ordena el PC con "LUZ,<modo>":
//     OFF      todo apagado                    (coordinador en REPOSO)
//     ESPERA   ámbar intermitente              (INICIANDO)
//     MARCHA   verde fijo                      (en marcha)
//     PALLET   ámbar/verde alternando + pitido (la cinta saca el pallet
//              lleno / falta poner un pallet vacío)
//     PARO     rojo fijo                       (parada con STOP)
//     FALLO    rojo intermitente + zumbador    (fallo, pulsar START)
// - "PITIDO": pitido corto (pieza rechazada).  "?": ID,PANEL,<Estado>
//
// CONEXIONADO
//   D2  OUT del sensor IR de la plataforma (FC-51: LOW = pieza)
//   D3  pulsador START   D4 pulsador STOP   D5 pulsador PALLET
//       (cada pulsador entre el pin y GND; se usa INPUT_PULLUP)
//   D9  LED verde   D10 LED ámbar   D11 LED rojo (220 ohm)   D12 zumbador
//==============================================================================

//Patillas
const int SENSOR_PLAT   = 2;
const int BOTON_START   = 3;
const int BOTON_STOP    = 4;
const int BOTON_PALLET  = 5;
const int LED_VERDE     = 9;
const int LED_AMBAR     = 10;
const int LED_ROJO      = 11;
const int ZUMBADOR      = 12;

const bool SENSOR_ACTIVO_BAJO = true;
const unsigned long ANTIRREBOTE   = 40;    // ms
const unsigned long PERIODO_SENSOR = 1000; // ms entre reenvíos del sensor
const unsigned long PARPADEO      = 400;   // ms

//Estado de la baliza (autómata tipo semáforo)
String Estado;
String EventoModo;                 // modo recibido del PC ("" si no ha llegado nada)
unsigned long TimeInicioEstado;
unsigned long TimeFinPitido = 0;

//Entradas con antirrebote
const int NUM_ENTRADAS = 4;
const int  PinEntrada[NUM_ENTRADAS]   = {SENSOR_PLAT, BOTON_START, BOTON_STOP, BOTON_PALLET};
const char LetraEntrada[NUM_ENTRADAS] = {'d', 's', 'x', 'c'};
bool          Estable[NUM_ENTRADAS];
bool          Ultimo[NUM_ENTRADAS];
unsigned long TimeCambio[NUM_ENTRADAS];
unsigned long TimeEnvioSensor = 0;

String LineaRecibida = "";

//------------------------------------------------------------------------------
// Rutina   : Activa
// Propósito: true si la entrada i está activa (pulsado / pieza presente).
//------------------------------------------------------------------------------
bool Activa(int i) {
  int v = digitalRead(PinEntrada[i]);
  if (i == 0 && !SENSOR_ACTIVO_BAJO) return v == HIGH;
  return v == LOW;                     // pulsadores con pull-up y FC-51
}

//------------------------------------------------------------------------------
// Rutina   : EnviarSensor
// Propósito: Envía al PC el valor del sensor de la plataforma (d,1 / d,0).
//------------------------------------------------------------------------------
void EnviarSensor() {
  Serial.println(Estable[0] ? "d,1" : "d,0");
  TimeEnvioSensor = millis();
}

//------------------------------------------------------------------------------
// Rutina   : LeerEntradas
// Propósito: Antirrebote de pulsadores y sensor. Envía s / x / c al pulsar
//            y d,1 / d,0 cuando cambia el sensor de la plataforma.
//------------------------------------------------------------------------------
void LeerEntradas() {
  unsigned long Ahora = millis();
  for (int i = 0; i < NUM_ENTRADAS; i++) {
    bool v = Activa(i);
    if (v != Ultimo[i]) { Ultimo[i] = v; TimeCambio[i] = Ahora; }
    if (Ahora - TimeCambio[i] > ANTIRREBOTE && v != Estable[i]) {
      Estable[i] = v;
      if (i == 0)  EnviarSensor();
      else if (v)  Serial.println(LetraEntrada[i]);
    }
  }
  if (Ahora - TimeEnvioSensor >= PERIODO_SENSOR) EnviarSensor();
}

//------------------------------------------------------------------------------
// Funciones con las acciones a ejecutar al entrar en cada estado de la baliza
//------------------------------------------------------------------------------

// Enciende/apaga los tres LEDs de la baliza.
void Luces(int verde, int ambar, int rojo) {
  digitalWrite(LED_VERDE, verde);
  digitalWrite(LED_AMBAR, ambar);
  digitalWrite(LED_ROJO, rojo);
}

// Salidas al entrar en cada modo de la baliza (los parpadeos van en Parpadeos()).
void LanzarAccionesEstado(String Estado) {
  if      (Estado == "OFF")    Luces(LOW, LOW, LOW);
  else if (Estado == "MARCHA") Luces(HIGH, LOW, LOW);
  else if (Estado == "PARO")   Luces(LOW, LOW, HIGH);
  else if (Estado == "PALLET") TimeFinPitido = millis() + 800;   // aviso al operador
  // ESPERA, PALLET y FALLO parpadean en loop()
}

//------------------------------------------------------------------------------
// Función de transición: el PC ordena el modo de la baliza
//------------------------------------------------------------------------------
String TransicionEstado(String EstadoActual, String EventoModo) {
  if (EventoModo == "OFF" || EventoModo == "MARCHA" || EventoModo == "ESPERA" ||
      EventoModo == "PALLET" || EventoModo == "PARO" || EventoModo == "FALLO")
    return EventoModo;
  return EstadoActual;                 // modo desconocido o sin orden: no cambia
}

//------------------------------------------------------------------------------
// Rutina   : LeerOrden
// Propósito: Lee una línea del PC. Devuelve el modo si es "LUZ,<modo>";
//            atiende "PITIDO" y "?".
//------------------------------------------------------------------------------
String LeerOrden() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (LineaRecibida.length() < 30) LineaRecibida += c;
      continue;
    }
    String Linea = LineaRecibida;
    LineaRecibida = "";
    if (Linea.startsWith("LUZ,"))  return Linea.substring(4);
    if (Linea == "PITIDO")         TimeFinPitido = millis() + 150;
    if (Linea == "?")              Serial.println(String("ID,PANEL,") + Estado);
  }
  return "";
}

//------------------------------------------------------------------------------
// Rutina   : Parpadeos
// Propósito: Salidas que dependen del tiempo dentro de cada estado.
//------------------------------------------------------------------------------
void Parpadeos() {
  unsigned long Ahora = millis();
  bool fase = ((Ahora - TimeInicioEstado) / PARPADEO) % 2;
  bool zumbar = Ahora < TimeFinPitido;
  if      (Estado == "ESPERA") Luces(LOW, fase, LOW);
  else if (Estado == "PALLET") Luces(!fase, fase, LOW);
  else if (Estado == "FALLO")  { Luces(LOW, LOW, fase); zumbar = zumbar || fase; }
  digitalWrite(ZUMBADOR, zumbar);
}

// Inicialización: pines, lectura inicial de entradas y baliza OFF.
void setup() {
  Serial.begin(115200);
  pinMode(SENSOR_PLAT, INPUT);
  pinMode(BOTON_START, INPUT_PULLUP);
  pinMode(BOTON_STOP, INPUT_PULLUP);
  pinMode(BOTON_PALLET, INPUT_PULLUP);
  pinMode(LED_VERDE, OUTPUT);
  pinMode(LED_AMBAR, OUTPUT);
  pinMode(LED_ROJO, OUTPUT);
  pinMode(ZUMBADOR, OUTPUT);
  for (int i = 0; i < NUM_ENTRADAS; i++) {
    Estable[i] = Ultimo[i] = Activa(i);
    TimeCambio[i] = 0;
  }
  Estado = "OFF";
  TimeInicioEstado = millis();
  LanzarAccionesEstado(Estado);
  Serial.println("# PANEL listo - baliza OFF");
}

// Bucle: entradas, orden del PC, transición de la baliza y parpadeos.
void loop() {
  LeerEntradas();
  EventoModo = LeerOrden();
  String NuevoEstado = TransicionEstado(Estado, EventoModo);
  if (NuevoEstado != Estado) {
    Estado = NuevoEstado;
    TimeInicioEstado = millis();
    LanzarAccionesEstado(Estado);
  }
  Parpadeos();
}
