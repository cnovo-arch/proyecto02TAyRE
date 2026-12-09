# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : ensenar_posiciones.py
 Propósito: Enseñar (teach-in) al Ned2 las poses de cada lugar de la celda y
            guardarlas en posiciones.json. El robot se pone en MODO
            APRENDIZAJE: se mueve el brazo con la mano hasta dejar la pinza
            en la posición de agarre del producto y se pulsa Enter.

 Uso:
   python ensenar_posiciones.py               -> enseña todos los lugares
   python ensenar_posiciones.py PAL2 DESC     -> enseña sólo esos lugares
   python ensenar_posiciones.py --probar      -> recorre las poses guardadas
   python ensenar_posiciones.py --comprobar   -> solo dice cuáles son alcanzables
   python ensenar_posiciones.py --ip 10.10.10.10

 Consejos:
   - Pinza vertical hacia abajo (pitch ~ 1.57 rad).
   - La pose es la de AGARRE (altura a la que se cierra la pinza), el robot
     sube y baja solo unos centímetros por encima al hacer pick/place.
   - En los huecos del pallet, enseñad la altura a la que se SUELTA.
   - Comprobad con el plano del layout: las x, y que imprime deben coincidir
     con la tabla de cotas (±1 cm). Si X sale negativa hacia el operador,
     el robot está girado 180°.
==============================================================================
"""
import argparse
import json
import os

import config

LUGARES = [
    ("ESPERA", "Pose ALTA de espera (~25 cm), fuera del detector de metales"),
    ("PLAT", "Agarre de la pieza en la PLATAFORMA de alimentación"),
    ("INSP1", "Dejar/coger sobre el SENSOR 1 (detector de metales, derecha de la caja)"),
    ("INSP2", "Dejar/coger sobre el SENSOR 2 (control de calidad, izquierda de la caja)"),
    ("PAL1", "Hueco 1 del PALLET sobre la cinta (el más alejado del robot)"),
    ("PAL2", "Hueco 2 del PALLET"),
    ("PAL3", "Hueco 3 del PALLET (junto al robot)"),
    ("DESC", "ENCIMA del cubo de descarte (se suelta desde ahí)"),
]


def cargar():
    """Rutina cargar: lee posiciones.json si existe."""
    if os.path.exists(config.FICHERO_POSICIONES):
        with open(config.FICHERO_POSICIONES, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def guardar(datos):
    """Rutina guardar: escribe posiciones.json (una línea por lugar)."""
    lineas = ["{"]
    items = list(datos.items())
    for i, (k, v) in enumerate(items):
        valor = json.dumps(v, ensure_ascii=False) if k.startswith("_") else "[%s]" % ", ".join("%g" % x for x in v)
        lineas.append('  "%s": %s%s' % (k, valor, "," if i < len(items) - 1 else ""))
    with open(config.FICHERO_POSICIONES, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lineas + ["}"]) + "\n")
    print("Guardado en %s" % config.FICHERO_POSICIONES)


def ensenar(robot, nombres):
    """
    --------------------------------------------------------------------------
    Rutina   : ensenar
    Propósito: Para cada lugar pide colocar el brazo a mano y guarda la pose.
    Entradas : robot (NiryoRobot conectado), nombres (lista de lugares).
    --------------------------------------------------------------------------
    """
    datos = cargar()
    robot.set_learning_mode(True)
    for nombre, desc in LUGARES:
        if nombres and nombre not in nombres:
            continue
        input("\n[%s] %s\n  Mueve el brazo a mano y pulsa Enter..." % (nombre, desc))
        p = robot.get_pose()
        datos[nombre] = [round(v, 4) for v in (p.x, p.y, p.z, p.roll, p.pitch, p.yaw)]
        print("  %s = %s" % (nombre, datos[nombre]))
        guardar(datos)
    robot.set_learning_mode(False)


def alcanzable(robot, pose):
    """
    --------------------------------------------------------------------------
    Rutina   : alcanzable
    Propósito: Pregunta al Ned2 (cinemática inversa) si puede llegar a la
               pose SIN moverse. Devuelve (True, "") o (False, motivo).
    --------------------------------------------------------------------------
    """
    try:
        robot.inverse_kinematics(pose)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc).splitlines()[-1][:120]


def probar(robot, solo_comprobar=False):
    """
    --------------------------------------------------------------------------
    Rutina   : probar
    Propósito: Para cada lugar comprueba si la pose y la pose 5 cm por encima
               son alcanzables. Si lo son (y no es solo_comprobar), mueve el
               robot 5 cm por ENCIMA. Si un movimiento falla, lo indica y
               sigue con el siguiente lugar en vez de abortar.
    --------------------------------------------------------------------------
    """
    from robot_ned2 import crear_pose
    datos = cargar()
    robot.calibrate_auto()
    robot.set_learning_mode(False)
    robot.set_arm_max_velocity(40)
    malos = []
    for nombre, _ in LUGARES:
        if nombre not in datos:
            print("  falta %s" % nombre)
            malos.append(nombre)
            continue
        x, y, z, r, p, w = datos[nombre]
        ok_pose, motivo = alcanzable(robot, crear_pose([x, y, z, r, p, w]))
        encima = crear_pose([x, y, z + 0.05, r, p, w])
        ok_encima, motivo2 = alcanzable(robot, encima)
        print("\n[%s] pose: %s | 5 cm encima: %s" % (nombre, "OK" if ok_pose else "NO ALCANZABLE",
                                                     "OK" if ok_encima else "NO ALCANZABLE"))
        if not (ok_pose and ok_encima):
            print("   ", motivo or motivo2)
            print("    -> volved a enseñarla: python ensenar_posiciones.py %s" % nombre)
            malos.append(nombre)
            continue
        if solo_comprobar:
            continue
        input("Enter para ir encima de %s..." % nombre)
        try:
            (robot.move if hasattr(robot, "move") else robot.move_pose)(encima)
        except Exception as exc:  # noqa: BLE001
            print("    MOVIMIENTO FALLIDO: %s" % str(exc).splitlines()[-1][:120])
            malos.append(nombre)
    if "ESPERA" in datos and "ESPERA" not in malos and not solo_comprobar:
        try:
            (robot.move if hasattr(robot, "move") else robot.move_pose)(crear_pose(datos["ESPERA"]))
        except Exception:  # noqa: BLE001
            pass
    print("\nResumen: %s" % ("todas las poses OK" if not malos else "repetid " + " ".join(malos)))


def main():
    """Rutina main: conecta con el Ned2 y ejecuta la opción elegida."""
    ap = argparse.ArgumentParser()
    ap.add_argument("lugares", nargs="*", help="lugares a enseñar (por defecto todos)")
    ap.add_argument("--probar", action="store_true", help="comprueba y recorre las poses (5 cm encima)")
    ap.add_argument("--comprobar", action="store_true", help="solo comprueba si son alcanzables, sin mover")
    ap.add_argument("--ip", default=config.NED2_IP)
    a = ap.parse_args()
    from pyniryo import NiryoRobot
    robot = NiryoRobot(a.ip)
    try:
        if a.probar or a.comprobar:
            probar(robot, solo_comprobar=a.comprobar)
        else:
            ensenar(robot, [l.upper() for l in a.lugares])
    finally:
        robot.close_connection()


if __name__ == "__main__":
    main()
