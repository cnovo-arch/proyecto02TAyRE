# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : analisis_composicion.py
 Propósito: Análisis formal de la celda completa (sesión 09):
              G = G_A || G_R || G_I1 || G_I2 || G_P || G_L || G_C
            Composición paralela: un evento común solo ocurre si TODOS los
            autómatas que lo tienen en su alfabeto lo admiten; un evento
            propio lo ejecuta su autómata sin que los demás se muevan.
            Calcula:
              - estados y transiciones alcanzables (Ac(G))
              - estados sin salida (deadlock) y co-accesibilidad: desde cada
                estado alcanzable, ¿se puede llegar a uno marcado? Si sí,
                L(G) = prefix-closure de Lm(G): la celda NO tiene bloqueo
              - qué autómatas comparten cada evento (= qué dispositivos se
                comunican con ese mensaje)
              - la tabla del supervisor Φ: en qué estados está habilitado
                cada evento controlable
 Uso: python analisis_composicion.py
==============================================================================
"""
from collections import deque

import modelos as M

EC = "imnjbgf"                   # controlables: órdenes del Supervisor
NOMBRE = {"1_alimentador": "G_A", "2_robot": "G_R", "3_inspeccion1": "G_I1", "4_inspeccion2": "G_I2",
          "5_pallet": "G_P", "6_lotes": "G_L", "7_coordinador": "G_C"}


def preparar():
    """Rutina preparar: lista de (nombre, f, alfabeto, x0, Xm) de cada autómata."""
    auts = []
    for A in M.AUTOMATAS:
        f = {(o, e): d for o, e, d in A["trans"]}
        auts.append((NOMBRE[A["clave"]], f, set(M.alfabeto(A)), A["x0"], set(A["xm"])))
    return auts


def siguiente(auts, x, e):
    """Rutina siguiente: estado compuesto tras el evento e, o None si algún autómata que lo tiene no lo admite."""
    y = list(x)
    for k, (_, f, alf, _, _) in enumerate(auts):
        if e in alf:
            if (x[k], e) not in f:
                return None
            y[k] = f[(x[k], e)]
    return tuple(y)


def componer(auts):
    """Rutina componer: estados y transiciones alcanzables desde x0 (búsqueda en anchura)."""
    eventos = sorted(set().union(*(a[2] for a in auts)))
    x0 = tuple(a[3] for a in auts)
    vistos, trans, cola = {x0}, [], deque([x0])
    while cola:
        x = cola.popleft()
        for e in eventos:
            y = siguiente(auts, x, e)
            if y is not None:
                trans.append((x, e, y))
                if y not in vistos:
                    vistos.add(y)
                    cola.append(y)
    return x0, vistos, trans


def coaccesibles(auts, estados, trans):
    """Rutina coaccesibles: estados desde los que se llega a uno marcado (todos los autómatas marcados)."""
    marcados = {x for x in estados if all(x[k] in auts[k][4] for k in range(len(auts)))}
    previos = {}
    for x, _, y in trans:
        previos.setdefault(y, []).append(x)
    co, cola = set(marcados), deque(marcados)
    while cola:
        y = cola.popleft()
        for x in previos.get(y, []):
            if x not in co:
                co.add(x)
                cola.append(x)
    return marcados, co


def tabla_supervisor(auts):
    """Rutina tabla_supervisor: para cada evento controlable, estados de cada autómata en que está habilitado (Γ)."""
    filas = {}
    for e in EC:
        filas[e] = {}
        for nombre, f, alf, _, _ in auts:
            if e in alf:
                filas[e][nombre] = sorted({o for (o, ev) in f if ev == e}, key=lambda s: (len(s), s))
    return filas


def compartidos(auts):
    """Rutina compartidos: autómatas que tienen cada evento en su alfabeto."""
    return {e: [a[0] for a in auts if e in a[2]] for e in M.EVENTOS}


def analizar():
    """Rutina analizar: devuelve un dict con todos los resultados."""
    auts = preparar()
    x0, estados, trans = componer(auts)
    marcados, co = coaccesibles(auts, estados, trans)
    salidas = {x for x, _, _ in trans}
    return {
        "auts": auts, "x0": x0, "n_estados": len(estados), "n_trans": len(trans),
        "deadlock": sorted(estados - salidas), "no_coacc": sorted(estados - co), "n_marcados": len(marcados),
        "tabla": tabla_supervisor(auts), "compartidos": compartidos(auts),
        "max_teorico": eval("*".join(str(len(A["estados"])) for A in M.AUTOMATAS)),
    }


def main():
    r = analizar()
    print("G = " + " || ".join(a[0] for a in r["auts"]))
    print("x0 = (%s)" % ", ".join(r["x0"]))
    print("Estados alcanzables: %d de %d posibles; transiciones: %d; estados marcados: %d"
          % (r["n_estados"], r["max_teorico"], r["n_trans"], r["n_marcados"]))
    print("Deadlock (sin ningún evento posible): %s" % (r["deadlock"] or "ninguno"))
    print("No co-accesibles (bloqueo): %s" % (r["no_coacc"][:5] or "ninguno -> L(G) = prefix-closure de Lm(G): SIN BLOQUEO"))
    print("\nEventos compartidos (comunicación entre dispositivos):")
    for e, a in r["compartidos"].items():
        if len(a) > 1:
            print("  %s  %-20s %s" % (e, M.EVENTOS[e][0], " ".join(a)))
    print("\nTabla del supervisor Φ: estados en que cada orden está habilitada")
    for e, cols in r["tabla"].items():
        print("  %s  %s" % (e, "   ".join("%s∈{%s}" % (k, ",".join(v)) for k, v in cols.items())))


if __name__ == "__main__":
    main()
