# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : robot_ned2.py
 Propósito: DRIVER del robot Niryo Ned2 y de su cinta transportadora, con la
            librería pyniryo (compatible con pyniryo 1.1.x y 1.2.x).
            simulacion.RobotSimulado ofrece la misma interfaz sin hardware.

 Interfaz:
   conectar()            abre la conexión TCP con el Ned2
   iniciar()             calibra, detecta pinza y cinta, va a la pose ESPERA
   ir_espera()           pose alta de espera (fuera del detector)
   coger(lugar)          pick en PLAT / INSP1 / INSP2
   dejar(lugar)          place en INSP1 / INSP2 / PAL1..3 / DESC
   cinta(encender)       arranca o para la cinta (salida del pallet lleno)
   sensor_plataforma()   True si el sensor IR de Niryo ve una pieza en PLAT
   luz(rgb)              anillo LED del Ned2
   cerrar()              para la cinta y cierra la conexión
==============================================================================
"""
import json

import config


def cargar_posiciones(fichero=config.FICHERO_POSICIONES):
    """
    --------------------------------------------------------------------------
    Rutina   : cargar_posiciones
    Propósito: Lee las poses enseñadas (x, y, z en m; roll, pitch, yaw en rad).
               'HOME' se acepta como sinónimo antiguo de 'ESPERA'.
    Salidas  : dict {lugar: [x, y, z, roll, pitch, yaw]}
    --------------------------------------------------------------------------
    """
    with open(fichero, encoding="utf-8") as fh:
        datos = {k: v for k, v in json.load(fh).items() if not k.startswith("_")}
    if "ESPERA" not in datos and "HOME" in datos:
        datos["ESPERA"] = datos["HOME"]
    return datos


def crear_pose(v):
    """
    --------------------------------------------------------------------------
    Rutina   : crear_pose
    Propósito: PoseObject [x, y, z, roll, pitch, yaw] con el MISMO convenio con
               el que get_pose() las devuelve (metadatos v1). En pyniryo >= 1.2
               PoseObject usa por defecto el convenio v2, que gira la pinza: las
               poses enseñadas saldrían "no alcanzables" o mal orientadas.
    --------------------------------------------------------------------------
    """
    from pyniryo import PoseObject
    try:
        from pyniryo import PoseMetadata
    except ImportError:
        try:
            from pyniryo.api.objects import PoseMetadata
        except ImportError:                         # pyniryo antiguo: solo hay un convenio
            return PoseObject(*v)
    return PoseObject(*v, metadata=PoseMetadata.v1())


class RobotNed2Real:
    """
    --------------------------------------------------------------------------
    Clase    : RobotNed2Real
    Propósito: Acceso al Ned2 real y a su cinta mediante pyniryo.
    --------------------------------------------------------------------------
    """

    def __init__(self, ip=config.NED2_IP, posiciones=None):
        self.ip = ip
        self.pos = posiciones if posiciones is not None else cargar_posiciones()
        self.robot = None
        self.id_cinta = None

    def conectar(self):
        """Rutina conectar: abre la conexión TCP (puerto 40001) con el Ned2."""
        from pyniryo import NiryoRobot
        self.robot = NiryoRobot(self.ip)

    def _pose(self, lugar):
        """Rutina _pose: PoseObject del lugar enseñado."""
        if lugar not in self.pos:
            raise KeyError("Falta la pose '%s' en %s (ensenar_posiciones.py)" % (lugar, config.FICHERO_POSICIONES))
        return crear_pose(self.pos[lugar])

    def _mover(self, pose):
        """Rutina _mover: movimiento a una pose (API nueva 'move' o antigua 'move_pose')."""
        (self.robot.move if hasattr(self.robot, "move") else self.robot.move_pose)(pose)

    def iniciar(self):
        """
        ----------------------------------------------------------------------
        Rutina   : iniciar
        Propósito: Calibración automática, detección de la pinza, velocidad
                   de trabajo, activación de la cinta (parada) e ir a ESPERA.
        ----------------------------------------------------------------------
        """
        self.robot.calibrate_auto()
        self.robot.update_tool()
        self.robot.set_learning_mode(False)
        self.robot.set_arm_max_velocity(config.NED2_VELOCIDAD)
        if self.id_cinta is None:
            self.id_cinta = self.robot.set_conveyor()
        self.cinta(False)
        self.robot.release_with_tool()
        self.ir_espera()

    def ir_espera(self):
        """Rutina ir_espera: pose ESPERA enseñada (o la de reposo de fábrica)."""
        if "ESPERA" in self.pos:
            self._mover(self._pose("ESPERA"))
        else:
            self.robot.move_to_home_pose()

    def coger(self, lugar):
        """Rutina coger: se sitúa encima, abre, baja, cierra la pinza y sube."""
        pose = self._pose(lugar)
        (self.robot.pick if hasattr(self.robot, "pick") else self.robot.pick_from_pose)(pose)

    def dejar(self, lugar):
        """Rutina dejar: se sitúa encima, baja, abre la pinza y sube."""
        pose = self._pose(lugar)
        (self.robot.place if hasattr(self.robot, "place") else self.robot.place_from_pose)(pose)

    def cinta(self, encender):
        """
        ----------------------------------------------------------------------
        Rutina   : cinta
        Propósito: Arranca (True) o para (False) la cinta conectada al Ned2.
        ----------------------------------------------------------------------
        """
        from pyniryo import ConveyorDirection
        if self.id_cinta is None:
            return
        if encender:
            sentido = ConveyorDirection.FORWARD if config.CINTA_SENTIDO_ADELANTE else ConveyorDirection.BACKWARD
            self.robot.run_conveyor(self.id_cinta, speed=config.CINTA_VELOCIDAD, direction=sentido)
        else:
            self.robot.stop_conveyor(self.id_cinta)

    def sensor_plataforma(self):
        """Rutina sensor_plataforma: lee el sensor IR de Niryo (puerto C = DI5)."""
        alto = self.robot.digital_read(config.SENSOR_PLATAFORMA_PIN_NED2).value
        return (not alto) if config.SENSOR_PLATAFORMA_ACTIVO_BAJO else bool(alto)

    def luz(self, rgb):
        """Rutina luz: color fijo del anillo LED (si el firmware lo permite)."""
        try:
            self.robot.led_ring_solid(list(rgb))
        except Exception:  # noqa: BLE001
            pass

    def cerrar(self):
        """Rutina cerrar: para la cinta y cierra la conexión."""
        if self.robot:
            try:
                self.cinta(False)
            except Exception:  # noqa: BLE001
                pass
            try:
                self.robot.close_connection()
            finally:
                self.robot = None
