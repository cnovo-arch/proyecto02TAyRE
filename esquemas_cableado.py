# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : esquemas_cableado.py
 Propósito: Dibuja los esquemas de conexionado de la celda OCEANIX:
   docs/diagramas/cableado_protoboard.png  -> los 2 Arduino UNO en UNA
                                              protoboard (agujero a agujero)
   docs/diagramas/conexiones_ned2.png      -> PC, Ned2, cinta, sensor IR,
                                              seta y Arduinos
 Los pines coinciden con inspeccion.ino y panel.ino.
 Uso: python esquemas_cableado.py
==============================================================================
"""
import os
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
DIAG = os.path.join(AQUI, "docs", "diagramas")

NCOL = 63
FILAS_Y = {f: y for f, y in zip("abcde", (10.9, 10.3, 9.7, 9.1, 8.5))}
FILAS_Y.update({f: y for f, y in zip("fghij", (7.0, 6.4, 5.8, 5.2, 4.6))})
RAIL = {"sup+": 12.7, "sup-": 12.1, "inf-": 3.4, "inf+": 2.8}


def hueco(ref):
    """Rutina hueco: 'e12' -> coordenadas (x, y) del agujero; 'sup-:28' -> raíl."""
    if ":" in ref:
        r, c = ref.split(":")
        return float(c), RAIL[r]
    return float(ref[1:]), FILAS_Y[ref[0]]


def protoboard(ax):
    """Rutina protoboard: placa de 830 puntos, raíles y numeración."""
    ax.add_patch(FancyBboxPatch((0.3, 2.25), NCOL + 0.4, 11.0, boxstyle="round,pad=0.25", fc="#F7F7F2", ec="#999999"))
    ax.add_patch(Rectangle((0.5, 7.5), NCOL, 0.5, fc="#E3E3DA", ec="none"))
    for nombre, y in RAIL.items():
        for c in range(1, NCOL + 1):
            if c % 6:
                ax.add_patch(Rectangle((c - 0.12, y - 0.12), 0.24, 0.24, fc="#BBBBBB", ec="none"))
        col = "#D62728" if "+" in nombre else "#1F4E99"
        dy = {"sup+": 0.3, "sup-": -0.3, "inf-": 0.3, "inf+": -0.3}[nombre]
        ax.plot([0.7, NCOL + 0.3], [y + dy] * 2, color=col, lw=1.5)
    for nombre, txt in (("sup+", "+5V Arduino 1"), ("sup-", "GND"), ("inf-", "GND"), ("inf+", "+5V Arduino 2")):
        ax.text(0.1, RAIL[nombre], txt, ha="right", va="center", fontsize=7.5, weight="bold",
                color="#D62728" if "+" in nombre else "#1F4E99")
    for f, y in FILAS_Y.items():
        ax.text(0.45, y, f, ha="center", va="center", fontsize=6.5, color="#777777")
        for c in range(1, NCOL + 1):
            ax.add_patch(Rectangle((c - 0.11, y - 0.11), 0.22, 0.22, fc="#CCCCCC", ec="none"))
    for c in [1] + list(range(5, NCOL + 1, 5)):
        ax.text(c, 11.4, str(c), ha="center", fontsize=6.5, color="#666666")
        ax.text(c, 4.05, str(c), ha="center", fontsize=6.5, color="#666666")
    ax.plot([31.5, 31.5], [2.4, 13.1], color="#999999", lw=1, ls=":")


def cable(ax, puntos, color, lw=2.2):
    """Rutina cable: cable de puente por una lista de puntos (x, y)."""
    xs, ys = zip(*puntos)
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="round", zorder=5)
    ax.add_patch(Circle(puntos[-1], 0.14, fc=color, ec="black", lw=0.5, zorder=6))


def led(ax, anodo, catodo, color, nombre):
    """Rutina led: LED; '+' marca la pata LARGA (ánodo)."""
    (xa, ya), (xc, yc) = hueco(anodo), hueco(catodo)
    arriba = ya > 7.5
    xm, ym = (xa + xc) / 2, ya + (0.6 if arriba else -0.6)
    for x in (xa, xc):
        ax.plot([x, xm + (x - xm) * 0.3], [ya, ym], color="#555555", lw=1.2, zorder=7)
    ax.add_patch(Circle((xm, ym), 0.4, fc=color, ec="black", lw=0.8, zorder=8))
    ax.text(xa - 0.3, ya + (-0.35 if arriba else 0.35), "+", ha="center", va="center", fontsize=8, weight="bold", zorder=9)
    ax.text(xm, 7.75, nombre, ha="center", va="center", fontsize=6.3, zorder=9)


def resistencia(ax, p, q, valor="220 Ω"):
    """Rutina resistencia: resistencia entre dos huecos / raíl."""
    (x1, y1), (x2, y2) = hueco(p), hueco(q)
    ax.plot([x1, x2], [y1, y2], color="#8C6D46", lw=1.3, zorder=6)
    xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
    ax.add_patch(Rectangle((xm - 0.17, ym - 0.28), 0.34, 0.56, fc="#E8D4A8", ec="#8C6D46", zorder=7))
    ax.text(xm + 0.3, ym, valor, fontsize=5.8, va="center", zorder=9)


def zumbador(ax, mas, menos):
    """Rutina zumbador: zumbador ACTIVO; la pata '+' es la más larga."""
    (x1, y1), (x2, y2) = hueco(mas), hueco(menos)
    arriba = y1 > 7.5
    xm, ym = (x1 + x2) / 2, y1 + (0.75 if arriba else -0.75)
    for x in (x1, x2):
        ax.plot([x, xm + (x - xm) * 0.4], [y1, ym], color="#555555", lw=1.2, zorder=7)
    ax.add_patch(Circle((xm, ym), 0.85, fc="#222222", ec="black", zorder=8))
    ax.text(x1 - 0.35, y1 + (-0.35 if arriba else 0.35), "+", ha="center", va="center", fontsize=8, weight="bold", zorder=9)
    ax.text(xm, 7.75, "ZUMBADOR", ha="center", va="center", fontsize=6.3, zorder=9)


def pulsador(ax, col, nombre):
    """Rutina pulsador: pulsador 6x6 a caballo de la ranura (patas e/f, col y col+2)."""
    ax.add_patch(Rectangle((col - 0.4, FILAS_Y["f"] - 0.3), 2.8, FILAS_Y["e"] - FILAS_Y["f"] + 0.6,
                           fc="#444444", ec="black", zorder=7))
    ax.add_patch(Circle((col + 1, 7.75), 0.55, fc="#AAAAAA", ec="black", zorder=8))
    for c in (col, col + 2):
        for f in "ef":
            ax.add_patch(Circle(hueco("%s%d" % (f, c)), 0.13, fc="#EEEEEE", ec="black", lw=0.4, zorder=9))
    ax.text(col + 1, 9.6, nombre, ha="center", va="center", fontsize=7, weight="bold", zorder=10)


def arduino(ax, x0, x1, y, nombre, pines, arriba):
    """Rutina arduino: caja del Arduino UNO con los pines usados en la x indicada."""
    alto = 2.2
    yb = y if arriba else y - alto
    ax.add_patch(FancyBboxPatch((x0, yb), x1 - x0, alto, boxstyle="round,pad=0.2", fc="#1B6E8C", ec="black"))
    ax.text((x0 + x1) / 2, yb + alto / 2 + (-0.25 if arriba else 0.25), nombre, color="white", fontsize=10.5,
            weight="bold", ha="center", va="center")
    pos = {}
    for p, px in pines.items():
        py = yb + alto if arriba else yb
        ax.add_patch(Rectangle((px - 0.35, py - 0.25), 0.7, 0.5, fc="#111111", zorder=3))
        ax.text(px, py + (-0.65 if arriba else 0.6), p, color="white", fontsize=7, ha="center", weight="bold", zorder=4)
        pos[p] = (px, py)
    return pos


def conectar(ax, pin, destino, carril, color, lw=2.2):
    """Rutina conectar: del pin baja/sube al carril y va recto al hueco destino."""
    (x0, y0), (x1, y1) = pin, hueco(destino)
    cable(ax, [(x0, y0), (x0, carril), (x1, carril), (x1, y1)], color, lw)


def esquema_protoboard():
    """
    --------------------------------------------------------------------------
    Rutina   : esquema_protoboard
    Propósito: Cableado de los dos Arduino en una protoboard de 830 puntos:
               columnas 1-30 = Arduino 1 (inspección), 32-63 = Arduino 2
               (panel). Raíles + separados; raíles - (GND) unidos.
    --------------------------------------------------------------------------
    """
    fig, ax = plt.subplots(figsize=(19, 12.5))
    protoboard(ax)
    a1 = arduino(ax, 0.5, 31, 17.3, "ARDUINO 1 · INSPECCIÓN (inspeccion.ino)",
                 {"D9": 1.5, "D10": 4.5, "D11": 7.5, "D6": 10.5, "D7": 13.5, "D8": 16.5, "D12": 19.5,
                  "D4": 24.5, "5V": 27.5, "GND": 29.5}, arriba=False)
    a2 = arduino(ax, 29.5, 64, -2.0, "ARDUINO 2 · PANEL (panel.ino)",
                 {"5V": 30.5, "GND": 31.7, "D9": 33.5, "D10": 37.5, "D11": 41.5, "D12": 45.5,
                  "D3": 51.5, "D4": 55.5, "D5": 59.5, "D2": 62.5}, arriba=True)

    # ---------------- ARDUINO 1 ----------------
    conectar(ax, a1["5V"], "sup+:28", 14.7, "#D62728")
    conectar(ax, a1["GND"], "sup-:30", 14.4, "#111111")
    colores_cable = {"D9": "#3B7DDD", "D10": "#2CA02C", "D11": "#FF7F0E", "D6": "#17BECF", "D7": "#98DF8A", "D8": "#D62728"}
    for an, colr, nom, pin in ((2, "#3B7DDD", "AZ1", "D9"), (5, "#2CA02C", "VE1", "D10"), (8, "#D62728", "RO1", "D11"),
                               (11, "#3B7DDD", "AZ2", "D6"), (14, "#2CA02C", "VE2", "D7"), (17, "#D62728", "RO2", "D8")):
        led(ax, "e%d" % an, "e%d" % (an + 1), colr, nom)
        resistencia(ax, "a%d" % (an + 1), "sup-:%d" % (an + 1), "")
        conectar(ax, a1[pin], "a%d" % an, 14.0, colores_cable[pin])
    ax.text(5, 7.05, "INSP1 (metales)", ha="center", fontsize=6.5, weight="bold")
    ax.text(14, 7.05, "INSP2 (calidad)", ha="center", fontsize=6.5, weight="bold")
    zumbador(ax, "e20", "e23")
    conectar(ax, a1["D12"], "a20", 14.0, "#9467BD")
    cable(ax, [hueco("a23"), hueco("sup-:23")], "#111111", 1.8)
    conectar(ax, a1["D4"], "b25", 14.0, "#E377C2")
    # detector de metales (cable gris de 3 hilos)
    ax.add_patch(FancyBboxPatch((33, 15.0), 9.5, 2.6, boxstyle="round,pad=0.25", fc="#D9C3A5", ec="black", zorder=4))
    ax.text(37.75, 16.3, "DETECTOR DE METALES (kit)\ncable gris de 3 hilos\nrojo = +   negro/azul = GND   otro = SEÑAL",
            ha="center", va="center", fontsize=7.5, zorder=5)
    cable(ax, [(33.5, 15.0), hueco("a25")], "#F2C500", 2.6)
    cable(ax, [(34.5, 15.0), hueco("sup+:27")], "#D62728", 2.6)
    cable(ax, [(35.5, 15.0), hueco("sup-:26")], "#1F4E99", 2.6)
    ax.text(25.3, 11.55, "señal", fontsize=6.5, color="#9C7F00", weight="bold")

    # ---------------- ARDUINO 2 ----------------
    conectar(ax, a2["5V"], "inf+:36", 0.75, "#D62728")
    conectar(ax, a2["GND"], "inf-:37", 1.05, "#111111")
    for an, ca, colr, nom, pin in (("f34", "f35", "#2CA02C", "VERDE\nmarcha", "D9"),
                                   ("f38", "f39", "#FFB000", "ÁMBAR\nespera/pallet", "D10"),
                                   ("f42", "f43", "#D62728", "ROJO\nparo/fallo", "D11")):
        led(ax, an, ca, colr, nom)
        resistencia(ax, "j" + ca[1:], "inf-:" + ca[1:])
        conectar(ax, a2[pin], "j" + an[1:], 1.5, {"D9": "#2CA02C", "D10": "#FFB000", "D11": "#FF7F0E"}[pin])
    zumbador(ax, "f46", "f49")
    conectar(ax, a2["D12"], "j46", 1.5, "#9467BD")
    cable(ax, [hueco("j49"), hueco("inf-:49")], "#111111", 1.8)
    for col, nom, pin, cw in ((52, "START", "D3", "#17BECF"), (56, "STOP", "D4", "#BCBD22"), (60, "PALLET", "D5", "#8C564B")):
        pulsador(ax, col, nom)
        conectar(ax, a2[pin], "j%d" % col, 1.5, cw)
        cable(ax, [hueco("a%d" % (col + 2)), hueco("sup-:%d" % (col + 2))], "#111111", 1.8)
    # unión de los dos raíles GND
    cable(ax, [hueco("sup-:63"), (64.3, RAIL["sup-"]), (64.3, RAIL["inf-"]), hueco("inf-:63")], "#111111", 2.0)
    ax.text(64.6, 7.75, "GND\nunidos", fontsize=7, va="center")
    # sensor IR de la plataforma (FC-51) -> D2 del Arduino 2
    ax.add_patch(FancyBboxPatch((65.2, -2.8), 5.0, 2.4, boxstyle="round,pad=0.2", fc="#6A3D9A", ec="black"))
    ax.text(67.7, -1.6, "SENSOR IR\nPLATAFORMA (FC-51)\nVCC  GND  OUT", color="white", ha="center", va="center", fontsize=7)
    cable(ax, [(65.8, -0.4), hueco("inf+:61")], "#D62728", 2.0)
    cable(ax, [(67.0, -0.4), hueco("inf-:62")], "#111111", 2.0)
    cable(ax, [(68.4, -0.4), (68.4, 1.5), (62.5, 1.5), a2["D2"]], "#6A3D9A", 2.0)

    ax.text(33, 20.6, "Cableado de los dos Arduino UNO en una protoboard de 830 puntos (vista desde arriba)",
            ha="center", fontsize=15, weight="bold")
    ax.text(33, 19.85, "Columnas 1-30: Arduino 1 (inspección)  ·  columnas 32-63: Arduino 2 (panel)  ·  "
            "raíles +5V SEPARADOS  ·  raíles GND unidos", ha="center", fontsize=10)
    nota = ("1. LED: pata LARGA (+) en la columna del cable que viene del pin; la corta, a la resistencia de 220 Ω, y la resistencia al raíl GND.\n"
            "   Arduino 1: AZ1/VE1/RO1 = INSP1 (midiendo / sin metal / con metal) · AZ2/VE2/RO2 = INSP2 (comprobando / calidad OK / NOK).\n"
            "2. Zumbador ACTIVO (suena con 5 V): pata + (larga) a la columna del pin. Si es pasivo no sonará con este programa.\n"
            "3. Pulsadores 6x6: a caballo de la ranura central. Pata de abajo-izquierda -> pin (fila j); pata de arriba-derecha -> GND (fila a).\n"
            "   Sin resistencias: el programa activa INPUT_PULLUP.\n"
            "4. Detector: medid con el polímetro la tensión de la SEÑAL respecto a GND sin metal y con metal.\n"
            "   ≤ 5 V -> como en el dibujo (señal a a25, D4 a b25). Si alimenta a 5 V, su rojo al raíl +5V Arduino 1.\n"
            "   > 5 V (detector de 12-24 V con su propia fuente) -> divisor: señal a a25, 10 kΩ de c25 a c29, 4,7 kΩ de a29 al raíl GND,\n"
            "   cable de D4 a b29 (en vez de b25), y el GND de esa fuente al raíl GND. ¡Nunca más de 5 V en un pin del Arduino!\n"
            "5. Sensor de la PLATAFORMA: solo si en config.py SENSOR_PLATAFORMA_EN = \"ARDUINO\". Si usáis el IR de Niryo, va al robot (puerto C).\n"
            "6. Algunas placas tienen los raíles cortados en el centro (línea roja/azul interrumpida): comprobadlo y puenteadlos si hace falta.\n"
            "7. Montad todo con los USB DESCONECTADOS y revisad antes de enchufar: ningún cable entre +5V y GND.")
    ax.text(0, -3.6, nota, fontsize=8.6, va="top", family="monospace")
    ax.set_xlim(-3.5, 71)
    ax.set_ylim(-10.6, 21.2)
    ax.set_aspect("equal")
    ax.axis("off")
    plt.tight_layout()
    ruta = os.path.join(DIAG, "cableado_protoboard.png")
    fig.savefig(ruta, dpi=150, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    print("  ", os.path.relpath(ruta, AQUI))


def esquema_ned2():
    """Rutina esquema_ned2: conexiones de PC, Ned2, cinta, sensor IR, seta y Arduinos."""
    g = r'''digraph G {
rankdir=LR; nodesep=0.35; ranksep=0.9; fontname="Helvetica"; labelloc=t; fontsize=18;
label="Conexiones del Ned2, la cinta y los Arduino (esquema, no a escala)";
node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, fillcolor="#EAF2FB", color="#1F4E79"];
edge [fontname="Helvetica", fontsize=9.5, color="#404040", penwidth=1.6];
pc [label="PC\n(supervisor.py + nodo_ned2.py)", fillcolor="#FFF2CC"];
a1 [label="Arduino 1\nINSPECCIÓN", fillcolor="#E8F5E9"];
a2 [label="Arduino 2\nPANEL", fillcolor="#E8F5E9"];
fuente [label="Fuente del Ned2 + caja de seguridad\n(seta de emergencia)\ntal como vienen de fábrica", fillcolor="#FDECEA"];
ir [label="Sensor IR de Niryo\n(en el soporte rojo de la\nplataforma de alimentación)", fillcolor="#E4DFEC"];
cinta [label="Cinta = salida de pallets llenos\nconector 1 = lado del MOTOR", fillcolor="#D9D9D9"];
subgraph cluster_ned { label="PANEL TRASERO DEL NED2"; style="rounded,filled"; fillcolor="#F2F2F2"; fontsize=13;
  pA [label="Puerto A o B\n(control de cinta)"];
  pC [label="Puerto C\n(sensor IR -> se lee como DI5)"];
  rj [label="RJ45 Ethernet\n(o Wi-Fi del robot)"];
  pw [label="Entrada de alimentación\n+ botón On/Off"];
  di [label="DI1-DI3 / DO1-DO3\nNO se usan", fillcolor="#FFFFFF", color="#AAAAAA", fontcolor="#888888"];
}
cinta -> pA [label="cable de la cinta\n(robot APAGADO al enchufar)"];
ir -> pC [label="solo si SENSOR_PLATAFORMA_EN = \"NED2\""];
pc -> rj [dir=both, label="10.10.10.10 (Wi-Fi)\n169.254.200.200 (cable)"];
fuente -> pw [label="robot apagado al conectar"];
pc -> a1 [dir=both, label="USB-B (datos + 5 V)"];
pc -> a2 [dir=both, label="USB-B (datos + 5 V)"];
}'''
    ruta = os.path.join(DIAG, "conexiones_ned2.png")
    subprocess.run(["dot", "-Tpng", "-Gdpi=160", "-o", ruta], input=g.encode("utf-8"), check=True)
    print("  ", os.path.relpath(ruta, AQUI))


if __name__ == "__main__":
    os.makedirs(DIAG, exist_ok=True)
    esquema_protoboard()
    esquema_ned2()
