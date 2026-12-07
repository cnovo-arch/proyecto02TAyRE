//==============================================================================
// Programa : inspeccion.ino            (ARDUINO 1 - ZONA DE INSPECCIÓN)
// Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
//
// Dos autómatas, uno por posición de la caja del detector, con la misma
// estructura que el programa del semáforo (Estado, eventos,
// TransicionEstado(), LanzarAccionesEstado()):
//
//  INSP1 = DETECTOR DE METALES (jflap/3_inspeccion_metal.jff)
//    Estados: LIBRE, MIDIENDO, SIN_METAL, CON_METAL
//    q  (PC) pieza dejada en INSP1  -> MIDIENDO (>= 7 s muestreando el detector)
//    y  (a PC) sin metal            z  (a PC) con metal
//    r  (PC) el robot la ha cogido  -> LIBRE
//
//  INSP2 = CONTROL ALEATORIO DE CALIDAD (jflap/4_inspeccion_calidad.jff)
//    Estados: LIBRE, COMPROBANDO, CALIDAD_OK, CALIDAD_NOK
//    a  (PC) pieza dejada en INSP2  -> COMPROBANDO (sorteo, DURACION_CALIDAD)
//    k  (a PC) calidad OK           v  (a PC) fallo de calidad
//    g  (PC) el robot la ha cogido  -> LIBRE
//
//  s (PC) = START / rearme: las dos posiciones vuelven a LIBRE.
//  Auxiliares: "?" -> ID,INSPECCION,<EstadoMetal>/<EstadoCalidad>
//              "PROB,<0..100>" -> % de fallos aleatorios de calidad
//
// CONEXIONADO
//   D4  salida del detector de metales (sensor 1)   -> FERROSO_ACTIVO_BAJO
//   D9  LED azul 1  (midiendo)      D10 LED verde 1 (sin metal)   D11 LED rojo 1 (con metal)
//   D6  LED azul 2  (comprobando)   D7  LED verde 2 (calidad OK)  D8  LED rojo 2 (calidad NOK)
//   D12 zumbador                    (220 ohm en serie con cada LED)
//   ¡Si el detector funciona a 12-24 V, su salida va al Arduino a través de un
//    divisor de tensión (10k/4k7) o un optoacoplador!
//==============================================================================

//Patillas
const int SENSOR_METAL = 4;
const int LED_AZUL1 = 9,  LED_VERDE1 = 10, LED_ROJO1 = 11;
const int LED_AZUL2 = 6,  LED_VERDE2 = 7,  LED_ROJO2 = 8;
const int ZUMBADOR  = 12;

//Configuración
const bool FERROSO_ACTIVO_BAJO = true;          // detector NPN: LOW = metal detectado
const unsigned long DURACION_METAL   = 7000;    // ms (el enunciado exige >= 7 s)
const unsigned long DURACION_CALIDAD = 3000;    // ms del control de calidad
const unsigned long PERIODO_MUESTREO = 50;      // ms entre lecturas del detector
const int MUESTRAS_PARA_METAL        = 3;       // lecturas con metal para dar "con metal"
int ProbFalloCalidad = 20;                      // % de fallos aleatorios (orden PROB)

//Estados de los dos autómatas
String EstadoMetal;
String EstadoCalidad;

//Eventos
char          EventoOrden;          // letra recibida del PC (0 si no ha llegado nada)
unsigned long EventoTiempoMetal;    // ms desde que empezó el estado de INSP1
unsigned long EventoTiempoCalidad;  // ms desde que empezó el estado de INSP2

//Variables
unsigned long TimeInicioMetal, TimeInicioCalidad, TimeUltimaMuestra, TimeFinPitido = 0;
int  MuestrasMetal;
bool HayMetal;
bool FalloCalidad;
String LineaRecibida = "";

//------------------------------------------------------------------------------
// Rutina   : Enviar
// Propósito: Manda una línea (un evento) al PC.
//------------------------------------------------------------------------------
void Enviar(String Linea) {
  Serial.println(Linea);
}

//------------------------------------------------------------------------------
// Rutina   : LeerMetal
// Propósito: Lectura instantánea del detector de metales.
//------------------------------------------------------------------------------
bool LeerMetal() {
  int v = digitalRead(SENSOR_METAL);
  return FERROSO_ACTIVO_BAJO ? (v == LOW) : (v == HIGH);
}

//------------------------------------------------------------------------------
// Rutina   : Leds
// Propósito: Enciende los tres LEDs de una posición (azul, verde, rojo).
//------------------------------------------------------------------------------
void Leds(int azul, int verde, int rojo, int a, int v, int r) {
  digitalWrite(azul, a);
  digitalWrite(verde, v);
  digitalWrite(rojo, r);
}

//==============================================================================
//  INSP1 - DETECTOR DE METALES
//==============================================================================

//------------------------------------------------------------------------------
// Rutina   : LanzarAccionesMetal
// Propósito: Salidas al entrar en cada estado de INSP1.
//------------------------------------------------------------------------------
void LanzarAccionesMetal(String Estado) {
  if (Estado == "LIBRE") {
    Leds(LED_AZUL1, LED_VERDE1, LED_ROJO1, LOW, LOW, LOW);
  } else if (Estado == "MIDIENDO") {
    Leds(LED_AZUL1, LED_VERDE1, LED_ROJO1, HIGH, LOW, LOW);
    MuestrasMetal = 0;
    HayMetal = false;
    TimeUltimaMuestra = millis();
  } else if (Estado == "SIN_METAL") {
    Leds(LED_AZUL1, LED_VERDE1, LED_ROJO1, LOW, HIGH, LOW);
    Enviar("y");
  } else if (Estado == "CON_METAL") {
    Leds(LED_AZUL1, LED_VERDE1, LED_ROJO1, LOW, LOW, HIGH);
    Enviar("z");
    TimeFinPitido = millis() + 200;
  }
}

//------------------------------------------------------------------------------
// Rutina   : TransicionMetal
// Propósito: Función de transición de INSP1 (jflap/3_inspeccion_metal.jff).
//------------------------------------------------------------------------------
String TransicionMetal(String EstadoActual, char EventoOrden, unsigned long EventoTiempo) {
  if (EventoOrden == 's') return "LIBRE";                         // rearme
  if (EstadoActual == "LIBRE") {
    if (EventoOrden == 'q') return "MIDIENDO";
  } else if (EstadoActual == "MIDIENDO") {
    if (EventoTiempo >= DURACION_METAL) return HayMetal ? "CON_METAL" : "SIN_METAL";
  } else if (EstadoActual == "SIN_METAL" || EstadoActual == "CON_METAL") {
    if (EventoOrden == 'r') return "LIBRE";
  }
  return EstadoActual;                                            // evento ignorado
}

//==============================================================================
//  INSP2 - CONTROL ALEATORIO DE CALIDAD
//==============================================================================

//------------------------------------------------------------------------------
// Rutina   : LanzarAccionesCalidad
// Propósito: Salidas al entrar en cada estado de INSP2.
//------------------------------------------------------------------------------
void LanzarAccionesCalidad(String Estado) {
  if (Estado == "LIBRE") {
    Leds(LED_AZUL2, LED_VERDE2, LED_ROJO2, LOW, LOW, LOW);
  } else if (Estado == "COMPROBANDO") {
    Leds(LED_AZUL2, LED_VERDE2, LED_ROJO2, HIGH, LOW, LOW);
    FalloCalidad = random(100) < ProbFalloCalidad;               // sorteo
  } else if (Estado == "CALIDAD_OK") {
    Leds(LED_AZUL2, LED_VERDE2, LED_ROJO2, LOW, HIGH, LOW);
    Enviar("k");
  } else if (Estado == "CALIDAD_NOK") {
    Leds(LED_AZUL2, LED_VERDE2, LED_ROJO2, LOW, LOW, HIGH);
    Enviar("v");
    TimeFinPitido = millis() + 200;
  }
}

//------------------------------------------------------------------------------
// Rutina   : TransicionCalidad
// Propósito: Función de transición de INSP2 (jflap/4_inspeccion_calidad.jff).
//------------------------------------------------------------------------------
String TransicionCalidad(String EstadoActual, char EventoOrden, unsigned long EventoTiempo) {
  if (EventoOrden == 's') return "LIBRE";                         // rearme
  if (EstadoActual == "LIBRE") {
    if (EventoOrden == 'a') return "COMPROBANDO";
  } else if (EstadoActual == "COMPROBANDO") {
    if (EventoTiempo >= DURACION_CALIDAD) return FalloCalidad ? "CALIDAD_NOK" : "CALIDAD_OK";
  } else if (EstadoActual == "CALIDAD_OK" || EstadoActual == "CALIDAD_NOK") {
    if (EventoOrden == 'g') return "LIBRE";
  }
  return EstadoActual;
}

//------------------------------------------------------------------------------
// Rutina   : LeerOrden
// Propósito: Lee del puerto serie. Devuelve la letra del evento recibido (o 0)
//            y atiende las órdenes auxiliares "?" y "PROB,n".
//------------------------------------------------------------------------------
char LeerOrden() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (LineaRecibida.length() < 30) LineaRecibida += c;
      continue;
    }
    String Linea = LineaRecibida;
    LineaRecibida = "";
    if (Linea == "?") {
      Enviar(String("ID,INSPECCION,") + EstadoMetal + "/" + EstadoCalidad);
    } else if (Linea.startsWith("PROB,")) {
      ProbFalloCalidad = constrain((int)Linea.substring(5).toInt(), 0, 100);
    } else if (Linea.length() >= 1 && Linea[0] >= 'a' && Linea[0] <= 'z') {
      return Linea[0];
    }
  }
  return 0;
}

// Inicialización: pines, semilla aleatoria y las dos posiciones en LIBRE.
void setup() {
  Serial.begin(115200);
  pinMode(SENSOR_METAL, INPUT_PULLUP);
  int salidas[] = {LED_AZUL1, LED_VERDE1, LED_ROJO1, LED_AZUL2, LED_VERDE2, LED_ROJO2, ZUMBADOR};
  for (int i = 0; i < 7; i++) pinMode(salidas[i], OUTPUT);
  randomSeed(analogRead(A5));          // A5 al aire: semilla aleatoria
  EstadoMetal = "LIBRE";
  EstadoCalidad = "LIBRE";
  TimeInicioMetal = TimeInicioCalidad = millis();
  LanzarAccionesMetal(EstadoMetal);
  LanzarAccionesCalidad(EstadoCalidad);
  Serial.println("# INSPECCION lista - INSP1 LIBRE / INSP2 LIBRE");
}

// Bucle: lee eventos, muestrea el detector, transita los dos autómatas y lanza salidas.
void loop() {
  unsigned long Ahora = millis();

  //Eventos
  EventoOrden         = LeerOrden();
  EventoTiempoMetal   = Ahora - TimeInicioMetal;
  EventoTiempoCalidad = Ahora - TimeInicioCalidad;

  //Muestreo del detector mientras INSP1 mide
  if (EstadoMetal == "MIDIENDO" && Ahora - TimeUltimaMuestra >= PERIODO_MUESTREO) {
    TimeUltimaMuestra = Ahora;
    if (LeerMetal()) MuestrasMetal++;
    HayMetal = MuestrasMetal >= MUESTRAS_PARA_METAL;
  }

  //Transición de INSP1
  String NuevoMetal = TransicionMetal(EstadoMetal, EventoOrden, EventoTiempoMetal);
  if (NuevoMetal != EstadoMetal || EventoOrden == 's') {
    Serial.println(String("# INSP1 ") + EstadoMetal + " -> " + NuevoMetal);
    EstadoMetal = NuevoMetal;
    TimeInicioMetal = Ahora;
    LanzarAccionesMetal(EstadoMetal);
  }

  //Transición de INSP2
  String NuevoCalidad = TransicionCalidad(EstadoCalidad, EventoOrden, EventoTiempoCalidad);
  if (NuevoCalidad != EstadoCalidad || EventoOrden == 's') {
    Serial.println(String("# INSP2 ") + EstadoCalidad + " -> " + NuevoCalidad);
    EstadoCalidad = NuevoCalidad;
    TimeInicioCalidad = Ahora;
    LanzarAccionesCalidad(EstadoCalidad);
  }

  //Pitido corto de rechazo
  digitalWrite(ZUMBADOR, Ahora < TimeFinPitido);
}
