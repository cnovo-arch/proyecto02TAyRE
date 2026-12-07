# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : config.py
 Propósito: Parámetros de la celda OCEANIX. AJUSTAR antes de usar.
==============================================================================
"""

# --- Robot Ned2 ---------------------------------------------------------------
# 10.10.10.10 si estáis en el Wi-Fi del robot, 169.254.200.200 por cable directo
NED2_IP = "169.254.200.200"
NED2_VELOCIDAD = 60                 # % de la velocidad máxima del brazo
FICHERO_POSICIONES = "posiciones.json"
# Tras dejar en estos lugares el robot sube a la pose ESPERA (alta). En INSP1
# es obligatorio (la pinza metálica no debe quedarse sobre el detector).
IR_A_ESPERA_TRAS = ("INSP1", "INSP2", "DESC")

# --- Cinta transportadora = SALIDA DE PALLETS LLENOS (conectada al Ned2) -------
CINTA_VELOCIDAD = 50                # % (1..100)
CINTA_SENTIDO_ADELANTE = True       # cambiad a False si el pallet se aleja del operador
T_EVACUAR_PALLET = 12.0             # s que funciona la cinta para sacar el pallet lleno

# --- Sensor de la plataforma de alimentación -----------------------------------
#   "ARDUINO" -> sensor IR conectado al Arduino del PANEL (pin D2)
#   "NED2"    -> sensor IR de Niryo conectado al robot (puerto C, entrada DI5)
SENSOR_PLATAFORMA_EN = "ARDUINO"
SENSOR_PLATAFORMA_PIN_NED2 = "DI5"
SENSOR_PLATAFORMA_ACTIVO_BAJO = True   # el IR de Niryo y el FC-51 dan LOW con objeto

# --- Nodo del robot (servidor TCP en este mismo PC) ---------------------------
NODO_ROBOT_HOST = "127.0.0.1"
NODO_ROBOT_PUERTO = 5005

# --- Arduinos (USB) -------------------------------------------------------------
# "AUTO": el programa pregunta a cada puerto "?" y cada Arduino responde con su
# nombre (ID,INSPECCION / ID,PANEL). También podéis poner el puerto a mano:
# Windows "COM3" | Linux "/dev/ttyACM0" | macOS "/dev/cu.usbmodem1101"
ARDUINO_INSPECCION_PUERTO = "AUTO"
ARDUINO_PANEL_PUERTO = "AUTO"
ARDUINO_BAUDIOS = 115200

# --- Inspección -------------------------------------------------------------------
PROB_FALLO_CALIDAD = 20             # % de piezas con fallo aleatorio de calidad (INSP2)

# --- Tiempos máximos (s) del coordinador (watchdog) -----------------------------
TIMEOUTS = {
    "C1": 120,      # calibración del robot
    "C3": 60,       # plataforma -> INSP1
    "C4": 15,       # detector de metales (dura >= 7 s)
    "C5": 60,       # INSP1 -> descarte
    "C6": 60,       # INSP1 -> INSP2
    "C7": 15,       # control de calidad
    "C9": 60,       # INSP2 -> pallet
    "C10": 60,      # INSP2 -> descarte
}

# --- Simulación ---------------------------------------------------------------------
SIM_T_MOVIMIENTO = 1.0              # s por cada pick o place simulado
SIM_T_INSPECCION = 7.0              # s de la inspección de metales simulada
SIM_T_CALIDAD = 2.0                 # s del control de calidad simulado
SIM_T_CALIBRACION = 2.0

# --- Registro ----------------------------------------------------------------------
CARPETA_LOGS = "logs"
