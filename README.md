# Celda OCEANIX · TAyRE Proyecto 02

Empezad por **GUIA_PASO_A_PASO.md** y, para cablear, por **docs/CABLEADO.md**.

| Placa / equipo | Programa |
|---|---|
| Arduino SUPERVISOR (maestro I2C) | `arduino/supervisor/supervisor.ino` |
| Arduino PERIFÉRICO (esclavo I2C 8, sensores de metal) | `arduino/periferico/periferico.ino` |
| PC conectado al Ned2 | `python robot_ned2_io.py` |

```
pip install -r requirements.txt
python test_robot_io.py           # prueba del programa del robot sin robot
python ensenar_posiciones.py --comprobar
```
