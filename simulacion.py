# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : simulacion.py
 Propósito: Gemelo digital de la celda (v3, inspección en paralelo) para probar sin hardware.
              MundoSimulado        : plataforma, INSP1, INSP2, pallet sobre la
                                     cinta de salida y cubo de descarte
              RobotSimulado        : misma interfaz que robot_ned2.RobotNed2Real
              ArduinoInspeccionSim : G_I1 y G_I2 (dos puestos: metales
                                     >= 7 s + calidad) igual que inspeccion.ino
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
        self.t_reponer = 0.3            # s que tarda el operador en poner la siguiente pieza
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
                threading.Timer(self.t_reponer, self._reponer_seguro).start()   # el operador tarda en poner la siguiente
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
    Propósito: Réplica de inspeccion.ino: dos puestos (G_I1 y G_I2) que miden
               el detector durante t_insp s de tiempo "limpio" y sortean el
               fallo de calidad. Misma lógica que el Arduino:
                 - con el robot cerca del detector (de p a q/a y de j/b/g/f
                   a t/u) los puestos no cuentan tiempo ni muestras
                 - detector_unico=True: un solo detector para los dos
                   puestos; la señal se atribuye a la pieza más nueva y, si
                   el otro puesto tiene una pieza con metal, se espera
               ciego=True: sin mundo; el metal de cada pieza lo dice el teclado.
    --------------------------------------------------------------------------
    """

    nombre = "INSPECCION"
    PUESTOS = {"1": ("inspeccion1", "m", "q", "y", "z", P.INSP1), "2": ("inspeccion2", "n", "a", "k", "v", P.INSP2)}

    def __init__(self, mundo, al_recibir, ciego=False, t_insp=config.SIM_T_INSPECCION,
                 semilla=None, detector_unico=True, log=print):
        self.mundo, self.al_recibir, self.ciego, self.log = mundo, al_recibir, ciego, log
        self.t_insp, self.detector_unico = t_insp, detector_unico
        self.t_solo_min = t_insp * 0.5 / 7.0      # 0,5 s de cada 7 (igual que T_SOLO_MIN del .ino)
        self.G = {k: modelos.crear(v[0], log=lambda *a: None) for k, v in self.PUESTOS.items()}
        self.prob = config.PROB_FALLO_CALIDAD
        self.rnd = random.Random(semilla)
        self.cola_ferroso = []
        self.robot_cerca = False
        self._p = {k: {} for k in self.PUESTOS}
        self._cola = queue.Queue()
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

    def _metal_en(self, k):
        """Rutina _metal_en: lo que lee el detector del puesto k (o el único detector)."""
        puestos = list(self.PUESTOS) if self.detector_unico else [k]
        for kk in puestos:
            if self.G[kk].estado[1] in "234":                 # hay pieza en el puesto
                if self.ciego:
                    if self._p[kk].get("ferroso"):
                        return True
                else:
                    pieza = self.mundo.lugares[self.PUESTOS[kk][5]]
                    if pieza and pieza["ferroso"]:
                        return True
        return False

    def _orden(self, m):
        """Rutina _orden: eventos y órdenes auxiliares que llegan del PC."""
        c = m.codigo
        if c == P.PROB and m.datos:
            self.prob = int(m.datos[0])
        elif c == P.CONSULTA:
            self._tx(P.ID, "INSPECCION", "%s/%s" % (self.G["1"].estado, self.G["2"].estado))
        elif c in "pjbgf":
            self.robot_cerca = True
        elif c in "qatu":
            self.robot_cerca = False
        for k, (_, _, dejada, _, _, _) in self.PUESTOS.items():
            if c in self.G[k].alfabeto and self.G[k].transitar(c) and c == dejada:
                self._p[k] = {"limpio": 0.0, "solo": 0.0, "muestras": 0, "metal": False,
                              "llegada": time.time(),
                              "ferroso": self.cola_ferroso.pop(0) if (self.ciego and self.cola_ferroso) else False}

    def _medir(self, k, dt):
        """Rutina _medir: un paso de muestreo del puesto k (misma lógica que MedirPuesto del .ino)."""
        p, o = self._p[k], "2" if k == "1" else "1"
        otro_ocupado = self.G[o].estado[1] in "234"
        if self.robot_cerca:
            return
        contar = True
        if self.detector_unico and otro_ocupado:
            soy_mas_antigua = p["llegada"] < self._p[o]["llegada"]
            if soy_mas_antigua and p["solo"] >= self.t_solo_min:
                contar = False                         # la señal nueva es de la otra pieza
            if not soy_mas_antigua and self._p[o]["metal"]:
                return                                 # espero a que se lleven la de metal
        p["limpio"] += dt
        if not otro_ocupado:
            p["solo"] += dt
        if contar and self._metal_en(k):
            p["muestras"] += 1
            p["metal"] = p["muestras"] >= 3

    def _bucle(self):
        """Rutina _bucle: equivalente a loop(): órdenes, muestreo y resultados."""
        antes = time.time()
        while self._activo:
            try:
                self._orden(self._cola.get(timeout=0.005))
            except queue.Empty:
                pass
            ahora = time.time()
            dt, antes = ahora - antes, ahora
            for k, (_, _, _, valida, rechazo, _) in self.PUESTOS.items():
                if self.G[k].estado[1] != "2":
                    continue
                self._medir(k, dt)
                if self._p[k]["limpio"] >= self.t_insp:
                    if self._p[k]["metal"]:
                        self.G[k].transitar(rechazo)
                        self._tx(rechazo, P.CAUSA_METAL)
                    elif self.rnd.randrange(100) < self.prob:
                        self.G[k].transitar(rechazo)
                        self._tx(rechazo, P.CAUSA_CALIDAD)
                    else:
                        self.G[k].transitar(valida)
                        self._tx(valida)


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
