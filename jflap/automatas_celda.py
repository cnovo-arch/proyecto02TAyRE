# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : automatas_celda.py
 Propósito: Modelo de estados de TODOS los procesos de la celda OCEANIX
            (con la cinta transportadora del layout) y generación de:
              - diagramas de estados PNG (estilo Moore: salidas en el estado)
              - ficheros .jff para abrir en JFLAP 7.1 (Finite Automaton)
              - verificación: determinismo, completitud, alcanzabilidad,
                minimalidad y una ejecución completa de la celda (2 pallets)
              - cadenas de prueba para "Input > Multiple Run" de JFLAP
 Uso      : python automatas_celda.py
==============================================================================
"""
import os
import subprocess
from xml.sax.saxutils import escape

AQUI = os.path.dirname(os.path.abspath(__file__))

import sys
sys.path.insert(0, os.path.dirname(AQUI))
from modelos import EVENTOS, AUTOMATAS, SALIDAS_COORDINADOR   # noqa: E402  (única fuente de verdad)


# =============================================================================
# ANÁLISIS
# =============================================================================
def alfabeto(A):
    """Rutina alfabeto: eventos que aparecen en el autómata (orden de EVENTOS)."""
    usados = {e for _, e, _ in A["trans"]}
    return [e for e in EVENTOS if e in usados]


def delta(A):
    """Rutina delta: función de transición como dict; falla si no es determinista."""
    f = {}
    for o, e, d in A["trans"]:
        if (o, e) in f:
            raise ValueError("%s NO determinista en (%s,%s)" % (A["clave"], o, e))
        f[(o, e)] = d
    return f


def analizar(A):
    """
    --------------------------------------------------------------------------
    Rutina   : analizar
    Propósito: Clasifica el autómata: determinismo (sin λ y sin dos
               transiciones con el mismo símbolo desde un estado), completitud,
               estados alcanzables/coaccesibles y minimalidad, tanto como
               aceptador (lo que hace JFLAP) como máquina de Moore (salidas).
    --------------------------------------------------------------------------
    """
    f = delta(A)
    X, S = list(A["estados"]), alfabeto(A)
    completo = all((x, e) in f for x in X for e in S)
    alc, pila = {A["x0"]}, [A["x0"]]
    while pila:
        x = pila.pop()
        for e in S:
            y = f.get((x, e))
            if y and y not in alc:
                alc.add(y)
                pila.append(y)
    coac = set(A["xm"])
    cambio = True
    while cambio:
        cambio = False
        for (x, e), y in f.items():
            if y in coac and x not in coac:
                coac.add(x)
                cambio = True

    def clases(con_salidas):
        trampa = "_T"
        estados = X + [trampa]
        g = lambda x, e: trampa if x == trampa else f.get((x, e), trampa)   # noqa: E731
        etiqueta = lambda x: ((x in A["xm"]), A["estados"][x][2] if (con_salidas and x != trampa) else "")  # noqa: E731
        part = {x: etiqueta(x) if x != trampa else ("T",) for x in estados}
        while True:
            firma = {x: (part[x],) + tuple(part[g(x, e)] for e in S) for x in estados}
            ids = {v: i for i, v in enumerate(sorted(set(firma.values()), key=str))}
            nueva = {x: ids[firma[x]] for x in estados}
            if len(set(nueva.values())) == len(set(part.values())):
                break
            part = nueva
        grupos = {}
        for x in X:
            grupos.setdefault(nueva[x], []).append(x)
        return [sorted(v) for v in grupos.values() if len(v) > 1]

    return {"det": True, "lambda": False, "completo": completo,
            "no_alcanzables": sorted(set(X) - alc), "bloqueantes": sorted(set(X) - coac),
            "equiv_fa": clases(False), "equiv_moore": clases(True),
            "n_x": len(X), "n_e": len(S), "n_f": len(f)}


def acepta(A, cadena):
    """Rutina acepta: simula el DFA como JFLAP (símbolo no definido = rechazo)."""
    f, x = delta(A), A["x0"]
    for c in cadena:
        if (x, c) not in f:
            return False, x, c
        x = f[(x, c)]
    return x in A["xm"], x, None


# =============================================================================
# EJECUCIÓN COMPLETA DE LA CELDA (todos los autómatas a la vez)
# =============================================================================
def ejecutar_celda(calidades, con_fallo=False):
    """
    --------------------------------------------------------------------------
    Rutina   : ejecutar_celda
    Propósito: Juega una ejecución de la celda (layout v2): cada evento se
               aplica a todos los autómatas que lo tienen en su alfabeto
               (sincronización) y se exige que esté definido en todos ellos.
               Las órdenes del coordinador se emiten al entrar en cada estado.
               calidades: lista de 'OK', 'METAL' o 'CALIDAD' por pieza.
    Salidas  : traza global (str) y estado final de cada autómata.
    --------------------------------------------------------------------------
    """
    est = {A["clave"]: A["x0"] for A in AUTOMATAS}
    f = {A["clave"]: delta(A) for A in AUTOMATAS}
    alf = {A["clave"]: set(alfabeto(A)) for A in AUTOMATAS}
    traza = []
    C, Pk = "7_coordinador", "5_pallet"

    def ev(e):
        for k in est:
            if e in alf[k]:
                if (est[k], e) not in f[k]:
                    raise AssertionError("Evento '%s' no definido en %s estado %s. Traza: %s"
                                         % (e, k, est[k], "".join(traza)))
                est[k] = f[k][(est[k], e)]
        traza.append(e)
        if e in alf[C]:
            for o in SALIDAS_COORDINADOR.get(est[C], ""):
                ev(o)

    ev("s")
    if con_fallo:                          # el robot falla al calibrar y se rearma
        ev("e")
        ev("s")
    ev("o")
    for cal in calidades:
        ev("d")                            # el operador pone una pieza
        ev("h")
        ev("p")
        ev("q")                            # INSP1 empieza a medir (>= 7 s)
        if cal == "METAL":
            ev("z")
            ev("r")
            ev("u")
            continue
        ev("y")
        ev("r")
        ev("a")                            # INSP2 empieza el control de calidad
        if cal == "CALIDAD":
            ev("v")
            ev("g")
            ev("u")
            continue
        ev("k")
        if est[Pk] not in ("P0", "P1", "P2"):
            ev("c")                        # el operador pone un pallet vacío
        ev("l")
        ev("g")
        ev("t")
        if est[Pk] == "P3":
            ev("w")                        # la cinta saca el pallet lleno (12 s)
    if est[Pk] == "P4":
        ev("c")
    ev("x")
    return "".join(traza), est


def proyectar(traza, A):
    """Rutina proyectar: deja sólo los eventos del alfabeto del autómata."""
    S = set(alfabeto(A))
    return "".join(c for c in traza if c in S)


# =============================================================================
# SALIDAS: PNG (graphviz) y .jff (JFLAP 7.1)
# =============================================================================
def _dot(A, con_nombres=True):
    g = ['digraph G {', 'rankdir=LR; nodesep=0.45; ranksep=0.75; fontname="Helvetica";',
         'labelloc=t; fontsize=20; label="%s";' % A["titulo"],
         'node [fontname="Helvetica", fontsize=11, style=filled, color="#1F4E79"];',
         'edge [fontname="Helvetica", fontsize=10, color="#404040"];',
         'inicio [shape=point, width=0.12, fillcolor=black];']
    for x, (nom, _, sal) in A["estados"].items():
        forma = "doublecircle" if x in A["xm"] else "circle"
        color = "#FDECEA" if "FALLO" in nom else ("#E8F5E9" if x in A["xm"] else "#EAF2FB")
        etiqueta = "%s\\n%s" % (x, nom.replace("_", "_\\n", 1) if len(nom) > 12 else nom)
        if sal and sal != "—":
            etiqueta += "\\n[%s]" % sal.replace(" · ", "\\n")
        g.append('%s [shape=%s, fillcolor="%s", label="%s"];' % (x, forma, color, etiqueta))
    g.append("inicio -> %s;" % A["x0"])
    agr = {}
    for o, e, d in A["trans"]:
        agr.setdefault((o, d), []).append(e)
    for (o, d), evs in agr.items():
        txt = "\\n".join("%s: %s" % (e, EVENTOS[e][0].lower()) if con_nombres else e for e in evs)
        g.append('%s -> %s [label="%s"];' % (o, d, txt))
    g.append("}")
    return "\n".join(g)


def png(A, carpeta):
    """Rutina png: dibuja el diagrama de estados del autómata."""
    ruta = os.path.join(carpeta, "estados_%s.png" % A["clave"])
    subprocess.run(["dot", "-Tpng", "-Gdpi=170", "-o", ruta], input=_dot(A).encode("utf-8"), check=True)
    return ruta


def jff(A, carpeta):
    """
    --------------------------------------------------------------------------
    Rutina   : jff
    Propósito: Escribe el autómata en formato JFLAP (.jff, tipo 'fa'). Las
               posiciones de los estados se calculan con Graphviz para que el
               dibujo salga ordenado al abrirlo en JFLAP.
    --------------------------------------------------------------------------
    """
    plano = subprocess.run(["dot", "-Tplain"], input=_dot(A, con_nombres=False).encode("utf-8"),
                           capture_output=True, check=True).stdout.decode()
    pos, alto = {}, 0
    for linea in plano.splitlines():
        p = linea.split()
        if p[0] == "graph":
            alto = float(p[3])
        elif p[0] == "node" and p[1] in A["estados"]:
            pos[p[1]] = (float(p[2]), float(p[3]))
    ids = {x: i for i, x in enumerate(A["estados"])}
    L = ['<?xml version="1.0" encoding="UTF-8" standalone="no"?><!--Created with JFLAP 7.1.--><structure>',
         "\t<type>fa</type>", "\t<automaton>", "\t\t<!--The list of states.-->"]
    for x, (nom, _, sal) in A["estados"].items():
        px, py = pos[x]
        L.append('\t\t<state id="%d" name="%s">' % (ids[x], x))
        L.append("\t\t\t<x>%.1f</x>" % (60 + px * 100))
        L.append("\t\t\t<y>%.1f</y>" % (60 + (alto - py) * 100))
        etiqueta = nom if not sal or sal == "—" else "%s / %s" % (nom, sal)
        L.append("\t\t\t<label>%s</label>" % escape(etiqueta.replace(" · ", "; ").replace("º", "").replace("á", "a").replace("é", "e")
                                                     .replace("í", "i").replace("ó", "o").replace("ú", "u")))
        if x == A["x0"]:
            L.append("\t\t\t<initial/>")
        if x in A["xm"]:
            L.append("\t\t\t<final/>")
        L.append("\t\t</state>")
    L.append("\t\t<!--The list of transitions.-->")
    for o, e, d in A["trans"]:
        L += ["\t\t<transition>", "\t\t\t<from>%d</from>" % ids[o], "\t\t\t<to>%d</to>" % ids[d],
              "\t\t\t<read>%s</read>" % e, "\t\t</transition>"]
    L += ["\t</automaton>", "</structure>"]
    ruta = os.path.join(carpeta, "%s.jff" % A["clave"])
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return ruta


if __name__ == "__main__":
    for A in AUTOMATAS:
        r = analizar(A)
        print("%-14s |X|=%2d |E|=%2d |f|=%2d  completo=%s  no_alc=%s  bloq=%s  equiv(FA)=%s  equiv(Moore)=%s"
              % (A["clave"], r["n_x"], r["n_e"], r["n_f"], r["completo"], r["no_alcanzables"],
                 r["bloqueantes"], r["equiv_fa"], r["equiv_moore"]))
    calidades = ["OK", "METAL", "OK", "CALIDAD", "OK", "OK", "OK", "OK"]
    traza, final = ejecutar_celda(calidades)
    print("\nTraza global (%d eventos):\n%s" % (len(traza), traza))
    print("Estado final:", final)
    for A in AUTOMATAS:
        cad = proyectar(traza, A)
        ok, x, _ = acepta(A, cad)
        print("  %-14s %-5s fin=%s  %s" % (A["clave"], "ACEPTA" if ok else "RECHAZA", x, cad))
    traza2, final2 = ejecutar_celda(["OK"], con_fallo=True)
    print("\nCon fallo de calibración:", traza2, final2)


# =============================================================================
# CADENAS DE PRUEBA PARA JFLAP (Input > Multiple Run)
# =============================================================================
PRUEBAS = {
    "1_alimentador": [("dp", "llega una pieza y el robot la coge"), ("dpdp", "dos piezas seguidas"),
                      ("p", "el robot no puede coger si no hay pieza"),
                      ("d", "acaba con la pieza esperando (A1 no es final)")],
    "2_robot": [("iompq", "calibrar y llevar de la plataforma a INSP1"),
                ("iompqnrajgt", "pieza buena: PLAT, INSP1, INSP2, pallet"),
                ("iompqbru", "pieza con metal: PLAT, INSP1, descarte"),
                ("iompqnrafgu", "fallo de calidad: PLAT, INSP1, INSP2, descarte"),
                ("iompeio", "falla al coger y se rearma"),
                ("m", "no puede moverse sin calibrar"),
                ("iomq", "no puede dejar en INSP1 sin haber cogido"),
                ("iompqn", "acaba a medio movimiento (R5 no es final)")],
    "3_inspeccion_metal": [("qyr", "sin metal y retirada"), ("qzr", "con metal y retirada"),
                           ("qs", "rearme a mitad de la medida"),
                           ("qr", "no se retira antes de tener resultado"),
                           ("qy", "acaba con la pieza sin retirar (I2 no es final)")],
    "4_inspeccion_calidad": [("akg", "calidad OK y retirada"), ("avg", "fallo de calidad y retirada"),
                             ("ag", "no se retira antes de tener resultado"),
                             ("ak", "acaba con la pieza sin retirar (Q2 no es final)")],
    "5_pallet": [("tttwc", "se llena, la cinta lo saca y se pone otro"), ("tttwctttwc", "dos pallets"),
                 ("tttt", "no cabe una 4ª pieza"), ("tttc", "no se pone pallet antes de sacar el lleno"),
                 ("tttw", "acaba sin pallet en la cinta (P4 no es final)")],
    "6_lotes": [("ww", "objetivo: 2 pallets"), ("www", "se puede seguir produciendo"),
                ("w", "con 1 pallet no se ha cumplido el objetivo")],
    "7_coordinador": [("sohqyaklt", "pieza buena al pallet"),
                      ("sohqzu", "pieza con metal al descarte"),
                      ("sohqyavu", "pieza con fallo de calidad al descarte"),
                      ("sohqyaklthqx", "STOP a mitad de ciclo no se atiende (se memoriza)"),
                      ("sohqyakltx", "STOP atendido al acabar el ciclo"),
                      ("sohqeso", "fallo, rearme y otra vez en marcha"),
                      ("sohqya", "acaba en el control de calidad (C7 no es final)"),
                      ("sohqk", "no hay control de calidad sin pasar por INSP2")],
}


def cadenas_prueba(A, traza_global):
    """Rutina cadenas_prueba: pruebas a mano + proyección de la ejecución completa."""
    filas = [(c, d, acepta(A, c)[0]) for c, d in PRUEBAS[A["clave"]]]
    cad = proyectar(traza_global, A)
    filas.append((cad, "ejecución completa: 8 piezas (1 con metal, 1 fallo de calidad), 2 pallets, STOP",
                  acepta(A, cad)[0]))
    return filas
