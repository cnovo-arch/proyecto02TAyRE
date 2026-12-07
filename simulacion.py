# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : simulacion.py
 Propósito: Gemelo digital de la celda (layout v2) para probar sin hardware.
              MundoSimulado        : plataforma, INSP1, INSP2, pallet sobre la
                                     cinta de salida y cubo de descarte
              RobotSimulado        : misma interfaz que robot_ned2.RobotNed2Real
              ArduinoInspeccionSim : G_I1 (metales >= 7 s) y G_I2 (calidad)
                                     igual que inspeccion.ino
              ArduinoPanelSim      : pulsadores, baliza y sensor de la
                                     plataforma igual que panel.ino
==============================================================================
"""
import queue
import random
import threading
import time

import config
import modelos
import protocolo as P


class MundoSimulado:
    """
    --------------------------------------------------------------------------
    Clase    : MundoSimulado
    Propósito: Estado físico de la celda. El operador deja piezas en una
               bandeja (cola) y, en cuanto la plataforma está libre, pone la
               siguiente. El pallet vive sobre la cinta: si la cinta funciona
               con el pallet lleno, el pallet sale y el hueco queda vacío.
    --------------------------------------------------------------------------
    """

    def __init__(self):
        self.bandeja, self.plat = [], None
        self.lugares = {P.INSP1: None, P.INSP2: None}
        self.pallet, self.hay_pallet = {}, True
        self.descarte, self.pallets_retirados = [], []
        self.motor = False
        self.al_cambiar_sensor = []
        self._n = 0
        self._lock = threading.RLock()

    def _avisar(self):
        v = self.plat is not None
        for f in list(self.al_cambiar_sensor):
            f(v)

    def cargar(self, ferroso=False):
        """Rutina cargar: el operador deja una pieza (en la plataforma si está libre)."""
        with self._lock:
            self._n += 1
            self.bandeja.append({"id": self._n, "ferroso": ferroso})
            self._reponer()

    def _reponer(self):
        if self.plat is None and self.bandeja:
            self.plat = self.bandeja.pop(0)
            self._avisar()

    def sensor(self):
        """Rutina sensor: True si hay pieza en la plataforma."""
        return self.plat is not None

    def coger(self, lugar):
        """Rutina coger: el robot retira la pieza de PLAT, INSP1 o INSP2."""
        with self._lock:
            if lugar == P.PLAT:
                if self.plat is None:
                    raise RuntimeError("SIM: no hay pieza en la plataforma")
                pieza, self.plat = self.plat, None
                self._avisar()
                threading.Timer(0.3, self._reponer_seguro).start()   # el operador tarda en poner la siguiente
                return pieza
            pieza = self.lugares.get(lugar)
            if pieza is None:
                raise RuntimeError("SIM: no hay pieza en %s" % lugar)
            self.lugares[lugar] = None
            return pieza

    def _reponer_seguro(self):
        with self._lock:
            self._reponer()

    def dejar(self, lugar, pieza):
        """Rutina dejar: el robot deja la pieza en INSP1, INSP2, PALk o DESC."""
        with self._lock:
            if lugar in self.lugares:
                self.lugares[lugar] = pieza
            elif lugar in P.PALLET:
                if not self.hay_pallet or lugar in self.pallet:
                    raise RuntimeError("SIM: no se puede dejar en %s" % lugar)
                self.pallet[lugar] = pieza
            elif lugar == P.DESC:
                self.descarte.append(pieza)

    def cinta(self, encender):
        """Rutina cinta: si arranca con el pallet lleno, el pallet sale de la celda."""
        with self._lock:
            self.motor = encender
            if encender and self.hay_pallet and len(self.pallet) == modelos.CAPACIDAD_PALLET:
                self.pallets_retirados.append(self.pallet)
                self.pallet, self.hay_pallet = {}, False

    def poner_pallet(self):
        """Rutina poner_pallet: el operador pone un pallet vacío entre los topes."""
        with self._lock:
            if not self.hay_pallet:
                self.pallet, self.hay_pallet = {}, True


class RobotSimulado:
    """
    --------------------------------------------------------------------------
    Clase    : RobotSimulado
    Propósito: Robot + cinta simulados (misma interfaz que RobotNed2Real).
               fallar_en = 'PLAT' (p. ej.) provoca un error al coger/dejar allí.
    --------------------------------------------------------------------------
    """

    def __init__(self, mundo, t_mov=config.SIM_T_MOVIMIENTO, t_cal=config.SIM_T_CALIBRACION, log=print):
        self.mundo, self.t, self.t_cal, self.log = mundo, t_mov, t_cal, log
        self.pinza, self.fallar_en = None, None

    def conectar(self):
        self.log("  [NED2-SIM] conectado")

    def iniciar(self):
        time.sleep(self.t_cal)

    def ir_espera(self):
        time.sleep(self.t / 3)

    def coger(self, lugar):
        time.sleep(self.t)
        if lugar == self.fallar_en:
            raise RuntimeError("fallo simulado al coger en %s" % lugar)
        self.pinza = self.mundo.coger(lugar)
        self.log("  [NED2-SIM] pick en %s (pieza %d)" % (lugar, self.pinza["id"]))

    def dejar(self, lugar):
        time.sleep(self.t)
        if lugar == self.fallar_en:
            raise RuntimeError("fallo simulado al dejar en %s" % lugar)
        self.mundo.dejar(lugar, self.pinza)
        self.log("  [NED2-SIM] place en %s (pieza %d)" % (lugar, self.pinza["id"]))
        self.pinza = None

    def cinta(self, encender):
        self.mundo.cinta(encender)

    def sensor_plataforma(self):
        return self.mundo.sensor()

    def luz(self, rgb):
        pass

    def cerrar(self):
        self.mundo.motor = False


class ArduinoInspeccionSim:
    """
    --------------------------------------------------------------------------
    Clase    : ArduinoInspeccionSim
    Propósito: Réplica de inspeccion.ino con sus dos autómatas:
               G_I1 metales (q -> >= 7 s -> y / z) y G_I2 calidad (a -> sorteo
               -> k / v). ciego=True: sin mundo; el metal lo dice el teclado.
    --------------------------------------------------------------------------
    """

    nombre = "INSPECCION"

    def __init__(self, mundo, al_recibir, ciego=False, t_insp=config.SIM_T_INSPECCION,
                 t_cal=config.SIM_T_CALIDAD, semilla=None, log=print):
        self.mundo, self.al_recibir, self.ciego, self.log = mundo, al_recibir, ciego, log
        self.t_insp, self.t_cal = t_insp, t_cal
        self.M = modelos.crear("inspeccion_metal", log=lambda *a: None)
        self.Q = modelos.crear("inspeccion_calidad", log=lambda *a: None)
        self.prob = config.PROB_FALLO_CALIDAD
        self.rnd = random.Random(semilla)
        self.cola_ferroso = []
        self._cola = queue.Queue()
        self._t_m = self._t_q = None
        self._fallo = False
        self._activo = False

    def abrir(self):
        self._activo = True
        threading.Thread(target=self._bucle, daemon=True).start()

    def cerrar(self):
        self._activo = False

    def enviar(self, codigo, *datos):
        """Rutina enviar: el PC escribe una línea en el Arduino simulado."""
        self._cola.put(P.Mensaje(codigo, [str(d) for d in datos]))

    def _tx(self, codigo, *datos):
        self.al_recibir(P.decodificar(P.codificar(codigo, *datos)))

    def _bucle(self):
        """Rutina _bucle: equivalente a loop(): órdenes, temporizadores y resultados."""
        while self._activo:
            try:
                m = self._cola.get(timeout=0.01)
            except queue.Empty:
                m = None
            if m:
                c = m.codigo
                if c == P.PROB and m.datos:
                    self.prob = int(m.datos[0])
                elif c == P.CONSULTA:
                    self._tx(P.ID, "INSPECCION", "%s/%s" % (self.M.estado, self.Q.estado))
                else:
                    if c in self.M.alfabeto and self.M.transitar(c) == "I1":
                        self._t_m = time.time()
                    if c in self.Q.alfabeto and self.Q.transitar(c) == "Q1":
                        self._t_q = time.time()
                        self._fallo = self.rnd.randrange(100) < self.prob
            if self.M.estado == "I1" and time.time() - self._t_m >= self.t_insp:
                if self.ciego:
                    metal = self.cola_ferroso.pop(0) if self.cola_ferroso else False
                else:
                    pieza = self.mundo.lugares[P.INSP1]
                    metal = bool(pieza and pieza["ferroso"])
                e = "z" if metal else "y"
                self.M.transitar(e)
                self._tx(e)
            if self.Q.estado == "Q1" and time.time() - self._t_q >= self.t_cal:
                e = "v" if self._fallo else "k"
                self.Q.transitar(e)
                self._tx(e)


class ArduinoPanelSim:
    """
    --------------------------------------------------------------------------
    Clase    : ArduinoPanelSim
    Propósito: Réplica de panel.ino: pulsadores (s, x, c), baliza (LUZ),
               zumbador (PITIDO) y sensor de la plataforma (d,1 / d,0).
    --------------------------------------------------------------------------
    """

    nombre = "PANEL"

    def __init__(self, mundo, al_recibir, insp_sim, ciego=False, log=print):
        self.mundo, self.al_recibir, self.insp, self.ciego, self.log = mundo, al_recibir, insp_sim, ciego, log
        self.luz, self.pitidos = "OFF", 0
        self.historial_luz = []
        if config.SENSOR_PLATAFORMA_EN == "ARDUINO" and not ciego:
            mundo.al_cambiar_sensor.append(lambda v: self._tx("d", int(v)))

    def abrir(self):
        pass

    def cerrar(self):
        pass

    def _tx(self, codigo, *datos):
        self.al_recibir(P.decodificar(P.codificar(codigo, *datos)))

    def enviar(self, codigo, *datos):
        """Rutina enviar: órdenes del PC para el panel."""
        if codigo == P.LUZ and datos:
            if datos[0] != self.luz:
                self.log("  [BALIZA] %s" % datos[0])
                self.historial_luz.append(datos[0])
            self.luz = datos[0]
        elif codigo == P.PITIDO:
            self.pitidos += 1
        elif codigo == P.CONSULTA:
            self._tx(P.ID, "PANEL", self.luz)

    def pulsar(self, boton):
        """Rutina pulsar: pulsador del panel ('s', 'x' o 'c')."""
        if boton == "c":
            self.mundo.poner_pallet()
        self._tx(boton)

    def cargar(self, ferroso=False):
        """Rutina cargar: el operador pone una pieza en la plataforma."""
        if not self.ciego:
            self.mundo.cargar(ferroso)
            return
        self.insp.cola_ferroso.append(ferroso)          # robot real, sin Arduinos
        if config.SENSOR_PLATAFORMA_EN == "ARDUINO":
            self._tx("d", 1)                             # "hay pieza en la plataforma"
