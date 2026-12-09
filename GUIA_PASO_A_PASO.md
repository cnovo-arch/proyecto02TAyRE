# Proyecto 02 TAyRE · Celda robotizada OCEANIX S.A. "Inspección y empaque"
## Guía paso a paso (arquitectura Supervisor / Periférico, como en las prácticas 3 y 4)

**Entrega: 10/12/2026 a las 19:00.** Hay que subir el informe en PDF y un ZIP con los programas, y hacer la demostración de la celda funcionando.

---

## 0. Qué hace la celda y cómo está organizada

```
                                    ┌─► INSP1: metal (>= 7 s) + calidad aleatoria ─┐
 operador ─► PLATAFORMA (sensor IR) ┤                                               ├─ válida ───Ned2─► PALLET sobre la cinta (3 huecos)
                                    └─► INSP2: metal (>= 7 s) + calidad aleatoria ─┘─ rechazada ─Ned2─► CUBO DE DESCARTE
 El robot deja la pieza en INSP1. Mientras INSP1 mide, si llega otra pieza la deja en INSP2.
 En cuanto un puesto tiene resultado, la lleva al pallet o al cubo. Si no llega ninguna pieza, no espera.
 Pallet lleno ─► la cinta lo saca 12 s ─► el operador pone uno vacío y escribe C en el Monitor Serie
 Objetivo: 2 pallets completos y nº de piezas descartadas (con su causa: metal o calidad).
```

```
 Operador ──USB──► ARDUINO SUPERVISOR ──I2C (A4, A5)──► ARDUINO PERIFÉRICO ──► 2 sensores de metal (+ pila 9 V)
 (Monitor Serie)    (maestro, la lógica)                  (esclavo 8, inspección)
                         │  ▲
          DI1-DI3 (orden)│  │DO1-DO2 (estado)
                         ▼  │
                       Ned2 ◄──Ethernet── PC: python robot_ned2_io.py (aro LED + voz en inglés + cinta)
```

| Programa | Dónde se ejecuta | Qué hace |
|---|---|---|
| `arduino/supervisor/supervisor.ino` | **Arduino SUPERVISOR** | Los autómatas de la celda (G_C, G_A, G_P, G_L y copias de G_R, G_I1 y G_I2), elige la siguiente orden del robot, lee el sensor IR y atiende al operador |
| `arduino/periferico/periferico.ino` | **Arduino PERIFÉRICO** | G_I1 y G_I2: 7 s de medida con cada sensor y sorteo de calidad; responde por I2C |
| `robot_ned2_io.py` (+ `robot_ned2.py`) | **PC** conectado al Ned2 | G_R: lee la orden por DI1–DI3, mueve el robot, informa por DO1–DO2, pone el aro del color de cada acción, dice en inglés lo que hace y mueve la cinta |
| `ensenar_posiciones.py` | PC | Enseñar y comprobar las poses (`posiciones.json`) |
| `modelos.py`, `jflap/` | PC | El modelo formal (los 7 autómatas) y los ficheros de JFLAP |
| `test_robot_io.py`, `pruebas_arduino/` | PC | Pruebas sin hardware |

Cada proceso es un **autómata finito determinista (máquina de Moore)**, definido en `modelos.py` y en JFLAP (`jflap/*.jff`). El Supervisor implementa las mismas funciones de transición (`F_Alimentador`, `F_Robot`, ...); `pruebas_arduino/` comprueba que coinciden.

**Colores y frases del Ned2**

| Acción | Aro | Frase |
|---|---|---|
| Programa arrancado, espera START | blanco | "Robot ready. Waiting for start" |
| Calibrando (orden 111) | amarillo | "Calibrating" … "Ready" |
| Libre (DISPONIBLE) | cian | — |
| Plataforma → INSP1 / INSP2 | azul | "Fetching a piece for inspection one / two" |
| INSP1/INSP2 → pallet | verde | "Inspection one/two passed. Packing" |
| INSP1/INSP2 → cubo | magenta | "Inspection one/two rejected. Discarding" |
| Pallet lleno | naranja | "Pallet full. Conveyor on" … "Please place an empty pallet" |
| Fallo | rojo intermitente | "Error. Please restart the cell" |

> La voz usa la función `say()` del Ned2 (Google TTS): **el robot necesita Internet** (conectadlo a la Wi-Fi del aula desde Niryo Studio o a un router con Internet). Si no tiene, el programa lo avisa una vez y sigue: las frases se escriben en la terminal y el aro funciona igual.

---

## 1. Preparar el PC (una vez)

1. Instalad **Python 3.8 o superior** y el **Arduino IDE**.
2. Abrid una terminal en la carpeta e instalad las librerías: `pip install -r requirements.txt`
3. Prueba sin robot: `python test_robot_io.py`. Debe terminar con `TODAS LAS PRUEBAS DEL ROBOT SUPERADAS`.
4. (Opcional, necesita `g++`) Prueba de los dos Arduino juntos sin hardware: mirad `pruebas_arduino/LEEME.md`.

## 2. Cableado

Seguid **`docs/CABLEADO.md`** con `docs/diagramas/cableado_protoboard.png` y `docs/diagramas/conexiones_ned2.png`. En resumen:
- **I2C:** A4–A4, A5–A5 y GND entre los dos Arduino.
- **Ned2:**
  - D11, D12 y D10 del Supervisor van a DI1, DI2 y DI3;
  - DO1 y DO2 van a D2 y D3;
  - **GND del Ned2 al raíl GND**.
- **Sensores de metal:**
  - marrón al +9 V de la pila y azul a GND;
  - negro a D2 (INSP1) y D3 (INSP2) del Periférico.
  - **Medid antes el negro**: si da 9 V sin metal, poned un diodo.
- **Sensor IR de la plataforma:**
  - el sensor (cilindro amarillo) va al Ned2, que lo lee como DI5;
  - **DO3 del Ned2 a D4** del Supervisor.
- **Cable Ethernet** PC–Ned2 y **USB** de los dos Arduino al PC.

## 3. Cargar los programas

1. En el **Periférico**: abrid `arduino/periferico/periferico.ino` y pulsad Subir.
2. En el **Supervisor**: abrid `arduino/supervisor/supervisor.ino` y pulsad Subir. Ya viene con `SENSOR_ACTIVO_BAJO = false`, porque el sensor IR llega desde DO3 del Ned2.
3. En `config.py`:
   - la IP del robot (`169.254.200.200` por cable);
   - `SENSOR_PLATAFORMA_EN = "NED2"`, que ya viene así, y `SENSOR_PLATAFORMA_ACTIVO_BAJO` según cómo cambie DI5;
   - `CINTA_SENTIDO_ADELANTE`.

## 4. Layout (plano `docs/plano_layout_A3_escala_1-4.pdf`)

| Punto | X (cm) | Y (cm) | Z (cm) | Qué es |
|---|---|---|---|---|
| PLAT | −5 | −27 | 4,5 | Plataforma de alimentación (sensor IR en el soporte rojo) |
| INSP1 | 28 | 10 | 11 | Puesto 1: bobina derecha de la caja |
| INSP2 | 28 | 3 | 11 | Puesto 2: bobina izquierda de la caja |
| PAL1 / PAL2 / PAL3 | 0 | 32 / 27,5 / 23 | 10,5 | Huecos del pallet sobre la cinta (se llena del 1 al 3) |
| DESC | 16 | 1 | 15 | Encima del cubo de descarte |
| ESPERA | 14 | −6 | 25 | Pose alta de espera, fuera del detector |

Origen en el eje del robot. X va hacia el operador e Y hacia su derecha, que son los ejes del Ned2 cuando mira al operador. Son las cotas del plano; las poses reales se enseñan con `ensenar_posiciones.py` (apartado 5).

### 4.1 Cómo trazarlo y fijarlo
1. **Mesa y papel:** una sola mesa rígida (si son dos, unidlas por debajo). Papel de ≈ 82 × 78 cm, pegado por los cuatro lados.
2. **Robot primero:** frente (el lado opuesto a los conectores) mirando al operador. Dibujad el contorno de la base, pegad 4 escuadras y marcad el eje: es el origen.
3. **Ejes y alcance:** ejes X e Y, rejilla cada 10 cm y círculos de 15, 30 y 44 cm con un cordel.
4. **Puntos de trabajo:** cruz con su nombre en cada punto de la tabla. Colocad cada elemento sobre su cruz, dibujad su contorno y fijadlo con cinta de doble cara y **topes de cartón en L**:
   - **Plataforma**, con su sensor IR apuntando a la zona de la pieza.
   - **Caja del detector**, con la bobina 1 en INSP1 y la 2 en INSP2.
   - **Cubo de descarte.**
   - **Cinta**, con los **topes negros** que dejan el pallet siempre en el mismo sitio y un **tope al final** para que el pallet lleno no se caiga.
5. **Comprobación:** con `python ensenar_posiciones.py --probar` el robot pasa 5 cm por encima de cada punto. Si alguno no coincide, `python ensenar_posiciones.py PLAT` (por ejemplo) lo vuelve a enseñar a mano y actualiza `posiciones.json`.

### 4.2 Justificación del layout (texto base para el informe)
- **Todos los puntos están dentro del alcance del Ned2** (44 cm) y casi todos en la zona óptima de 15–30 cm.
- **Flujo corto y ordenado:**
  - la plataforma está a un lado, fuera del camino;
  - la caja de inspección está delante, con los dos puestos juntos;
  - el pallet y el descarte quedan a la misma distancia de INSP1 y de INSP2.
- **Dos puestos de inspección en paralelo:** los dos hacen los 7 s de detección de metal y el control aleatorio de calidad. Mientras uno mide, el robot carga el otro, así que las esperas de 7 s se solapan.
- **La cinta como salida de pallets:** el pallet lleno sale solo hacia el operador, que nunca entra en la zona del robot. Mientras tanto la celda sigue inspeccionando.
- **Operador fuera del alcance:** pone las piezas en la plataforma y maneja la celda desde el Monitor Serie del Supervisor.
- **Señalización:** el aro LED del Ned2 cambia de color con cada acción, y el robot dice en inglés lo que hace. El Monitor Serie del Supervisor muestra cada evento, el estado de todos los autómatas y el informe de producción.

---

## 5. Poses del robot

1. Encended el Ned2 y conectad el cable Ethernet.
2. `python ensenar_posiciones.py --comprobar`: dice qué poses son alcanzables, sin mover el robot.
3. Las que fallen, volved a enseñarlas a mano: `python ensenar_posiciones.py ESPERA PLAT INSP1 ...`. Poned la **pinza vertical**, a la altura de la pieza, y pulsad Enter.
4. `python ensenar_posiciones.py --probar`, hasta que diga **«todas las poses OK»**.

## 6. Puesta en marcha

> Antes de la primera puesta en marcha, probad cada módulo por separado con **`docs/PRUEBAS_POR_MODULOS.md`**.


1. Encended el Ned2 y conectad los dos Arduino por USB.
2. En una terminal: `python robot_ned2_io.py`. El aro se pone blanco y el robot dice "Robot ready. Waiting for start".
3. Abrid el **Monitor Serie del Supervisor** (9600 baudios) en el Arduino IDE.
4. Poned un **pallet vacío** entre los topes de la cinta y escribid **S** (START).
   - El robot calibra (amarillo) y queda libre (cian).
   - El Supervisor muestra `MARCHA`.
5. Id poniendo piezas en la plataforma:
   - cada pieza va a INSP1 o a INSP2, se mide 7 s y va al pallet o al cubo;
   - en el Monitor Serie del Supervisor sale cada evento, por ejemplo `[22.4 s] n | A1->A2 R2->R5 Q0->Q1 C2->C2`, y una línea por pieza: `PIEZA 3 | INSP2 | NOK METAL | CUBO | 14.8 s`.
6. Cuando el pallet se llena, la cinta lo saca 12 s. Recogedlo, poned uno vacío y escribid **C**.
7. Al segundo pallet sale **OBJETIVO CUMPLIDO** con las piezas descartadas. Escribid **X** (STOP) y **E** para ver el informe.

**Grabad un vídeo** de la demostración y **copiad el Monitor Serie** del Supervisor: es la traza de eventos y el informe de producción.

| Tecla en el Monitor Serie del Supervisor | Qué hace |
|---|---|
| `S` | START, reanudar tras STOP o rearmar tras FALLO |
| `X` | STOP: el robot acaba lo que tenga y no recibe más órdenes |
| `C` | Pallet vacío colocado (solo cuando la cinta ya ha sacado el lleno) |
| `E` | Estado de todos los autómatas e informe de producción |

| Síntoma | Solución |
|---|---|
| `Unable to connect to the robot : timed out` | Robot apagado, cable Ethernet o IP equivocada en `config.py`. |
| `El robot no acepta la orden` | ¿Está en marcha `robot_ned2_io.py`? Revisad los cables DI y el **GND común**. |
| El Supervisor muestra `Robot: 11 ERROR` | El robot ha fallado un movimiento. Retirad las piezas y escribid **S**: recalibra y sigue. |
| Habéis tenido que relanzar `robot_ned2_io.py` con el pallet a medias | Lanzadlo con `--hueco N`, el número que indica el Supervisor en el mensaje de FALLO; si no, dejaría la pieza encima de otra. |
| `El periferico no responde por I2C` | Cables A4, A5 y GND entre los Arduino. El Periférico debe tener cargado `periferico.ino`. |
| Siempre (o nunca) detecta metal | Medid el negro del sensor (apartado 3 de `CABLEADO.md`) y revisad `SENSOR_ACTIVO_BAJO` en `periferico.ino`. |
| No detecta las piezas de la plataforma | Mirad DI5 en Niryo Studio. Ajustad `SENSOR_PLATAFORMA_ACTIVO_BAJO` en `config.py` y revisad el cable de DO3 a D4. `robot_ned2_io.py` tiene que estar en marcha, porque es el que copia el sensor. |
| El robot no habla | El Ned2 no tiene Internet. El aro y la celda funcionan igual. |
| El pallet sale hacia el lado contrario | `CINTA_SENTIDO_ADELANTE` en `config.py`. |

---

## 7. Rúbrica del producto y cómo la cubre el proyecto

| Ítem (puntos) | Qué hay en el proyecto |
|---|---|
| 1. Layout (0,5) | Plano con cotas, contornos, topes y justificación (apartado 4) |
| 2. Sensores y señales (1) | Sensor IR de la plataforma y 2 sensores inductivos. Aro LED del Ned2 con un color por acción y voz en inglés. Monitor Serie con eventos e informe |
| 3. Software del Ned2 (1) | `robot_ned2_io.py`: protocolo DI/DO de 3 + 2 bits, 7 órdenes, cinta, aro, voz y fallos con rearme |
| 4. Sincronización y control (5,5) | Supervisor / Periférico por I2C y Supervisor / Ned2 por DI/DO, como en las prácticas 3 y 4. 7 autómatas, composición síncrona, control supervisor (órdenes controlables con prioridad), watchdog, parada ordenada y rearme |
| 5. Empacar 2 pallets (1) | G_L con objetivo de 2 pallets e informe de descartadas con su causa |
| 6. Optimización (1) | Dos puestos en paralelo: mientras uno mide 7 s, el robot carga el otro. El robot no espera al sensor si tiene un resultado que recoger. Se sigue trabajando mientras la cinta saca el pallet. Tiempo por pieza en el Monitor Serie |

## 8. Material para el informe

| Apartado | De dónde sale |
|---|---|
| Layout | `docs/diagramas/layout_celda.png` + foto + apartado 4.2 |
| Especificación formal (eventos, estados, f, x0, Xm) | `jflap/DIAGRAMAS_DE_ESTADOS.md` o `docs/ESPECIFICACION_FORMAL.md` |
| Diagramas de estados / JFLAP | `jflap/diagramas/estados_*.png`, `jflap/*.jff` |
| ¿DFA / NFA? | Apartado 3 de `jflap/DIAGRAMAS_DE_ESTADOS.md` |
| Programas, diseño modular y rutinas | `arduino/*/*.ino`, `robot_ned2_io.py`, `docs/diagramas/modular_*.png`, apartado 4 de `ESPECIFICACION_FORMAL.md` |
| Comunicaciones | Apartado 3 de `ESPECIFICACION_FORMAL.md` + `comunicaciones.png` + `secuencia_ciclo.png` |
| Cableado | `docs/CABLEADO.md` + `cableado_protoboard.png` + `conexiones_ned2.png` |
| Resultados | Copia del Monitor Serie del Supervisor (eventos + informe) + vídeo |
| Auto-calificación | Escribidla vosotros como gerente que ha contratado la celda |

Con las poses ya buenas, `python generar_documentacion.py` rehace el plano y todos los diagramas.

## 9. Entrega
1. **Informe en PDF**, con **participación y aportes individuales**. Si falta, hay penalización: la plantilla habla de un 50 % y el enunciado de un 80 % de la nota del informe.
2. **ZIP con los programas**: esta carpeta con vuestros `posiciones.json` y `config.py`.
3. **Demostración** de la celda completando 2 pallets.
