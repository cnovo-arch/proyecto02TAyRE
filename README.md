# Celda OCEANIX · TAyRE Proyecto 02

Empezad por **GUIA_PASO_A_PASO.md** y, para cablear, por **docs/CABLEADO.md**. Los estados de cada dispositivo y cómo se conectan están en **docs/ESTADOS_Y_CONEXIONES.md**.

| Placa / equipo | Programa |
|---|---|
| Arduino SUPERVISOR (maestro I2C) | `arduino/supervisor/supervisor.ino` |
| Arduino PERIFÉRICO (esclavo I2C 8, sensores de metal) | `arduino/periferico/periferico.ino` |
| PC en la LAN de la mesa, igual que el Ned2 | `python robot_ned2_io.py` (busca el robot solo) |

```
pip install -r requirements.txt
python test_robot_io.py           # prueba del programa del robot sin robot
python test_red_y_posiciones.py   # prueba de la búsqueda del robot y de las posiciones, sin robot
python buscar_ned2.py             # busca el Ned2 en la LAN y prueba su voz
python ensenar_posiciones.py --comprobar   # revisa posiciones.json (sin robot)
python ensenar_posiciones.py --convertir   # una vez: pasa las poses antiguas a articulaciones
python analisis_composicion.py    # composición de los 7 autómatas: sin bloqueo
```
