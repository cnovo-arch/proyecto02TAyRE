# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : modelos.py
 Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
 Propósito: ESPECIFICACIÓN FORMAL de todos los procesos de la celda (layout
            v2: plataforma de alimentación, inspección en 2 posiciones y
            pallet sobre la cinta de salida). Es la ÚNICA fuente de verdad:
            la usan supervisor.py, nodo_ned2.py, simulacion.py, las pruebas
            y el generador de diagramas / ficheros JFLAP (jflap/).

   Cada proceso es un autómata finito determinista G = (X, E, f, x0, Xm)
   con salidas por estado (máquina de Moore):
     G_A  alimentador (plataforma + sensor IR)   -> PC (supervisor.py)
     G_R  robot Ned2                            -> nodo_ned2.py
     G_I1 inspección 1: metales (>= 7 s)        -> Arduino 1 (inspeccion.ino)
     G_I2 inspección 2: calidad aleatoria       -> Arduino 1 (inspeccion.ino)
     G_P  pallet + cinta de salida (12 s)       -> PC
     G_L  lotes (objetivo 2 pallets)            -> PC
     G_C  coordinador (sincronización)          -> PC

   Alfabeto común: UNA LETRA POR EVENTO (igual que en JFLAP). Esas mismas
   letras son el lenguaje de comunicación entre PC, robot y Arduinos.
==============================================================================
"""
from automata import Automata

# =============================================================================
# ALFABETO GLOBAL: una letra por evento (26 letras, todas usadas)
# =============================================================================
EVENTOS = {
    "s": ("START", "Pulsador START (marcha / rearme)", "Operador"),
    "x": ("STOP", "Pulsador STOP (se memoriza y se atiende al acabar el ciclo)", "Operador"),
    "c": ("PALLET_COLOCADO", "Pulsador PALLET: hay un pallet vacío entre los topes de la cinta", "Operador"),
    "d": ("PIEZA_DETECTADA", "El sensor IR de la plataforma ve una pieza", "Sensor plataforma"),
    "h": ("HAY_PIEZA", "Condición: el alimentador está en CON_PIEZA", "Alimentador"),
    "i": ("INICIAR_ROBOT", "Orden: calibrar el robot e ir a ESPERA", "Coordinador"),
    "o": ("ROBOT_OK", "El robot está calibrado y en ESPERA", "Robot"),
    "e": ("ERROR", "Fallo del robot, pérdida de enlace o timeout", "Robot / watchdog"),
    "m": ("MOVER_PLAT_INSP1", "Orden: llevar la pieza de la plataforma a INSP1", "Coordinador"),
    "n": ("MOVER_INSP1_INSP2", "Orden: llevar la pieza sin metal de INSP1 a INSP2", "Coordinador"),
    "b": ("MOVER_INSP1_DESC", "Orden: llevar la pieza con metal de INSP1 al descarte", "Coordinador"),
    "j": ("MOVER_INSP2_PALLET", "Orden: llevar la pieza conforme de INSP2 al pallet", "Coordinador"),
    "f": ("MOVER_INSP2_DESC", "Orden: llevar la pieza con fallo de calidad al descarte", "Coordinador"),
    "p": ("COGIDA_PLAT", "El robot ha cogido la pieza de la plataforma", "Robot"),
    "q": ("DEJADA_INSP1", "El robot ha dejado la pieza en INSP1 y se ha apartado", "Robot"),
    "r": ("COGIDA_INSP1", "El robot ha cogido la pieza de INSP1", "Robot"),
    "a": ("DEJADA_INSP2", "El robot ha dejado la pieza en INSP2 y se ha apartado", "Robot"),
    "g": ("COGIDA_INSP2", "El robot ha cogido la pieza de INSP2", "Robot"),
    "t": ("DEJADA_PALLET", "El robot ha dejado la pieza en el pallet", "Robot"),
    "u": ("DEJADA_DESC", "El robot ha soltado la pieza en el cubo de descarte", "Robot"),
    "y": ("SIN_METAL", "INSP1: t >= 7 s y el detector no ha visto metal", "Inspección 1"),
    "z": ("CON_METAL", "INSP1: t >= 7 s y el detector ha visto metal", "Inspección 1"),
    "k": ("CALIDAD_OK", "INSP2: control aleatorio de calidad superado", "Inspección 2"),
    "v": ("CALIDAD_NOK", "INSP2: fallo aleatorio de los parámetros de calidad", "Inspección 2"),
    "l": ("HAY_HUECO", "Condición: hay pallet y le queda hueco (pallet en P0, P1 o P2)", "Pallet"),
    "w": ("PALLET_EVACUADO", "La cinta ha funcionado 12 s y el pallet lleno ha salido", "Pallet (temporizador)"),
}

# =============================================================================
# AUTÓMATAS  (estados: id -> (nombre, significado, salidas en ese estado))
# =============================================================================
AUTOMATAS = [
    {
        "clave": "1_alimentador", "titulo": "G_A · ALIMENTADOR (plataforma + sensor IR)",
        "estados": {
            "A0": ("VACIA", "No hay pieza en la plataforma", "—"),
            "A1": ("CON_PIEZA", "Hay una pieza esperando al robot", "—"),
        },
        "trans": [("A0", "d", "A1"), ("A1", "p", "A0")],
        "x0": "A0", "xm": ["A0"],
    },
    {
        "clave": "2_robot", "titulo": "G_R · ROBOT NED2",
        "estados": {
            "R0": ("SIN_CALIBRAR", "Robot encendido, sin calibrar", "anillo blanco"),
            "R1": ("CALIBRANDO", "Calibrando y yendo a ESPERA", "anillo ámbar"),
            "R2": ("EN_ESPERA", "Pinza vacía y libre, esperando orden", "anillo verde"),
            "R3": ("COGIENDO_PLAT", "Pick en la plataforma", "anillo azul"),
            "R4": ("DEJANDO_INSP1", "Place en INSP1 y vuelta a ESPERA", "anillo azul"),
            "R5": ("COGIENDO_INSP1_OK", "Pick en INSP1 (destino INSP2)", "anillo azul"),
            "R6": ("DEJANDO_INSP2", "Place en INSP2 y vuelta a ESPERA", "anillo azul"),
            "R7": ("COGIENDO_INSP1_NOK", "Pick en INSP1 (destino descarte)", "anillo azul"),
            "R8": ("COGIENDO_INSP2_OK", "Pick en INSP2 (destino pallet)", "anillo azul"),
            "R9": ("DEJANDO_PALLET", "Place en el hueco libre del pallet", "anillo azul"),
            "R10": ("COGIENDO_INSP2_NOK", "Pick en INSP2 (destino descarte)", "anillo azul"),
            "R11": ("DEJANDO_DESC", "Soltar encima del cubo de descarte", "anillo azul"),
            "R12": ("FALLO", "Error de movimiento; espera rearme", "anillo rojo"),
        },
        "trans": [("R0", "i", "R1"), ("R1", "o", "R2"), ("R2", "i", "R1"),
                  ("R2", "m", "R3"), ("R3", "p", "R4"), ("R4", "q", "R2"),
                  ("R2", "n", "R5"), ("R5", "r", "R6"), ("R6", "a", "R2"),
                  ("R2", "b", "R7"), ("R7", "r", "R11"),
                  ("R2", "j", "R8"), ("R8", "g", "R9"), ("R9", "t", "R2"),
                  ("R2", "f", "R10"), ("R10", "g", "R11"), ("R11", "u", "R2")]
                 + [(x, "e", "R12") for x in ("R1", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11")]
                 + [("R12", "i", "R1")],
        "x0": "R0", "xm": ["R2"],
    },
    {
        "clave": "3_inspeccion_metal", "titulo": "G_I1 · INSPECCIÓN 1: DETECTOR DE METALES (>= 7 s)",
        "estados": {
            "I0": ("LIBRE", "INSP1 vacía", "LEDs OFF"),
            "I1": ("MIDIENDO", "Pieza en INSP1: muestreo del detector durante >= 7 s", "LED azul 1"),
            "I2": ("SIN_METAL", "Resultado: sin metal; espera a que el robot la recoja", "LED verde 1"),
            "I3": ("CON_METAL", "Resultado: con metal; espera a que el robot la recoja", "LED rojo 1 + pitido"),
        },
        "trans": [("I0", "q", "I1"), ("I1", "y", "I2"), ("I1", "z", "I3"),
                  ("I2", "r", "I0"), ("I3", "r", "I0"),
                  ("I0", "s", "I0"), ("I1", "s", "I0"), ("I2", "s", "I0"), ("I3", "s", "I0")],
        "x0": "I0", "xm": ["I0"],
    },
    {
        "clave": "4_inspeccion_calidad", "titulo": "G_I2 · INSPECCIÓN 2: CONTROL ALEATORIO DE CALIDAD",
        "estados": {
            "Q0": ("LIBRE", "INSP2 vacía", "LEDs OFF"),
            "Q1": ("COMPROBANDO", "Pieza en INSP2: sorteo del fallo de calidad (T_CALIDAD)", "LED azul 2"),
            "Q2": ("CALIDAD_OK", "Supera el control; espera a que el robot la recoja", "LED verde 2"),
            "Q3": ("CALIDAD_NOK", "No supera el control; espera a que el robot la recoja", "LED rojo 2 + pitido"),
        },
        "trans": [("Q0", "a", "Q1"), ("Q1", "k", "Q2"), ("Q1", "v", "Q3"),
                  ("Q2", "g", "Q0"), ("Q3", "g", "Q0"),
                  ("Q0", "s", "Q0"), ("Q1", "s", "Q0"), ("Q2", "s", "Q0"), ("Q3", "s", "Q0")],
        "x0": "Q0", "xm": ["Q0"],
    },
    {
        "clave": "5_pallet", "titulo": "G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)",
        "estados": {
            "P0": ("VACIO", "0/3 piezas", "—"),
            "P1": ("UNO", "1/3 piezas", "—"),
            "P2": ("DOS", "2/3 piezas", "—"),
            "P3": ("EVACUANDO", "3/3: la cinta saca el pallet lleno durante 12 s", "cinta ON · baliza PALLET"),
            "P4": ("SIN_PALLET", "Se espera a que el operador ponga un pallet vacío", "cinta OFF · baliza PALLET + pitido"),
        },
        "trans": [("P0", "t", "P1"), ("P1", "t", "P2"), ("P2", "t", "P3"), ("P3", "w", "P4"), ("P4", "c", "P0")],
        "x0": "P0", "xm": ["P0"],
    },
    {
        "clave": "6_lotes", "titulo": "G_L · LOTES (objetivo: 2 pallets)",
        "estados": {
            "L0": ("CERO", "Ningún pallet completado", "—"),
            "L1": ("UNO", "1 pallet completado", "—"),
            "L2": ("OBJETIVO", "2 o más pallets: objetivo cumplido", "mensaje OBJETIVO + descartados"),
        },
        "trans": [("L0", "w", "L1"), ("L1", "w", "L2"), ("L2", "w", "L2")],
        "x0": "L0", "xm": ["L2"],
    },
    {
        "clave": "7_coordinador", "titulo": "G_C · COORDINADOR (sincronización de la celda)",
        "estados": {
            "C0": ("REPOSO", "Celda apagada, se espera START", "baliza OFF"),
            "C1": ("INICIANDO", "Calibrando el robot", "orden i · ámbar intermitente"),
            "C2": ("ESPERA_PIEZA", "Se espera una pieza en la plataforma", "verde"),
            "C3": ("PLAT_A_INSP1", "El robot lleva la pieza a INSP1", "orden m"),
            "C4": ("INSPECCION_METAL", "INSP1 mide metales (>= 7 s)", "—"),
            "C5": ("INSP1_A_DESC", "Pieza con metal al descarte", "orden b · pitido"),
            "C6": ("INSP1_A_INSP2", "Pieza sin metal a INSP2", "orden n"),
            "C7": ("CONTROL_CALIDAD", "INSP2 comprueba la calidad", "—"),
            "C8": ("ESPERA_PALLET", "Pieza conforme: se espera hueco en el pallet", "—"),
            "C9": ("INSP2_A_PALLET", "Pieza conforme al hueco libre del pallet", "orden j,PALk"),
            "C10": ("INSP2_A_DESC", "Pieza con fallo de calidad al descarte", "orden f · pitido"),
            "C11": ("PARADA", "Parada ordenada (STOP)", "rojo fijo"),
            "C12": ("FALLO", "Fallo; se espera rearme con START", "rojo intermitente + zumbador"),
        },
        "trans": [("C0", "s", "C1"), ("C1", "o", "C2"),
                  ("C2", "h", "C3"), ("C2", "x", "C11"),
                  ("C3", "q", "C4"),
                  ("C4", "y", "C6"), ("C4", "z", "C5"),
                  ("C5", "u", "C2"),
                  ("C6", "a", "C7"),
                  ("C7", "k", "C8"), ("C7", "v", "C10"),
                  ("C8", "l", "C9"),
                  ("C9", "t", "C2"),
                  ("C10", "u", "C2"),
                  ("C11", "s", "C2"), ("C12", "s", "C1")]
                 + [(x, "e", "C12") for x in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10")],
        "x0": "C0", "xm": ["C2", "C11"],
    },
]
# Órdenes (eventos) que el coordinador emite al ENTRAR en cada estado
SALIDAS_COORDINADOR = {"C1": "i", "C3": "m", "C5": "b", "C6": "n", "C9": "j", "C10": "f"}

# Accesos cómodos por nombre corto
POR_NOMBRE = {A["clave"].split("_", 1)[1]: A for A in AUTOMATAS}
CAPACIDAD_PALLET = 3
OBJETIVO_PALLETS = 2


def alfabeto(A):
    """Rutina alfabeto: eventos que usa el autómata A (en el orden de EVENTOS)."""
    usados = {e for _, e, _ in A["trans"]}
    return [e for e in EVENTOS if e in usados]


def crear(nombre, **kw):
    """
    --------------------------------------------------------------------------
    Rutina   : crear
    Propósito: Instancia el autómata 'nombre' (alimentador, robot,
               inspeccion_metal, inspeccion_calidad, pallet, lotes,
               coordinador) como objeto Automata.
    --------------------------------------------------------------------------
    """
    A = POR_NOMBRE[nombre]
    return Automata(nombre.upper(), A["estados"], {e: EVENTOS[e][0] for e in alfabeto(A)},
                    A["trans"], A["x0"], A["xm"], **kw)
