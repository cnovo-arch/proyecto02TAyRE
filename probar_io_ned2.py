# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : probar_io_ned2.py
 Propósito: Prueba de los cables entre el Arduino SUPERVISOR y el Ned2 sin
            Niryo Studio (paso 5 de las pruebas). Con el robot encendido y
            SIN robot_ned2_io.py en marcha:
              l  -> lee DI1, DI2, DI3 y DI5 durante 12 s (escribid T en el
                    Supervisor mientras tanto)
              1 / 2 / 3 -> cambia DO1 / DO2 / DO3 (el Supervisor lo muestra)
              0  -> todas las DO en LOW
              q  -> salir (deja las DO en LOW)
 Uso: python probar_io_ned2.py   (busca el robot en la red; o --ip 192.168.1.37)
==============================================================================
"""
import argparse
import time

import red_ned2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", default=None, help="IP del robot (por defecto la busca)")
    a = ap.parse_args()
    from pyniryo import NiryoRobot, PinID, PinState
    try:
        ip = red_ned2.obtener_ip(a.ip)
    except RuntimeError as exc:
        print("!! %s" % exc)
        return
    print("Conectando con el Ned2 en %s ..." % ip)
    r = NiryoRobot(ip)
    do = {"1": PinID.DO1, "2": PinID.DO2, "3": PinID.DO3}
    estado = {k: False for k in do}

    def poner(k, v):
        r.digital_write(do[k], PinState.HIGH if v else PinState.LOW)
        estado[k] = v

    def leer():
        return {n: ("HIGH" if r.digital_read(p) == PinState.HIGH else "LOW ")
                for n, p in (("DI1", PinID.DI1), ("DI2", PinID.DI2), ("DI3", PinID.DI3), ("DI5", "DI5"))}

    for k in do:
        poner(k, False)
    print("Conectado. Todas las DO en LOW.")
    try:
        while True:
            c = input("\n[l] leer DI 12 s  [1/2/3] cambiar DO1/DO2/DO3  [0] DO a LOW  [q] salir > ").strip().lower()
            if c == "l":
                print("Leyendo 12 s: escribid T en el Monitor Serie del Supervisor ahora.")
                ant, fin = None, time.time() + 12
                while time.time() < fin:
                    v = leer()
                    if v != ant:
                        print("  %5.1f s   %s" % (12 - (fin - time.time()), "   ".join("%s=%s" % kv for kv in v.items())))
                        ant = v
                    time.sleep(0.2)
            elif c in do:
                poner(c, not estado[c])
                print("  DO1=%s  DO2=%s  DO3=%s" % tuple("HIGH" if estado[k] else "LOW" for k in "123"))
            elif c == "0":
                for k in do:
                    poner(k, False)
                print("  DO1, DO2 y DO3 en LOW")
            elif c == "q":
                break
    finally:
        for k in do:
            try:
                poner(k, False)
            except Exception:  # noqa: BLE001
                pass
        r.close_connection()
        print("Desconectado (DO en LOW).")


if __name__ == "__main__":
    main()
