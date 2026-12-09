# Pruebas de los dos Arduino sin hardware

`celda_sim.cpp` compila **los dos programas tal cual** (`arduino/supervisor/supervisor.ino` y
`arduino/periferico/periferico.ino`) para el PC. `Arduino.h` y `Wire.h` son una imitación de
las librerías de Arduino:
- las dos placas se comunican por un I2C simulado;
- un Ned2 simulado sigue el mismo protocolo DI/DO que `robot_ned2_io.py`;
- un "mundo" simulado pone piezas (con o sin metal) en la plataforma y en los sensores.

Escenarios:
- `produccion`:
  - una pieza sola (el robot no espera a otra);
  - dos piezas en paralelo (la segunda va a INSP2 mientras INSP1 mide);
  - producción hasta 2 pallets con piezas con metal y fallos de calidad;
  - STOP.
- `fallo`: el robot falla al coger, la celda pasa a FALLO, se rearma con S y sigue.
- `stop`: STOP con el robot en movimiento; la celda acaba el movimiento, no da más órdenes y reanuda con S.
- `modulos`: las ayudas de prueba (teclas L, m, q y ? del Periférico; tecla T y aviso del sensor IR del Supervisor).

`comprobar_trazas.py` lee lo que el Supervisor escribe en el Monitor Serie y comprueba que cada
evento está definido en los autómatas de `modelos.py` / JFLAP y que los estados coinciden.

Necesita `g++` (Linux, macOS, o MinGW / WSL en Windows):

```
cd pruebas_arduino
g++ -std=c++17 -I. -o celda_sim celda_sim.cpp
./celda_sim produccion eco      # "eco" muestra el Monitor Serie de las dos placas
./celda_sim fallo
./celda_sim stop
./celda_sim modulos
python comprobar_trazas.py traza_*.txt
```
