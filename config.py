# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : config.py
 Propósito: Parámetros del programa del robot (robot_ned2_io.py) y de
            ensenar_posiciones.py. AJUSTAR antes de usar.
            Los parámetros de los Arduino están al principio de cada .ino.
==============================================================================
"""

# --- Robot Ned2 ---------------------------------------------------------------
# 169.254.200.200 por cable Ethernet directo, 10.10.10.10 en el Wi-Fi del robot
NED2_IP = "169.254.200.200"
NED2_VELOCIDAD = 60                 # % de la velocidad máxima del brazo
FICHERO_POSICIONES = "posiciones.json"

# --- Voz y anillo LED ------------------------------------------------------------
# say() usa Google TTS: el ROBOT necesita Internet. Si no lo tiene, las frases
# solo se escriben en la terminal (el anillo LED funciona igual).
VOZ = True

# --- Cinta transportadora = SALIDA DE PALLETS LLENOS (conectada al Ned2) -------
CINTA_VELOCIDAD = 50                # % (1..100)
CINTA_SENTIDO_ADELANTE = False      # si el pallet sale hacia el lado contrario, poned True
T_EVACUAR_PALLET = 12.0             # s que funciona la cinta para sacar el pallet lleno

# --- Sensor IR de la plataforma ---------------------------------------------------
#   "NED2"    -> (montaje actual) sensor conectado al panel trasero del Ned2 (entrada DI5);
#                el programa del robot lo copia en DO3, que va al pin 4 del Supervisor
#                (en supervisor.ino: SENSOR_ACTIVO_BAJO = false)
#   "ARDUINO" -> sensor tipo FC-51 conectado directamente al pin 4 del Supervisor
#                (en supervisor.ino: SENSOR_ACTIVO_BAJO = true)
SENSOR_PLATAFORMA_EN = "NED2"
SENSOR_PLATAFORMA_PIN_NED2 = "DI5"
SENSOR_PLATAFORMA_ACTIVO_BAJO = True   # DI5 en LOW = pieza. Si en Niryo Studio DI5 se pone en HIGH con pieza, poned False

# --- Comunicación por DI/DO con el Arduino SUPERVISOR -----------------------------
T_SONDEO_ROBOT = 0.05               # s entre las dos lecturas de DI1-DI3
