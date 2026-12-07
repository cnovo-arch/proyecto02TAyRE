# Proyecto 02 TAyRE · Celda robotizada OCEANIX S.A. "Inspección y empaque"
## Guía paso a paso (v3: plataforma + 2 puestos de inspección en paralelo + pallet sobre la cinta)

**Entrega: 10/12/2026 a las 19:00.** Hay que subir el informe en PDF y un ZIP con los programas, y hacer la demostración de la celda funcionando.

---

## 0. Qué hace la celda y cómo está organizada

```
                                    ┌─► INSP1: metales (>= 7 s) + calidad aleatoria ─┐
 operador ─► PLATAFORMA (sensor IR) ┤                                                ├─ válida ───Ned2─► PALLET sobre la cinta (3 huecos)
                                    └─► INSP2: metales (>= 7 s) + calidad aleatoria ─┘─ rechazada ─Ned2─► CUBO DE DESCARTE
 El robot deja la pieza en INSP1. Mientras INSP1 mide, si llega otra pieza la deja en INSP2.
 En cuanto un puesto tiene resultado, la lleva al pallet o al cubo. Si no llega ninguna pieza, no espera.
 Pallet lleno ─► la cinta lo saca 12 s hacia el operador ─► el operador pone uno vacío entre los topes y pulsa PALLET
 Objetivo: 2 pallets completos y nº de piezas descartadas (con su causa: metal o calidad).
```

Cada proceso es un **autómata finito determinista (máquina de Moore)**, definido una sola vez en `modelos.py`. Los mismos autómatas están en JFLAP (`jflap/*.jff`).

| Autómata | Proceso | Dónde se ejecuta |
|---|---|---|
| G_A | Alimentador (plataforma + sensor IR) | PC, `supervisor.py` |
| G_R | Robot Ned2 | PC, `nodo_ned2.py` (otra terminal) |
| G_I1 | Puesto INSP1: metales (>= 7 s) + calidad aleatoria | **Arduino 1**, `arduino/inspeccion/inspeccion.ino` |
| G_I2 | Puesto INSP2: metales (>= 7 s) + calidad aleatoria | **Arduino 1**, mismo programa |
| G_P | Pallet (3) sobre la cinta de salida (12 s) | PC, `supervisor.py` (la cinta se mueve a través del Ned2) |
| G_L | Lotes (objetivo de 2 pallets) | PC, `supervisor.py` |
| G_C | Coordinador (sincronización) | PC, `supervisor.py` |
| baliza | Pulsadores, baliza, zumbador y sensor de la plataforma | **Arduino 2**, `arduino/panel/panel.ino` |

**Lenguaje de comunicación:** una línea por mensaje. Los eventos son **las mismas letras que en JFLAP** (`m`, `q`, `y`, `k`...) y las órdenes auxiliares son palabras en mayúsculas (`CINTA,ON`, `LUZ,PALLET`). Está explicado en `docs/ESPECIFICACION_FORMAL.md`, apartado 3.

### Ficheros

| Fichero | Para qué sirve |
|---|---|
| `config.py` | **Lo primero que hay que editar**: IP del Ned2, dónde va el sensor de la plataforma, segundos de la cinta, % de fallos de calidad. |
| `posiciones.json` | Poses del robot sacadas del plano: PLAT, INSP1, INSP2, PAL1–3, DESC y ESPERA (en metros). |
| `supervisor.py` | **Programa principal** (coordinador, alimentador, pallet y lotes; bus de eventos). |
| `nodo_ned2.py` + `robot_ned2.py` | Robot y cinta con pyniryo. |
| `modelos.py` · `automata.py` · `protocolo.py` | Autómatas, motor de autómatas y lenguaje de comunicación. |
| `enlace_serie.py` | Comunicación con los Arduinos (detecta solos qué puerto es cada uno) y con el robot. |
| `simulacion.py` · `test_celda.py` | Celda simulada y pruebas automáticas. |
| `ensenar_posiciones.py` | Revisar o volver a enseñar las poses del robot. |
| `consola_serie.py` | Probar cada Arduino por separado. |
| `arduino/inspeccion/inspeccion.ino` · `arduino/panel/panel.ino` | Programas de los Arduinos (estructura del semáforo). |
| `jflap/` | `.jff` para JFLAP 7.1, diagramas de estados, cadenas de prueba y `DIAGRAMAS_DE_ESTADOS.md`. |
| `docs/` | Plano del layout (PDF A3 1:4), cableado (`CABLEADO.md`), diagramas y `ESPECIFICACION_FORMAL.md`. |
| `generar_documentacion.py` | Regenera `docs/` y `jflap/` si cambiáis `modelos.py` o `posiciones.json`. |

---

## 1. Preparar el PC (una vez)

1. Instalad **Python 3.8 o superior** y el **Arduino IDE**.
2. Descomprimid el ZIP y abrid una terminal en la carpeta. Instalad las librerías: `pip install -r requirements.txt`
3. Comprobad que todo funciona **sin hardware**: `python test_celda.py`. Debe terminar con `TODAS LAS PRUEBAS SUPERADAS`. La prueba:
   - simula una producción de 2 pallets con descartes por metal y por calidad;
   - comprueba que, mientras INSP1 mide, la siguiente pieza va a INSP2, y que con una sola pieza el robot no se queda esperando;
   - simula la salida del pallet por la cinta y dos piezas válidas esperando al pallet nuevo;
   - prueba STOP con el robot en movimiento, un fallo del robot con rearme y la pérdida del enlace;
   - comprueba que las trazas las aceptan los autómatas de JFLAP.

## 2. Ver la celda funcionando en simulación

```
python supervisor.py --sim
```

| Tecla + Enter | Acción |
|---|---|
| `s` | START (marcha o rearme) |
| `1` | Poner una pieza **sin metal** en la plataforma (si está ocupada, queda en la bandeja) |
| `2` | Poner una pieza **con metal** |
| `c` | Pallet vacío colocado (solo cuando la cinta ya ha sacado el lleno) |
| `x` | STOP (el robot acaba el movimiento que tenga y no hace más) |
| `e` | Estado e informe de producción |
| `fin` | Salir |

En `logs/` se guardan dos ficheros:
- `traza_celda.csv`: todas las transiciones de todos los autómatas;
- `produccion.csv`: una línea por pieza con puesto (INSP1/INSP2), resultado, causa, destino y tiempo de ciclo.

---

## 3. Layout (plano `docs/plano_layout_A3_escala_1-4.pdf`)

| Punto | X (cm) | Y (cm) | Z (cm) | Qué es |
|---|---|---|---|---|
| PLAT | −5 | −27 | 4,5 | Plataforma de alimentación (sensor IR en el soporte rojo) |
| INSP1 | 28 | 10 | 11 | Puesto 1: bobina derecha de la caja |
| INSP2 | 28 | 3 | 11 | Puesto 2: bobina izquierda de la caja |
| PAL1 / PAL2 / PAL3 | 0 | 32 / 27,5 / 23 | 10,5 | Huecos del pallet sobre la cinta (se llena del 1 al 3) |
| DESC | 16 | 1 | 15 | Encima del cubo de descarte |
| ESPERA | 14 | −6 | 25 | Pose alta de espera, fuera del detector |

Origen en el eje del robot. X va hacia el operador e Y hacia su derecha, que son los ejes del Ned2 cuando mira al operador. Estas cotas ya están en `posiciones.json`.

### 3.1 Cómo trazarlo y fijarlo
1. **Mesa y papel:** una sola mesa rígida (si son dos, unidlas por debajo). Papel de ≈ 82 × 78 cm, pegado por los cuatro lados.
2. **Robot primero:** frente (el lado opuesto a los conectores) mirando al operador. Dibujad el contorno de la base, pegad 4 escuadras y marcad el eje: es el origen.
3. **Ejes y alcance:** ejes X e Y, rejilla cada 10 cm y círculos de 15, 30 y 44 cm con un cordel.
4. **Puntos de trabajo:** cruz con su nombre en cada punto de la tabla. Colocad cada elemento sobre su cruz, dibujad su contorno y fijadlo con cinta de doble cara y **topes de cartón en L**:
   - **Plataforma**, con su sensor IR apuntando a la zona de la pieza.
   - **Caja del detector**, con la bobina 1 en INSP1 y la 2 en INSP2.
   - **Cubo de descarte.**
   - **Cinta**, con los **topes negros** que dejan el pallet siempre en el mismo sitio y un **tope al final** para que el pallet lleno no se caiga.
5. **Comprobación:** con `python ensenar_posiciones.py --probar` el robot pasa 5 cm por encima de cada punto. Si alguno no coincide, `python ensenar_posiciones.py PLAT` (por ejemplo) lo vuelve a enseñar a mano y actualiza `posiciones.json`.

### 3.2 Justificación del layout (texto base para el informe)
- **Todos los puntos están entre 16 y 32 cm del eje**, dentro del alcance de 44 cm y casi todos en la zona óptima de 15–30 cm. PAL1, a 32 cm, es válido.
- **Flujo corto y ordenado:**
  - la plataforma está a la izquierda, fuera del camino;
  - la caja del detector está delante, con los dos puestos juntos;
  - el pallet está a la derecha y el descarte en el centro, a la misma distancia de INSP1 y de INSP2.
- **Dos puestos de inspección en paralelo:** los dos hacen los 7 s de detector de metales y el control aleatorio de calidad. Mientras uno mide, el robot carga el otro, así que las esperas de 7 s se solapan y casi se duplica la producción.
- **La cinta como salida de pallets:** el pallet lleno sale solo hacia el operador, que nunca entra en la zona del robot para cambiarlo. Mientras tanto la celda sigue inspeccionando: las piezas válidas esperan en su puesto y las rechazadas van al cubo.
- **Operador fuera del alcance:** pone las piezas en la plataforma (zona de piezas por cargar a su izquierda), recoge los pallets llenos al final de la cinta y maneja el panel desde el borde de la mesa.
- **Detector protegido:** tras dejar una pieza el robot sube a ESPERA, y el Arduino no cuenta el tiempo de medida mientras el robot está cerca del detector, para que la pinza no falsee la medida.
- **Señalización:**
  - baliza: verde = marcha; ámbar intermitente = iniciando; ámbar/verde con pitido = pallet saliendo o falta pallet; rojo fijo = paro; rojo intermitente con zumbador = fallo;
  - LEDs de cada puesto: azul parpadeando = el robot trae la pieza, azul fijo = midiendo, verde = válida, rojo = rechazada con pitido;
  - anillo LED del Ned2 con el estado del robot.

---

## 4. Cableado de los dos Arduinos

Todo el detalle, agujero a agujero, está en **`docs/CABLEADO.md`** y `docs/diagramas/cableado_protoboard.png`.

- **Arduino 1 (inspección):**
  - detector de metales en D4 (un solo detector para los dos puestos; si tenéis dos, el segundo en D5 y `DETECTOR_UNICO = false`);
  - LEDs de INSP1 en D9/D10/D11 y de INSP2 en D6/D7/D8;
  - zumbador en D12.
- **Arduino 2 (panel):**
  - sensor IR de la plataforma en D2;
  - START/STOP/PALLET en D3/D4/D5;
  - baliza en D9/D10/D11 y zumbador en D12.
- **Detector de metales:** medid la tensión de su señal antes de conectarlo. Si supera 5 V, va con divisor de tensión.
- **Comprobación:** probad cada Arduino con `python consola_serie.py <PUERTO>`.

## 5. Robot y cinta

1. Conectad la **cinta (cable del lado del motor) al puerto A o B** del Ned2 con el robot apagado. Si el sensor del soporte rojo es el IR de Niryo, va al **puerto C** y en `config.py` ponéis `SENSOR_PLATAFORMA_EN = "NED2"`.
2. Conectad el PC al robot por la Wi-Fi del robot (`10.10.10.10`) o por cable (`169.254.200.200`, la que viene ya en `config.py`) y poned la IP en `config.py`. Si `nodo_ned2.py` da `timed out`, probad `ping` y `Test-NetConnection <IP> -Port 40001`.
3. Comprobad las poses con `python ensenar_posiciones.py --comprobar` y recorredlas con `python ensenar_posiciones.py --probar`.
   - **Yaw:** en `posiciones.json` está a 0; si la pinza no cierra por el lado corto de la pieza, volved a enseñar esa pose.
   - **Z:** son las del plano; comprobad que la pinza no choca.
4. Ajustad `T_EVACUAR_PALLET` (12 s) y `CINTA_SENTIDO_ADELANTE` para que el pallet llegue a la zona de pallets llenos. En v3 viene en `False` (sentido invertido); si el pallet va hacia el lado equivocado, ponedlo en `True`.

## 6. Puesta en marcha

**Paso A · Robot real, Arduinos simulados**
- Terminal 1: `python nodo_ned2.py`
- Terminal 2: `python supervisor.py --sin-arduinos`

Poned una pieza en la plataforma y pulsad `1` (o `2` si tiene metal).

**Paso B · Celda completa**
- Terminal 1: `python nodo_ned2.py`
- Terminal 2: `python supervisor.py`

1. Poned un pallet vacío entre los topes y pulsad **START**.
2. Id dejando piezas en la plataforma. La primera va a INSP1; si llega otra mientras INSP1 mide, va a INSP2. Cada pieza pasa ≥ 7 s en su puesto y después va al pallet (válida) o al cubo (metal o fallo de calidad). Si no ponéis más piezas, el robot recoge la que haya en cuanto tenga resultado.
3. Cuando el pallet se llena, la cinta lo saca (baliza ámbar/verde). Recogedlo, poned uno vacío y pulsad **PALLET**.
4. Al segundo pallet aparece **OBJETIVO CUMPLIDO** con las piezas descartadas y su causa. Pulsad STOP.

**Grabad un vídeo** de la demostración y guardad `logs/`.

| Síntoma | Solución |
|---|---|
| `Unable to connect to the robot : timed out` | Robot apagado, red equivocada o IP equivocada (paso 5.2). |
| `No encuentro el Arduino ...` | Cable USB o Monitor Serie abierto. También podéis poner el puerto a mano en `config.py`. |
| El robot no coge aunque haya pieza | El sensor de la plataforma no llega: `consola_serie.py` debe mostrar `d,1`. Revisad también `SENSOR_PLATAFORMA_EN`. |
| PALLET no hace nada | Solo se acepta cuando la cinta ya ha terminado de sacar el pallet lleno. |
| El pallet no llega o se pasa | `T_EVACUAR_PALLET`, `CINTA_SENTIDO_ADELANTE` y el tope final de la cinta. |
| Siempre (o nunca) detecta metal | `FERROSO_ACTIVO_BAJO` en `inspeccion.ino` y la sensibilidad del detector. |
| `TIMEOUT en ...` | Aumentad ese tiempo en `config.TIMEOUTS` (`R1`, `MOVIMIENTO` o `MEDIDA`). |
| Una pieza buena sale rechazada por METAL cuando hay dos en la caja | Con un solo detector, si las dos piezas llegan casi a la vez se rechazan las dos por seguridad. Subid la sensibilidad o separad más las bobinas; con dos detectores, `DETECTOR_UNICO = false`. |

---

## 7. Rúbrica del producto y cómo la cubre el proyecto

| Ítem (puntos) | Qué hay en el proyecto |
|---|---|
| 1. Layout (0,5) | Plano con cotas en 3D, contornos, topes y justificación (apartado 3) |
| 2. Sensores y señales (1) | Sensor IR de la plataforma y detector de metales. Baliza de 6 modos, 2 zumbadores, 6 LEDs de inspección y anillo LED del Ned2 |
| 3. Software del Ned2 (1) | `nodo_ned2.py` con G_R: 6 tipos de traslado en fases, cinta entre fases, errores |
| 4. Sincronización y control (5,5) | G_A alimentador, G_I1/G_I2 puestos de inspección, G_P pallet y cinta, G_R robot y G_C modo. Bus de eventos con composición síncrona, control supervisor (órdenes controlables con prioridad), watchdog, parada ordenada y rearme |
| 5. Empacar 2 pallets (1) | G_L con objetivo de 2 pallets e informe de descartadas con su causa |
| 6. Optimización (1) | Dos puestos de inspección en paralelo: mientras uno mide 7 s, el robot carga el otro. El robot no espera al sensor IR si tiene un resultado que recoger. La celda sigue trabajando mientras la cinta saca el pallet lleno. Tiempos por pieza en `produccion.csv` |

## 8. Material para el informe

| Apartado | De dónde sale |
|---|---|
| Layout | `docs/diagramas/layout_celda.png` + foto + apartado 3.2 |
| Especificación formal (eventos, estados, f, x0, Xm) | `jflap/DIAGRAMAS_DE_ESTADOS.md` o `docs/ESPECIFICACION_FORMAL.md` |
| Diagramas de estados / JFLAP | `jflap/diagramas/estados_*.png`, `jflap/*.jff` |
| ¿DFA / NFA? | Apartado 3 de `jflap/DIAGRAMAS_DE_ESTADOS.md` |
| Programa, diseño modular y rutinas | `supervisor.py`, `nodo_ned2.py`, `.ino`, `docs/diagramas/modular_*.png`, apartado 4 de `ESPECIFICACION_FORMAL.md` |
| Comunicaciones | Apartado 3 de `ESPECIFICACION_FORMAL.md` + `comunicaciones.png` + `secuencia_ciclo.png` |
| Cableado | `docs/CABLEADO.md` + `cableado_protoboard.png` + `conexiones_ned2.png` |
| Resultados | Informe de producción + `logs/produccion.csv` + vídeo |
| Auto-calificación | Escribidla vosotros como gerente que ha contratado la celda |

## 9. Entrega
1. **Informe en PDF**, con **participación y aportes individuales**. Si falta, hay penalización: la plantilla habla de un 50 % y el enunciado de un 80 % de la nota del informe.
2. **ZIP con los programas**: esta carpeta con vuestros `posiciones.json` y `config.py`.
3. **Demostración** de la celda completando 2 pallets.
