# Celda OCEANIX · Diagramas de estados de todos los procesos

Generado por `generar_doc_estados.py` a partir de `automatas_celda.py`. Los ficheros `.jff` de esta carpeta se abren directamente con **JFLAP 7.1**.

## 1. Método: cómo se hace el diagrama de estados de un proceso

1. **Divide la celda en procesos**, uno por componente de la rúbrica: alimentador, robot, inspección y pallet. Añade el **coordinador**, que es la sincronización, y los lotes para el objetivo de 2 pallets.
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

- Las **salidas del coordinador** son órdenes (`i m n b j f`), y cada una es un **evento de entrada** del robot.
- Las **respuestas del robot** (`o p q r a g t u e`) son entradas del coordinador y de los demás procesos:
  - `p` vacía la plataforma;
  - `q` y `a` ponen en marcha INSP1 e INSP2;
  - `r` y `g` las liberan;
  - `t` suma una pieza al pallet.
- Hay **eventos de condición**, que se calculan leyendo el estado de otro autómata:
  - `h` = hay pieza en la plataforma;
  - `l` = hay pallet y le queda hueco.
- La **cinta es la salida de los pallets llenos**. Cuando el pallet se llena (P3), la cinta funciona 12 s; al terminar llega el evento `w` y el operador pone un pallet vacío y pulsa PALLET (`c`).
- **STOP** se memoriza y solo se atiende en C2, así que la celda para al acabar el ciclo. **START** (`s`) también reinicia las dos posiciones de inspección al rearmar.
- **Optimización:** mientras la cinta saca el pallet lleno, la celda sigue trabajando. Solo una pieza conforme espera en C8 hasta que hay pallet.

## 2. Alfabeto de eventos (común a todos los autómatas)

| Letra | Evento | Significado | Lo genera | Lo usan |
|---|---|---|---|---|
| s | START | Pulsador START (marcha / rearme) | Operador | inspeccion_metal, inspeccion_calidad, coordinador |
| x | STOP | Pulsador STOP (se memoriza y se atiende al acabar el ciclo) | Operador | coordinador |
| c | PALLET_COLOCADO | Pulsador PALLET: hay un pallet vacío entre los topes de la cinta | Operador | pallet |
| d | PIEZA_DETECTADA | El sensor IR de la plataforma ve una pieza | Sensor plataforma | alimentador |
| h | HAY_PIEZA | Condición: el alimentador está en CON_PIEZA | Alimentador | coordinador |
| i | INICIAR_ROBOT | Orden: calibrar el robot e ir a ESPERA | Coordinador | robot |
| o | ROBOT_OK | El robot está calibrado y en ESPERA | Robot | robot, coordinador |
| e | ERROR | Fallo del robot, pérdida de enlace o timeout | Robot / watchdog | robot, coordinador |
| m | MOVER_PLAT_INSP1 | Orden: llevar la pieza de la plataforma a INSP1 | Coordinador | robot |
| n | MOVER_INSP1_INSP2 | Orden: llevar la pieza sin metal de INSP1 a INSP2 | Coordinador | robot |
| b | MOVER_INSP1_DESC | Orden: llevar la pieza con metal de INSP1 al descarte | Coordinador | robot |
| j | MOVER_INSP2_PALLET | Orden: llevar la pieza conforme de INSP2 al pallet | Coordinador | robot |
| f | MOVER_INSP2_DESC | Orden: llevar la pieza con fallo de calidad al descarte | Coordinador | robot |
| p | COGIDA_PLAT | El robot ha cogido la pieza de la plataforma | Robot | alimentador, robot |
| q | DEJADA_INSP1 | El robot ha dejado la pieza en INSP1 y se ha apartado | Robot | robot, inspeccion_metal, coordinador |
| r | COGIDA_INSP1 | El robot ha cogido la pieza de INSP1 | Robot | robot, inspeccion_metal |
| a | DEJADA_INSP2 | El robot ha dejado la pieza en INSP2 y se ha apartado | Robot | robot, inspeccion_calidad, coordinador |
| g | COGIDA_INSP2 | El robot ha cogido la pieza de INSP2 | Robot | robot, inspeccion_calidad |
| t | DEJADA_PALLET | El robot ha dejado la pieza en el pallet | Robot | robot, pallet, coordinador |
| u | DEJADA_DESC | El robot ha soltado la pieza en el cubo de descarte | Robot | robot, coordinador |
| y | SIN_METAL | INSP1: t >= 7 s y el detector no ha visto metal | Inspección 1 | inspeccion_metal, coordinador |
| z | CON_METAL | INSP1: t >= 7 s y el detector ha visto metal | Inspección 1 | inspeccion_metal, coordinador |
| k | CALIDAD_OK | INSP2: control aleatorio de calidad superado | Inspección 2 | inspeccion_calidad, coordinador |
| v | CALIDAD_NOK | INSP2: fallo aleatorio de los parámetros de calidad | Inspección 2 | inspeccion_calidad, coordinador |
| l | HAY_HUECO | Condición: hay pallet y le queda hueco (pallet en P0, P1 o P2) | Pallet | coordinador |
| w | PALLET_EVACUADO | La cinta ha funcionado 12 s y el pallet lleno ha salido | Pallet (temporizador) | pallet, lotes |

## G_A · ALIMENTADOR (plataforma + sensor IR)

**X** = {A0, A1} · **E** = {d, p} · **x0** = A0 · **Xm** = {A0}

![1_alimentador](diagramas/estados_1_alimentador.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| A0 (inicial) (marcado) | VACIA | No hay pieza en la plataforma | — |
| A1 | CON_PIEZA | Hay una pieza esperando al robot | — |

| Estado | Evento | Siguiente estado |
|---|---|---|
| A0 | d (PIEZA_DETECTADA) | A1 |
| A1 | p (COGIDA_PLAT) | A0 |

Fichero JFLAP: `1_alimentador.jff` · 2 estados, 2 símbolos, 2 transiciones.

## G_R · ROBOT NED2

**X** = {R0, R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12} · **E** = {i, o, e, m, n, b, j, f, p, q, r, a, g, t, u} · **x0** = R0 · **Xm** = {R2}

![2_robot](diagramas/estados_2_robot.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| R0 (inicial) | SIN_CALIBRAR | Robot encendido, sin calibrar | anillo blanco |
| R1 | CALIBRANDO | Calibrando y yendo a ESPERA | anillo ámbar |
| R2 (marcado) | EN_ESPERA | Pinza vacía y libre, esperando orden | anillo verde |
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

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `2_robot.jff` · 13 estados, 15 símbolos, 28 transiciones.

## G_I1 · INSPECCIÓN 1: DETECTOR DE METALES (>= 7 s)

**X** = {I0, I1, I2, I3} · **E** = {s, q, r, y, z} · **x0** = I0 · **Xm** = {I0}

![3_inspeccion_metal](diagramas/estados_3_inspeccion_metal.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| I0 (inicial) (marcado) | LIBRE | INSP1 vacía | LEDs OFF |
| I1 | MIDIENDO | Pieza en INSP1: muestreo del detector durante >= 7 s | LED azul 1 |
| I2 | SIN_METAL | Resultado: sin metal; espera a que el robot la recoja | LED verde 1 |
| I3 | CON_METAL | Resultado: con metal; espera a que el robot la recoja | LED rojo 1 + pitido |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `3_inspeccion_metal.jff` · 4 estados, 5 símbolos, 9 transiciones.

## G_I2 · INSPECCIÓN 2: CONTROL ALEATORIO DE CALIDAD

**X** = {Q0, Q1, Q2, Q3} · **E** = {s, a, g, k, v} · **x0** = Q0 · **Xm** = {Q0}

![4_inspeccion_calidad](diagramas/estados_4_inspeccion_calidad.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| Q0 (inicial) (marcado) | LIBRE | INSP2 vacía | LEDs OFF |
| Q1 | COMPROBANDO | Pieza en INSP2: sorteo del fallo de calidad (T_CALIDAD) | LED azul 2 |
| Q2 | CALIDAD_OK | Supera el control; espera a que el robot la recoja | LED verde 2 |
| Q3 | CALIDAD_NOK | No supera el control; espera a que el robot la recoja | LED rojo 2 + pitido |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `4_inspeccion_calidad.jff` · 4 estados, 5 símbolos, 9 transiciones.

## G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

**X** = {P0, P1, P2, P3, P4} · **E** = {c, t, w} · **x0** = P0 · **Xm** = {P0}

![5_pallet](diagramas/estados_5_pallet.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| P0 (inicial) (marcado) | VACIO | 0/3 piezas | — |
| P1 | UNO | 1/3 piezas | — |
| P2 | DOS | 2/3 piezas | — |
| P3 | EVACUANDO | 3/3: la cinta saca el pallet lleno durante 12 s | cinta ON · baliza PALLET |
| P4 | SIN_PALLET | Se espera a que el operador ponga un pallet vacío | cinta OFF · baliza PALLET + pitido |

| Estado | Evento | Siguiente estado |
|---|---|---|
| P0 | t (DEJADA_PALLET) | P1 |
| P1 | t (DEJADA_PALLET) | P2 |
| P2 | t (DEJADA_PALLET) | P3 |
| P3 | w (PALLET_EVACUADO) | P4 |
| P4 | c (PALLET_COLOCADO) | P0 |

Fichero JFLAP: `5_pallet.jff` · 5 estados, 3 símbolos, 5 transiciones.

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

## G_C · COORDINADOR (sincronización de la celda)

**X** = {C0, C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12} · **E** = {s, x, h, o, e, q, a, t, u, y, z, k, v, l} · **x0** = C0 · **Xm** = {C2, C11}

![7_coordinador](diagramas/estados_7_coordinador.png)

| Estado | Nombre | Significado | Salidas (Moore) |
|---|---|---|---|
| C0 (inicial) | REPOSO | Celda apagada, se espera START | baliza OFF |
| C1 | INICIANDO | Calibrando el robot | orden i · ámbar intermitente |
| C2 (marcado) | ESPERA_PIEZA | Se espera una pieza en la plataforma | verde |
| C3 | PLAT_A_INSP1 | El robot lleva la pieza a INSP1 | orden m |
| C4 | INSPECCION_METAL | INSP1 mide metales (>= 7 s) | — |
| C5 | INSP1_A_DESC | Pieza con metal al descarte | orden b · pitido |
| C6 | INSP1_A_INSP2 | Pieza sin metal a INSP2 | orden n |
| C7 | CONTROL_CALIDAD | INSP2 comprueba la calidad | — |
| C8 | ESPERA_PALLET | Pieza conforme: se espera hueco en el pallet | — |
| C9 | INSP2_A_PALLET | Pieza conforme al hueco libre del pallet | orden j,PALk |
| C10 | INSP2_A_DESC | Pieza con fallo de calidad al descarte | orden f · pitido |
| C11 (marcado) | PARADA | Parada ordenada (STOP) | rojo fijo |
| C12 | FALLO | Fallo; se espera rearme con START | rojo intermitente + zumbador |

| Estado | Evento | Siguiente estado |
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

Fichero JFLAP: `7_coordinador.jff` · 13 estados, 14 símbolos, 26 transiciones.

## 3. ¿DFA, NFA...? Clasificación

| Autómata | Tipo | ¿Completo? | Estados que JFLAP fusionaría al minimizar | ¿Mínimo como máquina de Moore? |
|---|---|---|---|---|
| alimentador | DFA | No (parcial) | ninguno | Sí |
| robot | DFA | No (parcial) | R0=R12 | Sí |
| inspeccion_metal | DFA | No (parcial) | I2=I3 | Sí |
| inspeccion_calidad | DFA | No (parcial) | Q2=Q3 | Sí |
| pallet | DFA | No (parcial) | ninguno | Sí |
| lotes | DFA | Sí | ninguno | Sí |
| coordinador | DFA | No (parcial) | C0=C12; C10=C5 | Sí |

- **Son DFA (AFD, autómatas finitos deterministas).** No hay transiciones λ y desde ningún estado salen dos flechas con la misma letra. Para cada estado y cada evento hay como mucho un siguiente estado. Lo comprueba `automatas_celda.py` y en JFLAP lo ves con *Test → Highlight Nondeterminism*, que no resalta nada.
- **No son NFA ni NFA-λ.** Un NFA permite varias flechas con la misma letra o flechas λ. Una celda real no puede «estar en dos estados a la vez»: el programa tiene que saber siempre qué hacer. (Técnicamente todo DFA es un caso particular de NFA, pero aquí no hay ningún no determinismo).
- **Son parciales (incompletos).** No todos los eventos están definidos en todos los estados, salvo en LOTES. Hay dos lecturas, y conviene que sepáis explicar la diferencia:
  - **JFLAP**: un evento no definido **rechaza** la cadena. Sirve para comprobar qué secuencias son válidas. Para tener un DFA completo de libro se añade un **estado trampa** al que van todos los eventos no definidos.
  - **Programa (Arduino)**: un evento no definido **se ignora**. Es como tener un bucle sobre el mismo estado; lo mismo que el botón del semáforo en ROJO.
- **Son máquinas de Moore** (DFA con salidas). Las luces y las órdenes dependen solo del estado, igual que en el semáforo (`LanzarAccionesEstado(Estado)`). Serían de Mealy si la salida dependiera de la transición.
- **Lenguajes regulares.** No hace falta pila ni cinta: no son autómatas de pila ni máquinas de Turing.
- **Minimización: ¡no la apliquéis a ciegas!** JFLAP minimiza el autómata como aceptador, sin mirar las salidas. Por eso fusionaría estados que solo se diferencian en ellas:
  - R0 y R12 (anillo blanco / rojo);
  - I2 e I3 (sin metal / con metal), y Q2 y Q3 (calidad OK / NOK);
  - C0 y C12 (baliza apagada / fallo), y C5 y C10 (órdenes `b` / `f`).
  Como **máquinas de Moore todos son mínimos**: no sobra ningún estado.

## 4. JFLAP 7.1 paso a paso

**A) Abrir los ficheros hechos:** *File → Open* → `6_coordinador.jff` (y los demás). Cada estado lleva su nombre (C2) y una etiqueta con el significado y las salidas.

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
| `dp` | Accept | llega una pieza y el robot la coge |
| `dpdp` | Accept | dos piezas seguidas |
| `p` | Reject | el robot no puede coger si no hay pieza |
| `d` | Reject | acaba con la pieza esperando (A1 no es final) |
| `dpdpdpdpdpdpdpdp` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_R · ROBOT NED2

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `iompq` | Accept | calibrar y llevar de la plataforma a INSP1 |
| `iompqnrajgt` | Accept | pieza buena: PLAT, INSP1, INSP2, pallet |
| `iompqbru` | Accept | pieza con metal: PLAT, INSP1, descarte |
| `iompqnrafgu` | Accept | fallo de calidad: PLAT, INSP1, INSP2, descarte |
| `iompeio` | Accept | falla al coger y se rearma |
| `m` | Reject | no puede moverse sin calibrar |
| `iomq` | Reject | no puede dejar en INSP1 sin haber cogido |
| `iompqn` | Reject | acaba a medio movimiento (R5 no es final) |
| `iompqnrajgtmpqbrumpqnrajgtmpqnrafgumpqnrajgtmpqnrajgtmpqnrajgtmpqnrajgt` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_I1 · INSPECCIÓN 1: DETECTOR DE METALES (>= 7 s)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `qyr` | Accept | sin metal y retirada |
| `qzr` | Accept | con metal y retirada |
| `qs` | Accept | rearme a mitad de la medida |
| `qr` | Reject | no se retira antes de tener resultado |
| `qy` | Reject | acaba con la pieza sin retirar (I2 no es final) |
| `sqyrqzrqyrqyrqyrqyrqyrqyr` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_I2 · INSPECCIÓN 2: CONTROL ALEATORIO DE CALIDAD

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `akg` | Accept | calidad OK y retirada |
| `avg` | Accept | fallo de calidad y retirada |
| `ag` | Reject | no se retira antes de tener resultado |
| `ak` | Reject | acaba con la pieza sin retirar (Q2 no es final) |
| `sakgakgavgakgakgakgakg` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `tttwc` | Accept | se llena, la cinta lo saca y se pone otro |
| `tttwctttwc` | Accept | dos pallets |
| `tttt` | Reject | no cabe una 4ª pieza |
| `tttc` | Reject | no se pone pallet antes de sacar el lleno |
| `tttw` | Reject | acaba sin pallet en la cinta (P4 no es final) |
| `tttwctttwc` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_L · LOTES (objetivo: 2 pallets)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `ww` | Accept | objetivo: 2 pallets |
| `www` | Accept | se puede seguir produciendo |
| `w` | Reject | con 1 pallet no se ha cumplido el objetivo |
| `ww` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

### G_C · COORDINADOR (sincronización de la celda)

| Cadena | Resultado esperado | Qué representa |
|---|---|---|
| `sohqyaklt` | Accept | pieza buena al pallet |
| `sohqzu` | Accept | pieza con metal al descarte |
| `sohqyavu` | Accept | pieza con fallo de calidad al descarte |
| `sohqyaklthqx` | Reject | STOP a mitad de ciclo no se atiende (se memoriza) |
| `sohqyakltx` | Accept | STOP atendido al acabar el ciclo |
| `sohqeso` | Accept | fallo, rearme y otra vez en marcha |
| `sohqya` | Reject | acaba en el control de calidad (C7 no es final) |
| `sohqk` | Reject | no hay control de calidad sin pasar por INSP2 |
| `sohqyaklthqzuhqyaklthqyavuhqyaklthqyaklthqyaklthqyakltx` | Accept | ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP |

La última cadena de cada tabla es la **misma ejecución de la celda** vista desde cada proceso. Es la traza global (8 piezas: 6 conformes, 1 con metal y 1 con fallo de calidad; 2 pallets y STOP) quedándose solo con las letras de ese autómata:

```
siodhmpqynrakljgtdhmpqzbrudhmpqynrakljgtdhmpqynravfgudhmpqynrakljgtwdhmpqynrakcljgtdhmpqynrakljgtdhmpqynrakljgtwcx
```

## 6. Del diagrama al programa (estructura del semáforo)

Para cada autómata se escribe lo mismo que en el ejemplo del semáforo:

- `String Estado`, con los valores de la columna Estado de las tablas;
- en `loop()`, leer las entradas y calcular los eventos (`EventoTiempo`, sensores, órdenes recibidas...);
- `TransicionEstado(Estado, eventos)`, que es la tabla de transiciones: un `if` por estado y, dentro, un `if` por evento;
- `LanzarAccionesEstado(Estado)`, que es la columna «Salidas»;
- si `NuevoEstado != Estado`, guardar el instante (`TimeInicioEstado`) y lanzar las acciones.

