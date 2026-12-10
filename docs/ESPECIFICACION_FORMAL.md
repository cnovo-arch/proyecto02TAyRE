# Celda OCEANIX · Especificación formal, comunicaciones y rutinas

Generado por `generar_documentacion.py`. Los diagramas de estados, los ficheros JFLAP y la clasificación DFA/Moore están en `jflap/DIAGRAMAS_DE_ESTADOS.md`.

## 1. Arquitectura: qué autómata se ejecuta en cada sitio

Es la arquitectura Supervisor / Periférico de las prácticas 3 y 4: el **Arduino SUPERVISOR** es el maestro I2C y da las órdenes; el **Arduino PERIFÉRICO** hace la inspección; el **Ned2** recibe órdenes por cables (DI/DO) y su programa Python se ejecuta en el PC.

| Autómata | Proceso (rúbrica) | Se ejecuta en | Programa |
|---|---|---|---|
| G_A | Alimentador (plataforma + sensor IR) | Arduino SUPERVISOR | arduino/supervisor/supervisor.ino |
| G_I1 | Puesto INSP1: metales (>= 7 s) + calidad aleatoria | Arduino PERIFÉRICO (copia en el Supervisor) | arduino/periferico/periferico.ino |
| G_I2 | Puesto INSP2: metales (>= 7 s) + calidad aleatoria | Arduino PERIFÉRICO (copia en el Supervisor) | arduino/periferico/periferico.ino |
| G_P | Pallet (3 huecos) sobre la cinta de salida | Arduino SUPERVISOR (la cinta la mueve el Ned2) | supervisor.ino + robot_ned2_io.py |
| G_R | Robot Ned2 | PC (pyniryo) (copia en el Supervisor) | robot_ned2_io.py + robot_ned2.py |
| G_L | Lotes (objetivo 2 pallets) | Arduino SUPERVISOR | supervisor.ino |
| G_C | Coordinador = modo de la celda (marcha / parada / fallo) | Arduino SUPERVISOR | supervisor.ino |

**Sincronización:** `Emitir()` del Supervisor aplica cada evento a todos los autómatas que lo tienen en su alfabeto (composición síncrona). Las copias de G_R, G_I1 y G_I2 se mantienen al día con lo que informan el robot (DO) y el periférico (I2C), y los eventos que son entradas del periférico se le envían por I2C.

**Control supervisor:** las órdenes del robot (`m n j b g f`) son eventos controlables. Una orden solo es posible si todos los autómatas que la tienen en su alfabeto la admiten (`Habilitado()`); por ejemplo, `j` exige pieza válida en INSP1, robot libre, celda en marcha y hueco en el pallet. Entre las posibles, `Politica()` elige: 1) sacar el resultado más antiguo, 2) cargar INSP1, 3) cargar INSP2.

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

### 3.1 Supervisor ↔ Ned2 (cables DI/DO, comunicación paralela como en P04E02)

| Bits | Sentido | Significado |
|---|---|---|
| DI3 DI2 DI1 = 000 | SUP→NED | Sin orden |
| 001 / 010 | SUP→NED | m: plataforma → INSP1 / n: plataforma → INSP2 |
| 011 / 100 | SUP→NED | j: INSP1 → hueco libre del pallet / b: INSP1 → cubo |
| 101 / 110 | SUP→NED | g: INSP2 → hueco libre del pallet / f: INSP2 → cubo |
| 111 | SUP→NED | i: calibrar / rearmar e ir a ESPERA |
| DO2 DO1 = 00 | NED→SUP | INICIANDO (solo admite 111) |
| 01 | NED→SUP | DISPONIBLE (admite órdenes) |
| 10 | NED→SUP | OCUPADO (ejecutando) |
| 11 | NED→SUP | ERROR (solo admite 111) |
| DO3 | NED→SUP | Copia del sensor IR de Niryo (solo si se usa ese sensor) |

**Protocolo:** con el robot DISPONIBLE el Supervisor pone la orden; el robot la lee dos veces (50 ms) y pasa a OCUPADO; el Supervisor la retira (000); el robot termina, comprueba que ve 000 y vuelve a DISPONIBLE. El Supervisor convierte el fin de cada orden en sus eventos: `i`→`o`, `m`→`p q`, `n`→`p a`, `j`/`g`→`t`, `b`/`f`→`u`; y ERROR en `e`.

### 3.2 Supervisor ↔ Periférico (I2C, dirección 8, como en P03E04 / P04E01)

| Sentido | Mensaje | Significado |
|---|---|---|
| SUP→PER | 1 byte `m` / `n` | El robot trae una pieza a INSP1 / INSP2 (RESERVADO) |
| SUP→PER | 1 byte `q` / `a` | Pieza dejada: empiezan los 7 s de medida |
| SUP→PER | 1 byte `j` `b` / `g` `f` | El robot se lleva la pieza de INSP1 / INSP2: el puesto queda LIBRE |
| SUP→PER | 1 byte `i` | Iniciar / rearme: los dos puestos LIBRES |
| SUP→PER | 2 bytes `P`, n | % de fallos aleatorios de calidad |
| SUP←PER | requestFrom(8, 2) cada 100 ms | `y` / `k`: válida · `z` / `v` + causa `M` (metal) o `C` (calidad) · `0` nada nuevo |

### 3.3 Operador → Supervisor (Monitor Serie, 9600 baudios)

| Tecla | Evento | Cuándo se admite |
|---|---|---|
| S | s START | C0 (marcha), C3 (reanudar), C4 (rearme) |
| X | x STOP | C2 |
| C | c PALLET colocado | P4 (la cinta ya ha sacado el pallet lleno) |
| E | — | Muestra el estado y el informe |
| T | — | C0: prueba de los cables al Ned2 |
| B | — | Prueba de los pulsadores (15 s) |

Los pulsadores START, STOP y PALLET (D5, D6, D7) generan `s`, `x` y `c`. Al arrancar se lee su nivel de reposo, así que valen con resistencia a +5 V o a GND.

Los estados de cada dispositivo y los enlaces entre ellos están en `ESTADOS_Y_CONEXIONES.md`.

![](diagramas/comunicaciones.png)

![](diagramas/secuencia_ciclo.png)

## 4. Descripción de las rutinas (encabezados)

### arduino/supervisor/supervisor.ino

| Rutina | Tipo | Descripción |
|---|---|---|
| setup | función | BLOQUE DE INICIALIZACIÓN |
| loop | función | BLOQUE DE EJECUCIÓN |
| F_Alimentador | función | G_A (plataforma + sensor IR) |
| F_Robot | función | G_R (copia del estado del Ned2) |
| F_Puesto | función | G_I1 (k = 0) y G_I2 (k = 1) |
| F_Pallet | función | G_P (3 huecos; en P0..P2 hay hueco y se permiten j / g) |
| F_Lotes | función | G_L (objetivo 2 pallets) |
| F_Coordinador | función | G_C (modo de la celda) |
| F_Transicion | función | llama a la función de transición del autómata k |
| Habilitado | función | true si TODOS los autómatas que tienen 'e' lo admiten |
| Encolar | función | añade un evento (y su dato) a la cola de pendientes |
| Procesar_Cola | función | aplica los eventos de uno en uno; cuando no queda ninguno, mira las condiciones (d) y la política (órdenes del robot) |
| Emitir | función | composición síncrona de un evento: 1) transita en todos los autómatas que lo tienen en su alfabeto 2) lo envía al periférico si es una entrada suya 3) usa sus datos (contadores, órdenes al robot) 4) ejecuta las acciones de los estados en los que se entra (Moore) |
| Datos_Evento | función | lo que significa cada evento para los contadores y las órdenes que hay que dar al robot |
| Acciones_Entrada | función | salidas de los estados (máquinas de Moore) |
| Condiciones | función | eventos que se generan cuando no hay nada pendiente |
| Politica | función | elige la orden del robot entre las HABILITADAS |
| Captura_Operador | función | Monitor Serie (S X C E T B ?) y pulsadores opcionales |
| Inicia_Pulsadores | función | INPUT_PULLUP y lectura del nivel de REPOSO de cada pulsador. Con resistencia a +5 V (o sin resistencia) el reposo es HIGH y pulsar da LOW; con resistencia a GND y el pulsador a +5 V el reposo es LOW y pulsar da HIGH. |
| Captura_Pulsadores | función | cada 30 ms; una pulsación es pasar del nivel de REPOSO al contrario con dos lecturas iguales (antirrebote). Devuelve la letra. |
| Captura_Robot | función | lee DO2 DO1 (estable 150 ms) y sigue el protocolo de órdenes |
| Captura_Periferico | función | cada 100 ms pide 2 bytes al periférico |
| Captura_Tiempos | función | fin de la cinta (w) y watchdog (e) |
| Leer_Estado_Robot | función | DO2 DO1 -> 0..3. Dos lecturas iguales (P04E02) |
| Leer_Sensor | función | true si hay pieza en la plataforma |
| Escribir_Orden | función | número de 3 bits en DI3 DI2 DI1 |
| Codigo_Orden | función | letra de la orden -> código de 3 bits |
| Enviar_Periferico | función | 1 byte con el evento por I2C |
| Enviar_Prob | función | % de fallos aleatorios de calidad al periférico |
| Muestra_Transicion | función | "[ 12.3 s] m \| A1->A2 R2->R3 I0->I1 C2->C2" |
| Muestra_Estado | función | estado de todos los autómatas en una línea |
| Registrar | función | una línea por pieza terminada |
| Informe | función | resumen de producción |
| Ayuda | función | órdenes del operador |
| Vigilar_Sensor | función | escribe "IR plataforma: PIEZA / vacia" cada vez que cambia |
| Prueba_Cables | función | pone DI1, DI2 y DI3 del Ned2 en HIGH de uno en uno (3 s cada uno) para verlo en el panel DIGITAL I/O de Niryo Studio |

### arduino/periferico/periferico.ino

| Rutina | Tipo | Descripción |
|---|---|---|
| setup | función | BLOQUE DE INICIALIZACIÓN |
| loop | función | BLOQUE DE EJECUCIÓN |
| Recibe_Orden | función | interrupción onReceive: el Supervisor envía datos |
| Envia_Resultado | función | interrupción onRequest: el Supervisor pide 2 bytes |
| Captura_Evento | función | saca el siguiente evento recibido ('0' si no hay) |
| F_Transicion | función | función de transición del puesto k |
| Acciones_Estado | función | acciones al entrar en cada estado |
| Encolar_Resultado | función | deja el resultado listo para la próxima consulta |
| Captura_Serie | función | órdenes de prueba escritas en el Monitor Serie |
| Vigilar_Sensores | función | con la tecla L, escribe cada cambio de los sensores |
| Muestra_Sensores | función | estado de los puestos y lectura de los sensores |
| Lee_Metal | función | lectura instantánea del sensor del puesto k |
| Muestra_Estado | función | escribe el cambio de estado en el Monitor Serie |

### robot_ned2_io.py

| Rutina | Tipo | Descripción |
|---|---|---|
| RobotCelda | clase | Autómata del robot visto desde fuera (INICIANDO, DISPONIBLE, OCUPADO, ERROR) + ejecución de cada orden + cinta + voz. |
| main | rutina | busca el Ned2 en la red, conecta y ejecuta el bucle; al salir deja 00. |
| informar | rutina | Escribe el estado externo en DO2 (bit 1) y DO1 (bit 0). Los dos pines no cambian a la vez: primero se BAJAN los que pasan a LOW y después se SUBEN los que pasan a HIGH, para que el estado intermedio sea siempre 00 y nunca 11 (ERROR). |
| _leer_bits | rutina | lectura de DI3 DI2 DI1 como número 0..7 (bit2*4 + bit1*2 + bit0). |
| leer_orden | rutina | dos lecturas separadas 50 ms; se repite hasta que coinciden. |
| copiar_sensor | rutina | si el IR de la plataforma va al Ned2, lo copia en DO3. |
| luz | rutina | color del anillo LED (sin parar el programa si falla). |
| decir | rutina | El Ned2 dice la frase en inglés (say, idioma 0). say usa Google TTS: el ROBOT necesita Internet (LAN de la mesa). Si falla 2 veces seguidas, se avisa y a partir de ahí la frase solo se escribe en la terminal. |
| atender_cinta | rutina | para la cinta cuando ha pasado T_EVACUAR_PALLET. |
| _pallet | rutina | deja la pieza en el hueco libre; al 3º enciende la cinta. |
| ejecutar | rutina | Ejecuta una orden ya aceptada (estado OCUPADO): color, frase y movimientos fase a fase. Entre fases atiende la cinta. Las excepciones de pyniryo suben a bucle(). |
| esperar_sin_orden | rutina | espera a que el Arduino retire la orden (000). |
| paso | rutina | Una vuelta del bucle (como loop() en Arduino): 1) cinta y sensor IR 2) leer la orden 3) si el estado la admite: OCUPADO, ejecutar, esperar 000, DISPONIBLE (o ERROR si algo ha fallado) |
| bucle | rutina | estado INICIANDO y vueltas hasta Ctrl+C. |

### robot_ned2.py

| Rutina | Tipo | Descripción |
|---|---|---|
| normalizar | rutina | Admite los dos formatos de posiciones.json: antiguo "PLAT": [x, y, z, roll, pitch, yaw] nuevo "PLAT": {"articulaciones": [6], "encima": [6], "pose": [6]} |
| cargar_posiciones | rutina | Lee posiciones.json. 'HOME' se acepta como sinónimo de 'ESPERA'. |
| crear_pose | rutina | PoseObject [x, y, z, roll, pitch, yaw] con el MISMO convenio con el que get_pose() las devuelve (metadatos v1). En pyniryo >= 1.2 PoseObject usa por defecto el convenio v2, que gira la pinza. |
| leer_articulaciones | rutina | los 6 ángulos actuales como lista (JointsPosition en 1.2, lista en 1.1). |
| mover_articulaciones | rutina | movimiento articular (move + JointsPosition en 1.2, move_joints en 1.1). |
| RobotNed2Real | clase | Acceso al Ned2 real y a su cinta mediante pyniryo. |
| conectar | rutina | abre la conexión TCP (puerto 40001) con el Ned2. |
| _lugar | rutina | datos del lugar enseñado (o error claro si falta). |
| _mover_pose | rutina | movimiento a una pose (API nueva 'move' o antigua 'move_pose'). |
| iniciar | rutina | Calibración automática, detección de la pinza, velocidad de trabajo, volumen, activación de la cinta (parada) e ir a ESPERA. |
| ir_espera | rutina | posición ESPERA enseñada (o la de reposo de fábrica). |
| coger | rutina | se sitúa encima, abre, baja, cierra la pinza y sube (por articulaciones). |
| dejar | rutina | se sitúa encima, baja, abre la pinza y sube (por articulaciones). |
| cinta | rutina | Arranca (True) o para (False) la cinta conectada al Ned2. |
| sensor_plataforma | rutina | lee el sensor IR de Niryo (puerto C = DI5). |
| luz | rutina | color fijo del anillo LED (si el firmware lo permite). |
| cerrar | rutina | para la cinta y cierra la conexión. |

### red_ned2.py

| Rutina | Tipo | Descripción |
|---|---|---|
| responde | rutina | True si en ip:40001 hay un servidor escuchando (el de pyniryo). |
| ips_del_pc | rutina | Direcciones IPv4 del PC (sin 127.x). Usa el truco de "conectar" un socket UDP (no envía nada) y el nombre del equipo. |
| redes_a_explorar | rutina | la subred /24 de cada IP del PC (no las 169.254.x.x, que son 65 000 direcciones). |
| explorar | rutina | Prueba el puerto 40001 en todas las direcciones de las redes (64 a la vez: unos 2 s por red /24). |
| leer_ultima | rutina | IP guardada la última vez (o None). |
| guardar_ultima | rutina | recuerda la IP para la próxima vez. |
| olvidar_ultima | rutina | borra la IP guardada. |
| elegir | rutina | con un robot pide confirmación; con varios, que se elija uno. |
| obtener_ip | rutina | Devuelve la IP del Ned2 que hay que usar (ver cabecera). |

### ensenar_posiciones.py

| Rutina | Tipo | Descripción |
|---|---|---|
| cargar | rutina | lee posiciones.json si existe (dict lugar -> valor tal cual). |
| guardar | rutina | escribe posiciones.json (una línea por lugar). |
| salto | rutina | mayor diferencia entre dos juegos de articulaciones (rad). |
| calcular_encima | rutina | Articulaciones con la pinza ALTURA_APROXIMACION más arriba que 'pose', calculadas por el propio Ned2 (cinemática inversa) en el momento de enseñar, con el brazo justo ahí. |
| pose_lista | rutina | PoseObject -> [x, y, z, roll, pitch, yaw] redondeada. |
| preparar | rutina | calibra (si hace falta) y detecta la pinza, como hace la celda al arrancar. |
| ensenar | rutina | Para cada lugar pide colocar el brazo a mano y guarda sus articulaciones, las de encima y la pose. |
| convertir | rutina | Pasa los lugares que solo tienen la pose antigua al formato nuevo, pidiendo al Ned2 la cinemática inversa. Los que no se puedan convertir hay que enseñarlos otra vez. |
| comprobar | rutina | Revisa posiciones.json SIN conectar con el robot: que estén todos los lugares en el formato nuevo y dentro de los límites articulares del Ned2. |
| probar | rutina | Recorre los lugares como lo hará la celda: va ENCIMA de cada uno y, si se pide, baja al punto y vuelve a subir. Si un movimiento falla, lo indica y sigue con el siguiente. |
| main | rutina | conecta con el Ned2 (si hace falta) y ejecuta la opción elegida. |

### analisis_composicion.py

| Rutina | Tipo | Descripción |
|---|---|---|
| preparar | rutina | lista de (nombre, f, alfabeto, x0, Xm) de cada autómata. |
| siguiente | rutina | estado compuesto tras el evento e, o None si algún autómata que lo tiene no lo admite. |
| componer | rutina | estados y transiciones alcanzables desde x0 (búsqueda en anchura). |
| coaccesibles | rutina | estados desde los que se llega a uno marcado (todos los autómatas marcados). |
| tabla_supervisor | rutina | para cada evento controlable, estados de cada autómata en que está habilitado (Γ). |
| compartidos | rutina | autómatas que tienen cada evento en su alfabeto. |
| analizar | rutina | devuelve un dict con todos los resultados. |

### modelos.py

| Rutina | Tipo | Descripción |
|---|---|---|
| _puesto | rutina | autómata de un puesto de inspección (INSP1 o INSP2). |
| alfabeto | rutina | eventos que usa el autómata A (en el orden de EVENTOS). |
| crear | rutina | Instancia el autómata 'nombre' (alimentador, robot, inspeccion1, inspeccion2, pallet, lotes, coordinador) como objeto Automata. |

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

