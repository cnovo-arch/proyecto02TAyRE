# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : config.py
 Propósito: Parámetros del programa del robot (robot_ned2_io.py),
            ensenar_posiciones.py, buscar_ned2.py y probar_io_ned2.py.
            AJUSTAR antes de usar.
            Los parámetros de los Arduino están al principio de cada .ino.
==============================================================================
"""

# --- Robot Ned2: red ----------------------------------------------------------------
# "auto"            -> (montaje actual) Ned2 y PC conectados a la LAN de la mesa. La IP
#                      la da el router (DHCP) y puede cambiar: el programa busca el robot
#                      solo (red_ned2.py) y recuerda la última IP en ultima_ip_ned2.txt.
# "192.168.x.y"     -> IP fija que veis en Niryo Studio (más rápido; si cambia, poned "auto").
# "169.254.200.200" -> cable directo PC-robot (sin Internet en el robot: no habla).
# "10.10.10.10"     -> PC conectado al Wi-Fi propio del robot (hotspot).
NED2_IP = "10.10.10.10"         # Wi-Fi propio del robot (hotspot): IP fija
NED2_PUERTO = 40001                 # puerto TCP del servidor de pyniryo en el Ned2
FICHERO_ULTIMA_IP = "ultima_ip_ned2.txt"

NED2_VELOCIDAD = 80                 # % de la velocidad máxima del brazo (antes 60)

# --- Posiciones (ensenar_posiciones.py) ------------------------------------------------
FICHERO_POSICIONES = "posiciones.json"
ALTURA_APROXIMACION = 0.06          # m por encima del punto de agarre/dejada (se baja en vertical)

# --- Voz y anillo LED -----------------------------------------------------------------
# say() usa Google TTS: el ROBOT necesita Internet (por eso va a la LAN de la mesa).
# Si falla 2 veces seguidas, las frases solo se escriben en la terminal.
VOZ = True
OBJETIVO_PALLETS = 2                # al llenar este pallet, el robot da la misión por terminada
VOLUMEN = 200                       # volumen del altavoz del Ned2: 100 = normal, hasta 200 = amplificado

# --- Cinta transportadora = SALIDA DE PALLETS LLENOS (conectada al Ned2) -------------
CINTA_VELOCIDAD = 50                # % (1..100)
CINTA_SENTIDO_ADELANTE = True       # sentido de la maqueta (antes False); si sale al revés, poned False
T_EVACUAR_PALLET = 8.5             # s que funciona la cinta para sacar el pallet lleno

# --- Sensor IR de la plataforma ---------------------------------------------------------
#   "NED2"    -> (montaje actual) sensor conectado al panel trasero del Ned2 (entrada DI5);
#                el programa del robot lo copia en DO3, que va al pin 4 del Supervisor
#                (en supervisor.ino: SENSOR_ACTIVO_BAJO = false)
#   "ARDUINO" -> sensor tipo FC-51 conectado directamente al pin 4 del Supervisor
#                (en supervisor.ino: SENSOR_ACTIVO_BAJO = true)
SENSOR_PLATAFORMA_EN = "NED2"
SENSOR_PLATAFORMA_PIN_NED2 = "DI5"
SENSOR_PLATAFORMA_ACTIVO_BAJO = True   # DI5 en LOW = pieza. Si en Niryo Studio DI5 se pone en HIGH con pieza, poned False

# --- Aviso de PALLET NUEVO -------------------------------------------------------------
# Sin cable (por defecto): el robot sabe que ha llenado un pallet y queda en
# "esperando pallet". Como el Supervisor no puede mandar j ni g sin pallet (P4), la
# primera j/g que llega después significa que el operador ya ha pulsado C: el robot
# dice "New pallet placed. Resuming packing" y sigue con las frases de siempre.
# Opcional, para decirlo en el mismo instante de C: cable D8 del Supervisor -> AI1 del
# Ned2 y poned aquí "AI1" (más de 2,5 V = aviso).
AVISO_PALLET_PIN_NED2 = ""
AVISO_PALLET_UMBRAL_V = 2.5

# --- Comunicación por DI/DO con el Arduino SUPERVISOR ---------------------------------
T_SONDEO_ROBOT = 0.05               # s entre las dos lecturas de DI1-DI3
