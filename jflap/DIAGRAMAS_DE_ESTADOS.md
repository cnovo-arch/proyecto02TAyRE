# Celda OCEANIX · Diagramas de estados de todos los procesos

Generado por `generar_doc_estados.py` a partir de `automatas_celda.py`. Los ficheros `.jff` de esta carpeta se abren directamente con **JFLAP 7.1**.

## 1. Método: cómo se hace el diagrama de estados de un proceso

1. **Divide la celda en procesos**, uno por componente de la rúbrica: alimentador, robot, los dos puestos de inspección y pallet. Añade el **coordinador**, que es la sincronización, y los lotes para el objetivo de 2 pallets.
2. **Eventos de cada proceso.** Son lo que le llega: sensores, pulsadores, órdenes del coordinador y condiciones de tiempo (por ejemplo, «t ≥ 7 s», como `EventoTiempo` en el semáforo). Asigna **una letra a cada evento**, porque JFLAP lee caracteres.
3. **Estados.** Cada estado es lo que el proceso está haciendo o esperando. La regla es esta: si un mismo evento debe provocar reacciones distintas según lo que haya pasado antes, necesitas estados distintos.
4. **Salidas de cada estado**: LEDs, motor, órdenes. Es lo que hará `LanzarAccionesEstado()`. Las salidas dependen solo del estado, así que es una **máquina de Moore**, como el semáforo.
5. **Transiciones.** Desde cada estado, dibuja una flecha por cada evento que importe ahí. Los eventos que no importan no se dibujan, porque el programa los ignora (en el semáforo, el botón en NARANJA no hace nada).
6. **x0** es el estado al arrancar (`setup()`). **Xm** (estados marcados, los «finales» de JFLAP) son los de tarea completada o reposo seguro.
7. **Comprueba** tres cosas: que nunca salen dos flechas con la misma letra de un mismo estado (determinismo), que todo estado es alcanzable y que desde cualquier estado se puede volver a uno marcado.
8. **Contadores.**
   - Si están acotados (pallet 0–3), se **despliegan en estados**: P0, P1, P2, P3.
   - Si no tienen límite (piezas descartadas), son **variables** del programa. Como estados harían falta infinitos y ya no sería un autómata finito.

### Cómo se sincronizan los procesos

- **Composición síncrona.** Cada letra se aplica a la vez a todos los autómatas que la tienen en su alfabeto, y solo puede ocurrir si **todos** la admiten en su estado actual.
- **Órdenes controlables** (`m n j b g f`). Las da el supervisor, pero cada una necesita el permiso de varios autómatas:
  - `m` (plataforma → INSP1): pieza en la plataforma (G_A en A1), robot libre (G_R en R2), INSP1 libre (G_I1 en I0) y celda en marcha (G_C en C2);
  - `n` (plataforma → INSP2): igual, con INSP2 libre;
  - `j` / `g` (INSP1 / INSP2 → pallet): pieza VÁLIDA en ese puesto y **hueco en el pallet** (G_P en P0, P1 o P2, que tienen un bucle `j`/`g`);
  - `b` / `f` (INSP1 / INSP2 → cubo): pieza RECHAZADA en ese puesto.
- **Política del supervisor.** Entre las órdenes posibles elige, por este orden: sacar el resultado más antiguo y después cargar INSP1 y luego INSP2. Así, mientras INSP1 mide sus 7 s, si llega otra pieza va a INSP2, y si no llega ninguna el robot recoge INSP1 en cuanto tiene resultado (no se queda esperando al sensor IR).
- **Respuestas del robot** (`o p q a t u e`): `p` vacía la plataforma; `q` y `a` ponen a medir INSP1 e INSP2; `t` suma una pieza al pallet; `u` la suma a los descartes.
- **Resultados de los puestos** (`y z k v`): `z` y `v` llevan como dato la causa del rechazo (`METAL` o `CALIDAD`), que el supervisor usa para el informe de descartados.
- La **cinta es la salida de los pallets llenos**. Cuando el pallet se llena (P3), la cinta funciona 12 s; al terminar llega el evento `w` y el operador pone un pallet vacío y pulsa PALLET (`c`).
- **STOP** (`x`) deja la celda en PARADA: el robot acaba el movimiento que tenga y no recibe más órdenes; los puestos terminan su medida. **START** (`s`) reanuda. Tras un FALLO, START rearma: se calibra el robot y la orden `i` vacía los dos puestos.
- **Optimización:** mientras la cinta saca el pallet lleno o falta pallet, la celda sigue inspeccionando (las piezas válidas esperan en su puesto y las rechazadas van al cubo).

## 2. Alfabeto de eventos (común a todos los autómatas)

| Letra | Evento | Significado | Lo genera | Lo usan |
|---|---|---|---|---|
| s | START | Pulsador START (marcha, reanudar tras STOP o rearme tras FALLO) | Operador | coordinador |
| x | STOP | Pulsador STOP: no se dan más órdenes; el robot acaba el movimiento en curso | Operador | coordinador |
| c | PALLET_COLOCADO | Pulsador PALLET: hay un pallet vacío entre los topes de la cinta | Operador | pallet |
| d | PIEZA_DETECTADA | El sensor IR de la plataforma ve una pieza | Sensor plataforma | alimentador |
| i | INICIAR | Orden: calibrar el robot y vaciar los puestos de inspección | Coordinador | alimentador, robot, inspeccion1, inspeccion2 |
| o | ROBOT_OK | El robot está calibrado y en ESPERA | Robot | robot, coordinador |
| e | ERROR | Fallo del robot, pérdida de enlace o timeout | Robot / watchdog | robot, coordinador |
| m | MOVER_PLAT_INSP1 | Orden: llevar la pieza de la plataforma a INSP1 | Supervisor | alimentador, robot, inspeccion1, coordinador |
| n | MOVER_PLAT_INSP2 | Orden: llevar la pieza de la plataforma a INSP2 | Supervisor | alimentador, robot, inspeccion2, coordinador |
| j | MOVER_INSP1_PALLET | Orden: llevar la pieza válida de INSP1 al pallet | Supervisor | robot, inspeccion1, pallet, coordinador |
| b | MOVER_INSP1_DESC | Orden: llevar la pieza rechazada de INSP1 al cubo | Supervisor | robot, inspeccion1, coordinador |
| g | MOVER_INSP2_PALLET | Orden: llevar la pieza válida de INSP2 al pallet | Supervisor | robot, inspeccion2, pallet, coordinador |
| f | MOVER_INSP2_DESC | Orden: llevar la pieza rechazada de INSP2 al cubo | Supervisor | robot, inspeccion2, coordinador |
| p | COGIDA_PLAT | El robot ha cogido la pieza de la plataforma | Robot | alimentador, robot |
| q | DEJADA_INSP1 | El robot ha dejado la pieza en INSP1 y se ha apartado | Robot | robot, inspeccion1 |
| a | DEJADA_INSP2 | El robot ha dejado la pieza en INSP2 y se ha apartado | Robot | robot, inspeccion2 |
| t | DEJADA_PALLET | El robot ha dejado la pieza en el pallet | Robot | robot, pallet |
| u | DEJADA_DESC | El robot ha soltado la pieza en el cubo de descarte | Robot | robot |
| y | INSP1_VALIDA | INSP1: >= 7 s sin metal y control aleatorio de calidad superado | Inspección 1 | inspeccion1 |
| z | INSP1_RECHAZO | INSP1: metal detectado o fallo aleatorio de calidad (dato: METAL\|CALIDAD) | Inspección 1 | inspeccion1 |
| k | INSP2_VALIDA | INSP2: >= 7 s sin metal y control aleatorio de calidad superado | Inspección 2 | inspeccion2 |
| v | INSP2_RECHAZO | INSP2: metal detectado o fallo aleatorio de calidad (dato: METAL\|CALIDAD) | Inspección 2 | inspeccion2 |
| w | PALLET_EVACUADO | La cinta ha funcionado 12 s y el pallet lleno ha salido | Pallet (temporizador) | pallet, lotes |

## G_A · ALIMENTADOR (plataforma + sensor IR)

**X** = {A0, A1, A2} · **E** = {d, i, m, n, p} · **x0** = A0 · **Xm** = {A0}

![1_alimentador](diagramas/estados_1_alimentador.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| A0 (inicial) (marcado) | VACIA | No hay pieza en la plataforma | — |
| A1 | CON_PIEZA | Hay una pieza esperando al robot | — |
| A2 | RECOGIENDO | El robot va a por la pieza (orden m o n) | — |

| Estado | Evento | Siguiente estado |
|---|---|---|
| A0 | d (PIEZA_DETECTADA) | A1 |
| A1 | m (MOVER_PLAT_INSP1) | A2 |
| A1 | n (MOVER_PLAT_INSP2) | A2 |
| A2 | p (COGIDA_PLAT) | A0 |
| A0 | i (INICIAR) | A0 |
| A1 | i (INICIAR) | A1 |
| A2 | i (INICIAR) | A0 |

Fichero JFLAP: `1_alimentador.jff` · 3 estados, 5 símbolos, 7 transiciones.

## G_R · ROBOT NED2

**X** = {R0, R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11} · **E** = {i, o, e, m, n, j, b, g, f, p, q, a, t, u} · **x0** = R0 · **Xm** = {R2}

![2_robot](diagramas/estados_2_robot.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| R0 (inicial) | SIN_CALIBRAR | Robot encendido, sin calibrar | anillo blanco |
| R1 | CALIBRANDO | Calibrando y yendo a ESPERA | anillo ámbar |
| R2 (marcado) | LIBRE | Pinza vacía en ESPERA, esperando orden | anillo verde |
| R3 | COGIENDO_PLAT_1 | Pick en la plataforma (destino INSP1) | pick PLAT · anillo azul |
| R4 | DEJANDO_INSP1 | Place en INSP1 y vuelta a ESPERA | place INSP1 · anillo azul |
| R5 | COGIENDO_PLAT_2 | Pick en la plataforma (destino INSP2) | pick PLAT · anillo azul |
| R6 | DEJANDO_INSP2 | Place en INSP2 y vuelta a ESPERA | place INSP2 · anillo azul |
| R7 | INSP1_A_PALLET | Pick en INSP1 y place en el hueco libre del pallet | pick INSP1 + place PALk · anillo azul |
| R8 | INSP1_A_DESC | Pick en INSP1 y soltar en el cubo | pick INSP1 + place DESC · anillo azul |
| R9 | INSP2_A_PALLET | Pick en INSP2 y place en el hueco libre del pallet | pick INSP2 + place PALk · anillo azul |
| R10 | INSP2_A_DESC | Pick en INSP2 y soltar en el cubo | pick INSP2 + place DESC · anillo azul |
| R11 | FALLO | Error de movimiento; espera rearme | anillo rojo |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `2_robot.jff` · 12 estados, 14 símbolos, 27 transiciones.

## G_I1 · PUESTO DE INSPECCIÓN 1 (metales >= 7 s + calidad aleatoria)

**X** = {I0, I1, I2, I3, I4} · **E** = {i, m, j, b, q, y, z} · **x0** = I0 · **Xm** = {I0}

![3_inspeccion1](diagramas/estados_3_inspeccion1.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| I0 (inicial) (marcado) | LIBRE | INSP1 vacío | LEDs OFF |
| I1 | RESERVADO | El robot trae una pieza de la plataforma | LED azul 1 parpadea |
| I2 | MIDIENDO | Pieza en INSP1: detector >= 7 s y sorteo de calidad | LED azul 1 |
| I3 | VALIDA | Sin metal y calidad OK; espera al robot | LED verde 1 |
| I4 | RECHAZADA | Con metal o fallo de calidad; espera al robot | LED rojo 1 + pitido |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `3_inspeccion1.jff` · 5 estados, 7 símbolos, 11 transiciones.

## G_I2 · PUESTO DE INSPECCIÓN 2 (metales >= 7 s + calidad aleatoria)

**X** = {Q0, Q1, Q2, Q3, Q4} · **E** = {i, n, g, f, a, k, v} · **x0** = Q0 · **Xm** = {Q0}

![4_inspeccion2](diagramas/estados_4_inspeccion2.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| Q0 (inicial) (marcado) | LIBRE | INSP2 vacío | LEDs OFF |
| Q1 | RESERVADO | El robot trae una pieza de la plataforma | LED azul 2 parpadea |
| Q2 | MIDIENDO | Pieza en INSP2: detector >= 7 s y sorteo de calidad | LED azul 2 |
| Q3 | VALIDA | Sin metal y calidad OK; espera al robot | LED verde 2 |
| Q4 | RECHAZADA | Con metal o fallo de calidad; espera al robot | LED rojo 2 + pitido |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `4_inspeccion2.jff` · 5 estados, 7 símbolos, 11 transiciones.

## G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

**X** = {P0, P1, P2, P3, P4} · **E** = {c, j, g, t, w} · **x0** = P0 · **Xm** = {P0}

![5_pallet](diagramas/estados_5_pallet.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| P0 (inicial) (marcado) | VACIO | 0/3 piezas: admite j / g | — |
| P1 | UNO | 1/3 piezas: admite j / g | — |
| P2 | DOS | 2/3 piezas: admite j / g | — |
| P3 | EVACUANDO | 3/3: la cinta saca el pallet lleno durante 12 s | cinta ON · baliza PALLET |
| P4 | SIN_PALLET | Se espera a que el operador ponga un pallet vacío | cinta OFF · baliza PALLET + pitido |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `5_pallet.jff` · 5 estados, 5 símbolos, 11 transiciones.

## G_L · LOTES (objetivo: 2 pallets)

**X** = {L0, L1, L2} · **E** = {w} · **x0** = L0 · **Xm** = {L2}

![6_lotes](diagramas/estados_6_lotes.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| L0 (inicial) | CERO | Ningún pallet completado | — |
| L1 | UNO | 1 pallet completado | — |
| L2 (marcado) | OBJETIVO | 2 o más pallets: objetivo cumplido | mensaje OBJETIVO + descartados |

| Estado | Evento | Siguiente estado |
|---|---|---|
| L0 | w (PALLET_EVACUADO) | L1 |
| L1 | w (PALLET_EVACUADO) | L2 |
| L2 | w (PALLET_EVACUADO) | L2 |

Fichero JFLAP: `6_lotes.jff` · 3 estados, 1 símbolos, 3 transiciones.

## G_C · COORDINADOR (modo de la celda)

**X** = {C0, C1, C2, C3, C4} · **E** = {s, x, o, e, m, n, j, b, g, f} · **x0** = C0 · **Xm** = {C2, C3}

![7_coordinador](diagramas/estados_7_coordinador.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| C0 (inicial) | REPOSO | Celda apagada, se espera START | baliza OFF |
| C1 | INICIANDO | Calibrando el robot y vaciando los puestos | orden i · ámbar intermitente |
| C2 (marcado) | MARCHA | Se admiten las órdenes m n j b g f | verde (o PALLET) |
| C3 (marcado) | PARADA | STOP: no se dan órdenes nuevas | rojo fijo |
| C4 | FALLO | Fallo; se espera rearme con START | rojo intermitente + zumbador |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `7_coordinador.jff` · 5 estados, 10 símbolos, 14 transiciones.

## 3. ¿DFA, NFA...? Clasificación

| Autómata | Tipo | ¿Completo? | Estados que JFLAP fusionaría al minimizar | ¿Mínimo como máquina de Moore? |
|---|---|---|---|---|
| alimentador | DFA | No (parcial) | ninguno | Sí |
| robot | DFA | No (parcial) | R0=R11; R7=R9; R10=R8 | Sí |
| inspeccion1 | DFA | No (parcial) | ninguno | Sí |
| inspeccion2 | DFA | No (parcial) | ninguno | Sí |
| pallet | DFA | No (parcial) | ninguno | Sí |
| lotes | DFA | Sí | ninguno | Sí |
| coordinador | DFA | No (parcial) | C0=C4 | Sí |

- **Son DFA (AFD, autómatas finitos deterministas).** No hay transiciones λ y desde ningún estado salen dos flechas con la misma letra. Para cada estado y cada evento hay como mucho un siguiente estado. Lo comprueba `automatas_celda.py` y en JFLAP lo ves con *Test → Highlight Nondeterminism*, que no resalta nada.
- **No son NFA ni NFA-λ.** Un NFA permite varias flechas con la misma letra o flechas λ. Una celda real no puede «estar en dos estados a la vez»: el programa tiene que saber siempre qué hacer. (Técnicamente todo DFA es un caso particular de NFA, pero aquí no hay ningún no determinismo).
- **Son parciales (incompletos).** No todos los eventos están definidos en todos los estados, salvo en LOTES. Hay dos lecturas, y conviene que sepáis explicar la diferencia:
  - **JFLAP**: un evento no definido **rechaza** la cadena. Sirve para comprobar qué secuencias son válidas. Para tener un DFA completo de libro se añade un **estado trampa** al que van todos los eventos no definidos.
  - **Programa (Arduino)**: un evento no definido **se ignora**. Es como tener un bucle sobre el mismo estado; lo mismo que el botón del semáforo en ROJO.
- **Son máquinas de Moore** (DFA con salidas). Las luces y las órdenes dependen solo del estado, igual que en el semáforo (`LanzarAccionesEstado(Estado)`). Serían de Mealy si la salida dependiera de la transición.
- **Lenguajes regulares.** No hace falta pila ni cinta: no son autómatas de pila ni máquinas de Turing.
- **Minimización: ¡no la apliquéis a ciegas!** JFLAP minimiza el autómata como aceptador, sin mirar las salidas. Por eso fusionaría estados que solo se diferencian en ellas:
  - R0 y R11 (anillo blanco / rojo);
  - R7 y R9, y R8 y R10 (llevar desde INSP1 o desde INSP2: mismas transiciones, distinto movimiento);
  - C0 y C4 (baliza apagada / fallo).
  Como **máquinas de Moore todos son mínimos**: no sobra ningún estado.

## 4. JFLAP 7.1 paso a paso

**A) Abrir los ficheros hechos:** *File → Open* → `7_coordinador.jff` (y los demás). Cada estado lleva su nombre (C2) y una etiqueta con el significado y las salidas.

**B) Hacerlo a mano**:

1. *File → New → Finite Automaton*.
2. Herramienta **State Creator** (el círculo «q»): un clic por estado.
3. Clic derecho en un estado:
   - **Initial** para x0;
   - **Final** para cada estado de Xm;
   - **Change Label** para poner el significado y las salidas;
   - **Set Name**, si vuestra versión lo tiene, para llamarlo C0, C1...
4. Herramienta **Transition Creator** (la flecha): arrastrad de un estado a otro, escribid **una sola letra** y pulsad Enter. Para un bucle sobre el mismo estado, haced clic en el propio estado. **No dejéis ninguna transición vacía**, porque JFLAP la toma como λ y el autómata pasa a ser NFA.
5. Con la herramienta de selección (la flecha de puntero) colocad los estados como en los PNG.
6. *File → Save As* → `nombre.jff`.

**C) Comprobar:**

- *Test → Highlight Nondeterminism*: no debe resaltar nada, lo que confirma que es un **DFA**.
- *Test → Highlight λ-Transitions*: no debe resaltar nada.
- *Input → Multiple Run*: pegad las cadenas de la sección 5 (o pulsad *Load Inputs* y elegid `pruebas_<autómata>.txt`) → *Run Inputs*. Comparad la columna Result con la tabla.
- *Input → Step by State*: escribid una cadena y avanzad paso a paso viendo qué estado se ilumina. Va muy bien para la defensa.
- *Convert → Minimize DFA*: solo para comentarlo en el informe (ver sección 3). Os pedirá completar el autómata con un estado trampa.

**D) Con salidas (opcional):** *File → New → Moore Machine*. Al crear cada estado JFLAP pide su salida; poned, por ejemplo, `V` (verde), `A` (ámbar) o `R` (rojo). Las transiciones son las mismas letras. Al simular veréis la secuencia de luces.

**E) Limitación:** JFLAP no calcula la **composición síncrona** de varios autómatas. *Convert → Combine Automata* solo los pone juntos en el mismo lienzo, sin sincronizarlos. Por eso cada proceso va en su propio `.jff`; la sincronización la hace el coordinador en el programa, y `automatas_celda.py` la comprueba con una ejecución completa de la celda.

## 5. Cadenas de prueba (Input → Multiple Run)

### G_A · ALIMENTADOR (plataforma + sensor IR)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `dmp` | Accept | llega una pieza y el robot la lleva a INSP1 |
| `dmpdnp` | Accept | dos piezas: la 1ª a INSP1 y la 2ª a INSP2 |
| `dmi` | Accept | rearme con el robot yendo a por la pieza |
| `mp` | Reject | no se puede ordenar recogerla si no hay pieza |
| `dm` | Reject | acaba con el robot yendo a por la pieza (A2 no es final) |
| `idmpdnpdmpdnpdmpdnpdmpdnp` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_R · ROBOT NED2

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `iompq` | Accept | calibrar y llevar de la plataforma a INSP1 |
| `iompqnpa` | Accept | INSP1 y, mientras mide, otra pieza a INSP2 |
| `iompqjt` | Accept | pieza válida de INSP1 al pallet |
| `iompqnpabugt` | Accept | INSP1 al cubo e INSP2 al pallet |
| `iompeio` | Accept | falla al coger y se rearma |
| `m` | Reject | no puede moverse sin calibrar |
| `iomq` | Reject | no puede dejar en INSP1 sin haber cogido |
| `iompqj` | Reject | acaba a medio movimiento (R7 no es final) |
| `iompqnpajtmpqgtnpabumpqgtnpabumpqgtnpajtgt` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_I1 · PUESTO DE INSPECCIÓN 1 (metales >= 7 s + calidad aleatoria)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `mqyj` | Accept | válida y al pallet |
| `mqzb` | Accept | rechazada y al cubo |
| `mqi` | Accept | rearme a mitad de la medida |
| `mqyb` | Reject | una pieza válida no puede ir al cubo |
| `mqj` | Reject | no se retira antes de tener resultado |
| `mqy` | Reject | acaba con la pieza sin retirar (I3 no es final) |
| `imqyjmqzbmqzbmqyj` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_I2 · PUESTO DE INSPECCIÓN 2 (metales >= 7 s + calidad aleatoria)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `nakg` | Accept | válida y al pallet |
| `navf` | Accept | rechazada y al cubo |
| `nakf` | Reject | una pieza válida no puede ir al cubo |
| `na` | Reject | acaba midiendo (Q2 no es final) |
| `inakgnakgnakgnakg` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `jtjtjtwc` | Accept | se llena, la cinta lo saca y se pone otro |
| `jtgtjtwcgtjtgtwc` | Accept | dos pallets con piezas de INSP1 e INSP2 |
| `jtjtjtj` | Reject | no se manda una pieza al pallet lleno |
| `jtjtjtc` | Reject | no se pone pallet antes de sacar el lleno |
| `jtjtjtw` | Reject | acaba sin pallet en la cinta (P4 no es final) |
| `jtgtgtwcgtjtgtwc` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_L · LOTES (objetivo: 2 pallets)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `ww` | Accept | objetivo: 2 pallets |
| `www` | Accept | se puede seguir produciendo |
| `w` | Reject | con 1 pallet no se ha cumplido el objetivo |
| `ww` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_C · COORDINADOR (modo de la celda)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `somnjb` | Accept | en marcha da órdenes al robot |
| `somxs` | Accept | STOP y reanudar |
| `soeso` | Accept | fallo, rearme y otra vez en marcha |
| `somx` | Accept | acaba parada (C3 es final) |
| `soxm` | Reject | con la celda parada no hay órdenes |
| `sm` | Reject | no hay órdenes mientras se calibra |
| `s` | Reject | acaba calibrando (C1 no es final) |
| `somnjmgnbmgnbmgnjgx` | Accept | ejecución completa: 8 piezas en paralelo (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

La última cadena de cada tabla es la **misma ejecución de la celda** vista desde cada proceso. Es la traza global (8 piezas inspeccionadas en paralelo en INSP1 e INSP2: 6 válidas, 1 con metal y 1 con fallo de calidad; 2 pallets y STOP) quedándose solo con las letras de ese autómata:

```
siodmpqdnpadyjtmpqdkgtnpadzbumpqdkgtwcnpadzbumpqdkgtnpayjtkgtwcx
```

## 6. Del diagrama al programa (estructura del semáforo)

Para cada autómata se escribe lo mismo que en el ejemplo del semáforo:

- `String Estado`, con los valores de la columna Estado de las tablas;
- en `loop()`, leer las entradas y calcular los eventos (`EventoTiempo`, sensores, órdenes recibidas...);
- `TransicionEstado(Estado, eventos)`, que es la tabla de transiciones: un `if` por estado y, dentro, un `if` por evento;
- `LanzarAccionesEstado(Estado)`, que es la columna «Salidas»;
- si `NuevoEstado != Estado`, guardar el instante (`TimeInicioEstado`) y lanzar las acciones.

