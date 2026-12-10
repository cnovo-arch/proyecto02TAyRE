# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : test_red_y_posiciones.py
 Propósito: Prueba SIN robot de red_ned2.py y ensenar_posiciones.py:
              - encuentra un "robot" (servidor en el puerto) por IP fija,
                por la IP guardada y explorando una red
              - con varios robots pregunta cuál es el vuestro
              - ensenar guarda articulaciones + encima + pose
              - si la cinemática inversa falla, pide subir la pinza a mano
              - convertir pasa el formato antiguo al nuevo
              - comprobar no necesita el robot
 Uso: python test_red_y_posiciones.py
==============================================================================
"""
import builtins
import json
import os
import socket
import tempfile

import config
import ensenar_posiciones as EP
import red_ned2


class Servidor:
    """Un puerto abierto en 127.0.0.1 que hace de servidor pyniryo."""

    def __enter__(self):
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(50)
        config.NED2_PUERTO = self.s.getsockname()[1]
        return self

    def __exit__(self, *a):
        self.s.close()


class Pose:
    def __init__(self, v):
        self.x, self.y, self.z, self.roll, self.pitch, self.yaw = v


class NiryoFalso:
    """Brazo en modo aprendizaje: cada Enter lo 'mueve' a la siguiente posición."""

    def __init__(self, ik_falla=False):
        self.i = 0
        self.ik_falla = ik_falla
        self.calibrado = self.herramienta = False

    def calibrate_auto(self): self.calibrado = True
    def update_tool(self): self.herramienta = True
    def set_learning_mode(self, v): pass

    def get_joints(self):
        return [0.1 * self.i, -0.3, 0.2, 0.0, -1.4, 0.0]

    def get_pose(self):
        return Pose([0.2, 0.01 * self.i, 0.08, 0.0, 1.57, 0.0])

    def inverse_kinematics(self, pose):
        if self.ik_falla:
            raise RuntimeError("Command INVERSE_KINEMATICS KO")
        return [0.1 * self.i, -0.2, 0.1, 0.0, -1.4, 0.0] if pose.z > 0.1 else [0.1 * self.i, -0.3, 0.2, 0.0, -1.4, 0.0]


def con_entradas(robot):
    """Sustituye input(): cada Enter 'mueve' el brazo (robot.i += 1)."""
    def entrada(msg=""):
        if "Mueve el brazo" in msg:
            robot.i += 1
        if "SUBE la pinza" in msg:
            robot.ik_falla_subido = True
        return ""
    return entrada


def main():
    # ---------------------------------------------------------------- red
    with tempfile.TemporaryDirectory() as tmp, Servidor():
        os.chdir(tmp)
        assert red_ned2.responde("127.0.0.1")
        assert red_ned2.obtener_ip("127.0.0.1") == "127.0.0.1"
        assert red_ned2.leer_ultima() == "127.0.0.1", "guarda la IP usada"
        config.NED2_IP = "auto"
        assert red_ned2.obtener_ip(None, log=lambda *a: None) == "127.0.0.1", "auto usa la IP guardada"
        red_ned2.olvidar_ultima()
        import ipaddress
        assert red_ned2.explorar([ipaddress.ip_network("127.0.0.0/29")]) == ["127.0.0.1"]
        assert red_ned2.elegir(["10.0.0.5"], preguntar=lambda m: "") == "10.0.0.5"
        assert red_ned2.elegir(["10.0.0.5"], preguntar=lambda m: "n") is None
        assert red_ned2.elegir(["10.0.0.5", "10.0.0.9"], preguntar=lambda m: "2", log=lambda *a: None) == "10.0.0.9"
        config.NED2_PUERTO = 1                                    # nadie escucha
        try:
            red_ned2.obtener_ip("127.0.0.1")
            raise AssertionError("debía fallar")
        except RuntimeError as exc:
            assert "no responde" in str(exc)
        assert red_ned2.ips_del_pc() is not None
        os.chdir("/")
    print("OK  red: IP fija, IP guardada, exploración, varios robots, robot que no responde")

    # ---------------------------------------------------------- posiciones
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        robot = NiryoFalso()
        builtins_input = builtins.input
        builtins.input = con_entradas(robot)
        try:
            EP.ensenar(robot, [])
        finally:
            builtins.input = builtins_input
        datos = json.load(open(config.FICHERO_POSICIONES, encoding="utf-8"))
        assert robot.calibrado and robot.herramienta, "calibra y detecta la pinza antes de enseñar"
        assert set(EP.NOMBRES) <= set(datos)
        assert "encima" not in datos["ESPERA"] and len(datos["ESPERA"]["articulaciones"]) == 6
        assert datos["PLAT"]["encima"][1] == -0.2 and datos["PLAT"]["articulaciones"][1] == -0.3
        assert EP.comprobar() == [], "comprobar sin robot: todo OK"
        print("OK  ensenar: articulaciones + encima + pose; comprobar sin robot")

        # IK que falla -> se pide subir la pinza a mano y se guardan esas articulaciones
        robot = NiryoFalso(ik_falla=True)
        builtins.input = con_entradas(robot)
        try:
            EP.ensenar(robot, ["PAL2"])
        finally:
            builtins.input = builtins_input
        datos = json.load(open(config.FICHERO_POSICIONES, encoding="utf-8"))
        assert datos["PAL2"]["encima"] == datos["PAL2"]["articulaciones"], "encima = lo que se lee tras subirla"
        print("OK  ensenar: si la cinemática inversa falla, se sube la pinza a mano")

        # convertir el formato antiguo
        antiguo = {k: [0.2, 0.0, 0.08, 0.0, 1.57, 0.0] for k in EP.NOMBRES}
        json.dump(antiguo, open(config.FICHERO_POSICIONES, "w"))
        assert len(EP.comprobar()) == len(EP.NOMBRES), "el formato antiguo se marca para convertir"
        EP.convertir(NiryoFalso())
        assert EP.comprobar() == []
        print("OK  convertir: formato antiguo -> articulaciones")
        os.chdir("/")
    print("\nTODAS LAS PRUEBAS DE RED Y POSICIONES SUPERADAS")


if __name__ == "__main__":
    main()
