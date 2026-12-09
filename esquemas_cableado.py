# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : esquemas_cableado.py
 Propósito: Dibuja los esquemas de conexionado de la celda OCEANIX
            (arquitectura Supervisor / Periférico de las prácticas 3 y 4):
   docs/diagramas/cableado_protoboard.png -> los 2 Arduino UNO, la protoboard,
                                             los 2 sensores de metal, la pila
                                             de 9 V, el sensor IR y el I2C
   docs/diagramas/conexiones_ned2.png     -> Supervisor <-> Ned2 (DI/DO),
                                             PC, cinta y sensor IR de Niryo
 Los pines coinciden con arduino/supervisor/supervisor.ino,
 arduino/periferico/periferico.ino y robot_ned2_io.py.
 Uso: python esquemas_cableado.py
==============================================================================
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
DIAG = os.path.join(AQUI, "docs", "diagramas")
ROJO, NEGRO, MARRON, AZUL = "#D62728", "#222222", "#8C564B", "#1F4E99"
VERDE, NARANJA, MORADO, GRIS, AMAR = "#2CA02C", "#FF7F0E", "#9467BD", "#7F7F7F", "#BCA000"


def cable(ax, pts, color, lw=2.4, ls="-"):
    """Rutina cable: polilínea con un punto en el extremo final."""
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="round", zorder=5)
    ax.add_patch(Circle(pts[-1], 0.35, fc=color, ec="black", lw=0.5, zorder=6))


def caja(ax, x0, y0, x1, y1, texto, fc, color="white", fs=10.5):
    """Rutina caja: rectángulo redondeado con texto centrado."""
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0.4", fc=fc, ec="black", zorder=2))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, texto, ha="center", va="center", color=color, fontsize=fs,
            weight="bold", zorder=3)


def pines(ax, xs, y, nombres, arriba):
    """Rutina pines: conectores del Arduino; devuelve {nombre: (x, y)}."""
    pos = {}
    for x, n in zip(xs, nombres):
        ax.add_patch(Rectangle((x - 0.6, y - 0.5), 1.2, 1.0, fc="#111111", zorder=3))
        ax.text(x, y + (-1.4 if arriba else 1.4), n, ha="center", va="center", color="white", fontsize=8,
                weight="bold", zorder=4)
        pos[n] = (x, y)
    return pos


def rail(ax, y, x0, x1, nombre, color):
    """Rutina rail: raíl de la protoboard."""
    ax.add_patch(Rectangle((x0, y - 0.45), x1 - x0, 0.9, fc="#F2F2EC", ec="#AAAAAA", zorder=1))
    ax.plot([x0 + 0.3, x1 - 0.3], [y, y], color=color, lw=1.2, ls=(0, (1, 1.5)), zorder=1)
    ax.text(x0 - 0.6, y, nombre, ha="right", va="center", fontsize=9, weight="bold", color=color)


def esquema_protoboard():
    """Rutina esquema_protoboard: los dos Arduino, protoboard, sensores, pila, IR e I2C."""
    fig, ax = plt.subplots(figsize=(17, 11.5))
    ax.set_xlim(-14, 104)
    ax.set_ylim(-5, 70)
    ax.axis("off")
    ax.set_title("Celda OCEANIX · Arduino SUPERVISOR + Arduino PERIFÉRICO (I2C, como en P03E04 / P04E01). "
                 "Sin LEDs ni resistencias", fontsize=13, weight="bold")
    # Raíles de la protoboard
    rail(ax, 62, 0, 100, "+9 V (pila)", ROJO)
    rail(ax, 59.5, 0, 100, "GND", AZUL)
    rail(ax, 9.5, 0, 100, "+5 V (Supervisor)", ROJO)
    rail(ax, 7, 0, 100, "GND", AZUL)
    ax.text(50, 64.3, "PROTOBOARD · raíles de arriba", ha="center", fontsize=9, color=GRIS)
    ax.text(50, 4.6, "PROTOBOARD · raíles de abajo", ha="center", fontsize=9, color=GRIS)
    cable(ax, [(99, 59.5), (101.5, 59.5), (101.5, 7), (99, 7)], NEGRO)       # une los dos GND
    ax.text(102.3, 33, "puente GND\n(arriba-abajo)", rotation=90, va="center", fontsize=8.5)

    # Arduino SUPERVISOR
    caja(ax, 12, 22, 44, 40, "ARDUINO UNO\nSUPERVISOR\n(maestro I2C)\nsupervisor.ino", "#1B6E8C", fs=12)
    sup_d = pines(ax, [14, 17, 20, 23, 26, 29, 34, 38, 42], 40.5, ["D2", "D3", "D4", "D5", "D6", "D7", "D10", "D11", "D12"], True)
    sup_a = pines(ax, [15, 19, 37, 41], 21.5, ["5V", "GND", "A4", "A5"], False)
    # Arduino PERIFÉRICO
    caja(ax, 60, 22, 92, 40, "ARDUINO UNO\nPERIFÉRICO\n(esclavo I2C, dir. 8)\nperiferico.ino", "#1B6E8C", fs=12)
    per_d = pines(ax, [66, 82], 40.5, ["D2", "D3"], True)
    per_a = pines(ax, [64, 72, 76], 21.5, ["GND", "A4", "A5"], False)

    # Alimentación y GND
    cable(ax, [sup_a["5V"], (15, 9.5)], ROJO)
    cable(ax, [sup_a["GND"], (19, 7)], NEGRO)
    cable(ax, [per_a["GND"], (64, 7)], NEGRO)
    # I2C
    cable(ax, [sup_a["A4"], (37, 16), (72, 16), per_a["A4"]], VERDE)
    cable(ax, [sup_a["A5"], (41, 13.5), (76, 13.5), per_a["A5"]], NARANJA)
    ax.text(56, 16.7, "SDA  A4 ↔ A4", ha="center", fontsize=9, color=VERDE, weight="bold")
    ax.text(56, 12.2, "SCL  A5 ↔ A5", ha="center", fontsize=9, color=NARANJA, weight="bold")

    # Pila de 9 V
    caja(ax, 92, 64.5, 100, 69, "PILA 9 V", "#444444", fs=10)
    cable(ax, [(94, 64.5), (94, 62)], ROJO)
    cable(ax, [(98, 64.5), (98, 63.2), (99.3, 63.2), (99.3, 59.5)], NEGRO)
    ax.text(93.2, 63.3, "+", fontsize=11, weight="bold", color=ROJO)
    ax.text(97.2, 63.3, "−", fontsize=12, weight="bold")

    # Sensores inductivos (NPN, 3 hilos)
    for x, nombre, pin in ((62, "SENSOR INSP1\n(inductivo NPN)", per_d["D2"]), (78, "SENSOR INSP2\n(inductivo NPN)", per_d["D3"])):
        caja(ax, x - 2, 46, x + 8, 52, nombre, "#5A5A5A", fs=9)
        cable(ax, [(x, 52), (x, 62)], MARRON)                     # marrón +
        cable(ax, [(x + 2, 52), (x + 2, 59.5)], AZUL)              # azul -
        cable(ax, [(x + 4, 46), (x + 4, 43.5), (pin[0], 43.5), pin], NEGRO)   # negro señal
        ax.text(x - 0.6, 55, "marrón +", rotation=90, fontsize=7.5, color=MARRON, va="center", ha="right")
        ax.text(x + 2.6, 55.6, "azul −", rotation=90, fontsize=7.5, color=AZUL, va="center")
        ax.text(x + 4.6, 44.4, "negro = señal", fontsize=7.5)

    # Sensor IR de la plataforma (FC-51) en el Supervisor
    caja(ax, -10, 26, -2, 32, "IR FC-51\nplataforma", "#7A3E9D", fs=9)
    cable(ax, [(-8, 26), (-8, 12.5), (3, 12.5), (3, 9.5)], ROJO)
    cable(ax, [(-6, 26), (-6, 14.5), (6, 14.5), (6, 7)], NEGRO)
    cable(ax, [(-4, 32), (-4, 45), (20, 45), sup_d["D4"]], MORADO)
    ax.text(-3.4, 38.5, "OUT → D4", rotation=90, fontsize=8.5, color=MORADO, va="center", weight="bold")
    ax.text(-13.9, 21.5, "VCC → +5 V\nGND → GND", fontsize=7)

    # Ned2 (cables DI / DO) en el Supervisor
    nedc = [("D2", "← DO1 Ned2", AMAR), ("D3", "← DO2 Ned2", AMAR), ("D10", "→ DI3 Ned2", ROJO),
            ("D11", "→ DI1 Ned2", ROJO), ("D12", "→ DI2 Ned2", ROJO)]
    for pin, txt, col in nedc:
        x, y = sup_d[pin]
        alto = 54 if pin in ("D2", "D3") else 51
        cable(ax, [(x, y), (x, alto)], col)
        ax.text(x, alto + 0.6, txt, rotation=90, ha="center", va="bottom", fontsize=8.5, weight="bold", color=col)
    cable(ax, [(-12, 55), (-12, 2.6), (1, 2.6), (1, 7)], NEGRO, ls="--")
    ax.text(-11.4, 57, "GND del Ned2\n(al raíl GND)", fontsize=8.5, weight="bold")
    # Pulsadores opcionales
    for pin in ("D5", "D6", "D7"):
        x, y = sup_d[pin]
        cable(ax, [(x, y), (x, 46.5)], GRIS, lw=1.6, ls="--")
    ax.text(27.5, 47.2, "opcional: START / STOP / PALLET\n(pulsador entre el pin y GND)", ha="center", fontsize=8, color=GRIS)
    # USB
    for x0, x1 in ((24, 32), (82, 90)):
        ax.add_patch(Rectangle((x0, 18.6), x1 - x0, 1.6, fc="#BBBBBB", ec="black", zorder=3))
        ax.text((x0 + x1) / 2, 19.4, "USB al PC", ha="center", va="center", fontsize=8, zorder=4)

    ax.text(-13, -4.5,
            "1. Todo apagado y desenchufado mientras se cablea.   2. TODOS los GND unidos: Supervisor, Periférico, Ned2, pila "
            "y sensores.\n3. Antes de llevar el NEGRO de un sensor al Arduino, medidlo con la pila puesta y SIN metal: "
            "si da ~9 V, poned un diodo 1N4148\n   en serie (raya hacia el sensor). Nunca llegan más de 5 V a un pin.   "
            "4. El raíl de +9 V NO se une nunca al de +5 V ni a ningún pin del Arduino.",
            fontsize=9, va="bottom")
    os.makedirs(DIAG, exist_ok=True)
    plt.savefig(os.path.join(DIAG, "cableado_protoboard.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("   docs/diagramas/cableado_protoboard.png")


def esquema_ned2():
    """Rutina esquema_ned2: Supervisor <-> Ned2 por DI/DO, PC, cinta y sensor IR de Niryo."""
    fig, ax = plt.subplots(figsize=(16, 10.5))
    ax.set_xlim(0, 100)
    ax.set_ylim(-2, 62)
    ax.axis("off")
    ax.set_title("Celda OCEANIX · conexiones del Ned2 (comunicación paralela como en P04E02, ahora con 3 bits de orden)",
                 fontsize=13, weight="bold")
    ax.text(2, 59, "ORDEN  Arduino → Ned2   (D10 D12 D11 → DI3 DI2 DI1)", fontsize=10.5, weight="bold", color=ROJO)
    ax.text(2, 53.2, "000 nada            001 m  PLAT→INSP1    010 n  PLAT→INSP2    011 j  INSP1→pallet\n"
            "100 b  INSP1→cubo    101 g  INSP2→pallet  110 f  INSP2→cubo    111 i  calibrar / rearmar",
            fontsize=8.8, family="monospace", va="bottom")
    ax.text(2, 50.5, "ESTADO  Ned2 → Arduino   (DO2 DO1 → D3 D2):   00 INICIANDO   01 DISPONIBLE   10 OCUPADO   11 ERROR",
            fontsize=10.5, weight="bold", color="#8A6D00")
    # Panel trasero del Ned2
    ax.add_patch(FancyBboxPatch((54, 16), 43, 31, boxstyle="round,pad=0.5", fc="#A9CCE3", ec="black"))
    ax.text(75.5, 45.3, "Ned2 · PANEL TRASERO", ha="center", fontsize=12, weight="bold")

    def borne(x, y, n):
        ax.add_patch(Rectangle((x - 1.3, y - 1), 2.6, 2, fc="#1A1A1A", ec="white", zorder=3))
        ax.text(x, y + 1.6, n, ha="center", fontsize=8.5, weight="bold")
        return x, y

    ax.text(64, 42.5, "DIGITAL INPUT", ha="center", fontsize=9, weight="bold")
    di = {n: borne(x, 38, n) for x, n in ((58, "DI1"), (62, "DI2"), (66, "DI3"), (70, "GND"))}
    ax.text(64, 30.5, "DIGITAL OUTPUT", ha="center", fontsize=9, weight="bold")
    do = {n: borne(x, 26, n) for x, n in ((58, "DO1"), (62, "DO2"), (66, "DO3"), (70, "GND"))}
    ax.text(64, 18.2, "leed la etiqueta impresa encima de cada borne", ha="center", fontsize=8, style="italic")
    cin = borne(84, 38, "CONVEYOR")
    irs = borne(92, 38, "IR SENSOR")
    eth = borne(88, 26, "ETHERNET")
    # Supervisor
    caja(ax, 4, 16, 28, 47, "ARDUINO\nSUPERVISOR", "#1B6E8C", fs=13)
    sp = {}
    for y, n in ((44, "D11"), (42, "D12"), (40, "D10"), (24, "D2"), (22, "D3"), (20, "D4")):
        ax.add_patch(Rectangle((28, y - 0.5), 1.4, 1.0, fc="#111111", zorder=3))
        ax.text(27, y, n, ha="right", va="center", color="white", fontsize=9, weight="bold", zorder=4)
        sp[n] = (29.4, y)
    # Órdenes (Arduino -> DI), en escalera para que no se crucen
    cable(ax, [sp["D11"], (44, 44), (44, 34.5), (58, 34.5), (58, 37)], ROJO)
    cable(ax, [sp["D12"], (42, 42), (42, 33), (62, 33), (62, 37)], ROJO)
    cable(ax, [sp["D10"], (40, 40), (40, 31.5), (66, 31.5), (66, 37)], ROJO)
    ax.text(36, 45, "órdenes", color=ROJO, fontsize=9, weight="bold")
    # Estado (DO -> Arduino)
    cable(ax, [(58, 25), (58, 24), sp["D2"]], AMAR)
    cable(ax, [(62, 25), (62, 22), sp["D3"]], AMAR)
    cable(ax, [(66, 25), (66, 20), sp["D4"]], MORADO, ls="--")
    ax.text(36, 24.6, "estado", color="#8A6D00", fontsize=9, weight="bold")
    ax.text(31, 18.3, "DO3 → D4 solo si el sensor IR es el de Niryo", fontsize=8.5, color=MORADO)
    # GND común
    cable(ax, [(70, 37), (70, 27)], NEGRO, lw=3)
    cable(ax, [(70, 25), (70, 12), (48, 12)], NEGRO, lw=3)
    caja(ax, 30, 10, 48, 14, "raíl GND de la protoboard", "#EEEEEE", color="black", fs=9.5)
    ax.text(59, 12.6, "GND COMÚN (imprescindible)", fontsize=9, weight="bold", ha="center")
    # Cinta, IR de Niryo, PC
    caja(ax, 79, 51, 89, 56, "CINTA\n(lado motor)", "#E7B800", color="black", fs=8.5)
    cable(ax, [(84, 51), (84, 39)], "#333333", lw=3)
    caja(ax, 90.5, 51, 99, 56, "IR de Niryo\n(si se usa)", "#7A3E9D", fs=8.5)
    cable(ax, [(94, 51), (94, 45), (92, 45), (92, 39)], MORADO, lw=2, ls="--")
    caja(ax, 72, 0, 98, 8, "PC:  python robot_ned2_io.py\n+ Monitor Serie del Supervisor (9600)", "#555555", fs=10)
    cable(ax, [(88, 25), (88, 8)], "#333333", lw=3)
    ax.text(88.7, 13, "cable Ethernet\n169.254.200.200", fontsize=8.5)
    cable(ax, [(72, 4), (12, 4), (12, 16)], GRIS, lw=3)
    ax.text(40, 4.7, "USB (Supervisor y Periférico)", fontsize=8.5, ha="center")
    ax.text(2, -1.6, "Robot APAGADO al conectar la cinta y los bornes.  DI1–DI3: entradas NPN de 0–5 V (máx. 5 mA). "
            "DO1–DO3: salidas PNP de 0–5 V. Nunca 9 V ni 12 V en estos bornes.", fontsize=9)
    plt.savefig(os.path.join(DIAG, "conexiones_ned2.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("   docs/diagramas/conexiones_ned2.png")


if __name__ == "__main__":
    esquema_protoboard()
    esquema_ned2()
