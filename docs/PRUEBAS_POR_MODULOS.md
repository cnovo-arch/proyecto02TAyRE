# Celda OCEANIX · Pruebas por módulos

Se prueba de lo más pequeño a lo más grande. **No paséis a la fase siguiente hasta que la anterior salga como se indica.** Si algo falla, el fallo está en lo último que habéis añadido.

Monitor Serie del Arduino IDE: **9600 baudios** y cualquier ajuste de fin de línea. Para ver los dos Arduino a la vez, abrid **dos ventanas del Arduino IDE**, cada una con su puerto COM.

---

## Fase 0 · Sin hardware (solo el PC)

| Paso | Qué hacer | Qué tiene que salir |
|---|---|---|
| 0.1 | `pip install -r requirements.txt` | Se instala `pyniryo` sin errores |
| 0.2 | `python test_robot_io.py` | `OK  calibrar, 3 piezas al pallet…`, `OK  movimientos por articulaciones…` y `TODAS LAS PRUEBAS DEL ROBOT SUPERADAS` |
| 0.2b | `python test_red_y_posiciones.py` | `TODAS LAS PRUEBAS DE RED Y POSICIONES SUPERADAS` |
| 0.3 | Arduino IDE, placa **Arduino Uno**: abrid `arduino/periferico/periferico.ino` y pulsad **Verificar** (✓) | `Compilación terminada`, sin errores |
| 0.4 | Lo mismo con `arduino/supervisor/supervisor.ino` | `Compilación terminada`. Si da error en `setWireTimeout`, actualizad **Arduino AVR Boards** en el Gestor de placas |
| 0.5 | (Opcional, con `g++`) `pruebas_arduino/LEEME.md` | `OK` en los 4 escenarios y `TRAZAS OK` |

## Fase 1 · Periférico solo (sensores de metal)

Montaje: el Periférico por USB y los dos sensores con la pila de 9 V. El Supervisor puede estar desconectado.

| Paso | Qué hacer | Qué tiene que salir |
|---|---|---|
| 1.1 | **Antes de conectar el negro** de cada sensor, medidlo sin metal (`CABLEADO.md`, apartado 3) | 0 V: se conecta directo. Unos 9 V: con el diodo |
| 1.2 | Subid `periferico.ino` y abrid su Monitor Serie | `=== PERIFERICO (INSP1 + INSP2) preparado, direccion I2C 8 ===` |
| 1.3 | Escribid **L** | `Aviso de los sensores: ACTIVADO`, `Sensor INSP1: sin metal` y `Sensor INSP2: sin metal` |
| 1.4 | Acercad una pieza metálica al sensor 1 y luego apartadla | `Sensor INSP1: METAL` y después `Sensor INSP1: sin metal`. Además se enciende el LED del sensor |
| 1.5 | Lo mismo con el sensor 2 | `Sensor INSP2: METAL` / `sin metal` |
| 1.6 | Pieza **con metal** sobre INSP1. Escribid **m** y después **q** | `INSP1 -> RESERVADO`, `INSP1 -> MIDIENDO 7 s` y, **a los 7 s**, `INSP1 -> RECHAZADA (METAL)` |
| 1.7 | Escribid **b** | `INSP1 -> LIBRE` |
| 1.8 | Pieza **sin metal** sobre INSP1: **m**, **q** | A los 7 s, `INSP1 -> VALIDA`. Una de cada cinco veces sale `RECHAZADA (CALIDAD)`: es el fallo aleatorio y es normal. Para vaciar el puesto: **j** si salió válida, **b** si salió rechazada |
| 1.9 | INSP2: **n**, **a** … y después **g** o **f** | Lo mismo con `INSP2` |
| 1.10 | Escribid **?** | Estado de cada puesto (L libre, R reservado, M midiendo, V válida, X rechazada) y lectura de cada pin |

Si falla:
- **Siempre `METAL` o nunca:** revisad la pila, el GND común y el diodo. Si el sensor funciona al revés, cambiad `SENSOR_ACTIVO_BAJO` en `periferico.ino`.
- **No responde a las teclas:** el Monitor Serie no está a 9600.

## Fase 2 · Supervisor + Periférico (I2C) + sensor IR

Montaje: A4–A4, A5–A5 y GND entre los dos Arduino. Los dos Arduino por USB. El sensor IR va al Ned2 y se prueba en las fases 3 y 4.

| Paso | Qué hacer | Qué tiene que salir en el Monitor Serie del **Supervisor** |
|---|---|---|
| 2.1 | Subid `supervisor.ino` | `=== SUPERVISOR OCEANIX preparado ===` y `ESTADO: A0 R0 I0 Q0 P0 L0 C0 \| robot 0 \| IR plataforma: vacia` |
| 2.2 | Esperad 5 s | **No** debe salir `!! El periferico no responde por I2C`. Si sale, revisad A4, A5, GND y que el Periférico tenga su programa |
| 2.3 | Escribid **E** | Línea `ESTADO: …` y el informe de producción (todo a 0) |
| 2.4 | (Si hay pulsadores) Al arrancar, mirad la línea `Pulsadores (reposo): D5=… D6=… D7=…`. Escribid **B** y pulsad START, STOP y PALLET | Cada pulsación da dos líneas: `D5 START  -> LOW   PULSADO` y `… suelto`. Si un botón no da nada: `CABLEADO.md`, pulsadores |


## Fase 3 · Cables entre el Supervisor y el Ned2

Montaje: robot encendido, cables DI/DO y **GND del Ned2 al raíl GND**. Conectad **Niryo Studio** al robot. **No** ejecutéis todavía `robot_ned2_io.py`.

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 3.1 | En Niryo Studio, abrid el panel de **entradas/salidas digitales**. En el Supervisor, escribid **T** | El Supervisor escribe `pin D11 -> DI1 en HIGH`, luego D12 → DI2 y luego D10 → DI3. En Niryo Studio se ve **DI1** en HIGH 3 s, después **DI2** y después **DI3**. Al final, `Fin de la prueba` con todos en LOW |
| 3.2 | En Niryo Studio, poned **DO1 en HIGH** | Supervisor: `Robot: 01 DISPONIBLE` |
| 3.3 | **DO1 en LOW** y **DO2 en HIGH** | `Robot: 10 OCUPADO` |
| 3.4 | **DO1 y DO2 en HIGH** | `Robot: 11 ERROR` |
| 3.5 | **DO1 y DO2 en LOW** | `Robot: 00 INICIANDO` |
| 3.6 | Poned una pieza (**sin metal**) delante del sensor amarillo y quitadla | En Niryo Studio cambia **DI5**. Anotad si se pone en LOW o en HIGH **con pieza** y ajustad `SENSOR_PLATAFORMA_ACTIVO_BAJO` en `config.py` (`True` si se pone en LOW) |
| 3.7 | En Niryo Studio, poned **DO3** en HIGH y después en LOW | Supervisor: `IR plataforma: PIEZA` y luego `IR plataforma: vacia` (más algún evento `d`) |
| 3.8 | Dejad **todas las DO en LOW**, desconectad Niryo Studio y pulsad **RESET** en el Supervisor | — |

Si falla:
- **Una entrada no cambia:** cable suelto o borne equivocado. Leed la etiqueta de cada borne.
- **Cambian dos a la vez:** hay dos cables cruzados.
- **No cambia nada:** falta el **GND común**.

## Fase 4 · Robot solo (programa Python)

| Paso | Qué hacer | Qué tiene que salir |
|---|---|---|
| 4.1 | `python buscar_ned2.py` | `>>> Ned2 en 192.168.x.y`, el robot dice "Hello. I am connected to the internet" y `VOZ OK`. Si hay varios robots, elegid el vuestro mirando Niryo Studio |
| 4.2 | `python ensenar_posiciones.py --comprobar` | Todos los lugares `OK`. Si dice `formato antiguo`: `python ensenar_posiciones.py --convertir` (una vez) |
| 4.3 | `python ensenar_posiciones.py --probar` | El robot va encima de cada punto (y baja si escribís `b`) y termina con `todos los lugares OK` |
| 4.4 | `python robot_ned2_io.py` | `Usando la IP de la última vez: 192.168.x.y`, `Conectando con el Ned2…`, **aro blanco** y el robot dice "Robot ready. Waiting for start" |
| 4.5 | Si el robot no habla | Tras dos fallos saldrá `[NED2] Aviso: el robot no puede hablar (...)`. Revisad la red con `buscar_ned2.py`; la celda funciona igual |
| 4.6 | Con el programa en marcha, poned una pieza en la plataforma y quitadla | Supervisor: `IR plataforma: PIEZA` y luego `vacia`. El robot copia el sensor en DO3 aunque todavía no se haya dado START |
| 4.7 | **Ctrl+C** y pulsad **RESET** en el Supervisor | `Programa detenido por el usuario` y el aro se apaga. Con el RESET se borra la pieza de la prueba |

## Fase 5 · Todo conectado, sin piezas

Montaje: los dos Arduino por USB, `python robot_ned2_io.py` en marcha, Monitor Serie del Supervisor abierto, **pallet vacío** en la cinta y plataforma vacía.

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 5.1 | Escribid **S** | **Supervisor:** `s \| C0->C1`, `>> INICIANDO…`, `i \| … R0->R1 …` y `Robot: 10 OCUPADO`. **Robot:** aro **amarillo**, `"Calibrating"`, calibra y dice `"Ready"`. **Supervisor:** `Robot: 01 DISPONIBLE`, `o \| R1->R2 C1->C2` y `>> MARCHA`. **Aro cian.** **Periférico:** `Fallos de calidad: 20 %` |
| 5.2 | Escribid **X** | `x \| C2->C3`, `>> PARADA…` y el informe |
| 5.3 | Escribid **S** | `s \| C3->C2`. Vuelve a MARCHA sin calibrar |

## Fase 6 · Piezas de una en una

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 6.1 | Pieza **sin metal** en la plataforma | **Supervisor:** `d`, `m` y `Pieza 1: plataforma -> INSP1`. **Robot:** aro **azul** y `"Fetching a piece for inspection one"`; la coge, la deja en INSP1 y sube a ESPERA. **Supervisor:** `p` y `q`. **Periférico:** `INSP1 -> MIDIENDO 7 s` |
| 6.2 | Esperad 7 s | **Periférico:** `VALIDA`. **Supervisor:** `y` y `j`. **Robot:** aro **verde**, `"Inspection one passed. Packing"`, la deja en **PAL1**. **Supervisor:** `t` y `PIEZA 1 \| INSP1 \| OK \| PAL1 \| … s` |
| 6.3 | Pieza **con metal** | … `z,M`, `b`, aro **magenta**, `"Inspection one rejected. Discarding"`, al cubo, `PIEZA 2 \| INSP1 \| NOK METAL \| CUBO` |
| 6.4 | Comprobad la precisión | La pinza coge y deja bien en cada punto. Si no, volved a enseñar esa pose |

## Fase 7 · Dos piezas en paralelo

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 7.1 | Poned una pieza y, **en cuanto el robot la deja en INSP1**, poned otra | **Supervisor:** `n` y `Pieza …: plataforma -> INSP2`. **Robot:** `"Fetching a piece for inspection two"` **mientras INSP1 sigue midiendo** |
| 7.2 | Esperad | Cada pieza va al pallet o al cubo en cuanto su puesto tiene resultado, primero la más antigua |

## Fase 8 · Pallet lleno y cinta

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 8.1 | Seguid hasta que entre la 3ª pieza válida | **Supervisor:** `>> PALLET 1 COMPLETO: la cinta lo saca (12 s)` y el informe. **Robot:** aro **naranja**, `"Pallet full. Conveyor on"`; la cinta funciona unos 12 s **hacia el lado correcto** (si no, cambiad `CINTA_SENTIDO_ADELANTE`) y después el robot dice `"Please place an empty pallet"`. **Supervisor:** `>> Ponga un pallet VACIO… escriba C` |
| 8.2 | Mientras tanto, poned más piezas | Se siguen inspeccionando. Las válidas **esperan en su puesto** y las rechazadas van al cubo |
| 8.3 | Retirad el pallet lleno, poned uno vacío y escribid **C** | `c \| P4->P0`. Las piezas que esperaban van al pallet nuevo |

## Fase 9 · Fallos y rearme

| Paso | Qué hacer | Qué tiene que pasar |
|---|---|---|
| 9.1 | En MARCHA, pulsad **Ctrl+C** en el programa del robot | **Supervisor:** `Robot: 00 INICIANDO`, `!! El programa del robot se ha parado`, `e,R \| … C2->C4` y `>> FALLO (robot)…` |
| 9.2 | Retirad las piezas de la pinza, de INSP1 y de INSP2. Volved a lanzar el programa del robot **con el hueco que dice el Supervisor** (`python robot_ned2_io.py --hueco N`) y escribid **S** | `s \| C4->C1`, el robot recalibra (amarillo) y la celda vuelve a `>> MARCHA` |
| 9.3 | En MARCHA, desenchufad el USB del Periférico | A los 3 s, `!! El periferico no responde por I2C` y `>> FALLO (periferico sin respuesta)` |
| 9.4 | Volved a enchufarlo, esperad 2 s y escribid **S** | La celda se rearma y sigue |

## Fase 10 · Producción completa (la demostración)

1. Pallet vacío y **S**. Id poniendo piezas, algunas con metal.
2. En el segundo pallet sale `>> OBJETIVO CUMPLIDO: 2 pallets. Piezas descartadas: N`.
3. Escribid **X** y **E**.
4. **Copiad todo el Monitor Serie del Supervisor** al informe: es la traza de eventos, una línea por pieza y el informe final. **Grabad el vídeo.**
