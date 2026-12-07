# Celda OCEANIX · Especificación formal, comunicaciones y rutinas

Generado por `generar_documentacion.py`. Los diagramas de estados, los ficheros JFLAP y la clasificación DFA/Moore están en `jflap/DIAGRAMAS_DE_ESTADOS.md`.

## 1. Arquitectura: qué autómata se ejecuta en cada sitio

| Autómata | Proceso (rúbrica) | Se ejecuta en | Programa |
|---|---|---|---|
| G_A | Alimentador (plataforma + sensor IR) | PC | supervisor.py |
| G_I1 | Inspección 1: detector de metales (>= 7 s) | Arduino 1 | arduino/inspeccion/inspeccion.ino |
| G_I2 | Inspección 2: control aleatorio de calidad | Arduino 1 | arduino/inspeccion/inspeccion.ino |
| G_P | Pallet (capacidad 3) sobre la cinta de salida | PC (motor de la cinta a través del Ned2) | supervisor.py |
| G_R | Robot Ned2 | PC, proceso aparte | nodo_ned2.py + robot_ned2.py |
| G_L | Lotes (objetivo 2 pallets) | PC | supervisor.py |
| G_C | Coordinador = sincronización de la celda | PC | supervisor.py |
| baliza | Señales luminosas / sonoras y pulsadores | Arduino 2 | arduino/panel/panel.ino |

**Sincronización:** `supervisor.py` aplica cada evento a todos los autómatas que lo tienen en su alfabeto (composición síncrona) y reenvía al Arduino 1 y al robot los eventos que son entradas suyas. Las salidas de los estados (Moore) generan las órdenes.

## 2. Autómatas G = (X, E, f, x0, Xm)

### G_A · ALIMENTADOR (plataforma + sensor IR)

X = {A0, A1} · E = {d, p} · x0 = A0 · Xm = {A0}

![](../jflap/diagramas/estados_1_alimentador.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| A0 | VACIA | No hay pieza en la plataforma | — |
| A1 | CON_PIEZA | Hay una pieza esperando al robot | — |

| Origen | Evento | Destino |
|---|---|---|
| A0 | d (PIEZA_DETECTADA) | A1 |
| A1 | p (COGIDA_PLAT) | A0 |

### G_R · ROBOT NED2

X = {R0, R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12} · E = {i, o, e, m, n, b, j, f, p, q, r, a, g, t, u} · x0 = R0 · Xm = {R2}

![](../jflap/diagramas/estados_2_robot.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| R0 | SIN_CALIBRAR | Robot encendido, sin calibrar | anillo blanco |
| R1 | CALIBRANDO | Calibrando y yendo a ESPERA | anillo ámbar |
| R2 | EN_ESPERA | Pinza vacía y libre, esperando orden | anillo verde |
| R3 | COGIENDO_PLAT | Pick en la plataforma | anillo azul |
| R4 | DEJANDO_INSP1 | Place en INSP1 y vuelta a ESPERA | anillo azul |
| R5 | COGIENDO_INSP1_OK | Pick en INSP1 (destino INSP2) | anillo azul |
| R6 | DEJANDO_INSP2 | Place en INSP2 y vuelta a ESPERA | anillo azul |
| R7 | COGIENDO_INSP1_NOK | Pick en INSP1 (destino descarte) | anillo azul |
| R8 | COGIENDO_INSP2_OK | Pick en INSP2 (destino pallet) | anillo azul |
| R9 | DEJANDO_PALLET | Place en el hueco libre del pallet | anillo azul |
| R10 | COGIENDO_INSP2_NOK | Pick en INSP2 (destino descarte) | anillo azul |
| R11 | DEJANDO_DESC | Soltar encima del cubo de descarte | anillo azul |
| R12 | FALLO | Error de movimiento; espera rearme | anillo rojo |

| Origen | Evento | Destino |
|---|---|---|
| R0 | i (INICIAR_ROBOT) | R1 |
| R1 | o (ROBOT_OK) | R2 |
| R2 | i (INICIAR_ROBOT) | R1 |
| R2 | m (MOVER_PLAT_INSP1) | R3 |
| R3 | p (COGIDA_PLAT) | R4 |
| R4 | q (DEJADA_INSP1) | R2 |
| R2 | n (MOVER_INSP1_INSP2) | R5 |
| R5 | r (COGIDA_INSP1) | R6 |
| R6 | a (DEJADA_INSP2) | R2 |
| R2 | b (MOVER_INSP1_DESC) | R7 |
| R7 | r (COGIDA_INSP1) | R11 |
| R2 | j (MOVER_INSP2_PALLET) | R8 |
| R8 | g (COGIDA_INSP2) | R9 |
| R9 | t (DEJADA_PALLET) | R2 |
| R2 | f (MOVER_INSP2_DESC) | R10 |
| R10 | g (COGIDA_INSP2) | R11 |
| R11 | u (DEJADA_DESC) | R2 |
| R1 | e (ERROR) | R12 |
| R3 | e (ERROR) | R12 |
| R4 | e (ERROR) | R12 |
| R5 | e (ERROR) | R12 |
| R6 | e (ERROR) | R12 |
| R7 | e (ERROR) | R12 |
| R8 | e (ERROR) | R12 |
| R9 | e (ERROR) | R12 |
| R10 | e (ERROR) | R12 |
| R11 | e (ERROR) | R12 |
| R12 | i (INICIAR_ROBOT) | R1 |

### G_I1 · INSPECCIÓN 1: DETECTOR DE METALES (>= 7 s)

X = {I0, I1, I2, I3} · E = {s, q, r, y, z} · x0 = I0 · Xm = {I0}

![](../jflap/diagramas/estados_3_inspeccion_metal.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| I0 | LIBRE | INSP1 vacía | LEDs OFF |
| I1 | MIDIENDO | Pieza en INSP1: muestreo del detector durante >= 7 s | LED azul 1 |
| I2 | SIN_METAL | Resultado: sin metal; espera a que el robot la recoja | LED verde 1 |
| I3 | CON_METAL | Resultado: con metal; espera a que el robot la recoja | LED rojo 1 + pitido |

| Origen | Evento | Destino |
|---|---|---|
| I0 | q (DEJADA_INSP1) | I1 |
| I1 | y (SIN_METAL) | I2 |
| I1 | z (CON_METAL) | I3 |
| I2 | r (COGIDA_INSP1) | I0 |
| I3 | r (COGIDA_INSP1) | I0 |
| I0 | s (START) | I0 |
| I1 | s (START) | I0 |
| I2 | s (START) | I0 |
| I3 | s (START) | I0 |

### G_I2 · INSPECCIÓN 2: CONTROL ALEATORIO DE CALIDAD

X = {Q0, Q1, Q2, Q3} · E = {s, a, g, k, v} · x0 = Q0 · Xm = {Q0}

![](../jflap/diagramas/estados_4_inspeccion_calidad.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| Q0 | LIBRE | INSP2 vacía | LEDs OFF |
| Q1 | COMPROBANDO | Pieza en INSP2: sorteo del fallo de calidad (T_CALIDAD) | LED azul 2 |
| Q2 | CALIDAD_OK | Supera el control; espera a que el robot la recoja | LED verde 2 |
| Q3 | CALIDAD_NOK | No supera el control; espera a que el robot la recoja | LED rojo 2 + pitido |

| Origen | Evento | Destino |
|---|---|---|
| Q0 | a (DEJADA_INSP2) | Q1 |
| Q1 | k (CALIDAD_OK) | Q2 |
| Q1 | v (CALIDAD_NOK) | Q3 |
| Q2 | g (COGIDA_INSP2) | Q0 |
| Q3 | g (COGIDA_INSP2) | Q0 |
| Q0 | s (START) | Q0 |
| Q1 | s (START) | Q0 |
| Q2 | s (START) | Q0 |
| Q3 | s (START) | Q0 |

### G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

X = {P0, P1, P2, P3, P4} · E = {c, t, w} · x0 = P0 · Xm = {P0}

![](../jflap/diagramas/estados_5_pallet.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| P0 | VACIO | 0/3 piezas | — |
| P1 | UNO | 1/3 piezas | — |
| P2 | DOS | 2/3 piezas | — |
| P3 | EVACUANDO | 3/3: la cinta saca el pallet lleno durante 12 s | cinta ON · baliza PALLET |
| P4 | SIN_PALLET | Se espera a que el operador ponga un pallet vacío | cinta OFF · baliza PALLET + pitido |

| Origen | Evento | Destino |
|---|---|---|
| P0 | t (DEJADA_PALLET) | P1 |
| P1 | t (DEJADA_PALLET) | P2 |
| P2 | t (DEJADA_PALLET) | P3 |
| P3 | w (PALLET_EVACUADO) | P4 |
| P4 | c (PALLET_COLOCADO) | P0 |

### G_L · LOTES (objetivo: 2 pallets)

X = {L0, L1, L2} · E = {w} · x0 = L0 · Xm = {L2}

![](../jflap/diagramas/estados_6_lotes.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| L0 | CERO | Ningún pallet completado | — |
| L1 | UNO | 1 pallet completado | — |
| L2 | OBJETIVO | 2 o más pallets: objetivo cumplido | mensaje OBJETIVO + descartados |

| Origen | Evento | Destino |
|---|---|---|
| L0 | w (PALLET_EVACUADO) | L1 |
| L1 | w (PALLET_EVACUADO) | L2 |
| L2 | w (PALLET_EVACUADO) | L2 |

### G_C · COORDINADOR (sincronización de la celda)

X = {C0, C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12} · E = {s, x, h, o, e, q, a, t, u, y, z, k, v, l} · x0 = C0 · Xm = {C2, C11}

![](../jflap/diagramas/estados_7_coordinador.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| C0 | REPOSO | Celda apagada, se espera START | baliza OFF |
| C1 | INICIANDO | Calibrando el robot | orden i · ámbar intermitente |
| C2 | ESPERA_PIEZA | Se espera una pieza en la plataforma | verde |
| C3 | PLAT_A_INSP1 | El robot lleva la pieza a INSP1 | orden m |
| C4 | INSPECCION_METAL | INSP1 mide metales (>= 7 s) | — |
| C5 | INSP1_A_DESC | Pieza con metal al descarte | orden b · pitido |
| C6 | INSP1_A_INSP2 | Pieza sin metal a INSP2 | orden n |
| C7 | CONTROL_CALIDAD | INSP2 comprueba la calidad | — |
| C8 | ESPERA_PALLET | Pieza conforme: se espera hueco en el pallet | — |
| C9 | INSP2_A_PALLET | Pieza conforme al hueco libre del pallet | orden j,PALk |
| C10 | INSP2_A_DESC | Pieza con fallo de calidad al descarte | orden f · pitido |
| C11 | PARADA | Parada ordenada (STOP) | rojo fijo |
| C12 | FALLO | Fallo; se espera rearme con START | rojo intermitente + zumbador |

| Origen | Evento | Destino |
|---|---|---|
| C0 | s (START) | C1 |
| C1 | o (ROBOT_OK) | C2 |
| C2 | h (HAY_PIEZA) | C3 |
| C2 | x (STOP) | C11 |
| C3 | q (DEJADA_INSP1) | C4 |
| C4 | y (SIN_METAL) | C6 |
| C4 | z (CON_METAL) | C5 |
| C5 | u (DEJADA_DESC) | C2 |
| C6 | a (DEJADA_INSP2) | C7 |
| C7 | k (CALIDAD_OK) | C8 |
| C7 | v (CALIDAD_NOK) | C10 |
| C8 | l (HAY_HUECO) | C9 |
| C9 | t (DEJADA_PALLET) | C2 |
| C10 | u (DEJADA_DESC) | C2 |
| C11 | s (START) | C2 |
| C12 | s (START) | C1 |
| C1 | e (ERROR) | C12 |
| C2 | e (ERROR) | C12 |
| C3 | e (ERROR) | C12 |
| C4 | e (ERROR) | C12 |
| C5 | e (ERROR) | C12 |
| C6 | e (ERROR) | C12 |
| C7 | e (ERROR) | C12 |
| C8 | e (ERROR) | C12 |
| C9 | e (ERROR) | C12 |
| C10 | e (ERROR) | C12 |

## 3. Lenguaje de comunicación

Una línea ASCII por mensaje: `<código>[,<dato>...]\n`.

- Si el código es **una letra minúscula**, es un **evento** del alfabeto: la misma letra que en los autómatas y en JFLAP.
- Si es una **palabra en MAYÚSCULAS**, es una orden auxiliar.
- Las líneas que empiezan por `#` son de depuración.

### 3.1 Supervisor ↔ Robot Ned2 (TCP 127.0.0.1:5005, `nodo_ned2.py`)

| Sentido | Mensaje | Significado |
|---|---|---|
| PC→ROB | `i` | Calibrar, activar la cinta e ir a ESPERA |
| ROB→PC | `o` | Robot listo |
| PC→ROB | `m` | Llevar la pieza de la plataforma a INSP1 |
| ROB→PC | `p` | Cogida en la plataforma |
| ROB→PC | `q` | Dejada en INSP1 y robot en ESPERA |
| PC→ROB | `n` | Llevar la pieza sin metal de INSP1 a INSP2 |
| PC→ROB | `b` | Llevar la pieza con metal de INSP1 al descarte |
| ROB→PC | `r` | Cogida en INSP1 |
| ROB→PC | `a` | Dejada en INSP2 y robot en ESPERA |
| PC→ROB | `j,PALk` | Llevar la pieza conforme de INSP2 al hueco k del pallet |
| PC→ROB | `f` | Llevar la pieza con fallo de calidad de INSP2 al descarte |
| ROB→PC | `g` | Cogida en INSP2 |
| ROB→PC | `t,PALk` | Dejada en el pallet |
| ROB→PC | `u` | Soltada en el descarte |
| ROB→PC | `e,<código>` | Error: MOVIMIENTO, CALIBRACION, ESTADO_INCORRECTO... |
| PC→ROB | `CINTA,ON` / `CINTA,OFF` | Cinta de salida: sacar el pallet lleno (12 s) |
| ROB→PC | `d,1` / `d,0` | Sensor de la plataforma, solo si está conectado al Ned2 |
| PC→ROB | `?` | Identificación → `ID,ROBOT,<estado>` |

### 3.2 Supervisor ↔ Inspección (Arduino 1, USB 115200)

| Sentido | Mensaje | Significado |
|---|---|---|
| PC→INS | `q` | Hay pieza en INSP1: empieza la medida de metales (mínimo 7 s) |
| INS→PC | `y` / `z` | INSP1: sin metal / con metal |
| PC→INS | `r` | El robot ha retirado la pieza de INSP1 |
| PC→INS | `a` | Hay pieza en INSP2: empieza el control de calidad |
| INS→PC | `k` / `v` | INSP2: calidad OK / fallo aleatorio de calidad |
| PC→INS | `g` | El robot ha retirado la pieza de INSP2 |
| PC→INS | `s` | START / rearme: las dos posiciones vuelven a LIBRE |
| PC→INS | `PROB,<0..100>` | % de fallos aleatorios de calidad |
| PC→INS | `?` | Identificación → `ID,INSPECCION,<INSP1>/<INSP2>` |

### 3.3 Supervisor ↔ Panel (Arduino 2, USB 115200)

| Sentido | Mensaje | Significado |
|---|---|---|
| PAN→PC | `s` / `x` / `c` | Pulsadores START / STOP / PALLET cambiado |
| PAN→PC | `d,1` / `d,0` | Sensor de la plataforma (al cambiar y cada segundo) |
| PC→PAN | `LUZ,<modo>` | Baliza: OFF, ESPERA, MARCHA, PALLET, PARO, FALLO |
| PC→PAN | `PITIDO` | Pitido corto (pieza rechazada) |
| PC→PAN | `?` | Identificación → `ID,PANEL,<modo>` |

![](diagramas/comunicaciones.png)

![](diagramas/secuencia_ciclo.png)

## 4. Descripción de las rutinas (encabezados)

### supervisor.py

| Rutina | Tipo | Descripción |
|---|---|---|
| Celda | clase | Bus de eventos + autómatas del PC + acciones de cada estado. |
| consola | rutina | Hilo de teclado. Hace de panel de pulsadores y, en simulación, pone piezas en la plataforma (1 sin metal, 2 con metal). |
| montar_simulacion | rutina | Crea la celda simulada en este proceso: mundo, nodo del robot con robot simulado y los dos Arduinos simulados. ciego=True: solo se simulan los Arduinos (robot real). |
| main | rutina | monta la celda (real, simulada o mixta) y arranca el bucle. |
| recibir_de | rutina | devuelve un callback que encola los mensajes de 'origen'. |
| robot_desconectado | rutina | perder el enlace con el robot es un fallo 'e'. |
| bucle | rutina | Saca mensajes de la cola, los convierte en eventos y vigila los tiempos máximos (watchdog). |
| _recibir | rutina | Interpreta un mensaje de un nodo: d,0\|1 -> valor del sensor de la plataforma (nivel) x -> STOP: en C2 es evento; en mitad de ciclo se memoriza s -> START: solo si el coordinador lo admite (también reinicia la inspección) c -> PALLET: solo cuando la cinta ya ha sacado el lleno letra -> evento del alfabeto |
| emitir | rutina | Encola un evento y procesa todos los pendientes (incluidos los que generen las acciones y las condiciones) de uno en uno, para que cada evento sea atómico. |
| _procesar | rutina | Composición síncrona de un evento: 1) transita en todos los autómatas que lo tienen 2) lo reenvía al nodo remoto cuya entrada es 3) tras 't' calcula la condición k/l del pallet 4) ejecuta las salidas de los estados en los que se entra |
| _condiciones | rutina | Eventos que dependen de un NIVEL o del estado de otro autómata (se evalúan cuando no queda nada pendiente): d : plataforma VACIA y sensor IR activo x : STOP memorizado y coordinador en C2 (prioridad) h : coordinador en C2 y pieza en la plataforma l : coordinador en C8 y pallet con hueco (P0, P1 o P2) |
| _datos_evento | rutina | usa los datos y el significado de algunos eventos. |
| _enviar | rutina | orden auxiliar a un nodo (si está conectado). |
| _luz | rutina | ordena el modo de la baliza al Arduino del panel. |
| _plazo_estado | rutina | arma el watchdog del estado actual del coordinador. |
| _vigilar | rutina | Temporizadores del PC: - fin de la evacuación del pallet (12 s) -> evento w - tiempo máximo de cada estado del coordinador -> evento e |
| _actualizar_luz | rutina | Modo de la baliza según el coordinador y el pallet: FALLO > PARO > OFF/ESPERA > PALLET (cinta sacando el pallet o falta pallet) > MARCHA. Solo se envía si cambia. |
| _coordinador_C1 | rutina | calibrar el robot (la inspección se reinicia con s). |
| _coordinador_C2 | rutina | celda en marcha esperando pieza en la plataforma. |
| _coordinador_C3 | rutina | el robot lleva la pieza al detector de metales. |
| _coordinador_C4 | rutina | el Arduino mide >= 7 s (arranca solo con q). |
| _coordinador_C5 | rutina | pieza con metal al descarte. |
| _coordinador_C6 | rutina | pieza sin metal al control de calidad. |
| _coordinador_C7 | rutina | el Arduino sortea el fallo (arranca solo con a). |
| _coordinador_C8 | rutina | pieza conforme; si no hay hueco, se espera al operador. |
| _coordinador_C9 | rutina | al hueco libre siguiente (P0 -> PAL1, P1 -> PAL2...). |
| _coordinador_C10 | rutina | pieza con fallo de calidad al descarte. |
| _coordinador_C11 | rutina | parada ordenada. |
| _coordinador_C12 | rutina | se espera rearme con START. |
| _pallet_P3 | rutina | P3 EVACUANDO: pallet lleno; la cinta lo saca durante T_EVACUAR_PALLET s. |
| _pallet_P4 | rutina | P4 SIN_PALLET: cinta parada; el operador pone un pallet vacío y pulsa PALLET. |
| _registrar | rutina | anota cada pieza terminada en produccion.csv. |
| estado_celda | rutina | una línea con el estado de todos los autómatas. |
| informe | rutina | Resumen del lote: pallets, empacados, DESCARTADOS (y causa), tiempo medio de ciclo y productividad. |
| terminar | rutina | detiene el bucle principal. |

### nodo_ned2.py

| Rutina | Tipo | Descripción |
|---|---|---|
| NodoNed2 | clase | Puente coordinador <-> Ned2 gobernado por el autómata G_R. |
| main | rutina | arranca el nodo con el Ned2 real. |
| enviar | rutina | manda una línea al coordinador (si está conectado). |
| _evento | rutina | aplica el evento a G_R y lo comunica al coordinador. |
| atender | rutina | Interpreta un mensaje del coordinador. Las órdenes de movimiento solo se aceptan si G_R las admite en su estado actual (si no, responde e,ESTADO_INCORRECTO). |
| _atender_cinta_y_sensor | rutina | Aplica la última orden de la cinta y, si el sensor de la plataforma está en el Ned2, avisa de sus cambios (d,1 / d,0). Se llama entre fases de movimiento y cuando el robot está libre. |
| _fases | rutina | Descompone una orden en fases (acción, lugar, evento al terminar, datos del evento) según la tabla ORDENES. Cada fase es una transición de G_R. |
| _trabajador | rutina | Ejecuta las tareas fase a fase. Tras dejar en INSP1/2 o DESC sube a la pose ESPERA (config.IR_A_ESPERA_TRAS). Cualquier excepción del robot genera el evento 'e'. |
| servir | rutina | Conecta con el robot, arranca el trabajador y atiende al coordinador por TCP hasta que se pida detener. |
| _leer_cliente | rutina | lee líneas del socket y las pasa a atender(). |

### robot_ned2.py

| Rutina | Tipo | Descripción |
|---|---|---|
| cargar_posiciones | rutina | Lee las poses enseñadas (x, y, z en m; roll, pitch, yaw en rad). 'HOME' se acepta como sinónimo antiguo de 'ESPERA'. |
| RobotNed2Real | clase | Acceso al Ned2 real y a su cinta mediante pyniryo. |
| conectar | rutina | abre la conexión TCP (puerto 40001) con el Ned2. |
| _pose | rutina | PoseObject del lugar enseñado. |
| _mover | rutina | movimiento a una pose (API nueva 'move' o antigua 'move_pose'). |
| iniciar | rutina | Calibración automática, detección de la pinza, velocidad de trabajo, activación de la cinta (parada) e ir a ESPERA. |
| ir_espera | rutina | pose ESPERA enseñada (o la de reposo de fábrica). |
| coger | rutina | se sitúa encima, abre, baja, cierra la pinza y sube. |
| dejar | rutina | se sitúa encima, baja, abre la pinza y sube. |
| cinta | rutina | Arranca (True) o para (False) la cinta conectada al Ned2. |
| sensor_plataforma | rutina | lee el sensor IR de Niryo (puerto C = DI5). |
| luz | rutina | color fijo del anillo LED (si el firmware lo permite). |
| cerrar | rutina | para la cinta y cierra la conexión. |

### enlace_serie.py

| Rutina | Tipo | Descripción |
|---|---|---|
| detectar_arduinos | rutina | Abre cada puerto serie, envía "?" y lee la respuesta "ID,<nombre>,..." para saber qué Arduino hay en cada puerto. |
| EnlaceSerie | clase | Comunicación con un Arduino. Un hilo lee las líneas y las entrega a al_recibir(Mensaje); las de depuración ('#') se muestran en pantalla. |
| EnlaceRobot | clase | Cliente TCP del nodo del robot (nodo_ned2.py). Si se pierde la conexión llama a al_desconectar(). |
| abrir | rutina | abre el puerto, espera el reinicio de la placa y lanza el lector. |
| enviar | rutina | escribe una línea en el Arduino. |
| _lector | rutina | hilo que lee y decodifica las líneas del Arduino. |
| cerrar | rutina | detiene el lector y cierra el puerto. |
| abrir | rutina | conecta con el nodo (reintenta 1 vez por segundo). |
| enviar | rutina | manda una línea al nodo del robot. |
| _lector | rutina | hilo que lee líneas del socket. |
| cerrar | rutina | cierra el socket (desbloquea el lector). |

### protocolo.py

| Rutina | Tipo | Descripción |
|---|---|---|
| Mensaje | clase | Mensaje decodificado: código (letra de evento o palabra) y lista de datos. |
| codificar | rutina | Construye la línea a enviar: "codigo,dato1,dato2\n". |
| decodificar | rutina | Convierte una línea recibida en Mensaje. |
| es_evento | rutina | True si el código es una letra minúscula (evento). |

### automata.py

| Rutina | Tipo | Descripción |
|---|---|---|
| Automata | clase | Autómata determinista con acciones de entrada a estado y registro (traza) de todas las transiciones en CSV. |
| validar | rutina | Comprueba la coherencia del modelo formal (estados y eventos declarados, x0 y Xm contenidos en X, todos los estados alcanzables desde x0). |
| habilitados | rutina | Devuelve los eventos activos Γ(x) en el estado indicado. |
| acepta | rutina | True si f(estado_actual, evento) está definida. |
| salidas | rutina | texto de las salidas (Moore) del estado. |
| nombre_estado | rutina | texto 'Sx NOMBRE' del estado (actual por defecto). |
| en_marcado | rutina | True si el estado actual pertenece a Xm. |
| transitar | rutina | Aplica f(x, e) SIN ejecutar la acción de entrada (la ejecuta quien llama, cuando todos los autómatas que comparten el evento ya han transitado). |
| entrar | rutina | ejecuta la acción de entrada (salidas Moore) del estado. |
| disparar | rutina | Aplica la función de transición f(x, e). Si la transición existe, cambia de estado, la registra en la traza y ejecuta la acción de entrada del nuevo estado. |
| reiniciar | rutina | vuelve al estado inicial x0 sin ejecutar acciones. |
| cerrar | rutina | cierra el fichero de traza. |

### modelos.py

| Rutina | Tipo | Descripción |
|---|---|---|
| alfabeto | rutina | eventos que usa el autómata A (en el orden de EVENTOS). |
| crear | rutina | Instancia el autómata 'nombre' (alimentador, robot, inspeccion_metal, inspeccion_calidad, pallet, lotes, coordinador) como objeto Automata. |

### simulacion.py

| Rutina | Tipo | Descripción |
|---|---|---|
| MundoSimulado | clase | Estado físico de la celda. El operador deja piezas en una bandeja (cola) y, en cuanto la plataforma está libre, pone la siguiente. El pallet vive sobre la cinta: si la cinta funciona con el pallet lleno, el pallet sale y el hueco queda vacío. |
| RobotSimulado | clase | Robot + cinta simulados (misma interfaz que RobotNed2Real). fallar_en = 'PLAT' (p. ej.) provoca un error al coger/dejar allí. |
| ArduinoInspeccionSim | clase | Réplica de inspeccion.ino con sus dos autómatas: G_I1 metales (q -> >= 7 s -> y / z) y G_I2 calidad (a -> sorteo -> k / v). ciego=True: sin mundo; el metal lo dice el teclado. |
| ArduinoPanelSim | clase | Réplica de panel.ino: pulsadores (s, x, c), baliza (LUZ), zumbador (PITIDO) y sensor de la plataforma (d,1 / d,0). |
| cargar | rutina | el operador deja una pieza (en la plataforma si está libre). |
| sensor | rutina | True si hay pieza en la plataforma. |
| coger | rutina | el robot retira la pieza de PLAT, INSP1 o INSP2. |
| dejar | rutina | el robot deja la pieza en INSP1, INSP2, PALk o DESC. |
| cinta | rutina | si arranca con el pallet lleno, el pallet sale de la celda. |
| poner_pallet | rutina | el operador pone un pallet vacío entre los topes. |
| enviar | rutina | el PC escribe una línea en el Arduino simulado. |
| _bucle | rutina | equivalente a loop(): órdenes, temporizadores y resultados. |
| enviar | rutina | órdenes del PC para el panel. |
| pulsar | rutina | pulsador del panel ('s', 'x' o 'c'). |
| cargar | rutina | el operador pone una pieza en la plataforma. |

### ensenar_posiciones.py

| Rutina | Tipo | Descripción |
|---|---|---|
| cargar | rutina | lee posiciones.json si existe. |
| guardar | rutina | escribe posiciones.json (una línea por lugar). |
| ensenar | rutina | Para cada lugar pide colocar el brazo a mano y guarda la pose. |
| probar | rutina | Recorre las poses guardadas a 5 cm por ENCIMA de cada una para comprobarlas sin chocar. |
| main | rutina | conecta con el Ned2 y ejecuta la opción elegida. |

### consola_serie.py

| Rutina | Tipo | Descripción |
|---|---|---|
| main | rutina | abre el puerto indicado y envía lo que se teclea. |

### arduino/inspeccion/inspeccion.ino

| Rutina | Tipo | Descripción |
|---|---|---|
| Enviar | función | Manda una línea (un evento) al PC. |
| LeerMetal | función | Lectura instantánea del detector de metales. |
| Leds | función | Enciende los tres LEDs de una posición (azul, verde, rojo). |
| LanzarAccionesMetal | función | Salidas al entrar en cada estado de INSP1. |
| TransicionMetal | función | Función de transición de INSP1 (jflap/3_inspeccion_metal.jff). |
| LanzarAccionesCalidad | función | Salidas al entrar en cada estado de INSP2. |
| TransicionCalidad | función | Función de transición de INSP2 (jflap/4_inspeccion_calidad.jff). |
| LeerOrden | función | Lee del puerto serie. Devuelve la letra del evento recibido (o 0) y atiende las órdenes auxiliares "?" y "PROB,n". |
| setup | función | Inicialización: pines, semilla aleatoria y las dos posiciones en LIBRE. |
| loop | función | Bucle: lee eventos, muestrea el detector, transita los dos autómatas y lanza salidas. |

### arduino/panel/panel.ino

| Rutina | Tipo | Descripción |
|---|---|---|
| Activa | función | true si la entrada i está activa (pulsado / pieza presente). |
| EnviarSensor | función | Envía al PC el valor del sensor de la plataforma (d,1 / d,0). |
| LeerEntradas | función | Antirrebote de pulsadores y sensor. Envía s / x / c al pulsar y d,1 / d,0 cuando cambia el sensor de la plataforma. |
| Luces | función | Enciende/apaga los tres LEDs de la baliza. |
| LanzarAccionesEstado | función | Salidas al entrar en cada modo de la baliza (los parpadeos van en Parpadeos()). |
| TransicionEstado | función | Función de transición: el PC ordena el modo de la baliza |
| LeerOrden | función | Lee una línea del PC. Devuelve el modo si es "LUZ,<modo>"; atiende "PITIDO" y "?". |
| Parpadeos | función | Salidas que dependen del tiempo dentro de cada estado. |
| setup | función | Inicialización: pines, lectura inicial de entradas y baliza OFF. |
| loop | función | Bucle: entradas, orden del PC, transición de la baliza y parpadeos. |

