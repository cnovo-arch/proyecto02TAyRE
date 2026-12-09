# Celda OCEANIX · Cableado (arquitectura Supervisor / Periférico)

Es el mismo esquema que en las prácticas de IoT:
- el **Arduino SUPERVISOR** es el maestro I2C (como en P03E04 y P04E01) y habla con el Ned2 por cables DI/DO (como en P04E02);
- el **Arduino PERIFÉRICO** es el esclavo I2C con dirección 8 y lleva los dos sensores de metal.

**No hay LEDs, resistencias ni zumbadores en la protoboard.** El estado se ve en el anillo LED del Ned2, que además dice en inglés lo que hace, y en el Monitor Serie del Supervisor.

Esquemas:
- `diagramas/cableado_protoboard.png`: los dos Arduino, la protoboard, los sensores, la pila de 9 V y el I2C;
- `diagramas/conexiones_ned2.png`: el Supervisor con el Ned2, el PC y la cinta.

> **Regla de oro:** cablead con **todo apagado**: robot apagado, Arduinos sin USB y pila sin conectar. Al final, **todos los GND unidos**: Supervisor, Periférico, Ned2, pila y sensores.

---

## 0. Qué Arduino es cada uno

Elegid uno como **SUPERVISOR** y otro como **PERIFÉRICO** y ponedles una etiqueta.
- El **Periférico** es el que lleva los sensores de metal. En vuestra foto, el que ya tiene el cable gris del sensor.
- Cargad `arduino/supervisor/supervisor.ino` en el Supervisor y `arduino/periferico/periferico.ino` en el Periférico (apartado 6).

## 1. Raíles de la protoboard

| Raíl | Qué lleva | Se conecta a |
|---|---|---|
| Arriba **+** | **+9 V de la pila** | Polo + de la pila y cable **marrón** de los dos sensores |
| Arriba **−** | **GND** | Polo − de la pila y cable **azul** de los dos sensores |
| Abajo **+** | Libre | No hace falta: el sensor IR va al Ned2 |
| Abajo **−** | **GND** | **GND** del Supervisor, **GND** del Periférico y **GND del Ned2** |

- Unid los dos raíles **GND** (arriba y abajo) con un cable negro en un extremo de la protoboard.
- **Nunca** unáis el raíl de +9 V con el de +5 V ni con ningún pin del Arduino.

## 2. Arduino SUPERVISOR

| Pin del Supervisor | Va a | Para qué |
|---|---|---|
| **A4 (SDA)** | **A4** del Periférico | I2C, datos (cable verde) |
| **A5 (SCL)** | **A5** del Periférico | I2C, reloj (cable naranja) |
| **GND** | Raíl GND de abajo | GND común |
| **D11** | **DI1** del Ned2 | Orden, bit 0 |
| **D12** | **DI2** del Ned2 | Orden, bit 1 |
| **D10** | **DI3** del Ned2 | Orden, bit 2 |
| **D2** | **DO1** del Ned2 | Estado del robot, bit 0 |
| **D3** | **DO2** del Ned2 | Estado del robot, bit 1 |
| **D4** | **DO3** del Ned2 | Hay pieza en la plataforma: el robot copia aquí su sensor IR (apartado 5) |
| D5 / D6 / D7 (opcional) | Pulsador START / STOP / PALLET, cada uno con su otra pata a GND | Si no ponéis pulsadores, se manda desde el Monitor Serie |

El Arduino UNO R3 también tiene **SDA y SCL** en la fila de arriba, junto a AREF. Son los mismos pines que A4 y A5, así que podéis usar cualquiera de los dos, como en vuestra foto.

## 3. Arduino PERIFÉRICO y los dos sensores de metal

| Pin del Periférico | Va a |
|---|---|
| **D2** | Cable **negro** (señal) del sensor de **INSP1** |
| **D3** | Cable **negro** (señal) del sensor de **INSP2** |
| **A4 / A5** | A4 / A5 del Supervisor |
| **GND** | Raíl GND |

Cada sensor inductivo tiene 3 hilos y salida NPN, como el de la práctica 3:
- **Marrón (+)** al raíl de **+9 V**.
- **Azul (−)** al raíl **GND**.
- **Negro (señal)** a una columna libre de la protoboard: por ejemplo, la columna 40 para INSP1 y la 45 para INSP2. Desde esa columna, un cable va al pin D2 (o D3) del Periférico.

**Pila de 9 V:** el polo + va al raíl de +9 V y el polo − al raíl GND, el mismo GND de los Arduinos y del Ned2.

### Comprobación obligatoria antes de conectar el negro al Arduino
1. Conectad la pila y los cables marrón y azul, pero **dejad el negro suelto**.
2. Con el polímetro, medid el **negro respecto a GND sin metal delante**.
   - **0 V o casi nada:** el sensor es NPN de colector abierto. Conectad el negro directamente al pin. El programa activa la resistencia interna con `INPUT_PULLUP`, como en P03E03.
   - **Unos 9 V:** el sensor lleva su propia resistencia a +9 V. Si lo conectáis así, **quemaríais el pin**. Poned un **diodo 1N4148 en serie**: la **raya** hacia el sensor y la otra pata hacia el cable que va al Arduino. Con el diodo, sin metal el pin lee HIGH (5 V de la resistencia interna) y con metal lee LOW (unos 0,7 V).
3. Acercad una pieza metálica: el LED del sensor debe encenderse.

Si un sensor funciona al revés (con metal da HIGH), cambiad `SENSOR_ACTIVO_BAJO` en `periferico.ino` para ese puesto.

## 4. Ned2: entradas y salidas digitales (como en P04E02)

En la parte de atrás del Ned2 están los bornes **DIGITAL INPUT** (DI1, DI2, DI3) y **DIGITAL OUTPUT** (DO1, DO2, DO3), cada uno con su GND. **Leed la etiqueta impresa encima de cada borne**: el orden puede cambiar.

| Borne del Ned2 | Pin del Supervisor | Cable |
|---|---|---|
| **DI1** | D11 | Rojo |
| **DI2** | D12 | Rojo |
| **DI3** | D10 | Rojo |
| **DO1** | D2 | Amarillo |
| **DO2** | D3 | Amarillo |
| **DO3** | D4 (copia del sensor IR de la plataforma) | Morado |
| **GND** (de DIGITAL INPUT o de DIGITAL OUTPUT) | Raíl **GND** de la protoboard | **Negro: imprescindible** |

Límites del Ned2:
- **DI1–DI3:** entradas NPN de 0–5 V y como máximo 5 mA. El Arduino les da 0 o 5 V, igual que en la práctica 4.
- **DO1–DO3:** salidas PNP de 0–5 V.
- **Nunca** llevéis 9 V ni 12 V a estos bornes.

## 5. Sensor IR de la plataforma (elegid uno)

En vuestro montaje, **el sensor IR (el cilindro amarillo del soporte rojo) y la cinta van obligatoriamente al Ned2**:
- el sensor va a su conector del panel trasero del robot, que lo lee como entrada **DI5**;
- la cinta va a su borne **CONVEYOR**;
- **DO3** del Ned2 va al **pin D4** del Supervisor.

El programa del robot lee el sensor y lo copia en DO3, así que el Supervisor lo recibe en D4. Los programas ya vienen preparados para esto:
- `config.py`: `SENSOR_PLATAFORMA_EN = "NED2"`;
- `supervisor.ino`: `SENSOR_ACTIVO_BAJO = false`.

Comprobad en Niryo Studio cómo cambia **DI5** al poner una pieza delante del sensor:
- si pasa a **LOW** con pieza, dejad `SENSOR_PLATAFORMA_ACTIVO_BAJO = True` en `config.py`;
- si pasa a **HIGH**, ponedlo en `False`.

Probad también con una pieza **sin metal**. Si el sensor solo la ve cuando es metálica, es inductivo y no os sirve para la plataforma.

Si algún día usáis un sensor FC-51 conectado directamente al Arduino: VCC a 5V, GND a GND y OUT a D4. En ese caso, `SENSOR_ACTIVO_BAJO = true` y `SENSOR_PLATAFORMA_EN = "ARDUINO"`.

## 6. Cinta, red y USB

1. Con el robot **apagado**, conectad el cable de la cinta (el del **lado del motor**) al borne **CONVEYOR** del Ned2. Poned un **tope al final de la cinta**.
2. Conectad el **cable Ethernet** entre el PC y el Ned2. **Sí hace falta**: el programa `robot_ned2_io.py` se ejecuta en el PC y mueve el robot por red (IP `169.254.200.200`), igual que en la práctica 4. También vale la Wi-Fi del robot (IP `10.10.10.10`, cambiadla en `config.py`).
3. Conectad los **dos Arduino por USB** al PC. Les da corriente y permite cargar los programas y ver el Monitor Serie.

## 7. Comprobación por partes

Seguid **`docs/PRUEBAS_POR_MODULOS.md`**: cada módulo se prueba por separado (Periférico solo, Supervisor + Periférico, cables al Ned2, robot solo) y después todo junto.
