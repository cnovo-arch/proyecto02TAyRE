# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : plano_layout.py
 Propósito: PLANO DEL LAYOUT v2 de la celda OCEANIX (el del equipo):
            plataforma de alimentación, robot, caja del detector con INSP1 e
            INSP2, cubo de descarte y pallet sobre la cinta de salida.
              docs/diagramas/layout_celda.png         (informe / pantalla)
              docs/plano_layout_A3_escala_1-4.pdf    (imprimir al 100 %)
 Sistema de referencia (el del Ned2, con el robot mirando al operador):
   origen = eje vertical del robot · X hacia el operador · Y hacia la derecha
   del operador · Z hacia arriba. Cotas en cm. Las mismas posiciones están en
   posiciones.json (en metros).
==============================================================================
"""
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                    # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))


def puntos():
    """Rutina puntos: lee posiciones.json y devuelve {lugar: (X, Y, Z)} en cm."""
    with open(os.path.join(AQUI, "posiciones.json"), encoding="utf-8") as fh:
        datos = {k: v for k, v in json.load(fh).items() if not k.startswith("_")}
    return {k: (v[0] * 100, v[1] * 100, v[2] * 100) for k, v in datos.items()}


QUE_ES = {"PLAT": "Plataforma de alimentación (sensor IR)", "INSP1": "Puesto 1: metales (>= 7 s) + calidad",
          "INSP2": "Puesto 2: metales (>= 7 s) + calidad", "PAL1": "Hueco 1 del pallet (se llena primero)",
          "PAL2": "Hueco 2 del pallet", "PAL3": "Hueco 3 del pallet (junto al robot)",
          "DESC": "Cubo de descarte (soltar desde arriba)", "ESPERA": "Pose alta de espera"}
PAPEL = (-20, 62, -31, 47)


def _r(ax, xmin, xmax, ymin, ymax, **kw):
    """Rutina _r: rectángulo en cotas del robot (X abajo, Y a la derecha)."""
    ax.add_patch(Rectangle((ymin, -xmax), ymax - ymin, xmax - xmin, **kw))


def _t(ax, x, y, s, **kw):
    kw.setdefault("ha", "center")
    kw.setdefault("va", "center")
    ax.text(y, -x, s, **kw)


def _flecha(ax, p, q, color, rad=0.0, ls="-", lw=2.4):
    ax.add_patch(FancyArrowPatch((p[1], -p[0]), (q[1], -q[0]), connectionstyle="arc3,rad=%s" % rad,
                                 arrowstyle="-|>", mutation_scale=16, color=color, lw=lw, ls=ls, zorder=6))


def dibujar(ax):
    """
    --------------------------------------------------------------------------
    Rutina   : dibujar
    Propósito: Dibuja el plano en ejes cuyas unidades son cm reales
               (horizontal = Y del robot, vertical = -X).
    --------------------------------------------------------------------------
    """
    P = puntos()
    _r(ax, *PAPEL, fc="#FBF8F1", ec="#8C7B5A", lw=1.5, ls="--", zorder=0)
    _t(ax, PAPEL[1] - 1.5, PAPEL[2] + 1, "PAPEL fijado a la mesa (≈ 82 × 78 cm)", fontsize=7, color="#8C7B5A", ha="left")
    for v in range(-20, 70, 10):
        ax.axhline(-v, color="#E3DDD0", lw=0.5, zorder=0)
    for v in range(-50, 60, 10):
        ax.axvline(v, color="#E3DDD0", lw=0.5, zorder=0)
    for r, ls, txt, col in ((15, ":", "15 cm: demasiado cerca", "#7F7F7F"),
                            (30, "--", "30 cm: zona de trabajo óptima", "#2E75B6"),
                            (44, "-", "44 cm: ALCANCE MÁXIMO (zona peligrosa)", "#C00000")):
        ax.add_patch(Circle((0, 0), r, fill=False, ls=ls, ec=col, lw=1.1, zorder=1))
        ax.text(-0.7 * (r + 1.3), -0.71 * (r + 1.3), txt, fontsize=6.5, color=col, rotation=45,
                ha="center", va="center", bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.8))

    # Robot
    _r(ax, -9, 9, -9, 9, fc="#1F4E79", ec="black", lw=1.2, zorder=3)
    _t(ax, 0, 0, "NED2\n(mirando al\noperador)", fontsize=7, color="white", weight="bold", zorder=4)
    _t(ax, -13, 0, "↑ fuente y cables (parte trasera)", fontsize=6.5, color="#404040")
    ax.annotate("", xy=(0, -12), xytext=(0, 0), arrowprops=dict(arrowstyle="-|>", lw=1.2), zorder=7)
    ax.annotate("", xy=(12, 0), xytext=(0, 0), arrowprops=dict(arrowstyle="-|>", lw=1.2), zorder=7)
    _t(ax, 12.5, -1.8, "X", fontsize=9, weight="bold")
    _t(ax, 1.6, 11.5, "Y", fontsize=9, weight="bold")

    # Plataforma de alimentación (base blanca con dianas) + sensor IR
    xp, yp, zp = P["PLAT"]
    _r(ax, xp - 9, xp + 9, yp - 9, yp + 9, fc="#F2F2F2", ec="black", zorder=2)
    for dx in (-7.5, 7.5):
        for dy in (-7.5, 7.5):
            ax.add_patch(Circle((yp + dy, -(xp + dx)), 1.2, fc="white", ec="black", zorder=3))
    _r(ax, xp - 1.3, xp + 1.3, yp - 2, yp + 2, fc="#1F3864", ec="none", zorder=3)
    _r(ax, xp - 11.5, xp - 9, yp - 2.5, yp + 2.5, fc="#C00000", ec="black", zorder=3)
    _t(ax, xp - 12.7, yp, "sensor IR (soporte rojo)", fontsize=6.5, color="#C00000")
    _t(ax, xp + 11, yp, "PLATAFORMA DE ALIMENTACIÓN\n(el operador pone aquí la pieza)", fontsize=6.5)

    # Cinta = salida de pallets llenos, con el pallet entre topes
    _r(ax, -20, 50, 20, 36, fc="#BFBFBF", ec="black", zorder=2)
    _r(ax, -18, 48, 22, 34, fc="#262626", ec="none", zorder=2)
    _r(ax, -24, -20, 23, 29, fc="#595959", ec="black", zorder=2)
    _t(ax, -22, 17, "motor", fontsize=6.5)
    for xa in (15, 27):
        _flecha(ax, (xa - 3, 28), (xa + 4, 28), "#FFC000", lw=2)
    _r(ax, 38, 47, 23, 33, fc="none", ec="#E06666", ls="--", zorder=3)
    _t(ax, 42.5, 28, "pallet\nlleno", fontsize=6.5, color="#E06666")
    _t(ax, 22, 39.5, "CINTA = salida de pallets llenos (12 s)", fontsize=7.5, rotation=-90, weight="bold")
    _r(ax, -4.5, 4.5, 20.5, 36.5, fc="#E06666", ec="black", zorder=3)
    for k in (1, 2, 3):
        x, y, _ = P["PAL%d" % k]
        _r(ax, x - 3.5, x + 3.5, y - 2, y + 2, fc="#1F3864", ec="none", zorder=4)
        _t(ax, x + 2.5, y, str(k), fontsize=7, color="white", weight="bold", zorder=5)
    for xt in (-6.5, 5.5):
        for yt in (19.2, 36.8):
            _r(ax, xt, xt + 2, yt - 1, yt + 1, fc="black", ec="none", zorder=4)
    _t(ax, 0, 43, "PALLET\n(se pone aquí,\nentre los topes)", fontsize=6.5)

    # Caja del detector: puestos INSP1 e INSP2 (los dos detectan metal)
    x1, y1, _ = P["INSP1"]
    x2, y2, _ = P["INSP2"]
    _r(ax, x1 - 6, x1 + 6, y2 - 6, y1 + 6, fc="#D9C3A5", ec="black", zorder=2)
    for (x, y), col in (((x1, y1), "#2E75B6"), ((x2, y2), "#2E75B6")):
        ax.add_patch(Circle((y, -x), 1.3, fc=col, ec="black", zorder=4))
    ax.add_patch(Circle((y1, -x1), 10, fill=False, ec="#7030A0", ls=(0, (2, 2)), lw=1, zorder=4))
    _t(ax, x1 + 8.5, (y1 + y2) / 2, "CAJA DEL DETECTOR (tapa de cartón)\npuesto 1 (dcha.) y puesto 2 (izda.) en paralelo",
       fontsize=6.5)
    _t(ax, x1 + 13, (y1 + y2) / 2, "círculo morado: ni metal ni pinza durante los 7 s", fontsize=6, color="#7030A0")

    # Cubo de descarte
    xd, yd, _ = P["DESC"]
    ax.add_patch(Circle((yd, -xd), 4.5, fc="#C9A27A", ec="black", zorder=2))
    _t(ax, xd, yd - 8.5, "CUBO\nDESCARTE", fontsize=6.5)

    # Fuera del alcance
    _r(ax, 5, 30, -48, -36, fc="#F2F2F2", ec="#7F7F7F", ls="--", zorder=2)
    _t(ax, 17.5, -42, "piezas por cargar\npallets vacíos", fontsize=6.5)
    _r(ax, 48, 60, -8, 24, fc="#E2EFDA", ec="#548235", zorder=2)
    _t(ax, 54, 8, "ELECTRÓNICA: 2× Arduino UNO + 2 protoboards\nLEDs, zumbadores, START · STOP · PALLET", fontsize=6.5)
    ax.axhline(-70, color="black", lw=2)
    _t(ax, 72.5, 0, "BORDE DE LA MESA · OPERADOR", fontsize=8.5, weight="bold")

    # Flujo de la pieza
    _flecha(ax, P["PLAT"][:2], P["INSP1"][:2], "#C00000", rad=0.25)
    _flecha(ax, P["INSP1"][:2], P["INSP2"][:2], "#C00000", rad=-0.8)
    _flecha(ax, P["INSP2"][:2], P["PAL2"][:2], "#548235", rad=-0.25)
    _flecha(ax, P["INSP1"][:2], P["DESC"][:2], "#7F7F7F", rad=0.3, ls="--", lw=1.8)
    _flecha(ax, P["INSP2"][:2], P["DESC"][:2], "#7F7F7F", rad=-0.2, ls="--", lw=1.8)
    _t(ax, 17, -12, "1", fontsize=10, color="#C00000", weight="bold")
    _t(ax, 33, 6.5, "2", fontsize=10, color="#C00000", weight="bold")
    _t(ax, 16, 19, "3a", fontsize=9, color="#548235", weight="bold")
    _t(ax, 22, -1.5, "3b", fontsize=9, color="#7F7F7F", weight="bold")

    for nombre, (x, y, z) in P.items():
        if nombre == "ESPERA":
            ax.plot(y, -x, marker="*", ms=11, color="#2E75B6", zorder=8)
            _t(ax, x - 2.5, y, "ESPERA (Z≈%g cm)" % round(z), fontsize=6, color="#2E75B6", weight="bold")
            continue
        ax.plot([y - 1.2, y + 1.2], [-x, -x], color="#C00000", lw=1.4, zorder=8)
        ax.plot([y, y], [-x - 1.2, -x + 1.2], color="#C00000", lw=1.4, zorder=8)
        dx = {"PLAT": -5.5, "INSP1": 5.5, "INSP2": 5.5, "DESC": 0}.get(nombre, -5.5)
        dy = {"DESC": 6.5, "PAL2": 0}.get(nombre, 0)
        if nombre in ("PAL1", "PAL3"):
            dx = -6.5 if nombre == "PAL3" else -6.5
        if nombre == "PAL2":
            dx = -11
        _t(ax, x + dx, y + dy, "%s\n(%g, %g)" % (nombre, round(x, 1), round(y, 1)), fontsize=6.3, color="#C00000",
           weight="bold", zorder=9, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

    ax.set_aspect("equal")
    ax.set_xticks(range(-50, 60, 10))
    ax.set_yticks(range(-70, 31, 10))
    ax.set_xticklabels(["%d" % v for v in range(-50, 60, 10)], fontsize=7)
    ax.set_yticklabels(["%d" % -v for v in range(-70, 31, 10)], fontsize=7)
    ax.set_xlabel("Y (cm)  →  derecha del operador", fontsize=8)
    ax.set_ylabel("X (cm)  ↓  hacia el operador", fontsize=8)


def tabla_cotas():
    """Rutina tabla_cotas: filas (punto, X, Y, Z, radio, zona, qué es)."""
    filas = []
    for nombre, (x, y, z) in puntos().items():
        r = math.hypot(x, y)
        zona = "óptima" if 15 <= r <= 30 else ("válida" if r <= 40 else "límite")
        filas.append((nombre, "%.1f" % x, "%.1f" % y, "%.1f" % z, "%.1f" % r, zona, QUE_ES.get(nombre, "")))
    orden = ["PLAT", "INSP1", "INSP2", "PAL1", "PAL2", "PAL3", "DESC", "ESPERA"]
    return sorted(filas, key=lambda f: orden.index(f[0]) if f[0] in orden else 99)


def generar(carpeta_png="docs/diagramas", carpeta_pdf="docs"):
    """
    --------------------------------------------------------------------------
    Rutina   : generar
    Propósito: PNG del plano y PDF A3 a escala 1:4 exacta con la tabla de cotas.
    --------------------------------------------------------------------------
    """
    os.makedirs(carpeta_png, exist_ok=True)
    W, H = 29.7 / 2.54, 42.0 / 2.54
    fig = plt.figure(figsize=(W, H))
    ylim, xlim = (-75, 26), (-52, 52)
    ancho, alto = (xlim[1] - xlim[0]) / 4 / 2.54, (ylim[1] - ylim[0]) / 4 / 2.54
    izq, abajo = (W - ancho) / 2 + 0.15, H - alto - 1.15
    ax = fig.add_axes([izq / W, abajo / H, ancho / W, alto / H])
    dibujar(ax)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    fig.text(0.5, 1 - 0.45 / H, "Celda OCEANIX · Plano del layout (vista en planta)", ha="center", fontsize=14, weight="bold")
    fig.text(0.5, 1 - 0.75 / H, "Cotas en cm desde el eje del robot · X hacia el operador · Y hacia su derecha · "
             "ESCALA 1:4 en A3 (imprimir al 100 %)", ha="center", fontsize=8.5)
    ax.plot([-48, -28], [-65, -65], color="black", lw=3)
    for xt in (-48, -38, -28):
        ax.plot([xt, xt], [-66, -64], color="black", lw=1.5)
    ax.text(-38, -62.8, "20 cm reales = 5 cm impresos", ha="center", fontsize=6.5)
    tab = fig.add_axes([0.05, 0.015, 0.9, (abajo - 0.75) / H])
    tab.axis("off")
    t = tab.table(cellText=tabla_cotas(), colLabels=["Punto", "X (cm)", "Y (cm)", "Z (cm)", "Radio", "Zona", "Qué es"],
                  loc="upper center", colWidths=[0.09, 0.08, 0.08, 0.08, 0.08, 0.08, 0.51], cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(8)
    t.scale(1, 1.25)
    for (fila, _), celda in t.get_celld().items():
        if fila == 0:
            celda.set_facecolor("#1F4E79")
            celda.get_text().set_color("white")
            celda.get_text().set_weight("bold")
    fig.savefig(os.path.join(carpeta_png, "layout_celda.png"), dpi=170)
    fig.savefig(os.path.join(carpeta_pdf, "plano_layout_A3_escala_1-4.pdf"))
    plt.close(fig)
    print("   %s/layout_celda.png\n   %s/plano_layout_A3_escala_1-4.pdf" % (carpeta_png, carpeta_pdf))


if __name__ == "__main__":
    generar(os.path.join(AQUI, "docs", "diagramas"), os.path.join(AQUI, "docs"))
