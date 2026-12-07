# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : nodo_ned2.py
 Propósito: NODO DEL ROBOT NED2 (y de su cinta). Servidor TCP que recibe las
            órdenes del coordinador (supervisor.py) en el lenguaje de eventos
            (protocolo.py), las valida con el autómata G_R (modelos.py) y las
            ejecuta con pyniryo. Devuelve los eventos de fin de cada fase.

 Órdenes que recibe                 Eventos que devuelve (al acabar cada fase)
   i              calibrar             o              listo (en ESPERA)
   m              PLAT  -> INSP1       p, q           cogida en PLAT, dejada en INSP1
   n              PLAT  -> INSP2       p, a           cogida en PLAT, dejada en INSP2
   j,PALk         INSP1 -> PALk        t,PALk         dejada en el hueco k del pallet
   b              INSP1 -> DESC        u              soltada en el cubo
   g,PALk         INSP2 -> PALk        t,PALk         dejada en el hueco k del pallet
   f              INSP2 -> DESC        u              soltada en el cubo
   CINTA,ON|OFF   motor de la cinta    d,1 / d,0      sensor de la plataforma (si va al Ned2)
   ?              identificación       e,<código>     error del robot
                                       ID,ROBOT,<estado>

 Uso:  python nodo_ned2.py            (robot real, IP en config.py)
       python nodo_ned2.py --ip 10.10.10.10

 Diseño:
   hilo principal  -> servir() / _leer_cliente() / atender()
   hilo trabajador -> _trabajador(): ÚNICO hilo que usa pyniryo. Ejecuta las
                      fases de cada tarea y, entre fase y fase, atiende la
                      cinta y el sensor (pyniryo no admite llamadas paralelas)
==============================================================================
"""
import argparse
import os
import queue
import socket
import threading
import time

import config
import modelos
import protocolo as P

COLOR_ESTADO = {"R0": (255, 255, 255), "R1": (255, 160, 0), "R2": (0, 255, 0), "R11": (255, 0, 0)}

# Orden -> fases (acción, lugar, evento al terminar o None si esa fase no avisa).
# El lugar None = dato de la orden (hueco del pallet PAL1..PAL3)
ORDENES = {
    "i": [("iniciar", None, "o")],
    "m": [("coger", P.PLAT, "p"), ("dejar", P.INSP1, "q")],
    "n": [("coger", P.PLAT, "p"), ("dejar", P.INSP2, "a")],
    "j": [("coger", P.INSP1, None), ("dejar", None, "t")],
    "b": [("coger", P.INSP1, None), ("dejar", P.DESC, "u")],
    "g": [("coger", P.INSP2, None), ("dejar", None, "t")],
    "f": [("coger", P.INSP2, None), ("dejar", P.DESC, "u")],
}
CON_HUECO = ("j", "g")      # órdenes que llevan como dato el hueco del pallet


class NodoNed2:
    """
    --------------------------------------------------------------------------
    Clase    : NodoNed2
    Propósito: Puente coordinador <-> Ned2 gobernado por el autómata G_R.
    Entradas : driver (robot_ned2.RobotNed2Real o simulacion.RobotSimulado),
               host/puerto TCP, sensor_en_robot (sensor de la plataforma en el Ned2).
    --------------------------------------------------------------------------
    """

    def __init__(self, driver, host=config.NODO_ROBOT_HOST, puerto=config.NODO_ROBOT_PUERTO,
                 sensor_en_robot=(config.SENSOR_PLATAFORMA_EN == "NED2"), log=print, fichero_traza=None):
        self.driver = driver
        self.host, self.puerto = host, puerto
        self.sensor_en_robot = sensor_en_robot
        self.log = log
        self.G = modelos.crear("robot", log=log, fichero_traza=fichero_traza)
        self.tareas = queue.Queue()
        self.cliente = None
        self.detener = threading.Event()
        self.listo = threading.Event()
        self._lock_tx = threading.Lock()
        self._lock_cinta = threading.Lock()
        self._cinta_pedida = None      # True/False pendiente de aplicar
        self._cinta_actual = None
        self._sensor = None

    # ------------------------------------------------------------------
    def enviar(self, codigo, *datos):
        """Rutina enviar: manda una línea al coordinador (si está conectado)."""
        linea = P.codificar(codigo, *datos)
        with self._lock_tx:
            if self.cliente:
                try:
                    self.cliente.sendall(linea.encode("ascii"))
                    self.log("  ROB >> %s" % linea.strip())
                except OSError:
                    pass

    def _evento(self, e, *datos):
        """Rutina _evento: aplica el evento a G_R y lo comunica al coordinador."""
        self.G.transitar(e)
        self.driver.luz(COLOR_ESTADO.get(self.G.estado, (0, 0, 255)))
        self.enviar(e, *datos)

    # ------------------------------------------------------------------
    def atender(self, msg):
        """
        ----------------------------------------------------------------------
        Rutina   : atender
        Propósito: Interpreta un mensaje del coordinador. Las órdenes de
                   movimiento solo se aceptan si G_R las admite en su estado
                   actual (si no, responde e,ESTADO_INCORRECTO).
        ----------------------------------------------------------------------
        """
        c, d = msg.codigo, msg.datos
        if c == P.CONSULTA:
            self.enviar(P.ID, "ROBOT", self.G.estado)
        elif c == P.CINTA:
            with self._lock_cinta:
                self._cinta_pedida = bool(d) and d[0] == "ON"
        elif c in ORDENES:
            if c in CON_HUECO and (not d or d[0] not in P.PALLET):
                self.enviar("e", P.ERR_ORDEN)
            elif self.G.acepta(c):
                self.G.transitar(c)
                self.driver.luz(COLOR_ESTADO.get(self.G.estado, (0, 0, 255)))
                self.tareas.put((c, d[0] if d else None))
            else:
                self.enviar("e", P.ERR_ESTADO)
        else:
            self.log("  [ROB] mensaje ignorado: %s" % msg)

    # ------------------------------------------------------------------
    def _atender_cinta_y_sensor(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _atender_cinta_y_sensor
        Propósito: Aplica la última orden de la cinta y, si el sensor de la
                   plataforma está en el Ned2, avisa de sus cambios (d,1 / d,0).
                   Se llama entre fases de movimiento y cuando el robot está libre.
        ----------------------------------------------------------------------
        """
        with self._lock_cinta:
            pedida, self._cinta_pedida = self._cinta_pedida, None
        if pedida is not None and pedida != self._cinta_actual:
            self.driver.cinta(pedida)
            self._cinta_actual = pedida
            self.log("  [ROB] cinta %s" % ("ON" if pedida else "OFF"))
        if self.sensor_en_robot:
            valor = self.driver.sensor_plataforma()
            if valor != self._sensor:
                self._sensor = valor
                self.enviar("d", 1 if valor else 0)

    def _fases(self, orden, dato):
        """
        ----------------------------------------------------------------------
        Rutina   : _fases
        Propósito: Descompone una orden en fases (acción, lugar, evento al
                   terminar, datos del evento) según la tabla ORDENES. Las
                   fases con evento son transiciones de G_R.
        ----------------------------------------------------------------------
        """
        return [(acc, lugar or dato, ev, (dato,) if lugar is None else ())
                for acc, lugar, ev in ORDENES[orden]]

    def _trabajador(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _trabajador
        Propósito: Ejecuta las tareas fase a fase. Tras dejar en INSP1/2 o DESC
                   sube a la pose ESPERA (config.IR_A_ESPERA_TRAS). Cualquier
                   excepción del robot genera el evento 'e'.
        ----------------------------------------------------------------------
        """
        while not self.detener.is_set():
            self._atender_cinta_y_sensor()
            try:
                orden, dato = self.tareas.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                for accion, lugar, evento, datos in self._fases(orden, dato):
                    if accion == "iniciar":
                        self.driver.iniciar()
                        self._cinta_actual = False
                        datos = ()
                    elif accion == "coger":
                        self.driver.coger(lugar)
                    else:
                        self.driver.dejar(lugar)
                        if lugar in config.IR_A_ESPERA_TRAS:
                            self.driver.ir_espera()
                    if evento:
                        self._evento(evento, *datos)
                    self._atender_cinta_y_sensor()
            except Exception as exc:  # noqa: BLE001  cualquier fallo del robot
                self.log("  [ROB] ERROR: %s" % exc)
                self._evento("e", P.ERR_CALIBRACION if self.G.estado == "R1" else P.ERR_MOVIMIENTO)

    # ------------------------------------------------------------------
    def servir(self):
        """
        ----------------------------------------------------------------------
        Rutina   : servir
        Propósito: Conecta con el robot, arranca el trabajador y atiende al
                   coordinador por TCP hasta que se pida detener.
        ----------------------------------------------------------------------
        """
        self.driver.conectar()
        threading.Thread(target=self._trabajador, daemon=True).start()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.puerto))
        srv.listen(1)
        srv.settimeout(0.3)
        self.log("[ROB] Nodo Ned2 escuchando en %s:%d" % (self.host, self.puerto))
        self.listo.set()
        try:
            while not self.detener.is_set():
                try:
                    cli, dir_ = srv.accept()
                except socket.timeout:
                    continue
                self.log("[ROB] Coordinador conectado desde %s:%d" % dir_)
                self.cliente = cli
                self._sensor = None              # se reenviará el valor actual
                self._leer_cliente(cli)
                self.cliente = None
                self.log("[ROB] Coordinador desconectado")
        finally:
            srv.close()
            self.driver.cerrar()

    def _leer_cliente(self, cli):
        """Rutina _leer_cliente: lee líneas del socket y las pasa a atender()."""
        cli.settimeout(0.3)
        buf = b""
        while not self.detener.is_set():
            try:
                datos = cli.recv(1024)
            except socket.timeout:
                continue
            except OSError:
                break
            if not datos:
                break
            buf += datos
            while b"\n" in buf:
                linea, buf = buf.split(b"\n", 1)
                msg = P.decodificar(linea.decode("ascii", errors="replace"))
                if msg:
                    self.log("  ROB << %s" % ",".join([msg.codigo] + msg.datos))
                    self.atender(msg)
        cli.close()


def main():
    """Rutina main: arranca el nodo con el Ned2 real."""
    from robot_ned2 import RobotNed2Real
    ap = argparse.ArgumentParser(description="Nodo del robot Ned2 + cinta (OCEANIX)")
    ap.add_argument("--ip", default=config.NED2_IP)
    ap.add_argument("--puerto", type=int, default=config.NODO_ROBOT_PUERTO)
    a = ap.parse_args()
    os.makedirs(config.CARPETA_LOGS, exist_ok=True)
    nodo = NodoNed2(RobotNed2Real(a.ip), puerto=a.puerto,
                    fichero_traza=os.path.join(config.CARPETA_LOGS, "traza_robot.csv"))
    try:
        nodo.servir()
    except KeyboardInterrupt:
        nodo.detener.set()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
