# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : buscar_ned2.py
 Propósito: Primer paso con el robot en la LAN de la mesa:
              1) busca el Ned2 en la red y guarda su IP (ultima_ip_ned2.txt)
              2) se conecta y comprueba que el robot tiene Internet
                 haciéndole hablar (say usa Google TTS)
 Uso:
   python buscar_ned2.py              -> busca el robot y prueba la voz
   python buscar_ned2.py --sin-voz    -> solo lo busca
   python buscar_ned2.py --ip 192.168.1.37
   python buscar_ned2.py --olvidar    -> borra la IP guardada y vuelve a buscar
==============================================================================
"""
import argparse

import config
import red_ned2


def main():
    ap = argparse.ArgumentParser(description="Busca el Ned2 en la red y prueba su voz")
    ap.add_argument("--ip", default=None, help="IP del robot (por defecto la de config.py)")
    ap.add_argument("--sin-voz", action="store_true", help="no conectar ni hablar")
    ap.add_argument("--olvidar", action="store_true", help="borra la IP guardada antes de buscar")
    a = ap.parse_args()
    if a.olvidar:
        red_ned2.olvidar_ultima()
        print("IP guardada borrada.")
    try:
        ip = red_ned2.obtener_ip(a.ip)
    except RuntimeError as exc:
        print("\n!! %s" % exc)
        return
    print("\n>>> Ned2 en %s (guardada en %s)" % (ip, config.FICHERO_ULTIMA_IP))
    if ip == red_ned2.IP_CABLE_DIRECTO:
        print("    Ojo: por cable directo el robot NO tiene Internet y no podrá hablar.")
    if a.sin_voz:
        return
    from pyniryo import NiryoRobot
    robot = NiryoRobot(ip)
    try:
        try:
            robot.set_volume(config.VOLUMEN)
        except Exception:  # noqa: BLE001
            pass
        try:
            robot.led_ring_solid([0, 200, 255])
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            print("!! El anillo LED no responde: %s" % msg.splitlines()[-1][:160])
            if "ROS_HOSTNAME" in msg or "non-local host" in msg:
                print("   Pasa al cambiar la red sin reiniciar: APAGAD el robot con el botón, esperad 10 s,")
                print("   encendedlo, esperad a que el anillo se quede fijo y volved a ejecutar buscar_ned2.py.")
                return
            print("   (El anillo lo controla el robot ahora mismo; no importa. Sigo con la prueba de voz.)")
        try:
            robot.say("Hello. I am connected to the internet", 0)
            print(">>> VOZ OK: el robot tiene Internet.")
        except Exception as exc:  # noqa: BLE001
            print("!! El robot no puede hablar: %s" % str(exc).splitlines()[-1][:100])
            print("   Comprobad que la toma de la mesa da Internet (en Niryo Studio, ajustes del robot,")
            print("   debe tener una IP de la red de la mesa, no 169.254.200.200).")
        try:
            robot.led_ring_turn_off()
        except Exception:  # noqa: BLE001
            pass
    finally:
        robot.close_connection()


if __name__ == "__main__":
    main()
