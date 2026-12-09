# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : generar_documentacion.py
 Propósito: Genera TODO el material del informe directamente desde el código:
   docs/plano_layout_A3_escala_1-4.pdf + docs/diagramas/layout_celda.png
   jflap/  -> diagramas de estados, .jff, pruebas y DIAGRAMAS_DE_ESTADOS.md
   docs/diagramas/cableado_protoboard.png, conexiones_ned2.png,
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
                   'label="Diseño modular - supervisor.ino (Arduino SUPERVISOR, maestro I2C)";'] + BASE + [
        'loop [label="loop()", fillcolor="#FFF2CC"];',
        'op [label="Captura_Operador()\\nMonitor Serie S X C E\\n+ pulsadores opcionales"];',
        'rob [label="Captura_Robot()\\nDO2 DO1 -> o p q a t u e\\nprotocolo de órdenes"];',
        'per [label="Captura_Periferico()\\nrequestFrom(8, 2) cada 100 ms\\n-> y z k v"];',
        'tie [label="Captura_Tiempos()\\ncinta 12 s -> w\\nwatchdog -> e"];',
        'cola [label="Procesar_Cola()\\ncola de eventos", fillcolor="#FFF2CC"];',
        'cond [label="Condiciones()\\nd + Politica()"]; pol [label="Politica()\\nj b g f / m / n"];',
        'hab [label="Habilitado(e)"]; emi [label="Emitir(e)\\nCOMPOSICIÓN SÍNCRONA", fillcolor="#FFF2CC"];',
        'f [label="F_Alimentador  F_Robot  F_Puesto\\nF_Pallet  F_Lotes  F_Coordinador", fillcolor="#E8F5E9"];',
        'dat [label="Datos_Evento()\\ncontadores + orden al robot"]; acc [label="Acciones_Entrada()\\n(Moore)"];',
        'io [label="Leer_Estado_Robot  Leer_Sensor\\nEscribir_Orden  Codigo_Orden", fillcolor="#FCE4D6"];',
        'i2c [label="Enviar_Periferico  Enviar_Prob\\n(Wire)", fillcolor="#FCE4D6"];',
        'mon [label="Muestra_Transicion  Muestra_Estado\\nRegistrar  Informe  Ayuda", fillcolor="#EDEDED"];',
        'loop -> op; loop -> rob; loop -> per; loop -> tie; loop -> cola;',
        'cola -> emi; cola -> cond -> pol -> hab -> f; emi -> f; emi -> dat; emi -> acc; emi -> i2c; emi -> mon;',
        'rob -> io; dat -> io; per -> i2c; acc -> i2c;', '}']), "modular_supervisor.png")
    dot("\n".join(['digraph G {', 'rankdir=TB; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Diseño modular - periferico.ino (Arduino PERIFÉRICO, esclavo I2C 8)";'] + BASE + [
        'loop [label="loop()", fillcolor="#FFF2CC"]; rx [label="Recibe_Orden(n)\\n(interrupción onReceive)"];',
        'tx [label="Envia_Resultado()\\n(interrupción onRequest)"]; ce [label="Captura_Evento()\\ncola de recepción"];',
        'lm [label="Lee_Metal(k)\\ncada 50 ms"]; tr [label="F_Transicion(k)\\n7 s -> metal? sorteo?", fillcolor="#E8F5E9"];',
        'ac [label="Acciones_Estado(k)"]; er [label="Encolar_Resultado()"]; ms [label="Muestra_Estado(k)", fillcolor="#EDEDED"];',
        'rx -> ce [style=dashed, label="volatile"]; er -> tx [style=dashed, label="volatile"];',
        'loop -> ce; loop -> lm; loop -> tr; loop -> ac -> er; loop -> ms;', '}']), "modular_periferico.png")
    dot("\n".join(['digraph G {', 'rankdir=TB; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Diseño modular - robot_ned2_io.py (programa del Ned2)";'] + BASE + [
        'main [label="main()", fillcolor="#FFF2CC"]; bucle [label="RobotCelda.bucle()"];',
        'paso [label="paso()\\nleer orden -> OCUPADO -> ejecutar\\n-> esperar 000 -> DISPONIBLE", fillcolor="#FFF2CC"];',
        'leer [label="leer_orden()\\nDI3 DI2 DI1 (2 lecturas)"]; inf [label="informar()\\nDO2 DO1"];',
        'ej [label="ejecutar(orden)\\nORDENES: fases"]; pal [label="_pallet()\\nPAL1..3 + cinta"];',
        'cin [label="atender_cinta()"]; ir [label="copiar_sensor()\\nIR -> DO3"];',
        'luz [label="luz()\\nanillo LED"]; voz [label="decir()\\nsay() en inglés"];',
        'drv [label="RobotNed2Real (robot_ned2.py)\\niniciar coger dejar ir_espera cinta", fillcolor="#FCE4D6"];',
        'pos [label="posiciones.json", shape=note, fillcolor="#EDEDED"];',
        'main -> bucle -> paso; paso -> leer; paso -> inf; paso -> ej; paso -> cin; paso -> ir;',
        'ej -> luz; ej -> voz; ej -> pal; ej -> drv; pal -> drv; cin -> drv; drv -> pos;', '}']), "modular_robot.png")


def diagrama_comunicaciones():
    """Rutina diagrama_comunicaciones: nodos, enlaces y mensajes de cada enlace."""
    dot("\n".join(['digraph G {', 'rankdir=LR; labelloc=t; fontname="Helvetica"; fontsize=18;',
                   'label="Arquitectura y comunicaciones (como en las prácticas 3 y 4)";'] + BASE + [
        'op [label="Operador\\nMonitor Serie del Supervisor\\nS X C E", fillcolor="#EDEDED"];',
        'sup [label="Arduino SUPERVISOR\\nsupervisor.ino\\nG_C G_A G_P G_L\\n+ copias de G_R, G_I1, G_I2", fillcolor="#FFF2CC"];',
        'per [label="Arduino PERIFÉRICO\\nperiferico.ino\\nG_I1 + G_I2", fillcolor="#E8F5E9"];',
        'pc [label="PC\\nrobot_ned2_io.py (pyniryo)\\nG_R"];',
        'ned [label="Ned2\\nbrazo, anillo LED, voz\\ncinta de salida"];',
        'h1 [label="2 sensores inductivos\\n(INSP1, INSP2) + pila 9 V", fillcolor="#EDEDED"];',
        'h2 [label="sensor IR\\nplataforma", fillcolor="#EDEDED"];',
        'op -> sup [label="USB 9600"];',
        'sup -> per [dir=both, label="I2C (A4 A5), dir. 8\\nSUP→ i m n q a j b g f, P+%\\nPER→ [y z k v 0][M C -]"];',
        'sup -> ned [dir=both, label="cables DI / DO\\nSUP→ DI3 DI2 DI1: orden 0..7\\nNED→ DO2 DO1: estado 0..3"];',
        'pc -> ned [dir=both, label="Ethernet / Wi-Fi\\nTCP 40001"];',
        'per -> h1; sup -> h2;', '}']), "comunicaciones.png")


def diagrama_secuencia():
    """Rutina diagrama_secuencia: mensajes de dos piezas inspeccionadas en paralelo."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    msgs = [("IR", "SUP", "sensor = pieza 1  (d)"), ("SUP", "PER", "I2C 'm'  (INSP1 reservado)"),
            ("SUP", "NED", "DI = 001  (m)"), ("NED", "SUP", "DO = 10 OCUPADO"), ("SUP", "NED", "DI = 000"),
            ("NED", "SUP", "DO = 01 DISPONIBLE  (p, q)"), ("SUP", "PER", "I2C 'q'  -> INSP1 mide 7 s"),
            ("IR", "SUP", "sensor = pieza 2  (d)"), ("SUP", "PER", "I2C 'n'"), ("SUP", "NED", "DI = 010  (n)"),
            ("NED", "SUP", "DO = 10 OCUPADO"), ("SUP", "NED", "DI = 000"),
            ("NED", "SUP", "DO = 01 DISPONIBLE  (p, a)"), ("SUP", "PER", "I2C 'a'  -> INSP2 mide 7 s"),
            ("PER", "SUP", "respuesta 'y','-'  (INSP1 válida)"), ("SUP", "PER", "I2C 'j'"),
            ("SUP", "NED", "DI = 011  (j)"), ("NED", "SUP", "DO = 10 ... 01  (t: PAL1)"),
            ("PER", "SUP", "respuesta 'v','M'  (INSP2 metal)"), ("SUP", "PER", "I2C 'f'"),
            ("SUP", "NED", "DI = 110  (f)"), ("NED", "SUP", "DO = 10 ... 01  (u: cubo)")]
    xs = {"IR": 1, "SUP": 4, "PER": 7, "NED": 10}
    nombres = {"IR": "Sensor IR\nplataforma", "SUP": "Arduino\nSUPERVISOR", "PER": "Arduino\nPERIFÉRICO",
               "NED": "Ned2\n(robot_ned2_io.py)"}
    n = len(msgs)
    fig, ax = plt.subplots(figsize=(12, 12))
    for k, x in xs.items():
        ax.plot([x, x], [0, n + 1], color="#7F7F7F", lw=1, ls="--")
        ax.text(x, n + 1.5, nombres[k], ha="center", fontsize=10, weight="bold",
                bbox=dict(boxstyle="round", fc="#EAF2FB", ec="#1F4E79"))
    for i, (o, d, m) in enumerate(msgs):
        y = n - i
        ax.annotate("", xy=(xs[d], y), xytext=(xs[o], y),
                    arrowprops=dict(arrowstyle="->", color="#1F4E79" if o == "SUP" else "#C55A11", lw=1.5))
        ax.text((xs[o] + xs[d]) / 2, y + 0.13, m, ha="center", fontsize=8.5, family="monospace")
    ax.set_xlim(0, 11)
    ax.set_ylim(0, n + 2.4)
    ax.axis("off")
    ax.set_title("Secuencia de mensajes: dos piezas inspeccionadas en paralelo (INSP1 válida, INSP2 con metal)", fontsize=12)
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
        if not m or l.rstrip().endswith(";"):
            continue
        com, j = [], i - 1
        while j >= 0 and lineas[j].startswith("//"):
            com.insert(0, lineas[j].lstrip("/ ").strip())
            j -= 1
        texto = " ".join(c.split(" - ", 1)[1].strip() if c.startswith("Rutina") and " - " in c else
                         (c.split(":", 1)[1].strip() if c.startswith("Propósito") else c)
                         for c in com if c and not c.startswith("-") and not c.startswith("=")
                         and not (c.startswith("Rutina") and " - " not in c))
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
         "## 1. Arquitectura: qué autómata se ejecuta en cada sitio", "",
         "Es la arquitectura Supervisor / Periférico de las prácticas 3 y 4: el **Arduino SUPERVISOR** es el maestro "
         "I2C y da las órdenes; el **Arduino PERIFÉRICO** hace la inspección; el **Ned2** recibe órdenes por cables "
         "(DI/DO) y su programa Python se ejecuta en el PC.", ""]
    L += tabla(["Autómata", "Proceso (rúbrica)", "Se ejecuta en", "Programa"],
               [("G_A", "Alimentador (plataforma + sensor IR)", "Arduino SUPERVISOR", "arduino/supervisor/supervisor.ino"),
                ("G_I1", "Puesto INSP1: metales (>= 7 s) + calidad aleatoria", "Arduino PERIFÉRICO (copia en el Supervisor)", "arduino/periferico/periferico.ino"),
                ("G_I2", "Puesto INSP2: metales (>= 7 s) + calidad aleatoria", "Arduino PERIFÉRICO (copia en el Supervisor)", "arduino/periferico/periferico.ino"),
                ("G_P", "Pallet (3 huecos) sobre la cinta de salida", "Arduino SUPERVISOR (la cinta la mueve el Ned2)", "supervisor.ino + robot_ned2_io.py"),
                ("G_R", "Robot Ned2", "PC (pyniryo) (copia en el Supervisor)", "robot_ned2_io.py + robot_ned2.py"),
                ("G_L", "Lotes (objetivo 2 pallets)", "Arduino SUPERVISOR", "supervisor.ino"),
                ("G_C", "Coordinador = modo de la celda (marcha / parada / fallo)", "Arduino SUPERVISOR", "supervisor.ino")])
    L += ["", "**Sincronización:** `Emitir()` del Supervisor aplica cada evento a todos los autómatas que lo tienen en "
          "su alfabeto (composición síncrona). Las copias de G_R, G_I1 y G_I2 se mantienen al día con lo que informan el "
          "robot (DO) y el periférico (I2C), y los eventos que son entradas del periférico se le envían por I2C.", "",
          "**Control supervisor:** las órdenes del robot (`m n j b g f`) son eventos controlables. Una orden solo es "
          "posible si todos los autómatas que la tienen en su alfabeto la admiten (`Habilitado()`); por ejemplo, `j` "
          "exige pieza válida en INSP1, robot libre, celda en marcha y hueco en el pallet. Entre las posibles, "
          "`Politica()` elige: 1) sacar el resultado más antiguo, 2) cargar INSP1, 3) cargar INSP2.", "",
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
          "### 3.1 Supervisor ↔ Ned2 (cables DI/DO, comunicación paralela como en P04E02)", ""]
    L += tabla(["Bits", "Sentido", "Significado"], [
        ("DI3 DI2 DI1 = 000", "SUP→NED", "Sin orden"),
        ("001 / 010", "SUP→NED", "m: plataforma → INSP1 / n: plataforma → INSP2"),
        ("011 / 100", "SUP→NED", "j: INSP1 → hueco libre del pallet / b: INSP1 → cubo"),
        ("101 / 110", "SUP→NED", "g: INSP2 → hueco libre del pallet / f: INSP2 → cubo"),
        ("111", "SUP→NED", "i: calibrar / rearmar e ir a ESPERA"),
        ("DO2 DO1 = 00", "NED→SUP", "INICIANDO (solo admite 111)"),
        ("01", "NED→SUP", "DISPONIBLE (admite órdenes)"),
        ("10", "NED→SUP", "OCUPADO (ejecutando)"),
        ("11", "NED→SUP", "ERROR (solo admite 111)"),
        ("DO3", "NED→SUP", "Copia del sensor IR de Niryo (solo si se usa ese sensor)")])
    L += ["", "**Protocolo:** con el robot DISPONIBLE el Supervisor pone la orden; el robot la lee dos veces (50 ms) y "
          "pasa a OCUPADO; el Supervisor la retira (000); el robot termina, comprueba que ve 000 y vuelve a DISPONIBLE. "
          "El Supervisor convierte el fin de cada orden en sus eventos: `i`→`o`, `m`→`p q`, `n`→`p a`, `j`/`g`→`t`, "
          "`b`/`f`→`u`; y ERROR en `e`.", "",
          "### 3.2 Supervisor ↔ Periférico (I2C, dirección 8, como en P03E04 / P04E01)", ""]
    L += tabla(["Sentido", "Mensaje", "Significado"], [
        ("SUP→PER", "1 byte `m` / `n`", "El robot trae una pieza a INSP1 / INSP2 (RESERVADO)"),
        ("SUP→PER", "1 byte `q` / `a`", "Pieza dejada: empiezan los 7 s de medida"),
        ("SUP→PER", "1 byte `j` `b` / `g` `f`", "El robot se lleva la pieza de INSP1 / INSP2: el puesto queda LIBRE"),
        ("SUP→PER", "1 byte `i`", "Iniciar / rearme: los dos puestos LIBRES"),
        ("SUP→PER", "2 bytes `P`, n", "% de fallos aleatorios de calidad"),
        ("SUP←PER", "requestFrom(8, 2) cada 100 ms", "`y` / `k`: válida · `z` / `v` + causa `M` (metal) o `C` (calidad) · `0` nada nuevo")])
    L += ["", "### 3.3 Operador → Supervisor (Monitor Serie, 9600 baudios)", ""]
    L += tabla(["Tecla", "Evento", "Cuándo se admite"], [
        ("S", "s START", "C0 (marcha), C3 (reanudar), C4 (rearme)"), ("X", "x STOP", "C2"),
        ("C", "c PALLET colocado", "P4 (la cinta ya ha sacado el pallet lleno)"), ("E", "—", "Muestra el estado y el informe")])
    L += ["", "![](diagramas/comunicaciones.png)", "", "![](diagramas/secuencia_ciclo.png)", "",
          "## 4. Descripción de las rutinas (encabezados)", ""]
    for f in ("arduino/supervisor/supervisor.ino", "arduino/periferico/periferico.ino"):
        L += ["### %s" % f, ""] + tabla(["Rutina", "Tipo", "Descripción"], rutinas_arduino(f)) + [""]
    for f in ("robot_ned2_io.py", "robot_ned2.py", "ensenar_posiciones.py", "modelos.py", "automata.py"):
        L += ["### %s" % f, ""] + tabla(["Rutina", "Tipo", "Descripción"], rutinas_python(f)) + [""]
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
