# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : consola_serie.py
 Propósito: Probar cada Arduino POR SEPARADO desde el PC, escribiendo los
            mismos mensajes que usa la celda (una línea por mensaje).

 Uso      : python consola_serie.py                 (lista los puertos)
            python consola_serie.py COM4            (abre ese puerto)

 Arduino 1 (inspeccion.ino):
     ?        -> ID,INSPECCION,<INSP1>/<INSP2>
     q        -> pieza en INSP1: a los 7 s responde y (sin metal) o z (con metal)
     r        -> pieza retirada de INSP1
     a        -> pieza en INSP2: a los 3 s responde k (calidad OK) o v (NOK)
     g        -> pieza retirada de INSP2
     PROB,0   -> sin fallos de calidad (PROB,100: siempre falla)   s -> rearme
 Arduino 2 (panel.ino):
     ?             -> ID,PANEL,<modo>
     LUZ,MARCHA    -> verde  (OFF ESPERA MARCHA PALLET PARO FALLO)
     PITIDO        -> pitido corto
     Pulsad START/STOP/PALLET y poned una pieza en la plataforma: llegan s, x, c, d,1
 salir -> terminar
==============================================================================
"""
import sys

from enlace_serie import EnlaceSerie


def main():
    """Rutina main: abre el puerto indicado y envía lo que se teclea."""
    if len(sys.argv) < 2:
        from serial.tools import list_ports
        print("Puertos disponibles:")
        for p in list_ports.comports():
            print("  %s  %s" % (p.device, p.description))
        print("Uso: python consola_serie.py <PUERTO>")
        return
    enlace = EnlaceSerie(sys.argv[1], "ARDUINO",
                         al_recibir=lambda m: print("  << %s" % ",".join([m.codigo] + m.datos)))
    enlace.abrir()
    print(__doc__.split("Arduino 1")[1].split("=====")[0].replace("(inspeccion.ino):", "Arduino 1 (inspeccion.ino):", 1))
    try:
        while True:
            linea = input("> ").strip()
            if linea == "salir":
                break
            if linea:
                partes = linea.split(",")
                enlace.enviar(partes[0], *partes[1:])
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        enlace.cerrar()


if __name__ == "__main__":
    main()
