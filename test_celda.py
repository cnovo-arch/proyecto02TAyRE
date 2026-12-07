# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : test_celda.py
 Propósito: Pruebas automáticas SIN hardware de la celda completa (layout v2):
   A) 3 piezas: OK, CON METAL (INSP1 -> descarte), OK
   B) 1 pieza con fallo ALEATORIO de calidad (INSP2 -> descarte)
   C) 1 OK -> pallet 1 lleno -> la cinta lo saca -> 1 pieza OK espera en
      ESPERA_PALLET hasta que el operador pone otro pallet y pulsa PALLET
   D) 2 OK más -> pallet 2 lleno -> OBJETIVO CUMPLIDO -> pallet nuevo
      STOP en C2 -> todos los autómatas en estado marcado y las trazas de
      cada proceso son ACEPTADAS por los DFA de JFLAP (jflap/)
   E) STOP a mitad de ciclo -> termina el ciclo y para
   F) fallo del robot al coger de la plataforma -> FALLO -> rearme -> sigue
   G) pérdida del enlace con el robot -> FALLO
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

def esperar(cond, desc, t=12.0):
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
    mundo, nodo, panel, insp = montar_simulacion(celda, puerto, log=log.append, t_mov=0.03, t_cal=0.05,
                                                 t_insp=0.12, semilla=7)
    insp.t_cal = 0.06
    celda.nodos.update(INSPECCION=insp, PANEL=panel,
                       ROBOT=EnlaceRobot("127.0.0.1", puerto, celda.recibir_de("ROBOT"),
                                         celda.robot_desconectado, log=log.append))
    for e in celda.nodos.values():
        e.abrir()
    threading.Thread(target=celda.bucle, daemon=True).start()
    C = lambda: celda.G["coordinador"].estado          # noqa: E731
    Pal = lambda: celda.G["pallet"].estado             # noqa: E731
    ocioso = lambda: C() == "C2" and celda.G["robot"].estado == "R2" and celda.cola.empty() and not mundo.bandeja  # noqa: E731

    panel.pulsar("s")
    esperar(ocioso, "celda en marcha")
    assert panel.luz == "MARCHA"

    # A) OK, con metal, OK
    for metal in (False, True, False):
        panel.cargar(metal)
    esperar(lambda: celda.empacados == 2 and celda.descartados == 1 and ocioso(), "fase A")
    assert celda.desc_ferroso == 1 and mundo.descarte[0]["ferroso"] and set(mundo.pallet) == {"PAL1", "PAL2"}
    assert panel.pitidos == 1

    # B) fallo aleatorio de calidad
    insp.prob = 100
    panel.cargar(False)
    esperar(lambda: celda.descartados == 2 and ocioso(), "fase B")
    insp.prob = 0
    assert celda.desc_calidad == 1 and not mundo.descarte[1]["ferroso"]

    # C) se llena el pallet 1, la cinta lo saca y una pieza espera al pallet nuevo
    panel.cargar(False)
    esperar(lambda: Pal() in ("P3", "P4") and len(mundo.pallets_retirados) == 1, "pallet 1 lleno y en la cinta")
    assert panel.luz == "PALLET"
    esperar(lambda: Pal() == "P4" and not mundo.motor, "pallet 1 evacuado")
    panel.cargar(False)
    esperar(lambda: C() == "C8", "pieza conforme esperando pallet")
    panel.pulsar("c")
    esperar(lambda: celda.empacados == 4 and ocioso(), "pallet nuevo y pieza colocada")
    assert panel.luz == "MARCHA" and mundo.pallet.keys() == {"PAL1"}

    # D) pallet 2 -> objetivo
    for _ in range(2):
        panel.cargar(False)
    esperar(lambda: Pal() == "P4", "pallet 2 evacuado")
    assert celda.pallets == 2 and celda.G["lotes"].estado == "L2"
    assert any("OBJETIVO CUMPLIDO" in m for m in log)
    panel.pulsar("c")
    esperar(lambda: ocioso() and Pal() == "P0", "pallet 3 colocado")
    panel.pulsar("x")
    esperar(lambda: C() == "C11", "STOP en C2")
    assert not celda.ignorados, celda.ignorados
    for A in JF.AUTOMATAS:
        n = A["clave"].split("_", 1)[1]
        cad = "".join(celda.trazas[n])
        assert cad == JF.proyectar("".join(celda.traza), A), n      # composición síncrona sin ignorados
        ok, x, _ = JF.acepta(A, cad)
        assert ok, "JFLAP rechazaría la traza de %s (acaba en %s): %s" % (n, x, cad)
    trazas_ok = {n: "".join(t) for n, t in celda.trazas.items()}

    # E) STOP a mitad de ciclo
    panel.pulsar("s")
    esperar(ocioso, "reanudar")
    panel.cargar(False)
    esperar(lambda: C() in ("C4", "C6", "C7"), "ciclo en curso")
    panel.pulsar("x")
    esperar(lambda: C() == "C11", "parada a fin de ciclo")
    assert celda.empacados == 7 and panel.luz == "PARO"

    # F) fallo del robot al coger de la plataforma y rearme
    panel.pulsar("s")
    esperar(ocioso, "reanudar 2")
    nodo.driver.fallar_en = "PLAT"
    panel.cargar(False)
    esperar(lambda: C() == "C12", "fallo del robot")
    assert panel.luz == "FALLO" and celda.G["robot"].estado == "R12"
    nodo.driver.fallar_en = None
    panel.pulsar("s")                                    # rearme: la pieza sigue en la plataforma
    esperar(lambda: celda.empacados == 8 and ocioso(), "recuperación tras el fallo")

    # G) pérdida del enlace con el robot
    celda.nodos["ROBOT"].cerrar()
    esperar(lambda: C() == "C12", "fallo por enlace")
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
        print("  %-19s %s" % (n, t))
    print("\nTODAS LAS PRUEBAS SUPERADAS")
