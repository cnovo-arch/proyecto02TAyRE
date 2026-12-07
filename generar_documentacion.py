# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : generar_documentacion.py
 Propósito: Genera TODO el material del informe directamente desde el código:
   docs/plano_layout_A3_escala_1-4.pdf + docs/diagramas/layout_celda.png
   jflap/  -> diagramas de estados, .jff, pruebas y DIAGRAMAS_DE_ESTADOS.md
   docs/diagramas/comunicaciones.png, secuencia_ciclo.png, modular_*.png
   docs/ESPECIFICACION_FORMAL.md  (arquitectura, autómatas, lenguaje de
                                   comunicación y descripción de rutinas)
 Requiere : Graphviz ('dot') y matplotlib.      Uso: python generar_documentacion.py
==============================================================================
"""
import ast
import os
import re
import subprocess
import sys

import esquemas_cableado
import modelos
import plano_layout

AQUI = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(AQUI, "docs")
DIAG = os.path.join(DOCS, "diagramas")


def dot(fuente, nombre):
    """Rutina dot: renderiza un texto Graphviz a PNG."""
    ruta = os.path.join(DIAG, nombre)
    subprocess.run(["dot", "-Tpng", "-Gdpi=170", "-o", ruta], input=fuente.encode("utf-8"), check=True)
    print("  ", os.path.relpath(ruta, AQUI))


BASE = ['node [shape=box, style="rounded,filled", fillcolor="#EAF2FB", color="#1F4E79", fontname="Helvetica", fontsize=11];',
        'edge [color="#404040", fontname="Helvetica", fontsize=9];']


def diagramas_modulares():
    """
    --------------------------------------------------------------------------
    Rutina   : diagramas_modulares
    Propósito: Diseño modular (quién llama a quién) de cada programa.
    --------------------------------------------------------------------------
    """
    dot("\n".join(['digraph G {', 'rankdir=TB; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Diseño modular - supervisor.py (PC)";'] + BASE + [
        'main [label="main()\\nreal / --sim / --sin-arduinos", fillcolor="#FFF2CC"];',
        'det [label="detectar_arduinos()\\n\\"?\\" -> ID"]; consola [label="consola()\\nteclado"];',
        'bucle [label="Celda.bucle()\\ncola de mensajes + watchdog", fillcolor="#FFF2CC"];',
        'recibir [label="_recibir()\\nmensaje -> evento\\n(d = nivel, x memorizado)"];',
        'emitir [label="emitir()\\nBUS DE EVENTOS", fillcolor="#FFF2CC"];',
        'procesar [label="_procesar()\\ncomposición síncrona\\n+ reenvío"];',
        'cond [label="_condiciones()\\nd, x, h, l"]; vig [label="_vigilar()\\ncinta 12 s -> w\\ntimeouts -> e"];',
        'G [label="7 autómatas (modelos.py)\\nG_C G_A G_P G_L\\n+ copias G_R G_I1 G_I2", fillcolor="#E8F5E9"];',
        'acc [label="salidas Moore\\n_coordinador_C0..C12  _pallet_P3/P4\\n_lotes_L2  _actualizar_luz()"];',
        'prod [label="_registrar() / informe()\\nproduccion.csv"];',
        'er [label="EnlaceRobot (TCP)", fillcolor="#FCE4D6"]; es [label="EnlaceSerie x2 (USB)", fillcolor="#FCE4D6"];',
        'proto [label="protocolo.py\\ncodificar / decodificar", fillcolor="#EDEDED"];',
        'main -> det; main -> consola; main -> er; main -> es; main -> bucle;',
        'bucle -> recibir -> emitir; bucle -> vig -> emitir; emitir -> procesar -> G; emitir -> cond;',
        'procesar -> acc; acc -> emitir [label="órdenes"]; acc -> er; acc -> es; procesar -> prod;',
        'er -> bucle [label="hilo lector"]; es -> bucle [label="hilo lector"]; consola -> bucle;',
        'er -> proto; es -> proto;', '}']), "modular_supervisor.png")
    dot("\n".join(['digraph G {', 'rankdir=TB; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Diseño modular - nodo_ned2.py (robot + cinta)";'] + BASE + [
        'main [label="main()", fillcolor="#FFF2CC"]; servir [label="servir()\\nservidor TCP :5005", fillcolor="#FFF2CC"];',
        'leer [label="_leer_cliente()"]; at [label="atender()\\nvalida con G_R"];',
        'G [label="G_R (modelos.py)", fillcolor="#E8F5E9"]; cola [label="cola de tareas", shape=cylinder, fillcolor="#EDEDED"];',
        'trab [label="_trabajador()\\núnico hilo con pyniryo"]; fases [label="_fases()\\norden -> fases"];',
        'cs [label="_atender_cinta_y_sensor()\\nentre fases"]; ev [label="_evento() / enviar()"];',
        'drv [label="RobotNed2Real\\niniciar  coger  dejar  ir_espera\\ncinta  sensor_plataforma  luz", fillcolor="#FCE4D6"];',
        'pos [label="posiciones.json", shape=note, fillcolor="#EDEDED"]; ens [label="ensenar_posiciones.py", fillcolor="#FFF2CC"];',
        'main -> servir -> leer -> at -> G; at -> cola -> trab; trab -> fases; trab -> drv; trab -> cs -> drv;',
        'trab -> ev -> G; drv -> pos; ens -> pos;', '}']), "modular_robot.png")
    for nombre, titulo, cuerpo in (
        ("inspeccion", "inspeccion.ino (Arduino 1)", [
            'loop [label="loop()", fillcolor="#FFF2CC"]; lo [label="LeerOrden()\\nq r a g s  ?  PROB"];',
            'lm [label="LeerMetal()\\nmuestreo cada 50 ms"];',
            'tm [label="TransicionMetal()\\nINSP1: >= 7 s -> y / z", fillcolor="#E8F5E9"];',
            'tc [label="TransicionCalidad()\\nINSP2: sorteo -> k / v", fillcolor="#E8F5E9"];',
            'am [label="LanzarAccionesMetal()"]; ac [label="LanzarAccionesCalidad()"];',
            'le [label="Leds()"]; en [label="Enviar()\\ny z k v", fillcolor="#EDEDED"];',
            'loop -> lo; loop -> lm; loop -> tm; loop -> tc; loop -> am; loop -> ac;',
            'am -> le; ac -> le; am -> en; ac -> en;']),
        ("panel", "panel.ino (Arduino 2)", [
            'loop [label="loop()", fillcolor="#FFF2CC"]; le [label="LeerEntradas()\\nantirrebote"];',
            'act [label="Activa()"]; es [label="EnviarSensor()\\nd,1 / d,0"]; lo [label="LeerOrden()\\nLUZ  PITIDO  ?"];',
            'tr [label="TransicionEstado()\\nmodo de baliza", fillcolor="#E8F5E9"]; la [label="LanzarAccionesEstado()"];',
            'lu [label="Luces()"]; pa [label="Parpadeos()\\nESPERA PALLET FALLO"]; hw [label="LEDs + zumbador", fillcolor="#FCE4D6"];',
            'loop -> le -> act; le -> es; loop -> lo; loop -> tr; loop -> la -> lu -> hw; loop -> pa -> lu;'])):
        dot("\n".join(['digraph G {', 'rankdir=TB; labelloc=t; fontname="Helvetica"; fontsize=18;',
                       'label="Diseño modular - %s";' % titulo] + BASE + cuerpo + ['}']), "modular_%s.png" % nombre)


def diagrama_comunicaciones():
    """Rutina diagrama_comunicaciones: nodos, enlaces y mensajes de cada enlace."""
    dot("\n".join(['digraph G {', 'rankdir=LR; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Arquitectura y comunicaciones (lenguaje de eventos: una letra por evento)";'] + BASE + [
        'subgraph cluster_pc { label="PC"; style=dashed; fontsize=12;',
        'sup [label="supervisor.py\\nG_C coordinador · G_A alimentador\\nG_P pallet + cinta · G_L lotes\\n(copias de G_R, G_I1, G_I2)", fillcolor="#FFF2CC"];',
        'nodo [label="nodo_ned2.py\\nG_R robot"]; }',
        'ned [label="Ned2 + cinta de salida\\n(+ sensor IR si va al robot)"];',
        'a1 [label="Arduino 1\\ninspeccion.ino · G_I1 + G_I2", fillcolor="#E8F5E9"];',
        'a2 [label="Arduino 2\\npanel.ino · baliza", fillcolor="#E8F5E9"];',
        'h1 [label="detector de metales\\n6 LEDs (INSP1 + INSP2)", fillcolor="#EDEDED"];',
        'h2 [label="START STOP PALLET\\nsensor de la plataforma\\nbaliza + zumbador", fillcolor="#EDEDED"];',
        'sup -> nodo [dir=both, label="TCP :5005\\nPC→ i m n b j f CINTA\\nROB→ o p q r a g t u e d"];',
        'nodo -> ned [dir=both, label="pyniryo\\nTCP 40001"];',
        'sup -> a1 [dir=both, label="USB 115200\\nPC→ q r a g s PROB ?\\nINS→ y z k v ID"];',
        'sup -> a2 [dir=both, label="USB 115200\\nPC→ LUZ PITIDO ?\\nPAN→ s x c d ID"];',
        'a1 -> h1; a2 -> h2;', '}']), "comunicaciones.png")


def diagrama_secuencia():
    """Rutina diagrama_secuencia: mensajes de un ciclo con pieza conforme."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    msgs = [("PAN", "PC", "d,1  (pieza en la plataforma)"), ("PC", "ROB", "m"),
            ("ROB", "PC", "p  (cogida en PLAT)"), ("ROB", "PC", "q  (dejada en INSP1, robot en ESPERA)"),
            ("PC", "INS", "q"), ("INS", "PC", "y   (sin metal, >= 7 s)"), ("PC", "ROB", "n"),
            ("ROB", "PC", "r"), ("PC", "INS", "r"), ("ROB", "PC", "a  (dejada en INSP2)"), ("PC", "INS", "a"),
            ("INS", "PC", "k   (calidad OK)"), ("PC", "ROB", "j,PAL1  (hay hueco: l)"), ("ROB", "PC", "g"),
            ("PC", "INS", "g"), ("ROB", "PC", "t,PAL1")]
    xs = {"PAN": 1, "PC": 4, "ROB": 7, "INS": 10}
    nombres = {"PAN": "Arduino 2\nPANEL", "PC": "PC\nsupervisor", "ROB": "nodo Ned2", "INS": "Arduino 1\nINSPECCIÓN"}
    n = len(msgs)
    fig, ax = plt.subplots(figsize=(12, 9))
    for k, x in xs.items():
        ax.plot([x, x], [0, n + 1], color="#7F7F7F", lw=1, ls="--")
        ax.text(x, n + 1.5, nombres[k], ha="center", fontsize=10, weight="bold",
                bbox=dict(boxstyle="round", fc="#EAF2FB", ec="#1F4E79"))
    for i, (o, d, m) in enumerate(msgs):
        y = n - i
        ax.annotate("", xy=(xs[d], y), xytext=(xs[o], y),
                    arrowprops=dict(arrowstyle="->", color="#1F4E79" if o == "PC" else "#C55A11", lw=1.5))
        ax.text((xs[o] + xs[d]) / 2, y + 0.13, m, ha="center", fontsize=8.5, family="monospace")
    ax.set_xlim(0, 11)
    ax.set_ylim(0, n + 2.4)
    ax.axis("off")
    ax.set_title("Secuencia de mensajes de un ciclo (pieza conforme)", fontsize=13)
    plt.tight_layout()
    plt.savefig(os.path.join(DIAG, "secuencia_ciclo.png"), dpi=170)
    plt.close(fig)
    print("   docs/diagramas/secuencia_ciclo.png")


# =============================================================================
def rutinas_python(fichero):
    """Rutina rutinas_python: (nombre, tipo, propósito) de cada clase / rutina."""
    arbol = ast.parse(open(os.path.join(AQUI, fichero), encoding="utf-8").read())
    filas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(nodo) or ""
            m = re.search(r"Propósito:\s*(.+?)(?:\n\s*(?:Entradas|Salidas|Errores|Variables|Atributos|Uso)\b|\Z)", doc, re.S)
            texto = " ".join((m.group(1) if m else doc).split())
            texto = re.sub(r"^(Rutina \w+:|[CA]\d+ \w+:)\s*", "", texto).rstrip("-").strip()
            if texto:
                filas.append((nodo.name, "clase" if isinstance(nodo, ast.ClassDef) else "rutina", texto))
    return filas


def rutinas_arduino(fichero):
    """Rutina rutinas_arduino: funciones del .ino con el comentario que las precede."""
    lineas = open(os.path.join(AQUI, fichero), encoding="utf-8").read().splitlines()
    filas = []
    for i, l in enumerate(lineas):
        m = re.match(r"^(?:void|bool|char|String|int)\s+(\w+)\s*\(", l)
        if not m:
            continue
        com, j = [], i - 1
        while j >= 0 and lineas[j].startswith("//"):
            com.insert(0, lineas[j].lstrip("/ ").strip())
            j -= 1
        texto = " ".join(c.split(":", 1)[1].strip() if c.startswith("Propósito") else c
                         for c in com if c and not c.startswith("-") and not c.startswith("Rutina"))
        filas.append((m.group(1), "función", texto or {"setup": "Inicialización", "loop": "Bucle principal"}.get(m.group(1), "")))
    return filas


def tabla(cab, filas):
    lim = lambda s: str(s).replace("|", "\\|")      # noqa: E731
    return ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + ["| " + " | ".join(lim(c) for c in f) + " |" for f in filas]


def especificacion():
    """Rutina especificacion: escribe docs/ESPECIFICACION_FORMAL.md."""
    L = ["# Celda OCEANIX · Especificación formal, comunicaciones y rutinas", "",
         "Generado por `generar_documentacion.py`. Los diagramas de estados, los ficheros JFLAP y la clasificación "
         "DFA/Moore están en `jflap/DIAGRAMAS_DE_ESTADOS.md`.", "",
         "## 1. Arquitectura: qué autómata se ejecuta en cada sitio", ""]
    L += tabla(["Autómata", "Proceso (rúbrica)", "Se ejecuta en", "Programa"],
               [("G_A", "Alimentador (plataforma + sensor IR)", "PC", "supervisor.py"),
                ("G_I1", "Inspección 1: detector de metales (>= 7 s)", "Arduino 1", "arduino/inspeccion/inspeccion.ino"),
                ("G_I2", "Inspección 2: control aleatorio de calidad", "Arduino 1", "arduino/inspeccion/inspeccion.ino"),
                ("G_P", "Pallet (capacidad 3) sobre la cinta de salida", "PC (motor de la cinta a través del Ned2)", "supervisor.py"),
                ("G_R", "Robot Ned2", "PC, proceso aparte", "nodo_ned2.py + robot_ned2.py"),
                ("G_L", "Lotes (objetivo 2 pallets)", "PC", "supervisor.py"),
                ("G_C", "Coordinador = sincronización de la celda", "PC", "supervisor.py"),
                ("baliza", "Señales luminosas / sonoras y pulsadores", "Arduino 2", "arduino/panel/panel.ino")])
    L += ["", "**Sincronización:** `supervisor.py` aplica cada evento a todos los autómatas que lo tienen en su "
          "alfabeto (composición síncrona) y reenvía al Arduino 1 y al robot los eventos que son entradas suyas. "
          "Las salidas de los estados (Moore) generan las órdenes.", "",
          "## 2. Autómatas G = (X, E, f, x0, Xm)", ""]
    for A in modelos.AUTOMATAS:
        L += ["### %s" % A["titulo"], "",
              "X = {%s} · E = {%s} · x0 = %s · Xm = {%s}" % (", ".join(A["estados"]), ", ".join(modelos.alfabeto(A)),
                                                         A["x0"], ", ".join(A["xm"])), "",
              "![](../jflap/diagramas/estados_%s.png)" % A["clave"], ""]
        L += tabla(["Estado", "Nombre", "Significado", "Salidas"], [(x,) + v for x, v in A["estados"].items()])
        L.append("")
        L += tabla(["Origen", "Evento", "Destino"], [(o, "%s (%s)" % (e, modelos.EVENTOS[e][0]), d) for o, e, d in A["trans"]])
        L.append("")
    L += ["## 3. Lenguaje de comunicación", "",
          "Una línea ASCII por mensaje: `<código>[,<dato>...]\\n`.", "",
          "- Si el código es **una letra minúscula**, es un **evento** del alfabeto: la misma letra que en los "
          "autómatas y en JFLAP.",
          "- Si es una **palabra en MAYÚSCULAS**, es una orden auxiliar.",
          "- Las líneas que empiezan por `#` son de depuración.", "",
          "### 3.1 Supervisor ↔ Robot Ned2 (TCP 127.0.0.1:5005, `nodo_ned2.py`)", ""]
    L += tabla(["Sentido", "Mensaje", "Significado"], [
        ("PC→ROB", "`i`", "Calibrar, activar la cinta e ir a ESPERA"), ("ROB→PC", "`o`", "Robot listo"),
        ("PC→ROB", "`m`", "Llevar la pieza de la plataforma a INSP1"),
        ("ROB→PC", "`p`", "Cogida en la plataforma"), ("ROB→PC", "`q`", "Dejada en INSP1 y robot en ESPERA"),
        ("PC→ROB", "`n`", "Llevar la pieza sin metal de INSP1 a INSP2"),
        ("PC→ROB", "`b`", "Llevar la pieza con metal de INSP1 al descarte"),
        ("ROB→PC", "`r`", "Cogida en INSP1"), ("ROB→PC", "`a`", "Dejada en INSP2 y robot en ESPERA"),
        ("PC→ROB", "`j,PALk`", "Llevar la pieza conforme de INSP2 al hueco k del pallet"),
        ("PC→ROB", "`f`", "Llevar la pieza con fallo de calidad de INSP2 al descarte"),
        ("ROB→PC", "`g`", "Cogida en INSP2"), ("ROB→PC", "`t,PALk`", "Dejada en el pallet"),
        ("ROB→PC", "`u`", "Soltada en el descarte"),
        ("ROB→PC", "`e,<código>`", "Error: MOVIMIENTO, CALIBRACION, ESTADO_INCORRECTO..."),
        ("PC→ROB", "`CINTA,ON` / `CINTA,OFF`", "Cinta de salida: sacar el pallet lleno (12 s)"),
        ("ROB→PC", "`d,1` / `d,0`", "Sensor de la plataforma, solo si está conectado al Ned2"),
        ("PC→ROB", "`?`", "Identificación → `ID,ROBOT,<estado>`")])
    L += ["", "### 3.2 Supervisor ↔ Inspección (Arduino 1, USB 115200)", ""]
    L += tabla(["Sentido", "Mensaje", "Significado"], [
        ("PC→INS", "`q`", "Hay pieza en INSP1: empieza la medida de metales (mínimo 7 s)"),
        ("INS→PC", "`y` / `z`", "INSP1: sin metal / con metal"),
        ("PC→INS", "`r`", "El robot ha retirado la pieza de INSP1"),
        ("PC→INS", "`a`", "Hay pieza en INSP2: empieza el control de calidad"),
        ("INS→PC", "`k` / `v`", "INSP2: calidad OK / fallo aleatorio de calidad"),
        ("PC→INS", "`g`", "El robot ha retirado la pieza de INSP2"),
        ("PC→INS", "`s`", "START / rearme: las dos posiciones vuelven a LIBRE"),
        ("PC→INS", "`PROB,<0..100>`", "% de fallos aleatorios de calidad"),
        ("PC→INS", "`?`", "Identificación → `ID,INSPECCION,<INSP1>/<INSP2>`")])
    L += ["", "### 3.3 Supervisor ↔ Panel (Arduino 2, USB 115200)", ""]
    L += tabla(["Sentido", "Mensaje", "Significado"], [
        ("PAN→PC", "`s` / `x` / `c`", "Pulsadores START / STOP / PALLET cambiado"),
        ("PAN→PC", "`d,1` / `d,0`", "Sensor de la plataforma (al cambiar y cada segundo)"),
        ("PC→PAN", "`LUZ,<modo>`", "Baliza: OFF, ESPERA, MARCHA, PALLET, PARO, FALLO"),
        ("PC→PAN", "`PITIDO`", "Pitido corto (pieza rechazada)"), ("PC→PAN", "`?`", "Identificación → `ID,PANEL,<modo>`")])
    L += ["", "![](diagramas/comunicaciones.png)", "", "![](diagramas/secuencia_ciclo.png)", "",
          "## 4. Descripción de las rutinas (encabezados)", ""]
    for f in ("supervisor.py", "nodo_ned2.py", "robot_ned2.py", "enlace_serie.py", "protocolo.py", "automata.py",
              "modelos.py", "simulacion.py", "ensenar_posiciones.py", "consola_serie.py"):
        L += ["### %s" % f, ""] + tabla(["Rutina", "Tipo", "Descripción"], rutinas_python(f)) + [""]
    for f in ("arduino/inspeccion/inspeccion.ino", "arduino/panel/panel.ino"):
        L += ["### %s" % f, ""] + tabla(["Rutina", "Tipo", "Descripción"], rutinas_arduino(f)) + [""]
    with open(os.path.join(DOCS, "ESPECIFICACION_FORMAL.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("   docs/ESPECIFICACION_FORMAL.md")


def main():
    """Rutina main: genera todo el material del informe."""
    os.makedirs(DIAG, exist_ok=True)
    plano_layout.generar(DIAG, DOCS)
    esquemas_cableado.esquema_protoboard()
    esquemas_cableado.esquema_ned2()
    diagramas_modulares()
    diagrama_comunicaciones()
    diagrama_secuencia()
    especificacion()
    subprocess.run([sys.executable, os.path.join(AQUI, "jflap", "generar_doc_estados.py")], check=True)


if __name__ == "__main__":
    main()
