# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : test_robot_io.py
 Propósito: Prueba SIN robot de robot_ned2_io.py (sensor IR en el Ned2 -> DO3). Un Ned2 falso (mismas
            funciones de pyniryo) y un Arduino Supervisor falso que sigue el
            protocolo de 3 bits / 2 bits. Comprueba:
              - solo acepta 111 (calibrar) mientras está INICIANDO
              - cada orden mueve el robot a los lugares correctos
              - el pallet se llena PAL1 -> PAL2 -> PAL3 y entonces la cinta
                funciona T_EVACUAR_PALLET segundos
              - un fallo de movimiento da ERROR y 111 lo rearma
              - si el robot no puede hablar, la celda sigue funcionando
              - los lugares se recorren por ARTICULACIONES (encima -> punto ->
                pinza -> encima) y el formato antiguo (pose) sigue funcionando
 Uso: python test_robot_io.py
==============================================================================
"""
import config

config.SENSOR_PLATAFORMA_EN = "NED2"
config.T_SONDEO_ROBOT = 0.001
config.T_EVACUAR_PALLET = 0.05

from pyniryo import PinID, PinState   # noqa: E402

import robot_ned2_io as R             # noqa: E402
from robot_ned2 import RobotNed2Real  # noqa: E402

LUG = ("ESPERA", "PLAT", "INSP1", "INSP2", "PAL1", "PAL2", "PAL3", "DESC")
POS_ANTIGUAS = {k: [0.2, 0.0, 0.1, 0.0, 1.57, 0.0] for k in LUG}          # formato antiguo: pose
POS = {k: {"articulaciones": [i * 0.1, -0.3, 0.2, 0.0, -1.4, 0.0],           # formato nuevo
           "encima": [i * 0.1, -0.2, 0.1, 0.0, -1.4, 0.0], "pose": POS_ANTIGUAS[k]}
       for i, k in enumerate(LUG)}


class SupervisorFalso:
    """Arduino Supervisor: pone cada orden con el robot DISPONIBLE y la quita al verlo OCUPADO."""

    def __init__(self, ordenes):
        self.ordenes = list(ordenes)
        self.orden = 0
        self.escrita = False
        self.robot_estado = 0
        self.terminadas = []

    def actualizar(self):
        if self.escrita and self.robot_estado == R.OCUPADO and self.orden:
            self.terminadas.append(self.orden)
            self.orden = 0                       # el robot la ha aceptado: 000
        if not self.escrita and self.ordenes and self.robot_estado != R.OCUPADO:
            self.orden = self.ordenes.pop(0)
            self.escrita = True
        elif self.escrita and self.orden == 0 and self.robot_estado != R.OCUPADO:
            self.escrita = False


class NiryoFalso:
    """Las funciones de pyniryo que usa el programa, apuntando lo que pasa."""

    def __init__(self, sup, fallar_en=None, habla=False):
        self.sup, self.fallar_en, self.habla = sup, fallar_en, habla
        self.do = {}
        self.mov, self.luces, self.frases, self.cinta = [], [], [], []
        self.n_pick = 0
        self.pieza_plat = False

    def digital_read(self, pin):
        if pin in ("DI5", PinID.DI5):                    # sensor IR de la plataforma: LOW = pieza
            return PinState.LOW if self.pieza_plat else PinState.HIGH
        self.sup.actualizar()
        bit = {PinID.DI1: 1, PinID.DI2: 2, PinID.DI3: 4}[pin]
        return PinState.HIGH if self.sup.orden & bit else PinState.LOW

    def digital_write(self, pin, estado):
        self.do[pin] = estado == PinState.HIGH
        self.sup.robot_estado = int(self.do.get(PinID.DO2, False)) * 2 + int(self.do.get(PinID.DO1, False))

    def pick(self, pose):
        self.n_pick += 1
        if self.n_pick == self.fallar_en:
            raise RuntimeError("Command PICK KO : collision detected")
        self.mov.append("pick")

    def place(self, pose):
        self.mov.append("place")

    def move(self, pos):
        if type(pos).__name__ == "JointsPosition":
            self.mov.append(("art", [round(a, 3) for a in pos]))
        else:
            self.mov.append("pose")

    def grasp_with_tool(self):
        self.n_pick += 1
        if self.n_pick == self.fallar_en:
            raise RuntimeError("Command GRASP KO : collision detected")
        self.mov.append("cerrar")

    def release_with_tool(self):
        self.mov.append("abrir")

    def set_volume(self, v):
        self.volumen = v

    def say(self, texto, idioma):
        if not self.habla:
            raise RuntimeError("Command SAY KO : no internet")
        self.frases.append(texto)

    def led_ring_solid(self, c):
        self.luces.append(tuple(c))

    def led_ring_flashing(self, c, *a):
        self.luces.append(("parpadeo",) + tuple(c))

    def run_conveyor(self, *a, **k):
        self.cinta.append("ON")

    def stop_conveyor(self, *a):
        self.cinta.append("OFF")

    def set_conveyor(self):
        return 1

    def calibrate_auto(self): pass
    def update_tool(self): pass
    def set_learning_mode(self, v): pass
    def set_arm_max_velocity(self, v): pass
    def clear_collision_detected(self): pass
    def led_ring_turn_off(self): pass
    def close_connection(self): pass


def montar(ordenes, pos=None, **kw):
    pos = POS if pos is None else pos
    sup = SupervisorFalso(ordenes)
    niryo = NiryoFalso(sup, **kw)
    driver = RobotNed2Real("0.0.0.0", pos)
    driver.robot = niryo
    lugares = []
    for nombre in ("coger", "dejar"):
        original = getattr(driver, nombre)
        def envoltura(lugar, _o=original, _n=nombre):
            lugares.append("%s %s" % (_n, lugar))
            _o(lugar)
        setattr(driver, nombre, envoltura)
    log = []
    celda = R.RobotCelda(driver, log=log.append, voz=True)
    celda.informar(R.INICIANDO)
    return sup, niryo, celda, lugares, log


def correr(celda, sup, vueltas=400):
    for _ in range(vueltas):
        celda.paso()
        if not sup.ordenes and not sup.orden and celda.estado != R.OCUPADO and celda.fin_cinta is None:
            break


def main():
    # 1) orden m antes de calibrar: se ignora; luego 111 y el ciclo completo de 3 piezas al pallet
    sup, niryo, celda, lugares, log = montar([R.ORD_M])
    for _ in range(5):
        celda.paso()
    assert celda.estado == R.INICIANDO and not lugares, "sin calibrar no debe moverse"
    sup.ordenes = [R.ORD_INICIAR, R.ORD_M, R.ORD_J, R.ORD_N, R.ORD_B, R.ORD_M, R.ORD_G, R.ORD_N, R.ORD_F,
                   R.ORD_M, R.ORD_J]
    sup.orden, sup.escrita = 0, False          # el Arduino retira la m que el robot no aceptó
    correr(celda, sup)
    assert celda.estado == R.DISPONIBLE, celda.estado
    assert lugares[:4] == ["coger PLAT", "dejar INSP1", "coger INSP1", "dejar PAL1"], lugares[:4]
    assert lugares.count("dejar DESC") == 2
    assert [l for l in lugares if l.startswith("dejar PAL")] == ["dejar PAL1", "dejar PAL2", "dejar PAL3"]
    assert niryo.cinta.count("ON") == 1 and niryo.cinta[-1] == "OFF", niryo.cinta
    assert celda.hueco == 0
    assert any("no puede hablar" in m for m in log) and not celda.voz, "aviso de voz y sigue sin voz"
    assert R.AZUL in [list(c) for c in niryo.luces] and R.MAGENTA in [list(c) for c in niryo.luces]
    print("OK  calibrar, 3 piezas al pallet + cinta 12 s, 2 al cubo, sin voz")

    # 1a) cada lugar se recorre por articulaciones: encima -> abrir -> punto -> cerrar -> encima
    art = lambda k, c: ("art", [round(a, 3) for a in POS[k][c]])   # noqa: E731
    i = niryo.mov.index(art("PLAT", "encima"))
    assert niryo.mov[i:i + 5] == [art("PLAT", "encima"), "abrir", art("PLAT", "articulaciones"), "cerrar",
                                  art("PLAT", "encima")], niryo.mov[i:i + 5]
    i = niryo.mov.index(art("INSP1", "encima"), i)
    assert niryo.mov[i:i + 4] == [art("INSP1", "encima"), art("INSP1", "articulaciones"), "abrir",
                                  art("INSP1", "encima")], niryo.mov[i:i + 4]
    assert "pick" not in niryo.mov and "place" not in niryo.mov and "pose" not in niryo.mov
    print("OK  movimientos por articulaciones (sin cinemática inversa)")

    # 1b) el sensor IR de la plataforma (DI5) se copia en DO3, también antes de START
    niryo.pieza_plat = True
    celda.paso()
    assert niryo.do.get(PinID.DO3) is True, "DO3 debe estar en HIGH con pieza"
    niryo.pieza_plat = False
    celda.paso()
    assert niryo.do.get(PinID.DO3) is False, "DO3 debe estar en LOW sin pieza"
    print("OK  sensor IR de la plataforma (DI5) copiado en DO3")

    # 2) fallo al coger y rearme con 111
    sup, niryo, celda, lugares, log = montar([R.ORD_INICIAR, R.ORD_M], fallar_en=1, habla=True)
    correr(celda, sup, 50)
    assert celda.estado == R.ERROR and ("parpadeo",) + tuple(R.ROJO) in niryo.luces
    sup.ordenes = [R.ORD_N]
    correr(celda, sup, 20)
    assert celda.estado == R.ERROR and "dejar INSP2" not in lugares, "en ERROR solo vale 111"
    sup.ordenes, sup.orden, sup.escrita = [R.ORD_INICIAR, R.ORD_M], 0, False
    correr(celda, sup)
    assert celda.estado == R.DISPONIBLE and lugares[-2:] == ["coger PLAT", "dejar INSP1"], lugares
    assert "Fetching a piece for inspection one" in niryo.frases and "Calibrating" in niryo.frases
    print("OK  fallo de movimiento -> ERROR -> 111 -> sigue; frases en inglés")

    # 3) posiciones.json antiguo (solo pose): sigue funcionando con pick / place
    sup, niryo, celda, lugares, log = montar([R.ORD_INICIAR, R.ORD_M, R.ORD_J], pos=POS_ANTIGUAS)
    correr(celda, sup)
    assert celda.estado == R.DISPONIBLE and niryo.mov.count("pick") == 2 and niryo.mov.count("place") == 2, niryo.mov
    print("OK  formato antiguo de posiciones (pose) con pick / place")

    # 4) la voz solo se desactiva tras 2 fallos seguidos
    sup, niryo, celda, lugares, log = montar([])
    celda.decir("one")
    assert celda.voz, "un fallo suelto no desactiva la voz"
    celda.decir("two")
    assert not celda.voz
    print("OK  voz: se desactiva tras 2 fallos seguidos")
    print("\nTODAS LAS PRUEBAS DEL ROBOT SUPERADAS")


if __name__ == "__main__":
    main()
