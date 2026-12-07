# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : enlace_serie.py
 Propósito: Enlaces del PC con los dos Arduinos (USB-serie) y con el nodo
            del robot (TCP), todos con el lenguaje de eventos de protocolo.py.
              - detectar_arduinos(): encuentra solo qué puerto es cada Arduino
              - EnlaceSerie        : un Arduino (INSPECCION o PANEL)
              - EnlaceRobot        : cliente TCP de nodo_ned2.py
            Las tres clases tienen la misma interfaz: abrir(), enviar(),
            cerrar() y llaman a al_recibir(Mensaje) por cada línea recibida.
==============================================================================
"""
import socket
import threading
import time

import config
import protocolo as P


def detectar_arduinos(baudios=config.ARDUINO_BAUDIOS, log=print):
    """
    --------------------------------------------------------------------------
    Rutina   : detectar_arduinos
    Propósito: Abre cada puerto serie, envía "?" y lee la respuesta
               "ID,<nombre>,..." para saber qué Arduino hay en cada puerto.
    Salidas  : dict {"INSPECCION": puerto, "PANEL": puerto}
    --------------------------------------------------------------------------
    """
    import serial
    from serial.tools import list_ports
    encontrados = {}
    for info in list_ports.comports():
        try:
            with serial.Serial(info.device, baudios, timeout=0.2) as s:
                time.sleep(2.0)                      # el Arduino se reinicia al abrir
                s.reset_input_buffer()
                s.write(b"?\n")
                fin = time.time() + 1.5
                while time.time() < fin:
                    msg = P.decodificar(s.readline().decode("ascii", errors="replace"))
                    if msg and msg.codigo == P.ID and msg.datos:
                        encontrados[msg.datos[0]] = info.device
                        log("[PC] %s -> Arduino %s" % (info.device, msg.datos[0]))
                        break
        except (OSError, serial.SerialException):
            continue
    return encontrados


class EnlaceSerie:
    """
    --------------------------------------------------------------------------
    Clase    : EnlaceSerie
    Propósito: Comunicación con un Arduino. Un hilo lee las líneas y las
               entrega a al_recibir(Mensaje); las de depuración ('#') se
               muestran en pantalla.
    --------------------------------------------------------------------------
    """

    def __init__(self, puerto, nombre, al_recibir=None, baudios=config.ARDUINO_BAUDIOS, log=print):
        self.puerto, self.nombre, self.baudios = puerto, nombre, baudios
        self.al_recibir = al_recibir
        self.log = log
        self.ser = None
        self._activo = False
        self._lock = threading.Lock()

    def abrir(self):
        """Rutina abrir: abre el puerto, espera el reinicio de la placa y lanza el lector."""
        import serial
        self.ser = serial.Serial(self.puerto, self.baudios, timeout=0.2)
        time.sleep(2.0)
        self.ser.reset_input_buffer()
        self._activo = True
        threading.Thread(target=self._lector, daemon=True).start()
        self.log("[PC] Arduino %s abierto en %s" % (self.nombre, self.puerto))

    def enviar(self, codigo, *datos):
        """Rutina enviar: escribe una línea en el Arduino."""
        linea = P.codificar(codigo, *datos)
        with self._lock:
            self.ser.write(linea.encode("ascii"))
        self.log("  PC >> %s %s" % (self.nombre[:3], linea.strip()))

    def _lector(self):
        """Rutina _lector: hilo que lee y decodifica las líneas del Arduino."""
        while self._activo:
            try:
                linea = self.ser.readline().decode("ascii", errors="replace")
            except Exception as exc:  # noqa: BLE001
                self.log("[PC] Error leyendo %s: %s" % (self.nombre, exc))
                break
            if linea.strip().startswith("#"):
                self.log("  (%s) %s" % (self.nombre[:3], linea.strip()))
                continue
            msg = P.decodificar(linea)
            if msg and self.al_recibir:
                self.al_recibir(msg)

    def cerrar(self):
        """Rutina cerrar: detiene el lector y cierra el puerto."""
        self._activo = False
        if self.ser:
            time.sleep(0.3)
            self.ser.close()


class EnlaceRobot:
    """
    --------------------------------------------------------------------------
    Clase    : EnlaceRobot
    Propósito: Cliente TCP del nodo del robot (nodo_ned2.py). Si se pierde la
               conexión llama a al_desconectar().
    --------------------------------------------------------------------------
    """

    nombre = "ROBOT"

    def __init__(self, host, puerto, al_recibir, al_desconectar, log=print, intentos=30):
        self.host, self.puerto = host, puerto
        self.al_recibir, self.al_desconectar = al_recibir, al_desconectar
        self.log = log
        self.intentos = intentos
        self.sock = None
        self._lock = threading.Lock()

    def abrir(self):
        """Rutina abrir: conecta con el nodo (reintenta 1 vez por segundo)."""
        for i in range(self.intentos):
            try:
                self.sock = socket.create_connection((self.host, self.puerto), timeout=2)
                self.sock.settimeout(None)
                threading.Thread(target=self._lector, daemon=True).start()
                self.log("[PC] Conectado al nodo del robot %s:%d" % (self.host, self.puerto))
                return
            except OSError:
                if i == 0:
                    self.log("[PC] Esperando al nodo del robot (¿has lanzado nodo_ned2.py?)...")
                time.sleep(1)
        raise ConnectionError("No se pudo conectar con el nodo del robot")

    def enviar(self, codigo, *datos):
        """Rutina enviar: manda una línea al nodo del robot."""
        linea = P.codificar(codigo, *datos)
        with self._lock:
            self.sock.sendall(linea.encode("ascii"))
        self.log("  PC >> ROB %s" % linea.strip())

    def _lector(self):
        """Rutina _lector: hilo que lee líneas del socket."""
        buf = b""
        while True:
            try:
                datos = self.sock.recv(1024)
            except OSError:
                datos = b""
            if not datos:
                self.al_desconectar()
                return
            buf += datos
            while b"\n" in buf:
                linea, buf = buf.split(b"\n", 1)
                msg = P.decodificar(linea.decode("ascii", errors="replace"))
                if msg:
                    self.al_recibir(msg)

    def cerrar(self):
        """Rutina cerrar: cierra el socket (desbloquea el lector)."""
        for f in (lambda: self.sock.shutdown(socket.SHUT_RDWR), lambda: self.sock.close()):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass
