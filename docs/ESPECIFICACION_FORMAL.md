# Celda OCEANIX · Especificación formal, comunicaciones y rutinas

Generado por `generar_documentacion.py`. Los diagramas de estados, los ficheros JFLAP y la clasificación DFA/Moore están en `jflap/DIAGRAMAS_DE_ESTADOS.md`.

## 1. Arquitectura: qué autómata se ejecuta en cada sitio

| Autómata | Proceso (rúbrica) | Se ejecuta en | Programa |
|---|---|---|---|
| G_A | Alimentador (plataforma + sensor IR) | PC | supervisor.py |
| G_I1 | Puesto INSP1: metales (>= 7 s) + calidad aleatoria | Arduino 1 | arduino/inspeccion/inspeccion.ino |
| G_I2 | Puesto INSP2: metales (>= 7 s) + calidad aleatoria | Arduino 1 | arduino/inspeccion/inspeccion.ino |
| G_P | Pallet (capacidad 3) sobre la cinta de salida | PC (motor de la cinta a través del Ned2) | supervisor.py |
| G_R | Robot Ned2 | PC, proceso aparte | nodo_ned2.py + robot_ned2.py |
| G_L | Lotes (objetivo 2 pallets) | PC | supervisor.py |
| G_C | Coordinador = modo de la celda (marcha / parada / fallo) | PC | supervisor.py |
| baliza | Señales luminosas / sonoras y pulsadores | Arduino 2 | arduino/panel/panel.ino |

**Sincronización:** `supervisor.py` aplica cada evento a todos los autómatas que lo tienen en su alfabeto (composición síncrona) y reenvía al Arduino 1 y al robot los eventos que son entradas suyas.

**Control supervisor:** las órdenes del robot (`m n j b g f`) son eventos controlables. Una orden solo es posible si todos los autómatas que la tienen en su alfabeto la admiten (por ejemplo, `j` exige pieza válida en INSP1, robot libre, celda en marcha y hueco en el pallet). Entre las posibles, `_politica()` elige: 1) sacar el resultado más antiguo (pallet o cubo), 2) cargar INSP1, 3) cargar INSP2. Así las dos inspecciones trabajan en paralelo y el robot nunca espera al sensor IR si tiene una pieza que recoger.

## 2. Autómatas G = (X, E, f, x0, Xm)

### G_A · ALIMENTADOR (plataforma + sensor IR)

X = {A0, A1, A2} · E = {d, i, m, n, p} · x0 = A0 · Xm = {A0}

![](../jflap/diagramas/estados_1_alimentador.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| A0 | VACIA | No hay pieza en la plataforma | — |
| A1 | CON_PIEZA | Hay una pieza esperando al robot | — |
| A2 | RECOGIENDO | El robot va a por la pieza (orden m o n) | — |

| Origen | Evento | Destino |
|---|---|---|
| A0 | d (PIEZA_DETECTADA) | A1 |
| A1 | m (MOVER_PLAT_INSP1) | A2 |
| A1 | n (MOVER_PLAT_INSP2) | A2 |
| A2 | p (COGIDA_PLAT) | A0 |
| A0 | i (INICIAR) | A0 |
| A1 | i (INICIAR) | A1 |
| A2 | i (INICIAR) | A0 |

### G_R · ROBOT NED2

X = {R0, R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11} · E = {i, o, e, m, n, j, b, g, f, p, q, a, t, u} · x0 = R0 · Xm = {R2}

![](../jflap/diagramas/estados_2_robot.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| R0 | SIN_CALIBRAR | Robot encendido, sin calibrar | anillo blanco |
| R1 | CALIBRANDO | Calibrando y yendo a ESPERA | anillo ámbar |
| R2 | LIBRE | Pinza vacía en ESPERA, esperando orden | anillo verde |
| R3 | COGIENDO_PLAT_1 | Pick en la plataforma (destino INSP1) | pick PLAT · anillo azul |
| R4 | DEJANDO_INSP1 | Place en INSP1 y vuelta a ESPERA | place INSP1 · anillo azul |
| R5 | COGIENDO_PLAT_2 | Pick en la plataforma (destino INSP2) | pick PLAT · anillo azul |
| R6 | DEJANDO_INSP2 | Place en INSP2 y vuelta a ESPERA | place INSP2 · anillo azul |
| R7 | INSP1_A_PALLET | Pick en INSP1 y place en el hueco libre del pallet | pick INSP1 + place PALk · anillo azul |
| R8 | INSP1_A_DESC | Pick en INSP1 y soltar en el cubo | pick INSP1 + place DESC · anillo azul |
| R9 | INSP2_A_PALLET | Pick en INSP2 y place en el hueco libre del pallet | pick INSP2 + place PALk · anillo azul |
| R10 | INSP2_A_DESC | Pick en INSP2 y soltar en el cubo | pick INSP2 + place DESC · anillo azul |
| R11 | FALLO | Error de movimiento; espera rearme | anillo rojo |

| Origen | Evento | Destino |
|---|---|---|
| R0 | i (INICIAR) | R1 |
| R1 | o (ROBOT_OK) | R2 |
| R2 | i (INICIAR) | R1 |
| R2 | m (MOVER_PLAT_INSP1) | R3 |
| R3 | p (COGIDA_PLAT) | R4 |
| R4 | q (DEJADA_INSP1) | R2 |
| R2 | n (MOVER_PLAT_INSP2) | R5 |
| R5 | p (COGIDA_PLAT) | R6 |
| R6 | a (DEJADA_INSP2) | R2 |
| R2 | j (MOVER_INSP1_PALLET) | R7 |
| R7 | t (DEJADA_PALLET) | R2 |
| R2 | b (MOVER_INSP1_DESC) | R8 |
| R8 | u (DEJADA_DESC) | R2 |
| R2 | g (MOVER_INSP2_PALLET) | R9 |
| R9 | t (DEJADA_PALLET) | R2 |
| R2 | f (MOVER_INSP2_DESC) | R10 |
| R10 | u (DEJADA_DESC) | R2 |
| R1 | e (ERROR) | R11 |
| R3 | e (ERROR) | R11 |
| R4 | e (ERROR) | R11 |
| R5 | e (ERROR) | R11 |
| R6 | e (ERROR) | R11 |
| R7 | e (ERROR) | R11 |
| R8 | e (ERROR) | R11 |
| R9 | e (ERROR) | R11 |
| R10 | e (ERROR) | R11 |
| R11 | i (INICIAR) | R1 |

### G_I1 · PUESTO DE INSPECCIÓN 1 (metales >= 7 s + calidad aleatoria)

X = {I0, I1, I2, I3, I4} · E = {i, m, j, b, q, y, z} · x0 = I0 · Xm = {I0}

![](../jflap/diagramas/estados_3_inspeccion1.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| I0 | LIBRE | INSP1 vacío | LEDs OFF |
| I1 | RESERVADO | El robot trae una pieza de la plataforma | LED azul 1 parpadea |
| I2 | MIDIENDO | Pieza en INSP1: detector >= 7 s y sorteo de calidad | LED azul 1 |
| I3 | VALIDA | Sin metal y calidad OK; espera al robot | LED verde 1 |
| I4 | RECHAZADA | Con metal o fallo de calidad; espera al robot | LED rojo 1 + pitido |

| Origen | Evento | Destino |
|---|---|---|
| I0 | m (MOVER_PLAT_INSP1) | I1 |
| I1 | q (DEJADA_INSP1) | I2 |
| I2 | y (INSP1_VALIDA) | I3 |
| I2 | z (INSP1_RECHAZO) | I4 |
| I3 | j (MOVER_INSP1_PALLET) | I0 |
| I4 | b (MOVER_INSP1_DESC) | I0 |
| I0 | i (INICIAR) | I0 |
| I1 | i (INICIAR) | I0 |
| I2 | i (INICIAR) | I0 |
| I3 | i (INICIAR) | I0 |
| I4 | i (INICIAR) | I0 |

### G_I2 · PUESTO DE INSPECCIÓN 2 (metales >= 7 s + calidad aleatoria)

X = {Q0, Q1, Q2, Q3, Q4} · E = {i, n, g, f, a, k, v} · x0 = Q0 · Xm = {Q0}

![](../jflap/diagramas/estados_4_inspeccion2.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| Q0 | LIBRE | INSP2 vacío | LEDs OFF |
| Q1 | RESERVADO | El robot trae una pieza de la plataforma | LED azul 2 parpadea |
| Q2 | MIDIENDO | Pieza en INSP2: detector >= 7 s y sorteo de calidad | LED azul 2 |
| Q3 | VALIDA | Sin metal y calidad OK; espera al robot | LED verde 2 |
| Q4 | RECHAZADA | Con metal o fallo de calidad; espera al robot | LED rojo 2 + pitido |

| Origen | Evento | Destino |
|---|---|---|
| Q0 | n (MOVER_PLAT_INSP2) | Q1 |
| Q1 | a (DEJADA_INSP2) | Q2 |
| Q2 | k (INSP2_VALIDA) | Q3 |
| Q2 | v (INSP2_RECHAZO) | Q4 |
| Q3 | g (MOVER_INSP2_PALLET) | Q0 |
| Q4 | f (MOVER_INSP2_DESC) | Q0 |
| Q0 | i (INICIAR) | Q0 |
| Q1 | i (INICIAR) | Q0 |
| Q2 | i (INICIAR) | Q0 |
| Q3 | i (INICIAR) | Q0 |
| Q4 | i (INICIAR) | Q0 |

### G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

X = {P0, P1, P2, P3, P4} · E = {c, j, g, t, w} · x0 = P0 · Xm = {P0}

![](../jflap/diagramas/estados_5_pallet.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| P0 | VACIO | 0/3 piezas: admite j / g | — |
| P1 | UNO | 1/3 piezas: admite j / g | — |
| P2 | DOS | 2/3 piezas: admite j / g | — |
| P3 | EVACUANDO | 3/3: la cinta saca el pallet lleno durante 12 s | cinta ON · baliza PALLET |
| P4 | SIN_PALLET | Se espera a que el operador ponga un pallet vacío | cinta OFF · baliza PALLET + pitido |

| Origen | Evento | Destino |
|---|---|---|
| P0 | j (MOVER_INSP1_PALLET) | P0 |
| P0 | g (MOVER_INSP2_PALLET) | P0 |
| P1 | j (MOVER_INSP1_PALLET) | P1 |
| P1 | g (MOVER_INSP2_PALLET) | P1 |
| P2 | j (MOVER_INSP1_PALLET) | P2 |
| P2 | g (MOVER_INSP2_PALLET) | P2 |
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

### G_C · COORDINADOR (modo de la celda)

X = {C0, C1, C2, C3, C4} · E = {s, x, o, e, m, n, j, b, g, f} · x0 = C0 · Xm = {C2, C3}

![](../jflap/diagramas/estados_7_coordinador.png)

| Estado | Nombre | Significado | Salidas |
|---|---|---|---|
| C0 | REPOSO | Celda apagada, se espera START | baliza OFF |
| C1 | INICIANDO | Calibrando el robot y vaciando los puestos | orden i · ámbar intermitente |
| C2 | MARCHA | Se admiten las órdenes m n j b g f | verde (o PALLET) |
| C3 | PARADA | STOP: no se dan órdenes nuevas | rojo fijo |
| C4 | FALLO | Fallo; se espera rearme con START | rojo intermitente + zumbador |

| Origen | Evento | Destino |
|---|---|---|
| C0 | s (START) | C1 |
| C1 | o (ROBOT_OK) | C2 |
| C2 | m (MOVER_PLAT_INSP1) | C2 |
| C2 | n (MOVER_PLAT_INSP2) | C2 |
| C2 | j (MOVER_INSP1_PALLET) | C2 |
| C2 | b (MOVER_INSP1_DESC) | C2 |
| C2 | g (MOVER_INSP2_PALLET) | C2 |
| C2 | f (MOVER_INSP2_DESC) | C2 |
| C2 | x (STOP) | C3 |
| C3 | s (START) | C2 |
| C4 | s (START) | C1 |
| C1 | e (ERROR) | C4 |
| C2 | e (ERROR) | C4 |
| C3 | e (ERROR) | C4 |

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
| PC→ROB | `n` | Llevar la pieza de la plataforma a INSP2 |
| ROB→PC | `p` | Cogida en la plataforma |
| ROB→PC | `q` / `a` | Dejada en INSP1 / INSP2 y robot en ESPERA |
| PC→ROB | `j,PALk` / `g,PALk` | Llevar la pieza válida de INSP1 / INSP2 al hueco k del pallet |
| PC→ROB | `b` / `f` | Llevar la pieza rechazada de INSP1 / INSP2 al cubo |
| ROB→PC | `t,PALk` | Dejada en el pallet |
| ROB→PC | `u` | Soltada en el cubo |
| ROB→PC | `e,<código>` | Error: MOVIMIENTO, CALIBRACION, ESTADO_INCORRECTO... |
| PC→ROB | `CINTA,ON` / `CINTA,OFF` | Cinta de salida: sacar el pallet lleno (12 s) |
| ROB→PC | `d,1` / `d,0` | Sensor de la plataforma, solo si está conectado al Ned2 |
| PC→ROB | `?` | Identificación → `ID,ROBOT,<estado>` |

### 3.2 Supervisor ↔ Inspección (Arduino 1, USB 115200)

| Sentido | Mensaje | Significado |
|---|---|---|
| PC→INS | `m` / `n` | El robot trae una pieza a INSP1 / INSP2 (puesto RESERVADO, LED azul parpadea) |
| PC→INS | `q` / `a` | Pieza dejada en INSP1 / INSP2: empieza la medida (mínimo 7 s con el robot lejos) |
| INS→PC | `y` / `k` | INSP1 / INSP2: pieza válida (sin metal y calidad OK) |
| INS→PC | `z,<causa>` / `v,<causa>` | INSP1 / INSP2: pieza rechazada, causa METAL o CALIDAD |
| PC→INS | `j` `b` / `g` `f` | El robot se lleva la pieza de INSP1 / INSP2: el puesto vuelve a LIBRE |
| PC→INS | `p` `t` `u` | Avisos: el robot se acerca al detector (p, j, b, g, f) o se aleja (q, a, t, u) |
| PC→INS | `i` | Iniciar / rearme: los dos puestos vuelven a LIBRE |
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
| Celda | clase | Bus de eventos + autómatas del PC + política de órdenes + acciones de cada estado. |
| consola | rutina | Hilo de teclado. Hace de panel de pulsadores y, en simulación, pone piezas en la plataforma (1 sin metal, 2 con metal). |
| montar_simulacion | rutina | Crea la celda simulada en este proceso: mundo, nodo del robot con robot simulado y los dos Arduinos simulados. ciego=True: solo se simulan los Arduinos (robot real). |
| main | rutina | monta la celda (real, simulada o mixta) y arranca el bucle. |
| recibir_de | rutina | devuelve un callback que encola los mensajes de 'origen'. |
| robot_desconectado | rutina | perder el enlace con el robot es un fallo 'e'. |
| bucle | rutina | Saca mensajes de la cola, los convierte en eventos y vigila los tiempos máximos (watchdog). |
| _recibir | rutina | Interpreta un mensaje de un nodo: d,0\|1 -> valor del sensor de la plataforma (nivel) s / x -> START / STOP: solo si el coordinador los admite c -> PALLET: solo cuando la cinta ya ha sacado el lleno letra -> evento del alfabeto |
| emitir | rutina | Encola un evento y procesa todos los pendientes (incluidos los que generen las acciones, las condiciones y la política) de uno en uno, para que cada evento sea atómico. |
| habilitado | rutina | True si TODOS los autómatas con 'e' en su alfabeto lo admiten. |
| _procesar | rutina | Composición síncrona de un evento: 1) transita en todos los autómatas que lo tienen 2) lo reenvía a los nodos remotos que lo usan 3) usa los datos del evento (contadores, resultados) 4) ejecuta las salidas de los estados en los que se entra |
| _condiciones | rutina | Eventos que genera el PC cuando no queda nada pendiente: d : plataforma VACIA y sensor IR activo (nivel) orden del robot elegida por la política (si hay alguna) |
| _politica | rutina | Elige la orden del robot entre las HABILITADAS en la composición (robot libre, celda en MARCHA, puesto y pallet en el estado adecuado): 1) sacar el resultado más antiguo: pallet (j/g) si es válida y hay hueco; cubo (b/f) si es rechazada 2) cargar INSP1 (m) y, si está ocupado, INSP2 (n) |
| _datos_evento | rutina | usa los datos y el significado de algunos eventos. |
| _enviar | rutina | orden auxiliar a un nodo (si está conectado). |
| _luz | rutina | ordena el modo de la baliza al Arduino del panel. |
| _vigilar | rutina | Temporizadores del PC: - fin de la evacuación del pallet (12 s) -> evento w - watchdog: calibración, movimiento del robot o medida de un puesto que duran más de config.TIMEOUTS -> evento e |
| _actualizar_luz | rutina | Modo de la baliza según el coordinador y el pallet: FALLO > PARO > OFF/ESPERA > PALLET (cinta sacando el pallet o falta pallet) > MARCHA. Solo se envía si cambia. |
| _coordinador_C1 | rutina | calibrar el robot y vaciar los puestos (orden i). |
| _coordinador_C2 | rutina | el supervisor da órdenes en cuanto el robot queda libre. |
| _coordinador_C3 | rutina | no se dan órdenes nuevas (el robot acaba la que tenga). |
| _coordinador_C4 | rutina | se espera rearme con START. |
| _pallet_P3 | rutina | P3 EVACUANDO: pallet lleno; la cinta lo saca durante T_EVACUAR_PALLET s. |
| _pallet_P4 | rutina | P4 SIN_PALLET: cinta parada; el operador pone un pallet vacío y pulsa PALLET. |
| _registrar | rutina | anota cada pieza terminada en produccion.csv. |
| estado_celda | rutina | una línea con el estado de todos los autómatas. |
| informe | rutina | Resumen del lote: pallets, empacados, DESCARTADOS (y causa), tiempo medio por pieza y productividad. |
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
| _fases | rutina | Descompone una orden en fases (acción, lugar, evento al terminar, datos del evento) según la tabla ORDENES. Las fases con evento son transiciones de G_R. |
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
| _puesto | rutina | autómata de un puesto de inspección (INSP1 o INSP2). |
| alfabeto | rutina | eventos que usa el autómata A (en el orden de EVENTOS). |
| crear | rutina | Instancia el autómata 'nombre' (alimentador, robot, inspeccion1, inspeccion2, pallet, lotes, coordinador) como objeto Automata. |

### simulacion.py

| Rutina | Tipo | Descripción |
|---|---|---|
| MundoSimulado | clase | Estado físico de la celda. El operador deja piezas en una bandeja (cola) y, en cuanto la plataforma está libre, pone la siguiente. El pallet vive sobre la cinta: si la cinta funciona con el pallet lleno, el pallet sale y el hueco queda vacío. |
| RobotSimulado | clase | Robot + cinta simulados (misma interfaz que RobotNed2Real). fallar_en = 'PLAT' (p. ej.) provoca un error al coger/dejar allí. |
| ArduinoInspeccionSim | clase | Réplica de inspeccion.ino: dos puestos (G_I1 y G_I2) que miden el detector durante t_insp s de tiempo "limpio" y sortean el fallo de calidad. Misma lógica que el Arduino: - con el robot cerca del detector (de p a q/a y de j/b/g/f a t/u) los puestos no cuentan tiempo ni muestras - detector_unico=True: un solo detector para los dos puestos; la señal se atribuye a la pieza más nueva y, si el otro puesto tiene una pieza con metal, se espera ciego=True: sin mundo; el metal de cada pieza lo dice el teclado. |
| ArduinoPanelSim | clase | Réplica de panel.ino: pulsadores (s, x, c), baliza (LUZ), zumbador (PITIDO) y sensor de la plataforma (d,1 / d,0). |
| cargar | rutina | el operador deja una pieza (en la plataforma si está libre). |
| sensor | rutina | True si hay pieza en la plataforma. |
| coger | rutina | el robot retira la pieza de PLAT, INSP1 o INSP2. |
| dejar | rutina | el robot deja la pieza en INSP1, INSP2, PALk o DESC. |
| cinta | rutina | si arranca con el pallet lleno, el pallet sale de la celda. |
| poner_pallet | rutina | el operador pone un pallet vacío entre los topes. |
| enviar | rutina | el PC escribe una línea en el Arduino simulado. |
| _metal_en | rutina | lo que lee el detector del puesto k (o el único detector). |
| _orden | rutina | eventos y órdenes auxiliares que llegan del PC. |
| _medir | rutina | un paso de muestreo del puesto k (misma lógica que MedirPuesto del .ino). |
| _bucle | rutina | equivalente a loop(): órdenes, muestreo y resultados. |
| enviar | rutina | órdenes del PC para el panel. |
| pulsar | rutina | pulsador del panel ('s', 'x' o 'c'). |
| cargar | rutina | el operador pone una pieza en la plataforma. |

### ensenar_posiciones.py

| Rutina | Tipo | Descripción |
|---|---|---|
| cargar | rutina | lee posiciones.json si existe. |
| guardar | rutina | escribe posiciones.json (una línea por lugar). |
| ensenar | rutina | Para cada lugar pide colocar el brazo a mano y guarda la pose. |
| alcanzable | rutina | Pregunta al Ned2 (cinemática inversa) si puede llegar a la pose SIN moverse. Devuelve (True, "") o (False, motivo). |
| probar | rutina | Para cada lugar comprueba si la pose y la pose 5 cm por encima son alcanzables. Si lo son (y no es solo_comprobar), mueve el robot 5 cm por ENCIMA. Si un movimiento falla, lo indica y sigue con el siguiente lugar en vez de abortar. |
| main | rutina | conecta con el Ned2 y ejecuta la opción elegida. |

### consola_serie.py

| Rutina | Tipo | Descripción |
|---|---|---|
| main | rutina | abre el puerto indicado y envía lo que se teclea. |

### arduino/inspeccion/inspeccion.ino

| Rutina | Tipo | Descripción |
|---|---|---|
| Enviar | función | Manda una línea (un evento) al PC. |
| LeerMetal | función | Lectura instantánea del detector que ve el puesto k. |
| Ocupado | función | True si en el puesto k hay una pieza (midiendo o con resultado). |
| Leds | función | Enciende los tres LEDs del puesto k (azul, verde, rojo). |
| MedirPuesto | función | Un paso de muestreo del puesto k (cada PERIODO_MUESTREO ms). Solo cuenta tiempo y muestras con el robot lejos. Con un solo detector y los dos puestos ocupados: T_SOLO_MIN, su resultado de metal queda congelado (así no hay bloqueos: la más antigua siempre termina) |
| LanzarAccionesEstado | función | Salidas al entrar en cada estado del puesto k. |
| TransicionEstado | función | Función de transición del puesto k (jflap/3_inspeccion1.jff y jflap/4_inspeccion2.jff). Al acabar la medida decide metal y, si no hay metal, sortea el fallo aleatorio de calidad. |
| LeerOrden | función | Lee del puerto serie. Devuelve la letra del evento recibido (o 0) y atiende las órdenes auxiliares "?" y "PROB,n". |
| AvisoRobot | función | Actualiza RobotCerca con los avisos del PC (p j b g f = cerca; q a t u = lejos, con T_ASENTAR ms de margen). |
| setup | función | Inicialización: pines, semilla aleatoria y los dos puestos en LIBRE. |
| loop | función | Bucle: lee eventos, muestrea el detector, transita los dos puestos y lanza salidas. |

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

