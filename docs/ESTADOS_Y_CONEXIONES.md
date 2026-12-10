# Celda OCEANIX · Estados de cada dispositivo y conexiones

La celda tiene **tres dispositivos de control**: el Arduino SUPERVISOR, el Arduino PERIFÉRICO y el robot Ned2 con su programa en el PC. Cada uno es un sistema a eventos discretos (sesión 09): solo cambia de estado cuando ocurre un evento. Los tres se conectan por tres enlaces (I2C, cables DI/DO y Ethernet), y los mensajes de esos enlaces son exactamente los **eventos comunes** de sus autómatas (sesión 10: comunicación dispositivo-dispositivo).

![Estados de cada dispositivo y enlaces](diagramas/estados_y_conexiones.png)

---

## 1. Arquitectura IoT de la celda (sesión 10)

| Capa (modelo de 4 capas) | En la celda |
|---|---|
| **Percepción** | Sensores: IR de la plataforma (en el Ned2) y 2 sensores inductivos NPN (en el Periférico). Actuadores: brazo y pinza del Ned2, cinta transportadora, anillo LED y altavoz. Entradas del operador: Monitor Serie y pulsadores D5–D7. |
| **Comunicación** | I2C (Supervisor ↔ Periférico), comunicación paralela por cables DI/DO (Supervisor ↔ Ned2), Ethernet TCP/IP en la LAN de la mesa (PC ↔ Ned2, puerto 40001, pyniryo), USB serie a 9600 baudios (PC ↔ Arduinos) e Internet (Ned2 → Google TTS). |
| **Soporte** | Procesamiento en el **borde (edge)**: el Supervisor ejecuta los autómatas y el control supervisor; el Periférico hace las medidas; el PC ejecuta `robot_ned2_io.py`. Servicio en la **nube**: Google Text-To-Speech para la voz del robot. |
| **Negocio** | Lo que pide OCEANIX: inspeccionar cada pieza al menos 7 s, empacar pallets de 3, completar 2 pallets e informar de las piezas descartadas y su causa (informe del Monitor Serie). |

**Despliegue:** todo el control está en el borde, así que la celda funciona aunque se caiga Internet. Solo la voz usa la nube. Si el robot no tiene Internet, las frases se escriben en la terminal y la celda sigue.

**Tipos de comunicación (sesión 10):**
- dispositivo-dispositivo: I2C y cables DI/DO, sin nadie en medio;
- dispositivo-nodo de enlace: el Ned2 y el PC salen a la red por el router de la mesa;
- dispositivo-nube: `say()` envía el texto a Google TTS y el robot reproduce el audio.

---

## 2. Estados de cada dispositivo

Cada autómata es G = (X, E, f, Γ, x0, Xm), como en la sesión 09. Γ(x) son los eventos posibles en el estado x; un evento que no está en Γ(x) se ignora.

### 2.1 Arduino SUPERVISOR (maestro I2C, `supervisor.ino`)

Su estado "de dispositivo" es el del coordinador G_C. Además ejecuta G_A, G_P y G_L, y lleva una copia de G_R, G_I1 y G_I2 que actualiza con lo que le cuentan el robot y el Periférico.

| Autómata | Estados X | Eventos E | x0 | Xm |
|---|---|---|---|---|
| **G_C** coordinador | C0 REPOSO, C1 INICIANDO, C2 MARCHA, C3 PARADA, C4 FALLO | s, o, x, e y las órdenes m n j b g f | C0 | {C2, C3} |
| **G_A** alimentador | A0 VACÍA, A1 CON_PIEZA, A2 RECOGIENDO | d, m, n, p, i | A0 | {A0} |
| **G_P** pallet | P0, P1, P2 (piezas), P3 EVACUANDO, P4 SIN_PALLET | j, g, t, w, c | P0 | {P0} |
| **G_L** lotes | L0, L1, L2 OBJETIVO | w | L0 | {L2} |

Transiciones de G_C: f(C0,s)=C1 · f(C1,o)=C2 · f(C2,m|n|j|b|g|f)=C2 · f(C2,x)=C3 · f(C3,s)=C2 · f(C1|C2|C3,e)=C4 · f(C4,s)=C1. Al entrar en C1 el Supervisor emite `i` (salida de Moore). El resto de funciones de transición están en `ESPECIFICACION_FORMAL.md` y en `jflap/`.

### 2.2 Arduino PERIFÉRICO (esclavo I2C con dirección 8, `periferico.ino`)

Tiene un autómata por puesto, iguales entre sí. En el código cada estado es una letra.

| G_I1 (INSP1) | G_I2 (INSP2) | Letra en el código | Significado |
|---|---|---|---|
| I0 | Q0 | `L` LIBRE | Puesto vacío (x0 y estado marcado) |
| I1 | Q1 | `R` RESERVADO | El robot trae una pieza |
| I2 | Q2 | `M` MIDIENDO | 7 s de medida: metal si hay 3 o más lecturas con metal; si no, sorteo de calidad (20 % de fallos) |
| I3 | Q3 | `V` VÁLIDA | Sin metal y calidad correcta; espera al robot |
| I4 | Q4 | `X` RECHAZADA | Con metal o fallo de calidad; espera al robot |

Transiciones de G_I1: f(I0,m)=I1 · f(I1,q)=I2 · f(I2,y)=I3 · f(I2,z)=I4 · f(I3,j)=I0 · f(I4,b)=I0 · f(cualquiera,i)=I0. G_I2 igual, con n, a, k, v, g, f.

### 2.3 Robot Ned2 + PC (`robot_ned2_io.py`, pyniryo)

Hacia fuera se ve con el **modelo externo de la práctica P04E02**, que es lo que el Supervisor lee en DO2 DO1. Por dentro sigue el autómata G_R.

| Externo (DO2 DO1) | Estados de G_R | Qué admite |
|---|---|---|
| 00 INICIANDO | R0 SIN_CALIBRAR | Solo la orden 111 (`i`, calibrar) |
| 01 DISPONIBLE | R2 LIBRE (pinza vacía en ESPERA) | Todas las órdenes |
| 10 OCUPADO | R1 CALIBRANDO, R3–R10 traslados | Ninguna: está ejecutando |
| 11 ERROR | R11 FALLO | Solo 111 (rearme) |

Modelo externo: f(00, 111) = 10 · f(01, orden) = 10 · f(10, fin) = 01 · f(10, fallo) = 11 · f(11, 111) = 10. x0 = 00.

### 2.4 Sensores, actuadores y operador (capa de percepción)

| Elemento | Estados | Conectado a | Evento que produce o recibe |
|---|---|---|---|
| Sensor IR de la plataforma | VACÍA / PIEZA | DI5 del Ned2 (copia en DO3 → D4 del Supervisor) | `d`, cuando pasa a PIEZA con G_A en A0 |
| 2 sensores inductivos NPN | SIN METAL (HIGH) / METAL (LOW) | D2 y D3 del Periférico | Se leen cada 50 ms en MIDIENDO y deciden `z`/`v` (metal) |
| Pulsadores START, STOP, PALLET | suelto / pulsado | D5, D6, D7 del Supervisor | `s`, `x`, `c` |
| Cinta transportadora | PARADA / EN MARCHA | Borne CONVEYOR del Ned2 | Se enciende con la 3.ª pieza (G_P pasa a P3); `w` a los 12 s |
| Anillo LED y altavoz | un color y una frase por orden | Ned2 | Salidas de Moore de cada estado del robot |

---

## 3. Cómo se conectan: enlaces y lenguaje

| Enlace | Entre | Medio y protocolo | Mensajes | Eventos del modelo |
|---|---|---|---|---|
| **I2C** | Supervisor → Periférico | Bus I2C: A4 SDA, A5 SCL y GND común. Maestro y esclavo (dirección 8), como en P03E04 y P04E01 | 1 byte con la letra del evento; `P` + porcentaje de fallos | `i m n q a j b g f` |
| **I2C** | Periférico → Supervisor | El Supervisor pregunta cada 100 ms (`requestFrom(8, 2)`) | 2 bytes: resultado y causa (`M` metal, `C` calidad) | `y z k v` |
| **Paralela DI/DO** | Supervisor → Ned2 | 3 cables: D11, D12, D10 → DI1, DI2, DI3, con GND común | Orden de 3 bits (000 = sin orden) | `i m n j b g f` |
| **Paralela DI/DO** | Ned2 → Supervisor | 2 cables: DO1, DO2 → D2, D3; y DO3 → D4 | Estado de 2 bits; copia del sensor IR | `o p q a t u e`; `d` |
| **Ethernet (LAN)** | PC ↔ Ned2 | TCP/IP, puerto 40001, cliente-servidor (pyniryo). IP por DHCP: los programas la buscan solos | Movimientos, pinza, lectura y escritura de DI/DO, cinta, `say` | — |
| **Internet** | Ned2 → nube | Router de la mesa → Google TTS | Texto de cada frase | — |
| **USB serie** | PC ↔ Arduinos | 9600 baudios (Monitor Serie) | Teclas del operador; trazas e informe | `s x c` |

**Protocolo de órdenes con el Ned2 (para no repetir órdenes, como en P04E02):**
1. Con el robot en 01 DISPONIBLE, el Supervisor escribe la orden.
2. El robot la lee dos veces y pasa a 10 OCUPADO.
3. El Supervisor retira la orden (000).
4. El robot termina, comprueba que ve 000 y vuelve a 01 DISPONIBLE.
5. El Supervisor traduce el fin de la orden a eventos: `i`→`o`, `m`→`p q`, `n`→`p a`, `j`/`g`→`t`, `b`/`f`→`u`; y el paso a 11 en `e`.

---

## 4. La conexión vista como composición paralela (sesión 09)

La celda completa es G = G_A ‖ G_R ‖ G_I1 ‖ G_I2 ‖ G_P ‖ G_L ‖ G_C. Un evento **propio** lo ejecuta su autómata sin esperar a nadie; un evento **común** solo ocurre si todos los autómatas que lo tienen lo admiten, y entonces todos cambian a la vez. Cuando esos autómatas están en dispositivos distintos, el evento común es un **mensaje** del enlace que los une:

| Evento | Autómatas que lo comparten | Viaja por |
|---|---|---|
| `i` iniciar | G_A, G_R, G_I1, G_I2 | DI/DO (111) e I2C |
| `m` / `n` plataforma → INSP1 / INSP2 | G_A, G_R, G_I1 o G_I2, G_C | DI/DO (001 / 010) e I2C |
| `j` / `g` INSP → pallet | G_R, G_I1 o G_I2, G_P, G_C | DI/DO (011 / 101) e I2C |
| `b` / `f` INSP → cubo | G_R, G_I1 o G_I2, G_C | DI/DO (100 / 110) e I2C |
| `p` cogida en la plataforma | G_A, G_R | DO2 DO1 (fin de la orden) |
| `q` / `a` dejada en INSP1 / INSP2 | G_R, G_I1 o G_I2 | DO2 DO1, y el Supervisor la reenvía por I2C |
| `t` dejada en el pallet | G_R, G_P | DO2 DO1 |
| `o` robot listo, `e` error | G_R, G_C | DO2 DO1 |
| `w` pallet evacuado | G_P, G_L | interno del Supervisor (temporizador de 12 s) |

Los resultados `y z k v` son propios de G_I1 y G_I2: los genera el Periférico y el Supervisor los recibe por I2C para su copia.

**Resultado del análisis** (`python analisis_composicion.py`):
- La composición tiene **3486 estados alcanzables** (de 67 500 combinaciones posibles) y 13 115 transiciones.
- **Ningún estado es un deadlock**: siempre hay algún evento posible.
- **Todos los estados alcanzables son co-accesibles**: desde cualquiera se puede llegar a un estado marcado. Por tanto L(G) es igual al prefix-closure de Lm(G) y la celda **no tiene bloqueo** (ni deadlock ni livelock).

Por ejemplo, con el pallet lleno ya evacuado (P4), una pieza válida en cada puesto (I3 y Q3) y otra en la plataforma (A1), el robot se queda parado: `j` y `g` necesitan hueco en el pallet, y `m` y `n` necesitan un puesto libre. No es un bloqueo: el evento `c` (el operador coloca un pallet vacío) sigue siendo posible y la celda continúa.

---

## 5. Control supervisor: eventos controlables y tabla Φ

- **Controlables (Ec):** las órdenes del Supervisor `i m n j b g f`. El Supervisor decide si las da o no.
- **No controlables (Eu):** el resto: el operador (`s x c`), el sensor (`d`), el fin de cada movimiento (`o p q a t u`), los fallos (`e`), los resultados de la inspección (`y z k v`) y el temporizador de la cinta (`w`). Ocurren cuando ocurren.

Igual que en el ejemplo de las dos máquinas de la sesión 09, la regla Φ(x) dice qué eventos controlables se habilitan en cada estado. Una orden está habilitada (1) solo si **todos** los autómatas que la tienen están en uno de estos estados:

| Orden | G_A | G_R | G_I1 | G_I2 | G_P | G_C |
|---|---|---|---|---|---|---|
| `m` PLAT → INSP1 | A1 | R2 | I0 | — | — | C2 |
| `n` PLAT → INSP2 | A1 | R2 | — | Q0 | — | C2 |
| `j` INSP1 → pallet | — | R2 | I3 | — | P0, P1, P2 | C2 |
| `b` INSP1 → cubo | — | R2 | I4 | — | — | C2 |
| `g` INSP2 → pallet | — | R2 | — | Q3 | P0, P1, P2 | C2 |
| `f` INSP2 → cubo | — | R2 | — | Q4 | — | C2 |
| `i` calibrar / rearmar | cualquiera | R0, R2, R11 | cualquiera | cualquiera | — | se emite al entrar en C1 |

(— = ese autómata no tiene la orden en su alfabeto.)

Así, una pieza rechazada **nunca** puede ir al pallet (`j` exige I3) y nunca se manda una pieza a un pallet lleno o ausente (`j` y `g` exigen P0–P2). Si hay varias órdenes habilitadas, `Politica()` elige: primero sacar el resultado más antiguo, después cargar INSP1 y por último INSP2.

---

## 6. Un ciclo completo: cómo cambian los tres dispositivos

Una pieza válida que va a INSP1 y después al hueco PAL1:

| Paso | Qué pasa | Enlace | Supervisor | Periférico | Ned2 (DO2 DO1) |
|---|---|---|---|---|---|
| 1 | El sensor IR ve la pieza | DI5 → DO3 → D4 | `d`: A0 → A1 | — | 01 |
| 2 | Orden `m` | DI = 001 · I2C `m` | A1 → A2, R2 → R3 | I0 → I1 (RESERVADO) | 01 → 10 |
| 3 | El robot coge la pieza, la deja y vuelve a ESPERA | DO = 01 | `p`, `q`: A2 → A0, R3 → R4 → R2 | — | 10 → 01 |
| 4 | Empiezan los 7 s | I2C `q` | — | I1 → I2 (MIDIENDO) | 01 |
| 5 | Sin metal y calidad correcta | respuesta I2C `y` | `y`: copia I2 → I3 | I2 → I3 (VÁLIDA) | 01 |
| 6 | Orden `j` | DI = 011 · I2C `j` | R2 → R7, P0 → P0 | I3 → I0 (LIBRE) | 01 → 10 |
| 7 | Pieza en PAL1 | DO = 01 | `t`: R7 → R2, P0 → P1 | — | 10 → 01 |

Mientras INSP1 mide (pasos 4 y 5), si llega otra pieza, la orden habilitada es `n` y el robot la lleva a INSP2: los dos puestos trabajan en paralelo.
