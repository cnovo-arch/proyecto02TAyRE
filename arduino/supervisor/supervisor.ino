//==============================================================================
// Asignatura: TAyRE
// Programa  : supervisor.ino          (ARDUINO SUPERVISOR - maestro I2C)
// Proyecto  : Celda robotizada OCEANIX S.A. "Inspección y empaque"
// Realizado por: Laura Alonso, Carlos Novo, Teo Losada y Álvaro Martínez
//
// Es el "cerebro" de la celda, como el Supervisor de las prácticas P03E04,
// P04E01 y P04E02:
//   - habla con el PERIFÉRICO (inspección INSP1/INSP2) por I2C, dirección 8
//   - da órdenes al robot Ned2 por 3 bits (pines 12, 11, 10 -> DI2, DI1, DI3)
//     y lee su estado por 2 bits (pines 3, 2 <- DO2, DO1)
//   - recibe el sensor IR de la plataforma (está en el Ned2, que lo copia en DO3 -> pin 4)
//   - avisa al Ned2 de que hay un pallet vacío nuevo (pin 8 -> AI1) para que lo diga por voz
//   - el operador manda desde el Monitor Serie (9600 baudios):
//       S = START (marcha / reanudar / rearme)   X = STOP
//       C = pallet vacío colocado                E = estado e informe
//       T = prueba de los cables al Ned2 (solo en REPOSO)
//       B = prueba de los pulsadores (15 s: muestra cada cambio de D5, D6, D7)
//     (opcional: pulsadores START, STOP y PALLET en los pines 5, 6 y 7. Valen
//      con resistencia a +5 V o a GND, o sin resistencia: al arrancar se lee
//      su nivel de REPOSO y una pulsación es el cambio a la otra tensión)
//
// MODELO DES (el mismo de jflap/*.jff). Cada proceso es un autómata
// G = (X, E, f, x0, Xm). Un evento ocurre en TODOS los autómatas que lo
// tienen en su alfabeto y solo si TODOS lo admiten (composición síncrona).
//   G_A  alimentador  A0 VACIA, A1 CON_PIEZA, A2 RECOGIENDO           x0=A0
//   G_R  robot        R0 SIN_CALIBRAR ... R2 LIBRE ... R11 FALLO      x0=R0
//   G_I1 puesto 1     I0 LIBRE, I1 RESERVADO, I2 MIDIENDO, I3 VALIDA, I4 RECHAZADA
//   G_I2 puesto 2     Q0 ... Q4 (igual que G_I1)
//   G_P  pallet       P0, P1, P2 (piezas), P3 EVACUANDO, P4 SIN_PALLET
//   G_L  lotes        L0, L1, L2 OBJETIVO (2 pallets)
//   G_C  coordinador  C0 REPOSO, C1 INICIANDO, C2 MARCHA, C3 PARADA, C4 FALLO
//
// EVENTOS (una letra cada uno)
//   s START  x STOP  c PALLET_COLOCADO  d PIEZA_DETECTADA  e ERROR
//   i INICIAR (calibrar)  o ROBOT_OK
//   m PLAT->INSP1  n PLAT->INSP2  j INSP1->PALLET  b INSP1->CUBO
//   g INSP2->PALLET  f INSP2->CUBO                (órdenes = eventos CONTROLABLES)
//   p COGIDA_PLAT  q DEJADA_INSP1  a DEJADA_INSP2  t DEJADA_PALLET  u DEJADA_CUBO
//   y INSP1_VALIDA  z INSP1_RECHAZO  k INSP2_VALIDA  v INSP2_RECHAZO
//   w PALLET_EVACUADO (12 s de cinta)
//
// CONTROL SUPERVISOR: una orden solo se da si todos los autómatas la admiten
// (por ejemplo 'j' exige pieza VÁLIDA en INSP1, robot LIBRE, celda en MARCHA
// y hueco en el pallet). Entre las posibles se elige (Politica):
//   1) sacar el resultado más antiguo (pallet o cubo)
//   2) cargar INSP1 (m)   3) cargar INSP2 (n)
// Así, mientras INSP1 mide 7 s, si llega otra pieza va a INSP2; y si no llega
// ninguna, el robot recoge INSP1 en cuanto tiene resultado.
//
// COMUNICACIÓN CON EL Ned2 (paralela, como en P04E02)
//   Orden  (Arduino -> Ned2, DI3 DI2 DI1):
//     000 sin orden  001 m  010 n  011 j  100 b  101 g  110 f  111 i (calibrar/rearmar)
//   Estado (Ned2 -> Arduino, DO2 DO1):
//     00 INICIANDO  01 DISPONIBLE  10 OCUPADO  11 ERROR
//   Aviso de pallet nuevo (Arduino pin 8 -> AI1, entrada analógica): 5 V desde que se acepta c
//     (P4 -> P0) hasta que entra la primera pieza (P0 -> P1). El robot lo dice
//     por voz en el flanco de subida. Es solo una salida: no cambia el modelo.
//   Protocolo: con el robot DISPONIBLE el Supervisor pone la orden; el robot
//   la lee y pasa a OCUPADO; el Supervisor la retira (000); el robot termina,
//   comprueba que ve 000 y vuelve a DISPONIBLE -> fin de la orden.
//
// COMUNICACIÓN CON EL PERIFÉRICO (I2C, dirección 8, como en P03E04 / P04E01)
//   Supervisor -> Periférico: 1 byte con la letra del evento (i m n q a j b g f)
//                             o 2 bytes 'P', <0..100> (% de fallos de calidad)
//   Supervisor <- Periférico: requestFrom(8, 2) cada 100 ms ->
//                             [y|z|k|v|'0'] [causa: 'M' metal, 'C' calidad, '-']
//==============================================================================

// BIBLIOTECAS
#include <Wire.h>                // bus I2C (A4 = SDA, A5 = SCL)
#include <string.h>              // strchr

// PINES
const int Pin_Rob_Bit0 = 2;      // entrada <- DO1 del Ned2 (bit 0 del estado del robot)
const int Pin_Rob_Bit1 = 3;      // entrada <- DO2 del Ned2 (bit 1)
const int Pin_Sensor   = 4;      // entrada <- DO3 del Ned2 (copia del sensor IR de la plataforma)
const int Pin_Start    = 5;      // entrada <- pulsador START  (opcional)
const int Pin_Stop     = 6;      // entrada <- pulsador STOP   (opcional)
const int Pin_Pallet   = 7;      // entrada <- pulsador PALLET (opcional)
const int Pin_Aviso_Pallet = 8;  // salida  -> AI1 del Ned2 (pallet vacío colocado: el robot lo dice)
const int Pin_Ord_Bit2 = 10;     // salida  -> DI3 del Ned2 (bit 2 de la orden)
const int Pin_Ord_Bit0 = 11;     // salida  -> DI1 del Ned2 (bit 0)
const int Pin_Ord_Bit1 = 12;     // salida  -> DI2 del Ned2 (bit 1)

// CONFIGURACIÓN
const byte Dir_Periferico = 8;               // dirección I2C del periférico
const bool SENSOR_ACTIVO_BAJO = false;       // DO3 del Ned2: HIGH = hay pieza. (Con un FC-51 en el pin 4: true)
const int  PROB_FALLO_CALIDAD = 20;          // % de piezas con fallo aleatorio de calidad
const unsigned long T_EVACUAR       = 12000UL;   // ms de cinta para sacar el pallet lleno
const unsigned long T_SONDEO        = 100UL;     // ms entre consultas al periférico
const unsigned long T_MAX_CALIBRAR  = 120000UL;  // watchdog: calibración
const unsigned long T_MAX_MOVIMIENTO = 60000UL;  // watchdog: una orden del robot
const unsigned long T_MAX_MEDIDA    = 30000UL;   // watchdog: un puesto midiendo
const unsigned long T_AVISO_ORDEN   = 5000UL;    // aviso si el robot no acepta una orden
const unsigned long T_ESTABLE_ROBOT = 150UL;     // ms que debe mantenerse un estado del robot para aceptarlo
const unsigned long T_ESTABLE_INICIANDO = 1500UL; // 00 aparece de paso al cambiar DO2 y DO1: solo vale si dura 1,5 s
const unsigned long T_ANTIRREBOTE   = 30UL;      // ms entre lecturas de los pulsadores
const unsigned long T_PRUEBA_PULSADORES = 15000UL; // ms que dura la prueba B

// Estados externos del robot (DO2 DO1)
const int ROB_INICIANDO = 0, ROB_DISPONIBLE = 1, ROB_OCUPADO = 2, ROB_ERROR = 3;

// AUTÓMATAS (índice, alfabeto y letra con la que se muestran sus estados)
const int A_ = 0, R_ = 1, I1_ = 2, I2_ = 3, P_ = 4, L_ = 5, C_ = 6, N_AUT = 7;
const char* const ALFABETO[N_AUT] = {"dmnpi", "iomnjbgfpqatue", "mqyzjbi", "nakvgfi", "jgtwc", "w", "somnjbgfxe"};
const char LETRA[N_AUT] = {'A', 'R', 'I', 'Q', 'P', 'L', 'C'};

// VARIABLES DE ESTADO
int Estado[N_AUT];                   // estado actual de cada autómata (A0 -> 0, R11 -> 11...)
unsigned long T_Entrada[N_AUT];      // ms en que se entró en el estado actual (watchdog)

// Cola de eventos pendientes (los genera el operador, el robot, el periférico,
// los temporizadores y las acciones de los estados)
const int TAM_COLA = 12;
char ColaEv[TAM_COLA], ColaDato[TAM_COLA];
int  ColaIni = 0, ColaN = 0;

// Robot
int  EstRobot = ROB_INICIANDO;       // último estado leído de DO2 DO1
char OrdenEnCurso = 0;               // orden dada al robot (letra) o 0
bool OrdenEscrita = false;           // ya está en los pines
bool OrdenAceptada = false;          // el robot ha pasado a OCUPADO con ella
bool AvisoOrdenDado = false;
unsigned long T_Orden = 0;

// Periférico
unsigned long T_Ultimo_Sondeo = 0;
int  FallosPeriferico = 0;

// Piezas en los puestos (0 = INSP1, 1 = INSP2)
int  Pieza[2] = {0, 0};              // número de pieza
unsigned long T0Pieza[2] = {0, 0};   // ms en que salió de la plataforma
char Resultado[2] = {' ', ' '};      // 'V' válida, 'X' rechazada
char Causa[2] = {'-', '-'};          // 'M' metal, 'C' calidad
int  Resultados[2];                  // puestos con resultado, del más antiguo al más nuevo
int  NResultados = 0;
int  EnMano = -1;                    // puesto de la pieza que lleva el robot
int  HuecoDestino = 0;               // hueco del pallet al que va la pieza

// Pulsadores (START, STOP, PALLET)
const int  Pin_Pulsador[3] = {Pin_Start, Pin_Stop, Pin_Pallet};
const char Letra_Pulsador[3] = {'S', 'X', 'C'};
int  Reposo_Pulsador[3];             // nivel leído al arrancar, sin pulsar (HIGH o LOW)
int  Estable_Pulsador[3];            // último nivel estable (tras el antirrebote)
unsigned long T_Fin_Prueba_Pulsadores = 0;   // > millis() mientras dura la prueba B

// Producción
int NumPiezas = 0, Empacadas = 0, Descartadas = 0, DescMetal = 0, DescCalidad = 0, Pallets = 0;
unsigned long T_Total_Ciclos = 0;
unsigned long T_Fin_Evacuacion = 0;
bool Evacuando = false;
bool TimeoutDado = false;
char CausaFallo = '-';

// PROTOTIPOS DE RUTINAS
int  F_Alimentador(int, char);
int  F_Robot(int, char);
int  F_Puesto(int, char, int);
int  F_Pallet(int, char);
int  F_Lotes(int, char);
int  F_Coordinador(int, char);
int  F_Transicion(int, int, char);
bool Habilitado(char);
void Emitir(char, char);
void Datos_Evento(char, char);
void Acciones_Entrada(int);
void Encolar(char, char);
void Procesar_Cola();
void Condiciones();
char Politica();
void Captura_Operador();
char Captura_Pulsadores();
void Inicia_Pulsadores();
void Captura_Robot();
void Captura_Periferico();
void Captura_Tiempos();
int  Leer_Estado_Robot();
bool Leer_Sensor();
void Escribir_Orden(int);
int  Codigo_Orden(char);
void Enviar_Periferico(char);
void Enviar_Prob(int);
void Muestra_Transicion(char, char, int*);
void Muestra_Estado();
void Informe();
void Registrar(const char*);
void Ayuda();
void Vigilar_Sensor();
void Prueba_Cables();

// BLOQUE DE INICIALIZACIÓN
void setup()
{
  pinMode(Pin_Rob_Bit0, INPUT);
  pinMode(Pin_Rob_Bit1, INPUT);
  pinMode(Pin_Sensor, SENSOR_ACTIVO_BAJO ? INPUT_PULLUP : INPUT);
  pinMode(Pin_Ord_Bit0, OUTPUT);
  pinMode(Pin_Ord_Bit1, OUTPUT);
  pinMode(Pin_Ord_Bit2, OUTPUT);
  pinMode(Pin_Aviso_Pallet, OUTPUT);
  digitalWrite(Pin_Aviso_Pallet, LOW);       // sin aviso de pallet nuevo
  Escribir_Orden(0);                         // empieza sin orden: 000
  Wire.begin();                              // sin dirección: MAESTRO del bus I2C
  Wire.setWireTimeout(25000, true);          // si el periférico no está, no se queda colgado (25 ms)
  Serial.begin(9600);
  Inicia_Pulsadores();                       // lee el nivel de reposo de D5, D6 y D7
  for (int k = 0; k < N_AUT; k++) {          // x0 de todos los autómatas
    Estado[k] = 0;
    T_Entrada[k] = millis();
  }
  EstRobot = Leer_Estado_Robot();
  Serial.println(F("=== SUPERVISOR OCEANIX preparado ==="));
  Ayuda();
  Muestra_Estado();
}

// BLOQUE DE EJECUCIÓN
void loop()
{
  Captura_Operador();      // S X C E T por el Monitor Serie (y pulsadores opcionales)
  Vigilar_Sensor();        // avisa en el Monitor Serie cuando cambia el sensor IR
  Captura_Robot();         // estado del Ned2 por DO2 DO1 -> o p q a t u e
  Captura_Periferico();    // resultados de INSP1 / INSP2 por I2C -> y z k v
  Captura_Tiempos();       // fin de la cinta (w) y watchdog (e)
  Procesar_Cola();         // aplica los eventos; si no hay, condiciones y política
}

//==============================================================================
// FUNCIONES DE TRANSICIÓN (devuelven el estado siguiente o -1 si f no está
// definida: el evento no es posible en ese estado)
//==============================================================================

// Rutina: F_Alimentador - G_A (plataforma + sensor IR)
int F_Alimentador(int x, char e)
{
  if (e == 'i') return (x == 1) ? 1 : 0;              // rearme: A0->A0, A1->A1, A2->A0
  if (x == 0 && e == 'd') return 1;                    // llega una pieza
  if (x == 1 && (e == 'm' || e == 'n')) return 2;      // el robot va a por ella
  if (x == 2 && e == 'p') return 0;                    // el robot la ha cogido
  return -1;
}

// Rutina: F_Robot - G_R (copia del estado del Ned2)
int F_Robot(int x, char e)
{
  if (e == 'e') return (x == 1 || (x >= 3 && x <= 10)) ? 11 : -1;   // fallo durante un movimiento
  switch (x) {
    case 0:  if (e == 'i') return 1; break;                         // calibrar
    case 1:  if (e == 'o') return 2; break;                         // calibrado y en ESPERA
    case 2:  if (e == 'i') return 1;
             if (e == 'm') return 3;  if (e == 'n') return 5;
             if (e == 'j') return 7;  if (e == 'b') return 8;
             if (e == 'g') return 9;  if (e == 'f') return 10;
             break;
    case 3:  if (e == 'p') return 4; break;                         // cogida en la plataforma
    case 4:  if (e == 'q') return 2; break;                         // dejada en INSP1
    case 5:  if (e == 'p') return 6; break;
    case 6:  if (e == 'a') return 2; break;                         // dejada en INSP2
    case 7:  case 9:  if (e == 't') return 2; break;                // dejada en el pallet
    case 8:  case 10: if (e == 'u') return 2; break;                // soltada en el cubo
    case 11: if (e == 'i') return 1; break;                         // rearme
  }
  return -1;
}

// Rutina: F_Puesto - G_I1 (k = 0) y G_I2 (k = 1)
int F_Puesto(int x, char e, int k)
{
  const char Reservar = (k == 0) ? 'm' : 'n', Dejada  = (k == 0) ? 'q' : 'a';
  const char Valida   = (k == 0) ? 'y' : 'k', Rechazo = (k == 0) ? 'z' : 'v';
  const char APallet  = (k == 0) ? 'j' : 'g', ACubo   = (k == 0) ? 'b' : 'f';
  if (e == 'i') return 0;                              // rearme: el puesto se vacía
  if (x == 0 && e == Reservar) return 1;               // el robot trae una pieza
  if (x == 1 && e == Dejada) return 2;                 // empiezan los 7 s
  if (x == 2 && e == Valida) return 3;
  if (x == 2 && e == Rechazo) return 4;
  if (x == 3 && e == APallet) return 0;
  if (x == 4 && e == ACubo) return 0;
  return -1;
}

// Rutina: F_Pallet - G_P (3 huecos; en P0..P2 hay hueco y se permiten j / g)
int F_Pallet(int x, char e)
{
  if (x <= 2 && (e == 'j' || e == 'g')) return x;      // bucle: hay hueco
  if (x <= 2 && e == 't') return x + 1;                // una pieza más (P2 -t-> P3 lleno)
  if (x == 3 && e == 'w') return 4;                    // la cinta lo ha sacado
  if (x == 4 && e == 'c') return 0;                    // pallet vacío colocado
  return -1;
}

// Rutina: F_Lotes - G_L (objetivo 2 pallets)
int F_Lotes(int x, char e)
{
  if (e == 'w') return (x < 2) ? x + 1 : 2;
  return -1;
}

// Rutina: F_Coordinador - G_C (modo de la celda)
int F_Coordinador(int x, char e)
{
  if (e == 'e') return (x >= 1 && x <= 3) ? 4 : -1;    // fallo
  if (x == 0 && e == 's') return 1;                    // START
  if (x == 1 && e == 'o') return 2;                    // robot listo -> MARCHA
  if (x == 2 && strchr("mnjbgf", e) != NULL) return 2; // en MARCHA se permiten órdenes
  if (x == 2 && e == 'x') return 3;                    // STOP
  if (x == 3 && e == 's') return 2;                    // reanudar
  if (x == 4 && e == 's') return 1;                    // rearme
  return -1;
}

// Rutina: F_Transicion - llama a la función de transición del autómata k
int F_Transicion(int k, int x, char e)
{
  switch (k) {
    case A_:  return F_Alimentador(x, e);
    case R_:  return F_Robot(x, e);
    case I1_: return F_Puesto(x, e, 0);
    case I2_: return F_Puesto(x, e, 1);
    case P_:  return F_Pallet(x, e);
    case L_:  return F_Lotes(x, e);
    default:  return F_Coordinador(x, e);
  }
}

//==============================================================================
// BUS DE EVENTOS (composición síncrona)
//==============================================================================

// Rutina: Habilitado - true si TODOS los autómatas que tienen 'e' lo admiten
bool Habilitado(char e)
{
  if ((e == 'm' || e == 'n') && Estado[L_] == 2) return false;   // objetivo cumplido: no se cargan más piezas
  for (int k = 0; k < N_AUT; k++)
    if (strchr(ALFABETO[k], e) != NULL && F_Transicion(k, Estado[k], e) < 0)
      return false;
  return true;
}

// Rutina: Encolar - añade un evento (y su dato) a la cola de pendientes
void Encolar(char e, char dato)
{
  if (ColaN >= TAM_COLA) {
    Serial.println(F("!! Cola de eventos llena"));
    return;
  }
  int pos = (ColaIni + ColaN) % TAM_COLA;
  ColaEv[pos] = e;
  ColaDato[pos] = dato;
  ColaN++;
}

// Rutina: Procesar_Cola - aplica los eventos de uno en uno; cuando no queda
// ninguno, mira las condiciones (d) y la política (órdenes del robot)
void Procesar_Cola()
{
  for (int vueltas = 0; vueltas < 20; vueltas++) {
    if (ColaN == 0) {
      Condiciones();
      if (ColaN == 0) return;
    }
    char e = ColaEv[ColaIni], d = ColaDato[ColaIni];
    ColaIni = (ColaIni + 1) % TAM_COLA;
    ColaN--;
    Emitir(e, d);
  }
}

// Rutina: Emitir - composición síncrona de un evento:
//   1) transita en todos los autómatas que lo tienen en su alfabeto
//   2) lo envía al periférico si es una entrada suya
//   3) usa sus datos (contadores, órdenes al robot)
//   4) ejecuta las acciones de los estados en los que se entra (Moore)
void Emitir(char e, char dato)
{
  int Ant[N_AUT];
  bool Aceptado = false;
  for (int k = 0; k < N_AUT; k++) {
    Ant[k] = Estado[k];
    if (e == 0 || strchr(ALFABETO[k], e) == NULL) continue;
    int y = F_Transicion(k, Estado[k], e);
    if (y < 0) {
      Serial.print(F("   (evento '")); Serial.print(e);
      Serial.print(F("' ignorado en ")); Serial.print(LETRA[k]); Serial.print(Estado[k]);
      Serial.println(F(")"));
      continue;
    }
    Estado[k] = y;
    Aceptado = true;
  }
  if (!Aceptado) return;
  Muestra_Transicion(e, dato, Ant);
  if (strchr("imnqajbgf", e) != NULL) Enviar_Periferico(e);
  Datos_Evento(e, dato);
  for (int k = 0; k < N_AUT; k++) {
    if (Estado[k] != Ant[k]) {
      T_Entrada[k] = millis();
      TimeoutDado = false;
      Acciones_Entrada(k);
    }
  }
}

// Rutina: Datos_Evento - lo que significa cada evento para los contadores y
// las órdenes que hay que dar al robot
void Datos_Evento(char e, char dato)
{
  int k = (strchr("mqyzjb", e) != NULL) ? 0 : 1;      // puesto al que se refiere
  switch (e) {
    case 'm': case 'n':
      NumPiezas++;
      Pieza[k] = NumPiezas;
      T0Pieza[k] = millis();
      Resultado[k] = ' ';
      Causa[k] = '-';
      Serial.print(F("   Pieza ")); Serial.print(NumPiezas);
      Serial.print(F(": plataforma -> INSP")); Serial.println(k + 1);
      break;
    case 'y': case 'z': case 'k': case 'v':
      Resultado[k] = (e == 'y' || e == 'k') ? 'V' : 'X';
      Causa[k] = (Resultado[k] == 'V') ? '-' : ((dato == 'C') ? 'C' : 'M');
      if (NResultados < 2) Resultados[NResultados++] = k;
      Serial.print(F("   INSP")); Serial.print(k + 1); Serial.print(F(": pieza ")); Serial.print(Pieza[k]);
      if (Resultado[k] == 'V') Serial.println(F(" VALIDA"));
      else Serial.println(Causa[k] == 'M' ? F(" RECHAZADA (METAL)") : F(" RECHAZADA (CALIDAD)"));
      break;
    case 'j': case 'b': case 'g': case 'f':
      for (int i = 0; i < NResultados; i++)            // quita el puesto de la lista de resultados
        if (Resultados[i] == k) {
          for (int j = i; j < NResultados - 1; j++) Resultados[j] = Resultados[j + 1];
          NResultados--;
          break;
        }
      EnMano = k;
      HuecoDestino = Estado[P_];                       // P0 -> PAL1, P1 -> PAL2, P2 -> PAL3
      break;
    case 't':
      Empacadas++;
      Registrar(HuecoDestino == 0 ? "PAL1" : (HuecoDestino == 1 ? "PAL2" : "PAL3"));
      break;
    case 'u':
      Descartadas++;
      if (EnMano >= 0 && Causa[EnMano] == 'C') DescCalidad++; else DescMetal++;
      Registrar("CUBO");
      break;
    case 'i':
      NResultados = 0;                                 // los puestos se vacían
      EnMano = -1;
      break;
    case 'e':
      CausaFallo = dato;
      break;
  }
  if (strchr("imnjbgf", e) != NULL) {                  // es una orden para el robot
    OrdenEnCurso = e;
    OrdenEscrita = false;
    OrdenAceptada = false;
    AvisoOrdenDado = false;
  }
}

// Rutina: Acciones_Entrada - salidas de los estados (máquinas de Moore)
void Acciones_Entrada(int k)
{
  int x = Estado[k];
  if (k == C_) {
    if (x == 1) {                                      // C1 INICIANDO
      Serial.println(F(">> INICIANDO: calibrando el robot y vaciando INSP1 / INSP2"));
      digitalWrite(Pin_Aviso_Pallet, LOW);
      Enviar_Prob(PROB_FALLO_CALIDAD);
      Encolar('i', '-');
    } else if (x == 2) {                               // C2 MARCHA
      Serial.println(F(">> MARCHA: ponga piezas en la plataforma"));
    } else if (x == 3) {                               // C3 PARADA
      Serial.println(F(">> PARADA: el robot acaba lo que tenga. Escriba S para seguir."));
      Informe();
    } else if (x == 4) {                               // C4 FALLO
      Serial.print(F(">> FALLO ("));
      if (CausaFallo == 'R') Serial.print(F("robot"));
      else if (CausaFallo == 'I') Serial.print(F("periferico sin respuesta"));
      else if (CausaFallo == 'T') Serial.print(F("tiempo maximo superado"));
      else Serial.print(CausaFallo);
      Serial.println(F("). Retire las piezas de la pinza, INSP1 e INSP2 y escriba S para rearmar."));
      Serial.print(F("   Si relanzais el programa del robot: python robot_ned2_io.py --hueco "));
      Serial.println(Estado[P_] <= 2 ? Estado[P_] + 1 : 1);
    }
  } else if (k == P_) {
    if (x == 0) {                                      // P0: pallet vacío nuevo (c)
      digitalWrite(Pin_Aviso_Pallet, HIGH);            // el robot lo dice por voz
      Serial.println(F(">> Pallet nuevo colocado: se sigue empacando (aviso al robot por D8 -> AI1)"));
    } else if (x == 1) {                               // primera pieza en el pallet nuevo
      digitalWrite(Pin_Aviso_Pallet, LOW);
    } else if (x == 3) {                               // P3 EVACUANDO
      Pallets++;
      Evacuando = true;
      T_Fin_Evacuacion = millis() + T_EVACUAR;
      Serial.print(F(">> PALLET ")); Serial.print(Pallets);
      Serial.println(F(" COMPLETO: la cinta lo saca (12 s)"));
      Informe();
    } else if (x == 4 && Estado[L_] != 2) {            // P4 SIN_PALLET (si aún no hay 2 pallets)
      Serial.println(F(">> Ponga un pallet VACIO entre los topes de la cinta y escriba C"));
    }
  } else if (k == L_ && x == 2) {                      // L2 OBJETIVO
    Serial.print(F(">> OBJETIVO CUMPLIDO: 2 pallets. Piezas descartadas: "));
    Serial.println(Descartadas);
    Serial.println(F(">> MISION TERMINADA: ya no se cargan mas piezas. Escriba X para parar y E para ver el informe."));
  }
}

// Rutina: Condiciones - eventos que se generan cuando no hay nada pendiente
void Condiciones()
{
  if (Estado[A_] == 0 && Leer_Sensor()) {              // d: plataforma VACIA y sensor activo
    Encolar('d', '-');
    return;
  }
  if (Estado[C_] == 2 && Estado[R_] == 2 && OrdenEnCurso == 0 && EstRobot == ROB_DISPONIBLE) {
    char o = Politica();
    if (o != 0) Encolar(o, '-');
  }
}

// Rutina: Politica - elige la orden del robot entre las HABILITADAS
char Politica()
{
  for (int i = 0; i < NResultados; i++) {              // 1) el resultado más antiguo
    int k = Resultados[i];
    char e;
    if (Resultado[k] == 'V') e = (k == 0) ? 'j' : 'g';
    else                     e = (k == 0) ? 'b' : 'f';
    if (Habilitado(e)) return e;                       // (j / g necesitan hueco en el pallet)
  }
  if (Habilitado('m')) return 'm';                     // 2) cargar INSP1
  if (Habilitado('n')) return 'n';                     // 3) cargar INSP2
  return 0;
}

//==============================================================================
// CAPTURA DE EVENTOS
//==============================================================================

// Rutina: Captura_Operador - Monitor Serie (S X C E T B ?) y pulsadores opcionales
void Captura_Operador()
{
  char c = 0;
  if (Serial.available() > 0) {
    c = Serial.read();
    if (c >= 'a' && c <= 'z') c = c - 'a' + 'A';       // acepta minúsculas
  }
  char p = Captura_Pulsadores();                       // 'S', 'X', 'C' o 0
  if (c == 0) c = p;
  if (c == 'B') {
    T_Fin_Prueba_Pulsadores = millis() + T_PRUEBA_PULSADORES;
    Serial.println(F("PRUEBA DE PULSADORES (15 s): pulsad START (D5), STOP (D6) y PALLET (D7)."));
    Serial.println(F("   Cada pulsacion debe dar 2 lineas (pulsar y soltar). Durante la prueba no actuan."));
    return;
  }
  if (c == 'S' || c == 'X') {
    char e = (c == 'S') ? 's' : 'x';
    if (F_Coordinador(Estado[C_], e) >= 0) Encolar(e, '-');
    else Serial.println(F("   (no se admite ahora)"));
  } else if (c == 'C') {
    if (Estado[P_] == 4) Encolar('c', '-');
    else Serial.println(F("   PALLET: solo cuando la cinta ya ha sacado el pallet lleno"));
  } else if (c == 'E') {
    Muestra_Estado();
    Informe();
  } else if (c == 'T') {
    if (Estado[C_] == 0) Prueba_Cables();
    else Serial.println(F("   La prueba de cables solo se hace en REPOSO (recien encendido)"));
  } else if (c == '?' || c == 'H') {
    Ayuda();
  }
}

// Rutina: Inicia_Pulsadores - INPUT_PULLUP y lectura del nivel de REPOSO de cada pulsador.
// Con resistencia a +5 V (o sin resistencia) el reposo es HIGH y pulsar da LOW;
// con resistencia a GND y el pulsador a +5 V el reposo es LOW y pulsar da HIGH.
void Inicia_Pulsadores()
{
  for (int i = 0; i < 3; i++) pinMode(Pin_Pulsador[i], INPUT_PULLUP);
  delay(20);                                           // que se carguen las entradas
  Serial.print(F("Pulsadores (reposo):"));
  for (int i = 0; i < 3; i++) {
    Reposo_Pulsador[i] = digitalRead(Pin_Pulsador[i]);
    Estable_Pulsador[i] = Reposo_Pulsador[i];
    Serial.print(F(" D")); Serial.print(Pin_Pulsador[i]);
    Serial.print(Reposo_Pulsador[i] == HIGH ? F("=HIGH") : F("=LOW"));
  }
  Serial.println(F("   (B = probarlos)"));
}

// Rutina: Captura_Pulsadores - cada 30 ms; una pulsación es pasar del nivel de
// REPOSO al contrario con dos lecturas iguales (antirrebote). Devuelve la letra.
char Captura_Pulsadores()
{
  static unsigned long T_Ult = 0;
  static int Lectura_Ant[3] = {-1, -1, -1};
  if (millis() - T_Ult < T_ANTIRREBOTE) return 0;
  T_Ult = millis();
  bool Prueba = (long)(T_Fin_Prueba_Pulsadores - millis()) > 0;
  char Letra = 0;
  for (int i = 0; i < 3; i++) {
    int L = digitalRead(Pin_Pulsador[i]);
    if (L == Lectura_Ant[i] && L != Estable_Pulsador[i]) {      // cambio estable
      Estable_Pulsador[i] = L;
      bool Pulsado = (L != Reposo_Pulsador[i]);
      if (Prueba) {
        Serial.print(F("   D")); Serial.print(Pin_Pulsador[i]);
        Serial.print(i == 0 ? F(" START ") : (i == 1 ? F(" STOP  ") : F(" PALLET")));
        Serial.print(L == HIGH ? F(" -> HIGH") : F(" -> LOW "));
        Serial.println(Pulsado ? F("  PULSADO") : F("  suelto"));
      } else if (Pulsado && Letra == 0) {
        Letra = Letra_Pulsador[i];
      }
    }
    Lectura_Ant[i] = L;
  }
  if (!Prueba && T_Fin_Prueba_Pulsadores != 0) {
    T_Fin_Prueba_Pulsadores = 0;
    Serial.println(F("   Fin de la prueba de pulsadores. Si un pulsador no ha dado lineas, mirad docs/CABLEADO.md"));
  }
  return Letra;
}

// Rutina: Captura_Robot - lee DO2 DO1 (estable 150 ms) y sigue el protocolo de órdenes
void Captura_Robot()
{
  if (OrdenEnCurso != 0 && !OrdenEscrita && EstRobot != ROB_OCUPADO) {
    Escribir_Orden(Codigo_Orden(OrdenEnCurso));        // la orden se escribe con el robot quieto
    OrdenEscrita = true;
    T_Orden = millis();
  }
  static int Candidato = -1;                         // estado nuevo que aún no lleva T_ESTABLE_ROBOT ms
  static unsigned long T_Candidato = 0;
  int E = Leer_Estado_Robot();
  if (E == EstRobot) {
    Candidato = -1;
    if (OrdenEscrita && !OrdenAceptada && !AvisoOrdenDado && millis() - T_Orden > T_AVISO_ORDEN) {
      AvisoOrdenDado = true;
      Serial.println(F("   ?? El robot no acepta la orden: esta en marcha robot_ned2_io.py? (cables DI/DO y GND)"));
    }
    return;
  }
  if (E != Candidato) {                              // el robot cambia DO2 y DO1 uno tras otro:
    Candidato = E;                                   // se ignoran los estados de paso de unos ms
    T_Candidato = millis();
    return;
  }
  if (millis() - T_Candidato < (E == ROB_INICIANDO ? T_ESTABLE_INICIANDO : T_ESTABLE_ROBOT)) return;
  Candidato = -1;
  int Anterior = EstRobot;
  EstRobot = E;
  Serial.print(F("   Robot: "));
  if (E == ROB_INICIANDO) Serial.println(F("00 INICIANDO"));
  else if (E == ROB_DISPONIBLE) Serial.println(F("01 DISPONIBLE"));
  else if (E == ROB_OCUPADO) Serial.println(F("10 OCUPADO"));
  else Serial.println(F("11 ERROR"));
  if (E == ROB_OCUPADO && OrdenEscrita && !OrdenAceptada) {
    OrdenAceptada = true;                              // el robot la tiene: se retira (000)
    Escribir_Orden(0);
  } else if (E == ROB_DISPONIBLE && OrdenAceptada) {   // fin de la orden
    char o = OrdenEnCurso;
    OrdenEnCurso = 0;
    OrdenEscrita = OrdenAceptada = false;
    if (o == 'i') Encolar('o', '-');
    else if (o == 'm') { Encolar('p', '-'); Encolar('q', '-'); }
    else if (o == 'n') { Encolar('p', '-'); Encolar('a', '-'); }
    else if (o == 'j' || o == 'g') Encolar('t', '-');
    else if (o == 'b' || o == 'f') Encolar('u', '-');
  } else if (E == ROB_ERROR) {
    Escribir_Orden(0);
    OrdenEnCurso = 0;
    OrdenEscrita = OrdenAceptada = false;
    Encolar('e', 'R');
  } else if (E == ROB_INICIANDO && Anterior != ROB_INICIANDO && Estado[C_] >= 2 && Estado[C_] <= 3) {
    Serial.println(F("   !! El programa del robot se ha parado"));
    Encolar('e', 'R');
  }
}

// Rutina: Captura_Periferico - cada 100 ms pide 2 bytes al periférico
void Captura_Periferico()
{
  if (millis() - T_Ultimo_Sondeo < T_SONDEO) return;
  T_Ultimo_Sondeo = millis();
  Wire.requestFrom(Dir_Periferico, (uint8_t)2);
  if (Wire.available() >= 2) {
    char ev = Wire.read();
    char causa = Wire.read();
    FallosPeriferico = 0;
    if (ev == 'y' || ev == 'z' || ev == 'k' || ev == 'v') Encolar(ev, causa);
  } else {
    while (Wire.available()) Wire.read();
    FallosPeriferico++;
    if (FallosPeriferico == 30) {                       // 3 s sin respuesta
      Serial.println(F("   !! El periferico no responde por I2C (A4, A5, GND)"));
      if (Estado[C_] >= 1 && Estado[C_] <= 3) Encolar('e', 'I');
    }
  }
}

// Rutina: Captura_Tiempos - fin de la cinta (w) y watchdog (e)
void Captura_Tiempos()
{
  unsigned long Ahora = millis();
  if (Evacuando && (long)(Ahora - T_Fin_Evacuacion) >= 0) {
    Evacuando = false;
    Encolar('w', '-');
  }
  if (Estado[C_] < 1 || Estado[C_] > 3 || TimeoutDado) return;
  int r = Estado[R_];
  bool Excedido = false;
  if (r == 1 && Ahora - T_Entrada[R_] > T_MAX_CALIBRAR) Excedido = true;
  if (r >= 3 && r <= 10 && Ahora - T_Entrada[R_] > T_MAX_MOVIMIENTO) Excedido = true;
  if (Estado[I1_] == 2 && Ahora - T_Entrada[I1_] > T_MAX_MEDIDA) Excedido = true;
  if (Estado[I2_] == 2 && Ahora - T_Entrada[I2_] > T_MAX_MEDIDA) Excedido = true;
  if (Excedido) {
    TimeoutDado = true;
    Encolar('e', 'T');
  }
}

//==============================================================================
// ENTRADAS Y SALIDAS
//==============================================================================

// Rutina: Leer_Estado_Robot - DO2 DO1 -> 0..3. Dos lecturas iguales (P04E02)
int Leer_Estado_Robot()
{
  int L1, L2;
  do {
    L1 = digitalRead(Pin_Rob_Bit1) * 2 + digitalRead(Pin_Rob_Bit0);
    delay(5);
    L2 = digitalRead(Pin_Rob_Bit1) * 2 + digitalRead(Pin_Rob_Bit0);
  } while (L1 != L2);
  return L1;
}

// Rutina: Leer_Sensor - true si hay pieza en la plataforma
bool Leer_Sensor()
{
  int v = digitalRead(Pin_Sensor);
  return SENSOR_ACTIVO_BAJO ? (v == LOW) : (v == HIGH);
}

// Rutina: Escribir_Orden - número de 3 bits en DI3 DI2 DI1
void Escribir_Orden(int c)
{
  digitalWrite(Pin_Ord_Bit2, (c & 4) ? HIGH : LOW);
  digitalWrite(Pin_Ord_Bit1, (c & 2) ? HIGH : LOW);
  digitalWrite(Pin_Ord_Bit0, (c & 1) ? HIGH : LOW);
}

// Rutina: Codigo_Orden - letra de la orden -> código de 3 bits
int Codigo_Orden(char e)
{
  switch (e) {
    case 'm': return 1;  case 'n': return 2;  case 'j': return 3;
    case 'b': return 4;  case 'g': return 5;  case 'f': return 6;
    case 'i': return 7;
  }
  return 0;
}

// Rutina: Enviar_Periferico - 1 byte con el evento por I2C
void Enviar_Periferico(char e)
{
  Wire.beginTransmission(Dir_Periferico);
  Wire.write(e);
  if (Wire.endTransmission() != 0) Serial.println(F("   !! Error I2C al enviar al periferico"));
}

// Rutina: Enviar_Prob - % de fallos aleatorios de calidad al periférico
void Enviar_Prob(int p)
{
  Wire.beginTransmission(Dir_Periferico);
  Wire.write('P');
  Wire.write((byte)p);
  Wire.endTransmission();
}

//==============================================================================
// MONITOR SERIE
//==============================================================================

// Rutina: Muestra_Transicion - "[ 12.3 s] m | A1->A2 R2->R3 I0->I1 C2->C2"
void Muestra_Transicion(char e, char dato, int* Ant)
{
  Serial.print(F("["));
  Serial.print(millis() / 1000.0, 1);
  Serial.print(F(" s] "));
  Serial.print(e);
  if (dato != '-' && dato != 0) { Serial.print(','); Serial.print(dato); }
  Serial.print(F(" |"));
  for (int k = 0; k < N_AUT; k++) {
    if (strchr(ALFABETO[k], e) == NULL) continue;
    Serial.print(' ');
    Serial.print(LETRA[k]); Serial.print(Ant[k]);
    Serial.print(F("->"));
    Serial.print(LETRA[k]); Serial.print(Estado[k]);
  }
  Serial.println();
}

// Rutina: Muestra_Estado - estado de todos los autómatas en una línea
void Muestra_Estado()
{
  Serial.print(F("ESTADO:"));
  for (int k = 0; k < N_AUT; k++) {
    Serial.print(' ');
    Serial.print(LETRA[k]);
    Serial.print(Estado[k]);
  }
  Serial.print(F(" | robot "));
  Serial.print(EstRobot);
  Serial.println(Leer_Sensor() ? F(" | IR plataforma: PIEZA") : F(" | IR plataforma: vacia"));
}

// Rutina: Registrar - una línea por pieza terminada
void Registrar(const char* Destino)
{
  if (EnMano < 0) return;
  unsigned long t = millis() - T0Pieza[EnMano];
  T_Total_Ciclos += t;
  Serial.print(F("   PIEZA ")); Serial.print(Pieza[EnMano]);
  Serial.print(F(" | INSP")); Serial.print(EnMano + 1);
  Serial.print(Resultado[EnMano] == 'V' ? F(" | OK") : (Causa[EnMano] == 'C' ? F(" | NOK CALIDAD") : F(" | NOK METAL")));
  Serial.print(F(" | ")); Serial.print(Destino);
  Serial.print(F(" | ")); Serial.print(t / 1000.0, 1); Serial.println(F(" s"));
  EnMano = -1;
}

// Rutina: Informe - resumen de producción
void Informe()
{
  int Total = Empacadas + Descartadas;
  Serial.println(F("------------------------------------------------"));
  Serial.print(F(" Pallets completados : ")); Serial.print(Pallets); Serial.println(F(" / 2"));
  Serial.print(F(" Piezas inspeccionadas: ")); Serial.print(Total);
  Serial.print(F("   empacadas: ")); Serial.println(Empacadas);
  Serial.print(F(" DESCARTADAS: ")); Serial.print(Descartadas);
  Serial.print(F("  (metal ")); Serial.print(DescMetal);
  Serial.print(F(", calidad ")); Serial.print(DescCalidad); Serial.println(F(")"));
  if (Total > 0) {
    Serial.print(F(" Tiempo medio por pieza: "));
    Serial.print(T_Total_Ciclos / 1000.0 / Total, 1); Serial.println(F(" s"));
  }
  Serial.println(F("------------------------------------------------"));
}

// Rutina: Ayuda - órdenes del operador
void Ayuda()
{
  Serial.println(F("Ordenes: S = START/reanudar/rearmar   X = STOP   C = pallet colocado   E = estado"));
  Serial.println(F("         T = prueba de cables al Ned2 (solo en REPOSO)   B = prueba de pulsadores"));
}

// Rutina: Vigilar_Sensor - escribe "IR plataforma: PIEZA / vacia" cada vez que cambia
void Vigilar_Sensor()
{
  static int Ant = -1;
  int Hay = Leer_Sensor() ? 1 : 0;
  if (Hay != Ant) {
    Ant = Hay;
    Serial.println(Hay ? F("   IR plataforma: PIEZA") : F("   IR plataforma: vacia"));
  }
}

// Rutina: Prueba_Cables - pone DI1, DI2, DI3 y AI1 del Ned2 en HIGH de uno en
// uno (3 s cada uno) para verlo en Niryo Studio o con probar_io_ned2.py
void Prueba_Cables()
{
  const int Codigos[3] = {1, 2, 4};
  const int Pines[3] = {Pin_Ord_Bit0, Pin_Ord_Bit1, Pin_Ord_Bit2};
  Serial.println(F("PRUEBA DE CABLES Supervisor -> Ned2 (mirad DIGITAL INPUT en Niryo Studio)"));
  for (int i = 0; i < 3; i++) {
    Escribir_Orden(Codigos[i]);
    Serial.print(F("   pin D")); Serial.print(Pines[i]);
    Serial.print(F(" -> DI")); Serial.print(i + 1);
    Serial.println(F(" en HIGH durante 3 s (los otros en LOW)"));
    delay(3000);
  }
  Escribir_Orden(0);
  digitalWrite(Pin_Aviso_Pallet, HIGH);
  Serial.println(F("   pin D8 -> AI1 en HIGH (5 V) durante 3 s (aviso de pallet nuevo)"));
  delay(3000);
  digitalWrite(Pin_Aviso_Pallet, LOW);
  Serial.println(F("   Fin de la prueba: DI1, DI2, DI3 y AI1 en LOW"));
}
