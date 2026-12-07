# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : test_celda.py
 Propósito: Pruebas automáticas SIN hardware de la celda completa (v3,
            inspección en PARALELO en INSP1 e INSP2):
   A) 1 pieza y ninguna más: el robot NO espera al sensor IR; en cuanto
      INSP1 tiene resultado, la lleva al pallet
   B) 2 piezas seguidas (OK, METAL): mientras INSP1 mide, la 2ª va a INSP2;
      INSP1 -> pallet, INSP2 -> cubo (metal)
   C) 2 piezas (METAL, OK) con UN solo detector: INSP2 espera a que se
      lleven la pieza con metal de INSP1 y después mide; se llena el pallet 1
   D) fallo ALEATORIO de calidad -> cubo
   E) sin pallet: dos piezas válidas esperan en INSP1 e INSP2 hasta que el
      operador pone el pallet y pulsa PALLET
   F) pallet 2 lleno -> OBJETIVO CUMPLIDO -> STOP; todas las trazas son
      ACEPTADAS por los DFA de JFLAP (jflap/) y no se ignora ningún evento
   G) STOP con el robot moviéndose: acaba el movimiento y no da más órdenes
   H) fallo del robot al coger de la plataforma -> FALLO -> rearme -> sigue
   I) pérdida del enlace con el robot -> FALLO
 Se ejecuta dos veces: sensor de la plataforma en el Arduino PANEL y en el Ned2.
 Uso: python test_celda.py
==============================================================================
"""
import os
import sys
import threading
import time

import config
from enlace_serie import EnlaceRobot
from supervisor import Celda, montar_simulacion

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "jflap"))
import automatas_celda as JF   # noqa: E402


def esperar(cond, desc, t=15.0):
    fin = time.time() + t
    while time.time() < fin:
        if cond():
            return
        time.sleep(0.01)
    raise AssertionError("Timeout esperando: %s" % desc)


def escenario(sensor_en, puerto):
    config.SENSOR_PLATAFORMA_EN = sensor_en
    config.PROB_FALLO_CALIDAD = 0
    log = []
    celda = Celda(log=log.append)
    celda.t_evacuar = 0.3
    mundo, nodo, panel, insp = montar_simulacion(celda, puerto, log=log.append, t_mov=0.04, t_cal=0.05,
                                                 t_insp=0.2, semilla=7)
    mundo.t_reponer = 0.02
    celda.nodos.update(INSPECCION=insp, PANEL=panel,
                       ROBOT=EnlaceRobot("127.0.0.1", puerto, celda.recibir_de("ROBOT"),
                                         celda.robot_desconectado, log=log.append))
    for e in celda.nodos.values():
        e.abrir()
    threading.Thread(target=celda.bucle, daemon=True).start()
    G = lambda n: celda.G[n].estado                    # noqa: E731
    traza = lambda: "".join(celda.traza)               # noqa: E731
    ocioso = lambda: (G("coordinador") == "C2" and G("robot") == "R2" and G("inspeccion1") == "I0"   # noqa: E731
                      and G("inspeccion2") == "Q0" and G("alimentador") == "A0" and celda.cola.empty()
                      and not mundo.bandeja and mundo.plat is None)

    panel.pulsar("s")
    esperar(lambda: ocioso() and panel.luz == "MARCHA", "celda en marcha")

    # A) una sola pieza: no se espera a otra
    panel.cargar(False)
    esperar(lambda: celda.empacados == 1 and ocioso(), "fase A")
    assert "".join(celda.trazas["robot"]).endswith("mpqjt"), celda.trazas["robot"]

    # B) dos piezas: la 2ª entra en INSP2 mientras INSP1 mide
    n0 = len(traza())
    panel.cargar(False)
    panel.cargar(True)
    esperar(lambda: celda.empacados == 2 and celda.descartados == 1 and ocioso(), "fase B")
    tb = traza()[n0:]
    assert tb.index("n") < tb.index("y"), "INSP2 no se cargó mientras INSP1 medía: " + tb
    esperar(lambda: celda.desc_ferroso == 1 and mundo.descarte[-1]["ferroso"], "descarte por metal")
    esperar(lambda: panel.pitidos == 1, "pitido de rechazo")

    # C) METAL en INSP1 y OK en INSP2 con un solo detector: INSP2 espera y mide limpio
    n0 = len(traza())
    panel.cargar(True)
    panel.cargar(False)
    esperar(lambda: celda.descartados == 2 and celda.empacados == 3, "fase C")
    tc = traza()[n0:]
    assert tc.index("u") < tc.index("k"), "INSP2 dio resultado con la pieza con metal aún en INSP1: " + tc
    esperar(lambda: G("pallet") == "P4" and not mundo.motor and len(mundo.pallets_retirados) == 1, "pallet 1 evacuado")
    esperar(lambda: celda.desc_ferroso == 2, "segundo descarte por metal")

    # D) fallo aleatorio de calidad (sin pallet en la cinta, va al cubo igualmente)
    insp.prob = 100
    panel.cargar(False)
    esperar(lambda: celda.descartados == 3 and G("robot") == "R2" and G("inspeccion1") == "I0", "fase D")
    insp.prob = 0
    esperar(lambda: celda.desc_calidad == 1 and not mundo.descarte[-1]["ferroso"], "descarte por calidad")

    # E) sin pallet: las dos válidas esperan en INSP1 e INSP2
    panel.cargar(False)
    panel.cargar(False)
    esperar(lambda: G("inspeccion1") == "I3" and G("inspeccion2") == "Q3" and panel.luz == "PALLET",
            "dos piezas válidas esperando pallet")
    assert celda.empacados == 3
    panel.pulsar("c")
    esperar(lambda: celda.empacados == 5 and ocioso() and panel.luz == "MARCHA", "pallet nuevo y piezas colocadas")
    assert set(mundo.pallet) == {"PAL1", "PAL2"}

    # F) pallet 2 -> objetivo -> STOP y comprobación JFLAP
    panel.cargar(False)
    esperar(lambda: G("pallet") == "P4" and celda.pallets == 2 and G("lotes") == "L2"
            and any("OBJETIVO CUMPLIDO" in m for m in log), "pallet 2 evacuado y objetivo cumplido")
    panel.pulsar("c")
    esperar(lambda: ocioso() and G("pallet") == "P0", "pallet 3 colocado")
    panel.pulsar("x")
    esperar(lambda: G("coordinador") == "C3" and panel.luz == "PARO", "STOP")
    assert not celda.ignorados, celda.ignorados
    for A in JF.AUTOMATAS:
        n = A["clave"].split("_", 1)[1]
        cad = "".join(celda.trazas[n])
        assert cad == JF.proyectar(traza(), A), n                 # composición síncrona sin ignorados
        ok, x, _ = JF.acepta(A, cad)
        assert ok, "JFLAP rechazaría la traza de %s (acaba en %s): %s" % (n, x, cad)
    trazas_ok = {n: "".join(t) for n, t in celda.trazas.items()}

    # G) STOP con el robot en movimiento: termina y no da más órdenes
    panel.pulsar("s")
    esperar(ocioso, "reanudar")
    panel.cargar(False)
    esperar(lambda: G("robot") in ("R3", "R4"), "robot llevando la pieza a INSP1")
    panel.pulsar("x")
    esperar(lambda: G("inspeccion1") == "I3" and G("robot") == "R2", "pieza medida con la celda parada")
    time.sleep(0.2)
    assert G("coordinador") == "C3" and G("robot") == "R2" and celda.empacados == 6
    panel.pulsar("s")
    esperar(lambda: celda.empacados == 7 and ocioso(), "reanudar tras STOP")

    # H) fallo del robot al coger de la plataforma y rearme
    nodo.driver.fallar_en = "PLAT"
    panel.cargar(False)
    esperar(lambda: G("coordinador") == "C4" and panel.luz == "FALLO" and G("robot") == "R11", "fallo del robot")
    nodo.driver.fallar_en = None
    panel.pulsar("s")                                    # rearme: la pieza sigue en la plataforma
    esperar(lambda: celda.empacados == 8 and ocioso(), "recuperación tras el fallo")

    # I) pérdida del enlace con el robot
    celda.nodos["ROBOT"].cerrar()
    esperar(lambda: G("coordinador") == "C4", "fallo por enlace")
    celda.terminar()
    nodo.detener.set()
    return celda, trazas_ok, mundo


if __name__ == "__main__":
    for i, sensor in enumerate(("ARDUINO", "NED2")):
        celda, trazas, mundo = escenario(sensor, 5201 + i)
        print("OK sensor de la plataforma en %-7s: empacadas=%d descartadas=%d (metal %d, calidad %d) pallets=%d"
              % (sensor, celda.empacados, celda.descartados, celda.desc_ferroso, celda.desc_calidad, celda.pallets))
    print("\nTrazas de la producción de 2 pallets (aceptadas por los DFA de jflap/*.jff):")
    for n, t in trazas.items():
        print("  %-12s %s" % (n, t))
    print("\nTODAS LAS PRUEBAS SUPERADAS")
