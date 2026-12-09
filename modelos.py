# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : modelos.py
 Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
 Propósito: ESPECIFICACIÓN FORMAL de todos los procesos de la celda (v3:
            DOS PUESTOS DE INSPECCIÓN EN PARALELO). Es la ÚNICA fuente de
            verdad del modelo: de aquí salen los ficheros JFLAP (jflap/) y
            los diagramas, y arduino/supervisor/supervisor.ino implementa
            las mismas funciones de transición (pruebas_arduino/ lo comprueba).

   Cada proceso es un autómata finito determinista G = (X, E, f, x0, Xm)
   con salidas por estado (máquina de Moore):
     G_A  alimentador (plataforma + sensor IR)     -> Arduino SUPERVISOR
     G_R  robot Ned2                              -> robot_ned2_io.py (copia en el SUPERVISOR)
     G_I1 puesto 1: metales (>= 7 s) + calidad    -> Arduino PERIFÉRICO (copia en el SUPERVISOR)
     G_I2 puesto 2: metales (>= 7 s) + calidad    -> Arduino PERIFÉRICO (copia en el SUPERVISOR)
     G_P  pallet + cinta de salida (12 s)         -> Arduino SUPERVISOR (la cinta la mueve el Ned2)
     G_L  lotes (objetivo 2 pallets)              -> Arduino SUPERVISOR
     G_C  coordinador (modo de la celda)          -> Arduino SUPERVISOR

   Funcionamiento (v3): el robot deja la pieza en INSP1 y, mientras INSP1
   mide sus 7 s, si llega otra pieza a la plataforma la deja en INSP2. En
   cuanto un puesto tiene resultado, el robot la lleva al pallet (válida) o
   al cubo (con metal o fallo aleatorio de calidad). Si no llega ninguna
   pieza, el robot NO espera: recoge el resultado en cuanto está listo.

   CONTROL SUPERVISOR: las órdenes m n j b g f son eventos CONTROLABLES.
   Solo pueden ocurrir si TODOS los autómatas que las tienen en su alfabeto
   las admiten (composición síncrona): p. ej. 'm' exige pieza en la
   plataforma (G_A), robot libre (G_R), INSP1 libre (G_I1) y celda en
   marcha (G_C); 'j' exige además hueco en el pallet (G_P). Entre las
   órdenes posibles, el supervisor elige con la prioridad PRIORIDAD:
   primero sacar el resultado más antiguo, después cargar INSP1 y luego INSP2.

   Alfabeto común: UNA LETRA POR EVENTO (igual que en JFLAP). Esas mismas
   letras se usan en el I2C entre el Supervisor y el Periférico.
==============================================================================
"""
from automata import Automata

# =============================================================================
# ALFABETO GLOBAL: una letra por evento
# =============================================================================
EVENTOS = {
    "s": ("START", "Pulsador START (marcha, reanudar tras STOP o rearme tras FALLO)", "Operador"),
    "x": ("STOP", "Pulsador STOP: no se dan más órdenes; el robot acaba el movimiento en curso", "Operador"),
    "c": ("PALLET_COLOCADO", "Pulsador PALLET: hay un pallet vacío entre los topes de la cinta", "Operador"),
    "d": ("PIEZA_DETECTADA", "El sensor IR de la plataforma ve una pieza", "Sensor plataforma"),
    "i": ("INICIAR", "Orden: calibrar el robot y vaciar los puestos de inspección", "Coordinador"),
    "o": ("ROBOT_OK", "El robot está calibrado y en ESPERA", "Robot"),
    "e": ("ERROR", "Fallo del robot, pérdida de enlace o timeout", "Robot / watchdog"),
    "m": ("MOVER_PLAT_INSP1", "Orden: llevar la pieza de la plataforma a INSP1", "Supervisor"),
    "n": ("MOVER_PLAT_INSP2", "Orden: llevar la pieza de la plataforma a INSP2", "Supervisor"),
    "j": ("MOVER_INSP1_PALLET", "Orden: llevar la pieza válida de INSP1 al pallet", "Supervisor"),
    "b": ("MOVER_INSP1_DESC", "Orden: llevar la pieza rechazada de INSP1 al cubo", "Supervisor"),
    "g": ("MOVER_INSP2_PALLET", "Orden: llevar la pieza válida de INSP2 al pallet", "Supervisor"),
    "f": ("MOVER_INSP2_DESC", "Orden: llevar la pieza rechazada de INSP2 al cubo", "Supervisor"),
    "p": ("COGIDA_PLAT", "El robot ha cogido la pieza de la plataforma", "Robot"),
    "q": ("DEJADA_INSP1", "El robot ha dejado la pieza en INSP1 y se ha apartado", "Robot"),
    "a": ("DEJADA_INSP2", "El robot ha dejado la pieza en INSP2 y se ha apartado", "Robot"),
    "t": ("DEJADA_PALLET", "El robot ha dejado la pieza en el pallet", "Robot"),
    "u": ("DEJADA_DESC", "El robot ha soltado la pieza en el cubo de descarte", "Robot"),
    "y": ("INSP1_VALIDA", "INSP1: >= 7 s sin metal y control aleatorio de calidad superado", "Inspección 1"),
    "z": ("INSP1_RECHAZO", "INSP1: metal detectado o fallo aleatorio de calidad (dato: METAL|CALIDAD)", "Inspección 1"),
    "k": ("INSP2_VALIDA", "INSP2: >= 7 s sin metal y control aleatorio de calidad superado", "Inspección 2"),
    "v": ("INSP2_RECHAZO", "INSP2: metal detectado o fallo aleatorio de calidad (dato: METAL|CALIDAD)", "Inspección 2"),
    "w": ("PALLET_EVACUADO", "La cinta ha funcionado 12 s y el pallet lleno ha salido", "Pallet (temporizador)"),
}

# Órdenes controlables y su prioridad (ver Politica() en arduino/supervisor/supervisor.ino)
ORDENES = "mnjbgf"
ORDEN_SACAR = {"1": {"VALIDA": "j", "RECHAZO": "b"}, "2": {"VALIDA": "g", "RECHAZO": "f"}}
ORDEN_CARGAR = ("m", "n")            # primero INSP1, después INSP2

# =============================================================================
# AUTÓMATAS  (estados: id -> (nombre, significado, salidas en ese estado))
# =============================================================================
def _puesto(k, x, dejada, valida, rechazo, a_pallet, a_desc, cargar):
    """Rutina _puesto: autómata de un puesto de inspección (INSP1 o INSP2)."""
    X = ["%s%d" % (x, i) for i in range(5)]
    return {
        "clave": "%d_inspeccion%d" % (2 + k, k),
        "titulo": "G_I%d · PUESTO DE INSPECCIÓN %d (metales >= 7 s + calidad aleatoria)" % (k, k),
        "estados": {
            X[0]: ("LIBRE", "INSP%d vacío" % k, "LEDs OFF"),
            X[1]: ("RESERVADO", "El robot trae una pieza de la plataforma", "LED azul %d parpadea" % k),
            X[2]: ("MIDIENDO", "Pieza en INSP%d: detector >= 7 s y sorteo de calidad" % k, "LED azul %d" % k),
            X[3]: ("VALIDA", "Sin metal y calidad OK; espera al robot", "LED verde %d" % k),
            X[4]: ("RECHAZADA", "Con metal o fallo de calidad; espera al robot", "LED rojo %d + pitido" % k),
        },
        "trans": [(X[0], cargar, X[1]), (X[1], dejada, X[2]), (X[2], valida, X[3]), (X[2], rechazo, X[4]),
                  (X[3], a_pallet, X[0]), (X[4], a_desc, X[0])] + [(xx, "i", X[0]) for xx in X],
        "x0": X[0], "xm": [X[0]],
    }


AUTOMATAS = [
    {
        "clave": "1_alimentador", "titulo": "G_A · ALIMENTADOR (plataforma + sensor IR)",
        "estados": {
            "A0": ("VACIA", "No hay pieza en la plataforma", "—"),
            "A1": ("CON_PIEZA", "Hay una pieza esperando al robot", "—"),
            "A2": ("RECOGIENDO", "El robot va a por la pieza (orden m o n)", "—"),
        },
        "trans": [("A0", "d", "A1"), ("A1", "m", "A2"), ("A1", "n", "A2"), ("A2", "p", "A0"),
                  ("A0", "i", "A0"), ("A1", "i", "A1"), ("A2", "i", "A0")],
        "x0": "A0", "xm": ["A0"],
    },
    {
        "clave": "2_robot", "titulo": "G_R · ROBOT NED2",
        "estados": {
            "R0": ("SIN_CALIBRAR", "Robot encendido, sin calibrar", "anillo blanco"),
            "R1": ("CALIBRANDO", "Calibrando y yendo a ESPERA", "anillo ámbar"),
            "R2": ("LIBRE", "Pinza vacía en ESPERA, esperando orden", "anillo verde"),
            "R3": ("COGIENDO_PLAT_1", "Pick en la plataforma (destino INSP1)", "pick PLAT · anillo azul"),
            "R4": ("DEJANDO_INSP1", "Place en INSP1 y vuelta a ESPERA", "place INSP1 · anillo azul"),
            "R5": ("COGIENDO_PLAT_2", "Pick en la plataforma (destino INSP2)", "pick PLAT · anillo azul"),
            "R6": ("DEJANDO_INSP2", "Place en INSP2 y vuelta a ESPERA", "place INSP2 · anillo azul"),
            "R7": ("INSP1_A_PALLET", "Pick en INSP1 y place en el hueco libre del pallet", "pick INSP1 + place PALk · anillo azul"),
            "R8": ("INSP1_A_DESC", "Pick en INSP1 y soltar en el cubo", "pick INSP1 + place DESC · anillo azul"),
            "R9": ("INSP2_A_PALLET", "Pick en INSP2 y place en el hueco libre del pallet", "pick INSP2 + place PALk · anillo azul"),
            "R10": ("INSP2_A_DESC", "Pick en INSP2 y soltar en el cubo", "pick INSP2 + place DESC · anillo azul"),
            "R11": ("FALLO", "Error de movimiento; espera rearme", "anillo rojo"),
        },
        "trans": [("R0", "i", "R1"), ("R1", "o", "R2"), ("R2", "i", "R1"),
                  ("R2", "m", "R3"), ("R3", "p", "R4"), ("R4", "q", "R2"),
                  ("R2", "n", "R5"), ("R5", "p", "R6"), ("R6", "a", "R2"),
                  ("R2", "j", "R7"), ("R7", "t", "R2"),
                  ("R2", "b", "R8"), ("R8", "u", "R2"),
                  ("R2", "g", "R9"), ("R9", "t", "R2"),
                  ("R2", "f", "R10"), ("R10", "u", "R2")]
                 + [(x, "e", "R11") for x in ("R1", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10")]
                 + [("R11", "i", "R1")],
        "x0": "R0", "xm": ["R2"],
    },
    _puesto(1, "I", "q", "y", "z", "j", "b", "m"),
    _puesto(2, "Q", "a", "k", "v", "g", "f", "n"),
    {
        "clave": "5_pallet", "titulo": "G_P · PALLET SOBRE LA CINTA DE SALIDA (capacidad 3)",
        "estados": {
            "P0": ("VACIO", "0/3 piezas: admite j / g", "—"),
            "P1": ("UNO", "1/3 piezas: admite j / g", "—"),
            "P2": ("DOS", "2/3 piezas: admite j / g", "—"),
            "P3": ("EVACUANDO", "3/3: la cinta saca el pallet lleno durante 12 s", "cinta ON · baliza PALLET"),
            "P4": ("SIN_PALLET", "Se espera a que el operador ponga un pallet vacío", "cinta OFF · baliza PALLET + pitido"),
        },
        "trans": [(x, e, x) for x in ("P0", "P1", "P2") for e in "jg"]
                 + [("P0", "t", "P1"), ("P1", "t", "P2"), ("P2", "t", "P3"), ("P3", "w", "P4"), ("P4", "c", "P0")],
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
        "clave": "7_coordinador", "titulo": "G_C · COORDINADOR (modo de la celda)",
        "estados": {
            "C0": ("REPOSO", "Celda apagada, se espera START", "baliza OFF"),
            "C1": ("INICIANDO", "Calibrando el robot y vaciando los puestos", "orden i · ámbar intermitente"),
            "C2": ("MARCHA", "Se admiten las órdenes m n j b g f", "verde (o PALLET)"),
            "C3": ("PARADA", "STOP: no se dan órdenes nuevas", "rojo fijo"),
            "C4": ("FALLO", "Fallo; se espera rearme con START", "rojo intermitente + zumbador"),
        },
        "trans": [("C0", "s", "C1"), ("C1", "o", "C2")]
                 + [("C2", e, "C2") for e in "mnjbgf"]
                 + [("C2", "x", "C3"), ("C3", "s", "C2"), ("C4", "s", "C1")]
                 + [(x, "e", "C4") for x in ("C1", "C2", "C3")],
        "x0": "C0", "xm": ["C2", "C3"],
    },
]
# Órdenes (eventos) que el coordinador emite al ENTRAR en cada estado
SALIDAS_COORDINADOR = {"C1": "i"}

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
               inspeccion1, inspeccion2, pallet, lotes, coordinador) como
               objeto Automata.
    --------------------------------------------------------------------------
    """
    A = POR_NOMBRE[nombre]
    return Automata(nombre.upper(), A["estados"], {e: EVENTOS[e][0] for e in alfabeto(A)},
                    A["trans"], A["x0"], A["xm"], **kw)
