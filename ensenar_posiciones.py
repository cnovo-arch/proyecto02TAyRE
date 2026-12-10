# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : ensenar_posiciones.py
 Propósito: Enseñar (teach-in) al Ned2 los lugares de la celda y guardarlos en
            posiciones.json. El robot se pone en MODO APRENDIZAJE: se mueve el
            brazo con la mano hasta dejar la pinza en el punto de agarre y se
            pulsa Enter.

 QUÉ SE GUARDA (formato nuevo). Para cada lugar:
   "articulaciones": los 6 ángulos (rad) en el punto de agarre/dejada
   "encima"        : los 6 ángulos con la pinza ALTURA_APROXIMACION más arriba
   "pose"          : x, y, z, roll, pitch, yaw (solo informativo)
 El robot se mueve con las ARTICULACIONES, que no dependen de la pinza
 detectada ni de la cinemática inversa: los lugares ya no salen "no
 alcanzables" al día siguiente y no hay que volver a enseñarlos.

 Uso:
   python ensenar_posiciones.py               -> enseña todos los lugares
   python ensenar_posiciones.py PAL2 DESC     -> enseña sólo esos lugares
   python ensenar_posiciones.py --convertir   -> pasa las poses antiguas al formato nuevo
   python ensenar_posiciones.py --comprobar   -> revisa el fichero SIN conectar con el robot
   python ensenar_posiciones.py --probar      -> recorre los lugares (encima y, si queréis, abajo)
   python ensenar_posiciones.py --ip 192.168.1.37

 Consejos:
   - Pinza vertical hacia abajo.
   - El punto es el de AGARRE (altura a la que se cierra la pinza); el robot
     llega por encima y baja en vertical ALTURA_APROXIMACION (6 cm).
   - En los huecos del pallet, enseñad la altura a la que se SUELTA.
==============================================================================
"""
import argparse
import json
import os

import config
from robot_ned2 import (LUGARES as NOMBRES, crear_pose, leer_articulaciones, mover_articulaciones,
                        normalizar)

DESCRIPCION = {
    "ESPERA": "Posición ALTA de espera (~25 cm), fuera del detector de metales",
    "PLAT": "Agarre de la pieza en la PLATAFORMA de alimentación",
    "INSP1": "Dejar/coger sobre el SENSOR 1 (detector de metales, derecha de la caja)",
    "INSP2": "Dejar/coger sobre el SENSOR 2 (control de calidad, izquierda de la caja)",
    "PAL1": "Hueco 1 del PALLET sobre la cinta (el más alejado del robot)",
    "PAL2": "Hueco 2 del PALLET",
    "PAL3": "Hueco 3 del PALLET (junto al robot)",
    "DESC": "ENCIMA del cubo de descarte (se suelta desde ahí)",
}
# Límites articulares del Ned2 (rad), solo para avisar
LIMITES = [(-2.949, 2.949), (-2.09, 0.61), (-1.34, 1.57), (-2.089, 2.089), (-1.919, 1.922), (-2.53, 2.53)]
SALTO_MAXIMO = 0.9      # rad: si "encima" se aleja más de esto del agarre, la muñeca daría la vuelta


def cargar():
    """Rutina cargar: lee posiciones.json si existe (dict lugar -> valor tal cual)."""
    if os.path.exists(config.FICHERO_POSICIONES):
        with open(config.FICHERO_POSICIONES, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def guardar(datos):
    """Rutina guardar: escribe posiciones.json (una línea por lugar)."""
    datos["_nota"] = ("articulaciones y encima en rad (es lo que usa el robot); pose = x,y,z (m), roll,pitch,yaw (rad), "
                      "solo informativa. Enseñar: python ensenar_posiciones.py   Revisar: --comprobar")
    orden = ["_nota"] + [k for k in NOMBRES if k in datos] + [k for k in datos if k not in NOMBRES and k != "_nota"]
    lineas = ["{"]
    for i, k in enumerate(orden):
        lineas.append('  "%s": %s%s' % (k, json.dumps(datos[k], ensure_ascii=False), "," if i < len(orden) - 1 else ""))
    with open(config.FICHERO_POSICIONES, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lineas + ["}"]) + "\n")
    print("  Guardado en %s" % config.FICHERO_POSICIONES)


def salto(a, b):
    """Rutina salto: mayor diferencia entre dos juegos de articulaciones (rad)."""
    return max(abs(x - y) for x, y in zip(a, b))


def calcular_encima(robot, pose, agarre):
    """
    --------------------------------------------------------------------------
    Rutina   : calcular_encima
    Propósito: Articulaciones con la pinza ALTURA_APROXIMACION más arriba que
               'pose', calculadas por el propio Ned2 (cinemática inversa) en el
               momento de enseñar, con el brazo justo ahí.
    Salidas  : lista de 6 ángulos, o None si no se puede o si la solución
               obliga a girar la muñeca (salto > SALTO_MAXIMO)
    --------------------------------------------------------------------------
    """
    x, y, z, r, p, w = pose
    try:
        sol = robot.inverse_kinematics(crear_pose([x, y, z + config.ALTURA_APROXIMACION, r, p, w]))
        sol = [round(float(a), 4) for a in sol]
    except Exception:  # noqa: BLE001
        return None
    return sol if salto(sol, agarre) <= SALTO_MAXIMO else None


def pose_lista(p):
    """Rutina pose_lista: PoseObject -> [x, y, z, roll, pitch, yaw] redondeada."""
    return [round(v, 4) for v in (p.x, p.y, p.z, p.roll, p.pitch, p.yaw)]


def preparar(robot):
    """Rutina preparar: calibra (si hace falta) y detecta la pinza, como hace la celda al arrancar."""
    robot.calibrate_auto()
    robot.update_tool()


def ensenar(robot, nombres):
    """
    --------------------------------------------------------------------------
    Rutina   : ensenar
    Propósito: Para cada lugar pide colocar el brazo a mano y guarda sus
               articulaciones, las de encima y la pose.
    --------------------------------------------------------------------------
    """
    datos = cargar()
    preparar(robot)
    robot.set_learning_mode(True)
    for nombre in NOMBRES:
        if nombres and nombre not in nombres:
            continue
        input("\n[%s] %s\n  Mueve el brazo a mano y pulsa Enter..." % (nombre, DESCRIPCION[nombre]))
        art = leer_articulaciones(robot)
        pose = pose_lista(robot.get_pose())
        entrada = {"articulaciones": art}
        if nombre != "ESPERA":
            encima = calcular_encima(robot, pose, art)
            if encima is None:
                input("  No he podido calcular el punto de encima. SUBE la pinza unos %d cm en vertical, "
                      "sin girarla, y pulsa Enter..." % round(config.ALTURA_APROXIMACION * 100))
                encima = leer_articulaciones(robot)
            entrada["encima"] = encima
        entrada["pose"] = pose
        datos[nombre] = entrada
        print("  %s articulaciones = %s" % (nombre, art))
        guardar(datos)
    robot.set_learning_mode(False)
    print("\nListo. Revisadlo con: python ensenar_posiciones.py --probar")


def convertir(robot):
    """
    --------------------------------------------------------------------------
    Rutina   : convertir
    Propósito: Pasa los lugares que solo tienen la pose antigua al formato
               nuevo, pidiendo al Ned2 la cinemática inversa. Los que no se
               puedan convertir hay que enseñarlos otra vez.
    --------------------------------------------------------------------------
    """
    datos = cargar()
    preparar(robot)
    pendientes = []
    for nombre in NOMBRES:
        if nombre not in datos:
            pendientes.append(nombre)
            continue
        d = normalizar(datos[nombre])
        if "articulaciones" in d and ("encima" in d or nombre == "ESPERA"):
            print("  %-6s ya está en el formato nuevo" % nombre)
            continue
        try:
            art = [round(float(a), 4) for a in robot.inverse_kinematics(crear_pose(d["pose"]))]
        except Exception as exc:  # noqa: BLE001
            print("  %-6s NO se puede convertir (%s)" % (nombre, str(exc).splitlines()[-1][:70]))
            pendientes.append(nombre)
            continue
        entrada = {"articulaciones": art}
        if nombre != "ESPERA":
            encima = calcular_encima(robot, d["pose"], art)
            if encima is None:
                print("  %-6s sin punto de encima: enseñadlo otra vez" % nombre)
                pendientes.append(nombre)
                continue
            entrada["encima"] = encima
        entrada["pose"] = d["pose"]
        datos[nombre] = entrada
        print("  %-6s convertido" % nombre)
    guardar(datos)
    if pendientes:
        print("\nEnseñad estos lugares: python ensenar_posiciones.py %s" % " ".join(pendientes))
    else:
        print("\nTodos los lugares convertidos. Probadlos con --probar.")


def comprobar():
    """
    --------------------------------------------------------------------------
    Rutina   : comprobar
    Propósito: Revisa posiciones.json SIN conectar con el robot: que estén
               todos los lugares en el formato nuevo y dentro de los límites
               articulares del Ned2.
    Salidas  : lista de lugares que hay que enseñar otra vez
    --------------------------------------------------------------------------
    """
    datos = cargar()
    malos, antiguos = [], []
    for nombre in NOMBRES:
        if nombre not in datos:
            print("  %-6s FALTA" % nombre)
            malos.append(nombre)
            continue
        d = normalizar(datos[nombre])
        if "articulaciones" not in d or (nombre != "ESPERA" and "encima" not in d):
            print("  %-6s formato antiguo (solo pose)" % nombre)
            malos.append(nombre)
            antiguos.append(nombre)
            continue
        avisos = ["J%d fuera de límites" % (i + 1) for j in (d["articulaciones"], d.get("encima", d["articulaciones"]))
                  for i, (a, (lo, hi)) in enumerate(zip(j, LIMITES)) if not lo <= a <= hi]
        if "encima" in d and salto(d["encima"], d["articulaciones"]) > SALTO_MAXIMO:
            avisos.append("encima muy distinto del agarre")
        print("  %-6s %s" % (nombre, "OK" if not avisos else "REVISAR: " + ", ".join(sorted(set(avisos)))))
        if avisos:
            malos.append(nombre)
    if not malos:
        print("\nResumen: todos los lugares OK")
    elif antiguos:
        print("\nResumen: %d lugares en el formato antiguo. Con el robot encendido: python ensenar_posiciones.py "
              "--convertir\n         (los que no pueda convertir, enseñadlos: python ensenar_posiciones.py %s)"
              % (len(antiguos), " ".join(malos)))
    else:
        print("\nResumen: enseñad otra vez: " + " ".join(malos))
    return malos


def probar(robot):
    """
    --------------------------------------------------------------------------
    Rutina   : probar
    Propósito: Recorre los lugares como lo hará la celda: va ENCIMA de cada
               uno y, si se pide, baja al punto y vuelve a subir. Si un
               movimiento falla, lo indica y sigue con el siguiente.
    --------------------------------------------------------------------------
    """
    datos = cargar()
    preparar(robot)
    robot.set_learning_mode(False)
    robot.set_arm_max_velocity(40)
    malos = []
    for nombre in NOMBRES:
        if nombre not in datos:
            continue
        d = normalizar(datos[nombre])
        if "articulaciones" not in d:
            print("\n[%s] formato antiguo: ejecutad antes --convertir" % nombre)
            malos.append(nombre)
            continue
        input("\n[%s] Enter para ir %s..." % (nombre, "a ESPERA" if nombre == "ESPERA" else "ENCIMA"))
        try:
            mover_articulaciones(robot, d.get("encima", d["articulaciones"]))
            if "encima" in d and input("  b + Enter = bajar al punto y subir; Enter = seguir > ").strip().lower() == "b":
                mover_articulaciones(robot, d["articulaciones"])
                mover_articulaciones(robot, d["encima"])
        except Exception as exc:  # noqa: BLE001
            print("    MOVIMIENTO FALLIDO: %s" % str(exc).splitlines()[-1][:120])
            malos.append(nombre)
    if "ESPERA" in datos and "articulaciones" in normalizar(datos["ESPERA"]):
        try:
            mover_articulaciones(robot, normalizar(datos["ESPERA"])["articulaciones"])
        except Exception:  # noqa: BLE001
            pass
    print("\nResumen: %s" % ("todos los lugares OK" if not malos else "revisad " + " ".join(malos)))


def main():
    """Rutina main: conecta con el Ned2 (si hace falta) y ejecuta la opción elegida."""
    ap = argparse.ArgumentParser()
    ap.add_argument("lugares", nargs="*", help="lugares a enseñar (por defecto todos)")
    ap.add_argument("--convertir", action="store_true", help="pasa las poses antiguas a articulaciones")
    ap.add_argument("--comprobar", action="store_true", help="revisa posiciones.json sin conectar con el robot")
    ap.add_argument("--probar", action="store_true", help="recorre los lugares con el robot")
    ap.add_argument("--ip", default=None, help="IP del robot (por defecto la de config.py: auto)")
    a = ap.parse_args()
    if a.comprobar:
        comprobar()
        return
    import red_ned2
    from pyniryo import NiryoRobot
    try:
        ip = red_ned2.obtener_ip(a.ip)
    except RuntimeError as exc:
        print("!! %s" % exc)
        return
    print("Conectando con el Ned2 en %s ..." % ip)
    robot = NiryoRobot(ip)
    try:
        if a.convertir:
            convertir(robot)
        elif a.probar:
            probar(robot)
        else:
            ensenar(robot, [l.upper() for l in a.lugares])
    finally:
        robot.close_connection()


if __name__ == "__main__":
    main()
