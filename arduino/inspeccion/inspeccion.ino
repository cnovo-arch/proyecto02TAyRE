//==============================================================================
// Programa : inspeccion.ino            (ARDUINO 1 - ZONA DE INSPECCIÓN)
// Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
//
// v3: DOS PUESTOS DE INSPECCIÓN EN PARALELO (INSP1 e INSP2). Cada puesto es
// un autómata con la misma estructura que el programa del semáforo (Estado,
// eventos, TransicionEstado(), LanzarAccionesEstado()):
//
//   jflap/3_inspeccion1.jff  (INSP1)   y   jflap/4_inspeccion2.jff  (INSP2)
//   Estados: LIBRE, RESERVADO, MIDIENDO, VALIDA, RECHAZADA
//
//                    INSP1   INSP2
//   reservar (PC)      m       n     el robot trae una pieza de la plataforma
//   dejada   (PC)      q       a     -> MIDIENDO (>= 7 s de detector "limpio")
//   válida   (a PC)    y       k     sin metal y calidad OK
//   rechazo  (a PC)    z       v     z,METAL / z,CALIDAD   (v igual)
//   a pallet (PC)      j       g     -> LIBRE (el robot se la lleva)
//   a cubo   (PC)      b       f     -> LIBRE
//   i (PC) = INICIAR / rearme: los dos puestos vuelven a LIBRE.
//
// Avisos del PC (no cambian los estados): saber si el robot está cerca del
// detector para NO medir mientras tanto (su brazo puede activar el detector):
//   cerca : p (ha cogido en la plataforma y va hacia un puesto), j b g f
//   lejos : q a (ya ha dejado la pieza y ha subido a ESPERA), t u
//
// DETECTOR_UNICO = true  -> un solo detector (una salida, D4) para los dos
//   puestos. La señal se atribuye así:
//    - si la pieza más antigua ya midió sola >= T_SOLO_MIN sin metal y llega
//      otra al otro puesto, una señal nueva es de la pieza NUEVA;
//    - si la pieza más antigua tiene METAL, la nueva espera (no cuenta
//      tiempo) hasta que el robot se lleve la de metal, y luego mide limpio;
//    - si no se puede saber (la antigua aún no había medido sola T_SOLO_MIN)
//      se rechazan las dos: una pieza con metal NUNCA va al pallet.
// DETECTOR_UNICO = false -> un detector por puesto (D4 = INSP1, D5 = INSP2).
//
// Auxiliares: "?" -> ID,INSPECCION,<Estado1>/<Estado2>
//             "PROB,<0..100>" -> % de fallos aleatorios de calidad
//
// CONEXIONADO
//   D4  salida del detector de metales (INSP1, o el único)  -> FERROSO_ACTIVO_BAJO
//   D5  salida del 2º detector (INSP2), solo si DETECTOR_UNICO = false
//   D9  LED azul 1   D10 LED verde 1   D11 LED rojo 1     (INSP1)
//   D6  LED azul 2   D7  LED verde 2   D8  LED rojo 2     (INSP2)
//   D12 zumbador     (220 ohm en serie con cada LED)
//   ¡Si el detector funciona a 12-24 V, su salida va al Arduino a través de un
//    divisor de tensión (10k/4k7) o un optoacoplador!
//==============================================================================

//Patillas
const int SENSOR_METAL[2] = {4, 5};
const int LED_AZUL[2]  = {9, 6};
const int LED_VERDE[2] = {10, 7};
const int LED_ROJO[2]  = {11, 8};
const int ZUMBADOR = 12;

//Configuración
const bool DETECTOR_UNICO      = true;          // un solo detector para los dos puestos
const bool FERROSO_ACTIVO_BAJO = true;          // detector NPN: LOW = metal detectado
const unsigned long DURACION_MEDIDA  = 7000;    // ms de medida limpia (el enunciado exige >= 7 s)
const unsigned long T_SOLO_MIN       = 500;     // ms midiendo sola (10 muestras) para "congelar" su resultado
const unsigned long PERIODO_MUESTREO = 50;      // ms entre lecturas del detector
const unsigned long T_ASENTAR        = 500;     // ms tras alejarse el robot antes de volver a medir
const int MUESTRAS_PARA_METAL        = 3;       // lecturas con metal para dar "con metal"
int ProbFalloCalidad = 20;                      // % de fallos aleatorios (orden PROB)

//Letras de cada puesto: reservar, dejada, válida, rechazo, a pallet, a cubo
const char EV_RESERVAR[2] = {'m', 'n'};
const char EV_DEJADA[2]   = {'q', 'a'};
const char EV_VALIDA[2]   = {'y', 'k'};
const char EV_RECHAZO[2]  = {'z', 'v'};
const char EV_PALLET[2]   = {'j', 'g'};
const char EV_CUBO[2]     = {'b', 'f'};

//Estados de los dos autómatas
String Estado[2];

//Eventos
char EventoOrden;                   // letra recibida del PC (0 si no ha llegado nada)
bool EventoMedidaAcabada[2];        // el puesto ha acumulado DURACION_MEDIDA ms limpios

//Variables
unsigned long TiempoLimpio[2], TiempoSolo[2], Llegada[2];
int  MuestrasMetal[2];
bool HayMetal[2];
String Causa[2];
bool RobotCerca = false;
unsigned long TimeRobotLejos = 0, TimeUltimaMuestra = 0, TimeFinPitido = 0, TimeParpadeo = 0;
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
// Propósito: Lectura instantánea del detector que ve el puesto k.
//------------------------------------------------------------------------------
bool LeerMetal(int k) {
  int v = digitalRead(SENSOR_METAL[DETECTOR_UNICO ? 0 : k]);
  return FERROSO_ACTIVO_BAJO ? (v == LOW) : (v == HIGH);
}

//------------------------------------------------------------------------------
// Rutina   : Ocupado
// Propósito: True si en el puesto k hay una pieza (midiendo o con resultado).
//------------------------------------------------------------------------------
bool Ocupado(int k) {
  return Estado[k] == "MIDIENDO" || Estado[k] == "VALIDA" || Estado[k] == "RECHAZADA";
}

//------------------------------------------------------------------------------
// Rutina   : Leds
// Propósito: Enciende los tres LEDs del puesto k (azul, verde, rojo).
//------------------------------------------------------------------------------
void Leds(int k, int a, int v, int r) {
  digitalWrite(LED_AZUL[k], a);
  digitalWrite(LED_VERDE[k], v);
  digitalWrite(LED_ROJO[k], r);
}

//------------------------------------------------------------------------------
// Rutina   : MedirPuesto
// Propósito: Un paso de muestreo del puesto k (cada PERIODO_MUESTREO ms).
//            Solo cuenta tiempo y muestras con el robot lejos. Con un solo
//            detector y los dos puestos ocupados:
//             - la pieza MÁS ANTIGUA nunca espera; si ya midió sola
//               T_SOLO_MIN, su resultado de metal queda congelado
//             - la pieza MÁS NUEVA espera si la otra tiene metal
//            (así no hay bloqueos: la más antigua siempre termina)
//------------------------------------------------------------------------------
void MedirPuesto(int k, unsigned long Ahora) {
  int o = 1 - k;
  bool contar = true;
  if (RobotCerca || Ahora < TimeRobotLejos) return;          // el brazo está junto al detector
  if (DETECTOR_UNICO && Ocupado(o)) {
    bool SoyMasAntigua = Llegada[k] < Llegada[o];
    if (SoyMasAntigua && TiempoSolo[k] >= T_SOLO_MIN) contar = false;   // la señal nueva es de la otra
    if (!SoyMasAntigua && HayMetal[o]) return;                          // espero a que se lleven la de metal
  }
  TiempoLimpio[k] += PERIODO_MUESTREO;
  if (!Ocupado(o)) TiempoSolo[k] += PERIODO_MUESTREO;
  if (contar && LeerMetal(k)) MuestrasMetal[k]++;
  HayMetal[k] = MuestrasMetal[k] >= MUESTRAS_PARA_METAL;
}

//------------------------------------------------------------------------------
// Rutina   : LanzarAccionesEstado
// Propósito: Salidas al entrar en cada estado del puesto k.
//------------------------------------------------------------------------------
void LanzarAccionesEstado(int k, String Est) {
  if (Est == "LIBRE") {
    Leds(k, LOW, LOW, LOW);
  } else if (Est == "RESERVADO") {
    Leds(k, HIGH, LOW, LOW);                                   // parpadea en loop()
  } else if (Est == "MIDIENDO") {
    Leds(k, HIGH, LOW, LOW);
    TiempoLimpio[k] = 0;
    TiempoSolo[k] = 0;
    MuestrasMetal[k] = 0;
    HayMetal[k] = false;
    Llegada[k] = millis();
  } else if (Est == "VALIDA") {
    Leds(k, LOW, HIGH, LOW);
    Enviar(String(EV_VALIDA[k]));
  } else if (Est == "RECHAZADA") {
    Leds(k, LOW, LOW, HIGH);
    Enviar(String(EV_RECHAZO[k]) + "," + Causa[k]);
    TimeFinPitido = millis() + 200;
  }
}

//------------------------------------------------------------------------------
// Rutina   : TransicionEstado
// Propósito: Función de transición del puesto k (jflap/3_inspeccion1.jff y
//            jflap/4_inspeccion2.jff). Al acabar la medida decide metal y,
//            si no hay metal, sortea el fallo aleatorio de calidad.
//------------------------------------------------------------------------------
String TransicionEstado(int k, String EstadoActual, char EventoOrden, bool EventoMedidaAcabada) {
  if (EventoOrden == 'i') return "LIBRE";                      // iniciar / rearme
  if (EstadoActual == "LIBRE") {
    if (EventoOrden == EV_RESERVAR[k]) return "RESERVADO";
  } else if (EstadoActual == "RESERVADO") {
    if (EventoOrden == EV_DEJADA[k]) return "MIDIENDO";
  } else if (EstadoActual == "MIDIENDO") {
    if (EventoMedidaAcabada) {
      if (HayMetal[k]) { Causa[k] = "METAL"; return "RECHAZADA"; }
      if (random(100) < ProbFalloCalidad) { Causa[k] = "CALIDAD"; return "RECHAZADA"; }
      return "VALIDA";
    }
  } else if (EstadoActual == "VALIDA") {
    if (EventoOrden == EV_PALLET[k]) return "LIBRE";
  } else if (EstadoActual == "RECHAZADA") {
    if (EventoOrden == EV_CUBO[k]) return "LIBRE";
  }
  return EstadoActual;                                         // evento ignorado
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
      Enviar(String("ID,INSPECCION,") + Estado[0] + "/" + Estado[1]);
    } else if (Linea.startsWith("PROB,")) {
      ProbFalloCalidad = constrain((int)Linea.substring(5).toInt(), 0, 100);
    } else if (Linea.length() >= 1 && Linea[0] >= 'a' && Linea[0] <= 'z') {
      return Linea[0];
    }
  }
  return 0;
}

//------------------------------------------------------------------------------
// Rutina   : AvisoRobot
// Propósito: Actualiza RobotCerca con los avisos del PC (p j b g f = cerca;
//            q a t u = lejos, con T_ASENTAR ms de margen).
//------------------------------------------------------------------------------
void AvisoRobot(char Ev, unsigned long Ahora) {
  if (Ev == 'p' || Ev == 'j' || Ev == 'b' || Ev == 'g' || Ev == 'f') RobotCerca = true;
  if (Ev == 'q' || Ev == 'a' || Ev == 't' || Ev == 'u' || Ev == 'i') {
    RobotCerca = false;
    TimeRobotLejos = Ahora + T_ASENTAR;
  }
}

// Inicialización: pines, semilla aleatoria y los dos puestos en LIBRE.
void setup() {
  Serial.begin(115200);
  pinMode(SENSOR_METAL[0], INPUT_PULLUP);
  pinMode(SENSOR_METAL[1], INPUT_PULLUP);
  for (int k = 0; k < 2; k++) {
    pinMode(LED_AZUL[k], OUTPUT);
    pinMode(LED_VERDE[k], OUTPUT);
    pinMode(LED_ROJO[k], OUTPUT);
    Estado[k] = "LIBRE";
    LanzarAccionesEstado(k, Estado[k]);
  }
  pinMode(ZUMBADOR, OUTPUT);
  randomSeed(analogRead(A5));          // A5 al aire: semilla aleatoria
  Serial.println(DETECTOR_UNICO ? "# INSPECCION lista - 2 puestos, 1 detector (D4)"
                                : "# INSPECCION lista - 2 puestos, 2 detectores (D4, D5)");
}

// Bucle: lee eventos, muestrea el detector, transita los dos puestos y lanza salidas.
void loop() {
  unsigned long Ahora = millis();

  //Eventos
  EventoOrden = LeerOrden();
  AvisoRobot(EventoOrden, Ahora);
  if (Ahora - TimeUltimaMuestra >= PERIODO_MUESTREO) {
    TimeUltimaMuestra = Ahora;
    for (int k = 0; k < 2; k++)
      if (Estado[k] == "MIDIENDO") MedirPuesto(k, Ahora);
  }
  for (int k = 0; k < 2; k++)
    EventoMedidaAcabada[k] = (Estado[k] == "MIDIENDO" && TiempoLimpio[k] >= DURACION_MEDIDA);

  //Transición de los dos puestos
  for (int k = 0; k < 2; k++) {
    String Nuevo = TransicionEstado(k, Estado[k], EventoOrden, EventoMedidaAcabada[k]);
    if (Nuevo != Estado[k] || EventoOrden == 'i') {
      Serial.println(String("# INSP") + (k + 1) + " " + Estado[k] + " -> " + Nuevo);
      Estado[k] = Nuevo;
      LanzarAccionesEstado(k, Estado[k]);
    }
  }

  //Parpadeo del LED azul en RESERVADO y pitido corto de rechazo
  if (Ahora - TimeParpadeo >= 250) {
    TimeParpadeo = Ahora;
    for (int k = 0; k < 2; k++)
      if (Estado[k] == "RESERVADO") digitalWrite(LED_AZUL[k], !digitalRead(LED_AZUL[k]));
  }
  digitalWrite(ZUMBADOR, Ahora < TimeFinPitido);
}
