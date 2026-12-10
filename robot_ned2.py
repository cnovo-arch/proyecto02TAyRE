# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : robot_ned2.py
 Propósito: DRIVER del robot Niryo Ned2 y de su cinta transportadora, con la
            librería pyniryo (compatible con pyniryo 1.1.x y 1.2.x).

 POSICIONES POR ARTICULACIONES. Cada lugar de posiciones.json guarda los 6
 ángulos de las articulaciones (rad) en el punto de agarre y en el punto de
 ENCIMA (ALTURA_APROXIMACION más arriba). El robot se mueve con move_joints:
 no hace falta cinemática inversa, así que un lugar nunca sale "no alcanzable"
 al día siguiente. Antes salía porque la pose (x, y, z, roll, pitch, yaw)
 depende de la herramienta detectada (TCP) y de la versión de pyniryo.
 Si un lugar solo tiene la pose antigua, se usa pick/place como antes.

 Interfaz:
   conectar()            abre la conexión TCP con el Ned2 (puerto 40001)
   iniciar()             calibra, detecta pinza y cinta, va a ESPERA
   ir_espera()           posición alta de espera (fuera del detector)
   coger(lugar)          encima -> abre -> baja -> cierra -> sube
   dejar(lugar)          encima -> baja -> abre -> sube
   cinta(encender)       arranca o para la cinta (salida del pallet lleno)
   sensor_plataforma()   True si el sensor IR (DI5) ve una pieza en PLAT
   luz(rgb)              anillo LED del Ned2
   cerrar()              para la cinta y cierra la conexión
==============================================================================
"""
import json

import config

LUGARES = ("ESPERA", "PLAT", "INSP1", "INSP2", "PAL1", "PAL2", "PAL3", "DESC")


def normalizar(v):
    """
    --------------------------------------------------------------------------
    Rutina   : normalizar
    Propósito: Admite los dos formatos de posiciones.json:
                 antiguo  "PLAT": [x, y, z, roll, pitch, yaw]
                 nuevo    "PLAT": {"articulaciones": [6], "encima": [6], "pose": [6]}
    Salidas  : dict con las claves que haya (articulaciones, encima, pose)
    --------------------------------------------------------------------------
    """
    if isinstance(v, dict):
        return {k: list(v[k]) for k in ("articulaciones", "encima", "pose") if v.get(k)}
    return {"pose": list(v)}


def cargar_posiciones(fichero=config.FICHERO_POSICIONES):
    """
    --------------------------------------------------------------------------
    Rutina   : cargar_posiciones
    Propósito: Lee posiciones.json. 'HOME' se acepta como sinónimo de 'ESPERA'.
    Salidas  : dict {lugar: {"articulaciones":..., "encima":..., "pose":...}}
    --------------------------------------------------------------------------
    """
    with open(fichero, encoding="utf-8") as fh:
        datos = {k: normalizar(v) for k, v in json.load(fh).items() if not k.startswith("_")}
    if "ESPERA" not in datos and "HOME" in datos:
        datos["ESPERA"] = datos["HOME"]
    return datos


def crear_pose(v):
    """
    --------------------------------------------------------------------------
    Rutina   : crear_pose
    Propósito: PoseObject [x, y, z, roll, pitch, yaw] con el MISMO convenio con
               el que get_pose() las devuelve (metadatos v1). En pyniryo >= 1.2
               PoseObject usa por defecto el convenio v2, que gira la pinza.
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


def leer_articulaciones(robot):
    """Rutina leer_articulaciones: los 6 ángulos actuales como lista (JointsPosition en 1.2, lista en 1.1)."""
    return [round(float(a), 4) for a in robot.get_joints()]


def mover_articulaciones(robot, j):
    """Rutina mover_articulaciones: movimiento articular (move + JointsPosition en 1.2, move_joints en 1.1)."""
    try:
        from pyniryo import JointsPosition
    except ImportError:
        JointsPosition = None
    if JointsPosition is not None and hasattr(robot, "move"):
        robot.move(JointsPosition(*j))
    else:
        robot.move_joints(list(j))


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

    def _lugar(self, lugar):
        """Rutina _lugar: datos del lugar enseñado (o error claro si falta)."""
        if lugar not in self.pos:
            raise KeyError("Falta el lugar '%s' en %s (python ensenar_posiciones.py %s)"
                           % (lugar, config.FICHERO_POSICIONES, lugar))
        return normalizar(self.pos[lugar])

    def _mover_pose(self, pose):
        """Rutina _mover_pose: movimiento a una pose (API nueva 'move' o antigua 'move_pose')."""
        (self.robot.move if hasattr(self.robot, "move") else self.robot.move_pose)(pose)

    def iniciar(self):
        """
        ----------------------------------------------------------------------
        Rutina   : iniciar
        Propósito: Calibración automática, detección de la pinza, velocidad
                   de trabajo, volumen, activación de la cinta (parada) e ir
                   a ESPERA.
        ----------------------------------------------------------------------
        """
        self.robot.calibrate_auto()
        self.robot.update_tool()
        self.robot.set_learning_mode(False)
        self.robot.set_arm_max_velocity(config.NED2_VELOCIDAD)
        try:
            self.robot.set_volume(config.VOLUMEN)
        except Exception:  # noqa: BLE001
            pass
        if self.id_cinta is None:
            self.id_cinta = self.robot.set_conveyor()
        self.cinta(False)
        self.robot.release_with_tool()
        self.ir_espera()

    def ir_espera(self):
        """Rutina ir_espera: posición ESPERA enseñada (o la de reposo de fábrica)."""
        if "ESPERA" not in self.pos:
            self.robot.move_to_home_pose()
            return
        d = self._lugar("ESPERA")
        if "articulaciones" in d:
            mover_articulaciones(self.robot, d["articulaciones"])
        else:
            self._mover_pose(crear_pose(d["pose"]))

    def coger(self, lugar):
        """Rutina coger: se sitúa encima, abre, baja, cierra la pinza y sube (por articulaciones)."""
        d = self._lugar(lugar)
        if "articulaciones" in d and "encima" in d:
            mover_articulaciones(self.robot, d["encima"])
            self.robot.release_with_tool()
            mover_articulaciones(self.robot, d["articulaciones"])
            self.robot.grasp_with_tool()
            mover_articulaciones(self.robot, d["encima"])
        else:                                            # formato antiguo: pose
            (self.robot.pick if hasattr(self.robot, "pick") else self.robot.pick_from_pose)(crear_pose(d["pose"]))

    def dejar(self, lugar):
        """Rutina dejar: se sitúa encima, baja, abre la pinza y sube (por articulaciones)."""
        d = self._lugar(lugar)
        if "articulaciones" in d and "encima" in d:
            mover_articulaciones(self.robot, d["encima"])
            mover_articulaciones(self.robot, d["articulaciones"])
            self.robot.release_with_tool()
            mover_articulaciones(self.robot, d["encima"])
        else:
            (self.robot.place if hasattr(self.robot, "place") else self.robot.place_from_pose)(crear_pose(d["pose"]))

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
