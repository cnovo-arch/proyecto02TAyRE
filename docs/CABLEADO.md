# Celda OCEANIX · Cableado paso a paso

Esquemas: `diagramas/cableado_protoboard.png` (los dos Arduino en la protoboard, agujero a agujero) y `diagramas/conexiones_ned2.png` (PC, Ned2, cinta y sensores). Los pines coinciden con `inspeccion.ino`, `panel.ino` y `config.py`.

## 0. Antes de empezar

- **Todo apagado y desconectado mientras se cablea**: los USB de los Arduino sin enchufar y el robot apagado.
- **Material:**
  - 2 Arduino UNO y 1 protoboard de 830 puntos;
  - 9 LED (azul, verde y rojo para cada una de las dos posiciones de inspección; verde, ámbar y rojo para la baliza) con 9 resistencias de 220 Ω;
  - 2 zumbadores **activos** (los pasivos no suenan con este programa);
  - 3 pulsadores de 6×6 mm;
  - cables de puente macho-macho;
  - un sensor IR FC-51 si el sensor de la plataforma va al Arduino;
  - un polímetro.
- **Cómo funciona la protoboard:**
  - Los 5 agujeros de una columna dentro de cada mitad (a–e o f–j) están unidos entre sí.
  - Los raíles largos de arriba y de abajo (+ rojo, − azul) recorren la placa a lo largo. En algunas placas están **cortados en el centro**: comprobadlo con el polímetro y, si es así, puenteadlos.
- **Reparto:** columnas 1–30 para el **Arduino 1 (inspección)** y columnas 32–63 para el **Arduino 2 (panel)**.
  - Los raíles **+ van separados**: el de arriba es el 5V del Arduino 1 y el de abajo el 5V del Arduino 2. **Nunca los unáis.**
  - Los raíles **− (GND) van unidos entre sí** con un cable en la columna 63.

## 1. Arduino 1 · INSPECCIÓN (columnas 1–30, mitad superior a–e)

| Componente | En la protoboard | Cable al Arduino 1 |
|---|---|---|
| Alimentación | Raíl + superior (col. 28) / raíl − superior (col. 30) | **5V** → raíl + · **GND** → raíl − |
| LED azul 1 (INSP1 reservado / midiendo) | Pata **larga** en **e2**, corta en **e3**. Resistencia 220 Ω de **a3** al raíl − | **D9** → **a2** |
| LED verde 1 (INSP1 válida) | Larga en **e5**, corta en **e6**. 220 Ω de **a6** al raíl − | **D10** → **a5** |
| LED rojo 1 (INSP1 rechazada) | Larga en **e8**, corta en **e9**. 220 Ω de **a9** al raíl − | **D11** → **a8** |
| LED azul 2 (INSP2 reservado / midiendo) | Larga en **e11**, corta en **e12**. 220 Ω de **a12** al raíl − | **D6** → **a11** |
| LED verde 2 (INSP2 válida) | Larga en **e14**, corta en **e15**. 220 Ω de **a15** al raíl − | **D7** → **a14** |
| LED rojo 2 (INSP2 rechazada) | Larga en **e17**, corta en **e18**. 220 Ω de **a18** al raíl − | **D8** → **a17** |
| Zumbador | Pata **+** en **e20**, − en **e23**. Cable de **a23** al raíl − | **D12** → **a20** |
| Detector de metales: señal | Hilo de señal en **a25** | **D4** → **b25** |
| Detector de metales: alimentación | Rojo → raíl + superior (col. 27), **solo si es de 5 V**. Negro/azul → raíl − (col. 26) | — |

Colocad los LED de INSP1 cerca de la bobina 1 (derecha de la caja) y los de INSP2 cerca de la bobina 2 (izquierda): así se ve qué posición está trabajando.

**Los dos puestos detectan metal.** Si vuestro detector tiene **una sola salida** (cable gris de 3 hilos), dejad `DETECTOR_UNICO = true` en `inspeccion.ino`: las dos bobinas van a la misma señal (D4) y el programa decide de qué pieza es el metal. Si tenéis **dos detectores con salida propia**, poned `DETECTOR_UNICO = false` y llevad la señal del segundo (INSP2) a **D5**, igual que la del primero (por ejemplo, hilo en **a24** y D5 en **b24**, con su divisor si hace falta).

### El detector de metales (cable gris de 3 hilos)
1. **Identificad los hilos**: normalmente rojo = +, negro o azul = GND, y el tercero = señal. Si el kit trae instrucciones o etiqueta, seguidlas.
2. **Averiguad su tensión de alimentación.** Si funciona a 5 V, alimentadlo desde el raíl + del Arduino 1. Si necesita 12–24 V, usad su propia fuente y **unid el GND de esa fuente al raíl GND**.
3. **Medid con el polímetro la tensión de la señal respecto a GND**, con y sin una pieza metálica sobre la bobina:
   - **≤ 5 V**: conexión directa, como en la tabla.
   - **> 5 V**: montad un **divisor de tensión**. La señal entra en **a25**, una resistencia de **10 kΩ** va de **c25** a **c29**, otra de **4,7 kΩ** va de **a29** al raíl GND, y el cable de **D4** se conecta en **b29** en lugar de b25. Así 12 V se reducen a unos 4 V.
4. Si con metal la señal pasa a **0 V**, dejad `FERROSO_ACTIVO_BAJO = true` en `inspeccion.ino`. Si pasa a nivel **alto**, ponedlo a `false`.

## 2. Arduino 2 · PANEL (columnas 32–63, mitad inferior f–j)

| Componente | En la protoboard | Cable al Arduino 2 |
|---|---|---|
| Alimentación | Raíl + inferior (col. 36) / raíl − inferior (col. 37) | **5V** → raíl + inferior · **GND** → raíl − inferior |
| LED verde (marcha) | Larga en **f34**, corta en **f35**. 220 Ω de **j35** al raíl − inferior | **D9** → **j34** |
| LED ámbar (espera / pallet) | Larga en **f38**, corta en **f39**. 220 Ω de **j39** al raíl − | **D10** → **j38** |
| LED rojo (paro / fallo) | Larga en **f42**, corta en **f43**. 220 Ω de **j43** al raíl − | **D11** → **j42** |
| Zumbador | **+** en **f46**, − en **f49**. Cable de **j49** al raíl − | **D12** → **j46** |
| Pulsador START | Patas en e52, e54, f52, f54 (a caballo de la ranura). Cable de **a54** al raíl − **superior** | **D3** → **j52** |
| Pulsador STOP | Patas en e56, e58, f56, f58. Cable de **a58** al raíl − superior | **D4** → **j56** |
| Pulsador PALLET | Patas en e60, e62, f60, f62. Cable de **a62** al raíl − superior | **D5** → **j60** |
| Unión de las tierras | Cable del raíl − superior (col. 63) al raíl − inferior (col. 63) | — |
| Sensor IR de la plataforma (FC-51) | VCC → raíl + inferior (col. 61), GND → raíl − inferior (col. 62) | OUT → **D2** (cable directo) |

**Pulsadores**: se usan **dos patas en diagonal**, abajo-izquierda al pin y arriba-derecha a GND. Así siempre se pasa por el interruptor, sea cual sea la orientación del pulsador. No llevan resistencia, porque el programa activa `INPUT_PULLUP`.

**Sensor de la plataforma**: va en el soporte rojo de la plataforma de alimentación, apuntando a la zona donde se deja la pieza. Ajustad su potenciómetro para que detecte la pieza y no la base; cuando detecta, se enciende su LED. Solo se usa si en `config.py` tenéis `SENSOR_PLATAFORMA_EN = "ARDUINO"`. Si el sensor del soporte rojo es el IR de Niryo, va al **puerto C** del robot (apartado 4) y no a la protoboard.

## 3. Cinta transportadora (salida de los pallets llenos)

En este layout la cinta **no trae piezas**: el pallet está **encima de la cinta, entre los topes**, al lado del robot. Cuando se llena, la cinta funciona **12 s** (`T_EVACUAR_PALLET` en `config.py`) y lo lleva hacia el operador.

1. **Con el robot apagado**, conectad el cable que sale del **lado del motor** de la cinta (conector 1) al **puerto A o B** de la parte trasera del Ned2 (control de cinta). El motor no va a ningún Arduino.
2. **No conectéis a la vez la caja de control** de la cinta, si la tenéis.
3. Si el pallet se aleja del operador en lugar de acercarse, cambiad `CINTA_SENTIDO_ADELANTE` en `config.py`. Ajustad los 12 s para que el pallet llegue a la zona de pallets llenos.
4. Poned un **tope al final de la cinta**. El robot solo puede parar la cinta entre dos movimientos, así que puede tardar unos segundos más de 12; el tope evita que el pallet se caiga.
5. Los **topes negros** a los lados del hueco del pallet sirven para que el pallet vacío quede siempre en el mismo sitio: así no hay que volver a enseñar PAL1, PAL2 y PAL3.

## 4. Entradas del Niryo Ned2 (panel trasero)

| Qué | Dónde | Nota |
|---|---|---|
| Fuente de alimentación y caja de seguridad (seta) | Entrada de alimentación | Dejadlas como vienen. Conectad siempre con el robot apagado |
| Cable de la cinta (lado del motor) | **Puerto A o B** (control de cinta) | Robot apagado al enchufar |
| Sensor IR de Niryo (si es el del soporte rojo de la plataforma) | **Puerto C** (sensor de infrarrojos) | El robot lo lee como **DI5**: LOW = pieza. En `config.py`: `SENSOR_PLATAFORMA_EN = "NED2"` |
| PC | Wi-Fi del robot (10.10.10.10) o cable RJ45 (169.254.200.200) | Poned la IP en `config.py` |
| DI1–DI3 / DO1–DO3 | — | **No se usan en este proyecto.** Son entradas NPN de 0–5 V y como máximo 5 mA: no conectéis nunca 12 V ni un Arduino sin GND común |

Con este diseño **no hay cables entre los Arduino y el Ned2**: los dos Arduino van por USB al PC, y el PC habla con el robot por Wi-Fi o Ethernet.

## 5. USB y comprobación

1. Revisad con el polímetro, en continuidad, que **no hay contacto entre +5V y GND** en ningún raíl.
2. Enchufad el Arduino 1 y el Arduino 2 al PC por USB. En `config.py` dejad los puertos en `"AUTO"`.
3. Probad cada Arduino con `python consola_serie.py <PUERTO>`:
   - **Arduino 1:**
     - `?` → `ID,INSPECCION,LIBRE/LIBRE`;
     - `PROB,0`, `m` (el azul 1 parpadea) y `q`: el azul 1 queda fijo unos 7,5 s y llega `y`; se enciende el verde 1; después `j`;
     - repetid con metal sobre la bobina 1: llega `z,METAL`, se enciende el rojo 1 y pita; después `b`;
     - `n` y `a`: lo mismo en INSP2 (`k` o `v,METAL`); después `g` o `f`;
     - `PROB,100`, `m` y `q` sin metal: llega `z,CALIDAD`; después `b`.
   - **Arduino 2:**
     - START, STOP y PALLET envían `s`, `x` y `c`;
     - poner una pieza en la plataforma envía `d,1`;
     - `LUZ,MARCHA` enciende el verde, `LUZ,PALLET` alterna ámbar y verde con pitido, y `LUZ,FALLO` hace parpadear el rojo con el zumbador.
4. Si un LED no se enciende, casi siempre está **al revés**: la pata larga debe ir a la columna del pin.
