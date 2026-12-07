# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : supervisor.py
 Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
 Propósito: PROGRAMA PRINCIPAL DE LA CELDA (PC). Ejecuta los autómatas de
            modelos.py y los sincroniza mediante un BUS DE EVENTOS:

              autómata        dónde se ejecuta         en el PC
              G_C  coordinador          PC                    real
              G_A  alimentador (PLAT)   PC                    real
              G_P  pallet + cinta       PC (cinta vía Ned2)   real
              G_L  lotes                PC                    real
              G_R  robot                nodo_ned2.py          espejo (copia)
              G_I1 inspección metales   Arduino 1             espejo (copia)
              G_I2 control de calidad   Arduino 1             espejo (copia)

            Cada evento (una letra) se aplica a TODOS los autómatas que lo
            tienen en su alfabeto (composición síncrona); si en el estado
            actual no está definido, ese autómata lo ignora (como el botón
            del semáforo). Después se ejecutan las salidas de los estados en
            los que se ha entrado (máquinas de Moore) y las órdenes que van a
            otro nodo se le envían.

            Arduino 1 (INSPECCION): INSP1 detector de metales (>= 7 s) e
                                    INSP2 control aleatorio de calidad.
            Arduino 2 (PANEL)     : START/STOP/PALLET, baliza, zumbador y
                                    sensor IR de la plataforma.

 Uso:
   python nodo_ned2.py   (en otra terminal)  y después  python supervisor.py
   python supervisor.py --sim            celda completa simulada (sin hardware)
   python supervisor.py --sin-arduinos   robot real, Arduinos simulados

 Teclado (+ Enter):  s START   x STOP   c PALLET cambiado   e estado   fin salir
                     1 poner pieza sin metal   2 poner pieza con metal  (simulación)
==============================================================================
"""
import argparse
import collections
import csv
import os
import queue
import sys
import threading
import time

import config
import modelos
import protocolo as P
from enlace_serie import EnlaceRobot, EnlaceSerie, detectar_arduinos

# Eventos que cada nodo remoto recibe como ENTRADA (se le reenvían)
ENTRADAS_REMOTAS = {"ROBOT": set("imnbjf"), "INSPECCION": set("qragsr")}
ESPEJO = {"ROBOT": ("robot",), "INSPECCION": ("inspeccion_metal", "inspeccion_calidad")}
ESTADOS_CICLO = ("C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10")


class Celda:
    """
    --------------------------------------------------------------------------
    Clase    : Celda
    Propósito: Bus de eventos + autómatas del PC + acciones de cada estado.
    Variables: sensor_plat       último valor del sensor de la plataforma
               stop_memorizado   STOP pulsado durante un ciclo
               traza / trazas    eventos aceptados (global y por autómata)
               contadores de producción y tiempos de ciclo
    --------------------------------------------------------------------------
    """

    def __init__(self, log=print, carpeta_logs=None, mostrar_espejos=True):
        self.log = log
        silencio = lambda *a: None                       # noqa: E731
        espejos = {n for v in ESPEJO.values() for n in v}
        self.G = {n: modelos.crear(n, log=(log if mostrar_espejos or n not in espejos else silencio))
                  for n in modelos.POR_NOMBRE}
        self.nodos = {}
        self.cola = queue.Queue()
        self._pend = collections.deque()
        self._ocupado = False
        self._fin = threading.Event()
        self.sensor_plat = False
        self.t_evacuar = config.T_EVACUAR_PALLET
        self._fin_evacuacion = None
        self._luz_actual = None
        self.causa = ""
        self.stop_memorizado = False
        self.traza, self.trazas, self.ignorados = [], {n: [] for n in self.G}, []
        self.empacados = self.descartados = self.desc_ferroso = self.desc_calidad = self.pallets = 0
        self.ultimo_res, self.ultimo_fallo = ["", ""], ""
        self.t_ciclo_ini, self.t_marcha, self.tiempos = None, None, []
        self._plazo, self._n_entrada = None, 0
        self._csv_traza = self._csv_prod = None
        if carpeta_logs:
            os.makedirs(carpeta_logs, exist_ok=True)
            self._f_traza = open(os.path.join(carpeta_logs, "traza_celda.csv"), "a", newline="", encoding="utf-8")
            self._csv_traza = csv.writer(self._f_traza)
            self._csv_traza.writerow(["hora", "automata", "origen", "evento", "destino", "procedencia"])
            nuevo = not os.path.exists(os.path.join(carpeta_logs, "produccion.csv"))
            self._f_prod = open(os.path.join(carpeta_logs, "produccion.csv"), "a", newline="", encoding="utf-8")
            self._csv_prod = csv.writer(self._f_prod, delimiter=";")
            if nuevo:
                self._csv_prod.writerow(["hora", "pieza", "resultado", "metal", "calidad", "destino", "t_ciclo_s"])
        self.acciones = {(n, x): getattr(self, "_%s_%s" % (n, x)) for n in self.G for x in self.G[n].estados
                         if hasattr(self, "_%s_%s" % (n, x))}

    # ==================================================================
    #  ENTRADAS -> cola (cualquier hilo)
    # ==================================================================
    def recibir_de(self, origen):
        """Rutina recibir_de: devuelve un callback que encola los mensajes de 'origen'."""
        return lambda msg: self.cola.put((origen, msg))

    def robot_desconectado(self):
        """Rutina robot_desconectado: perder el enlace con el robot es un fallo 'e'."""
        if not self._fin.is_set():
            self.cola.put(("ROBOT", P.Mensaje("e", [P.ERR_ENLACE])))

    # ==================================================================
    #  BUCLE PRINCIPAL (un solo hilo procesa los eventos)
    # ==================================================================
    def bucle(self):
        """
        ----------------------------------------------------------------------
        Rutina   : bucle
        Propósito: Saca mensajes de la cola, los convierte en eventos y vigila
                   los tiempos máximos (watchdog).
        ----------------------------------------------------------------------
        """
        self.log("[PC] Celda lista en %s. Pulse START." % self.G["coordinador"].nombre_estado())
        self._actualizar_luz()
        while not self._fin.is_set():
            try:
                origen, msg = self.cola.get(timeout=0.1)
            except queue.Empty:
                self._vigilar()
                continue
            self._recibir(origen, msg)
            self._vigilar()

    def _recibir(self, origen, msg):
        """
        ----------------------------------------------------------------------
        Rutina   : _recibir
        Propósito: Interpreta un mensaje de un nodo:
                   d,0|1 -> valor del sensor de la plataforma (nivel)
                   x     -> STOP: en C2 es evento; en mitad de ciclo se memoriza
                   s     -> START: solo si el coordinador lo admite (también
                            reinicia la inspección)
                   c     -> PALLET: solo cuando la cinta ya ha sacado el lleno
                   letra -> evento del alfabeto
        ----------------------------------------------------------------------
        """
        c, d = msg.codigo, msg.datos
        gc = self.G["coordinador"].estado
        if c == "d":
            self.sensor_plat = bool(d) and d[0] == "1"
            self.emitir()                               # reevalúa las condiciones
        elif c == "x":
            if gc == "C2":
                self.emitir("x", origen=origen)
            elif gc in ESTADOS_CICLO and not self.stop_memorizado:
                self.stop_memorizado = True
                self.log("[PC] STOP memorizado: la celda parará al acabar el ciclo")
        elif c == "s":
            if self.G["coordinador"].acepta("s"):
                self.emitir("s", origen=origen)
        elif c == "c":
            if self.G["pallet"].estado == "P4":
                self.emitir("c", origen=origen)
            else:
                self.log("[PC] PALLET ignorado: solo se acepta cuando la cinta ya ha sacado el pallet lleno")
        elif msg.es_evento():
            self.emitir(c, d, origen)
        elif c == P.ID:
            self.log("[PC] %s" % ",".join(d))

    # ==================================================================
    #  BUS DE EVENTOS
    # ==================================================================
    def emitir(self, e=None, datos=(), origen="PC"):
        """
        ----------------------------------------------------------------------
        Rutina   : emitir
        Propósito: Encola un evento y procesa todos los pendientes (incluidos
                   los que generen las acciones y las condiciones) de uno en
                   uno, para que cada evento sea atómico.
        ----------------------------------------------------------------------
        """
        if e:
            self._pend.append((e, tuple(datos), origen))
        if self._ocupado:
            return
        self._ocupado = True
        try:
            while True:
                if not self._pend:
                    self._condiciones()
                    if not self._pend:
                        break
                self._procesar(*self._pend.popleft())
        finally:
            self._ocupado = False
        self._actualizar_luz()

    def _procesar(self, e, datos, origen):
        """
        ----------------------------------------------------------------------
        Rutina   : _procesar
        Propósito: Composición síncrona de un evento:
                   1) transita en todos los autómatas que lo tienen
                   2) lo reenvía al nodo remoto cuya entrada es
                   3) tras 't' calcula la condición k/l del pallet
                   4) ejecuta las salidas de los estados en los que se entra
        ----------------------------------------------------------------------
        """
        entrados = []
        for n, g in self.G.items():
            if e not in g.alfabeto:
                continue
            x = g.estado
            y = g.transitar(e)
            if y is None:
                self.ignorados.append((n, e, x, origen))
                continue
            self.trazas[n].append(e)
            entrados.append((n, y))
            if self._csv_traza:
                self._csv_traza.writerow([time.strftime("%H:%M:%S"), n, x, e, y, origen])
        if not entrados:
            return
        self.traza.append(e)
        for nodo, entradas in ENTRADAS_REMOTAS.items():
            if e in entradas and origen != nodo and nodo in self.nodos and \
                    any(n in ESPEJO[nodo] for n, _ in entrados):
                self.nodos[nodo].enviar(e, *datos)
        self._datos_evento(e, datos, origen)
        for n, y in entrados:
            accion = self.acciones.get((n, y))
            if accion:
                accion()

    def _condiciones(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _condiciones
        Propósito: Eventos que dependen de un NIVEL o del estado de otro
                   autómata (se evalúan cuando no queda nada pendiente):
                   d : plataforma VACIA y sensor IR activo
                   x : STOP memorizado y coordinador en C2 (prioridad)
                   h : coordinador en C2 y pieza en la plataforma
                   l : coordinador en C8 y pallet con hueco (P0, P1 o P2)
        ----------------------------------------------------------------------
        """
        ga, gc, gp = self.G["alimentador"].estado, self.G["coordinador"].estado, self.G["pallet"].estado
        if ga == "A0" and self.sensor_plat:
            self._pend.append(("d", (), "SENSOR"))
        elif gc == "C2" and self.stop_memorizado:
            self.stop_memorizado = False
            self._pend.append(("x", (), "STOP"))
        elif gc == "C2" and ga == "A1":
            self._pend.append(("h", (), "ALIMENTADOR"))
        elif gc == "C8" and gp in ("P0", "P1", "P2"):
            self._pend.append(("l", (), "PALLET"))

    def _datos_evento(self, e, datos, origen):
        """Rutina _datos_evento: usa los datos y el significado de algunos eventos."""
        if e == "p":
            self.sensor_plat = False                 # el robot se ha llevado la pieza
        elif e in "yz":
            self.ultimo_res[0] = "1" if e == "z" else "0"
            self.log("[PC] INSP1: %s" % ("CON METAL" if e == "z" else "sin metal"))
        elif e in "kv":
            self.ultimo_res[1] = "OK" if e == "k" else "FALLO"
            self.log("[PC] INSP2: calidad %s" % ("OK" if e == "k" else "NO SUPERADA"))
        elif e == "e" and self.G["coordinador"].estado == "C12":
            self.ultimo_fallo = "%s (%s)" % (",".join(datos) or "error", origen)
        elif e == "t":
            self.empacados += 1
            self._registrar("OK", datos[0] if datos else "PALLET")
        elif e == "u":
            self.descartados += 1
            self.desc_ferroso += self.causa == "METAL"
            self.desc_calidad += self.causa == "CALIDAD"
            self._registrar("NOK", P.DESC)

    # ==================================================================
    #  SALIDAS DE CADA ESTADO (máquinas de Moore)
    # ==================================================================
    def _enviar(self, nodo, codigo, *datos):
        """Rutina _enviar: orden auxiliar a un nodo (si está conectado)."""
        if nodo in self.nodos:
            try:
                self.nodos[nodo].enviar(codigo, *datos)
            except Exception as exc:  # noqa: BLE001
                self.log("[PC] No se pudo enviar a %s: %s" % (nodo, exc))

    def _luz(self, modo):
        """Rutina _luz: ordena el modo de la baliza al Arduino del panel."""
        self._enviar("PANEL", P.LUZ, modo)

    def _plazo_estado(self):
        """Rutina _plazo_estado: arma el watchdog del estado actual del coordinador."""
        self._n_entrada += 1
        x = self.G["coordinador"].estado
        self._plazo = (x, self._n_entrada, time.time() + config.TIMEOUTS[x]) if x in config.TIMEOUTS else None

    def _vigilar(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _vigilar
        Propósito: Temporizadores del PC:
                   - fin de la evacuación del pallet (12 s) -> evento w
                   - tiempo máximo de cada estado del coordinador -> evento e
        ----------------------------------------------------------------------
        """
        if self._fin_evacuacion and time.time() >= self._fin_evacuacion:
            self._fin_evacuacion = None
            self.emitir("w", origen="TEMPORIZADOR")
        if self._plazo and time.time() > self._plazo[2] and self._plazo[1] == self._n_entrada:
            self._plazo = None
            self.log("[PC] TIMEOUT en %s" % self.G["coordinador"].nombre_estado())
            self.emitir("e", [P.ERR_TIMEOUT], "WATCHDOG")

    def _actualizar_luz(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _actualizar_luz
        Propósito: Modo de la baliza según el coordinador y el pallet:
                   FALLO > PARO > OFF/ESPERA > PALLET (cinta sacando el pallet
                   o falta pallet) > MARCHA. Solo se envía si cambia.
        ----------------------------------------------------------------------
        """
        gc, gp = self.G["coordinador"].estado, self.G["pallet"].estado
        modo = {"C12": "FALLO", "C11": "PARO", "C0": "OFF", "C1": "ESPERA"}.get(gc)
        if modo is None:
            modo = "PALLET" if gp in ("P3", "P4") else "MARCHA"
        if modo != self._luz_actual:
            self._luz_actual = modo
            self._luz(modo)

    def _coordinador_C0(self):
        self._plazo = None

    def _coordinador_C1(self):
        """C1 INICIANDO: calibrar el robot (la inspección se reinicia con s)."""
        self._plazo_estado()
        self._enviar("INSPECCION", P.PROB, config.PROB_FALLO_CALIDAD)
        self.emitir("i")

    def _coordinador_C2(self):
        """C2 ESPERA_PIEZA: celda en marcha esperando pieza en la plataforma."""
        self._plazo_estado()
        if self.t_marcha is None:
            self.t_marcha = time.time()
        self.estado_celda()

    def _coordinador_C3(self):
        """C3 PLAT_A_INSP1: el robot lleva la pieza al detector de metales."""
        self._plazo_estado()
        self.t_ciclo_ini = time.time()
        self.ultimo_res = ["", ""]
        self.emitir("m")

    def _coordinador_C4(self):
        """C4 INSPECCION_METAL: el Arduino mide >= 7 s (arranca solo con q)."""
        self._plazo_estado()

    def _coordinador_C5(self):
        """C5 INSP1_A_DESC: pieza con metal al descarte."""
        self._plazo_estado()
        self.causa = "METAL"
        self._enviar("PANEL", P.PITIDO)
        self.emitir("b")

    def _coordinador_C6(self):
        """C6 INSP1_A_INSP2: pieza sin metal al control de calidad."""
        self._plazo_estado()
        self.emitir("n")

    def _coordinador_C7(self):
        """C7 CONTROL_CALIDAD: el Arduino sortea el fallo (arranca solo con a)."""
        self._plazo_estado()

    def _coordinador_C8(self):
        """C8 ESPERA_PALLET: pieza conforme; si no hay hueco, se espera al operador."""
        self._plazo_estado()
        if self.G["pallet"].estado not in ("P0", "P1", "P2"):
            self.log("[PC] Pieza conforme esperando pallet vacío en la cinta")

    def _coordinador_C9(self):
        """C9 INSP2_A_PALLET: al hueco libre siguiente (P0 -> PAL1, P1 -> PAL2...)."""
        self._plazo_estado()
        self.emitir("j", [P.PALLET[int(self.G["pallet"].estado[1])]])

    def _coordinador_C10(self):
        """C10 INSP2_A_DESC: pieza con fallo de calidad al descarte."""
        self._plazo_estado()
        self.causa = "CALIDAD"
        self._enviar("PANEL", P.PITIDO)
        self.emitir("f")

    def _coordinador_C11(self):
        """C11 PARADA: parada ordenada."""
        self._plazo = None
        self.log("[PC] Celda PARADA. Pulse START para continuar.")
        self.informe()

    def _coordinador_C12(self):
        """C12 FALLO: se espera rearme con START."""
        self._plazo = None
        self.stop_memorizado = False
        self.log("[PC] !!! FALLO: %s. Retire las piezas sueltas y pulse START para rearmar."
                 % (self.ultimo_fallo or "?"))

    def _pallet_P3(self):
        """P3 EVACUANDO: pallet lleno; la cinta lo saca durante T_EVACUAR_PALLET s."""
        self.pallets += 1
        self._fin_evacuacion = time.time() + self.t_evacuar
        self._enviar("ROBOT", P.CINTA, "ON")
        self.log("[PC] *** PALLET %d COMPLETO: la cinta lo saca (%.0f s) ***" % (self.pallets, self.t_evacuar))
        self.informe()

    def _pallet_P4(self):
        """P4 SIN_PALLET: cinta parada; el operador pone un pallet vacío y pulsa PALLET."""
        self._fin_evacuacion = None
        self._enviar("ROBOT", P.CINTA, "OFF")
        self.log("[PC] Ponga un pallet VACÍO entre los topes de la cinta y pulse PALLET")

    def _lotes_L2(self):
        if self.trazas["lotes"].count("w") == modelos.OBJETIVO_PALLETS:
            self.log("[PC] >>> OBJETIVO CUMPLIDO: %d pallets con %d piezas descartadas <<<"
                     % (modelos.OBJETIVO_PALLETS, self.descartados))

    # ==================================================================
    #  REGISTRO DE PRODUCCIÓN
    # ==================================================================
    def _registrar(self, resultado, destino):
        """Rutina _registrar: anota cada pieza terminada en produccion.csv."""
        t = time.time() - self.t_ciclo_ini if self.t_ciclo_ini else 0.0
        self.tiempos.append(t)
        if self._csv_prod:
            self._csv_prod.writerow([time.strftime("%H:%M:%S"), self.empacados + self.descartados, resultado,
                                     self.ultimo_res[0], self.ultimo_res[1] or "-", destino, "%.1f" % t])
            self._f_prod.flush()

    def estado_celda(self):
        """Rutina estado_celda: una línea con el estado de todos los autómatas."""
        self.log("[PC] %s | %s | %s | %s | empacadas=%d descartadas=%d pallets=%d/%d" % (
            self.G["coordinador"].nombre_estado(), self.G["alimentador"].nombre_estado(),
            self.G["robot"].nombre_estado(), self.G["pallet"].nombre_estado(), self.empacados, self.descartados,
            self.pallets, modelos.OBJETIVO_PALLETS))

    def informe(self):
        """
        ----------------------------------------------------------------------
        Rutina   : informe
        Propósito: Resumen del lote: pallets, empacados, DESCARTADOS (y causa),
                   tiempo medio de ciclo y productividad.
        ----------------------------------------------------------------------
        """
        total = self.empacados + self.descartados
        medio = sum(self.tiempos) / len(self.tiempos) if self.tiempos else 0.0
        minutos = (time.time() - self.t_marcha) / 60 if self.t_marcha else 0.0
        self.log("=" * 66)
        self.log(" INFORME DE PRODUCCIÓN OCEANIX")
        self.log("  Pallets completados : %d / objetivo %d" % (self.pallets, modelos.OBJETIVO_PALLETS))
        self.log("  Piezas              : %d inspeccionadas, %d empacadas" % (total, self.empacados))
        self.log("  DESCARTADAS         : %d  (con metal: %d, fallo de calidad: %d)"
                 % (self.descartados, self.desc_ferroso, self.desc_calidad))
        self.log("  Tiempo medio ciclo  : %.1f s   Productividad: %.2f piezas/min"
                 % (medio, total / minutos if minutos > 0 else 0.0))
        self.log("=" * 66)

    def terminar(self):
        """Rutina terminar: detiene el bucle principal."""
        self._fin.set()


# =============================================================================
def consola(celda, panel_sim=None):
    """
    --------------------------------------------------------------------------
    Rutina   : consola
    Propósito: Hilo de teclado. Hace de panel de pulsadores y, en simulación,
               pone piezas en la plataforma (1 sin metal, 2 con metal).
    --------------------------------------------------------------------------
    """
    for linea in sys.stdin:
        k = linea.strip().lower()
        if k in ("s", "x", "c"):
            if panel_sim:
                panel_sim.pulsar(k)
            else:
                celda.cola.put(("TECLADO", P.Mensaje(k)))
        elif k in ("1", "2") and panel_sim:
            panel_sim.cargar(ferroso=(k == "2"))
        elif k == "e":
            celda.estado_celda()
            celda.informe()
        elif k == "fin":
            celda.terminar()
            return


def montar_simulacion(celda, puerto_robot, ciego=False, log=print, **tiempos):
    """
    --------------------------------------------------------------------------
    Rutina   : montar_simulacion
    Propósito: Crea la celda simulada en este proceso: mundo, nodo del robot
               con robot simulado y los dos Arduinos simulados.
               ciego=True: solo se simulan los Arduinos (robot real).
    Salidas  : (mundo, nodo, panel_sim, insp_sim)
    --------------------------------------------------------------------------
    """
    from simulacion import ArduinoInspeccionSim, ArduinoPanelSim, MundoSimulado, RobotSimulado
    from nodo_ned2 import NodoNed2
    mundo = MundoSimulado()
    nodo = None
    if not ciego:
        robot = RobotSimulado(mundo, log=log, **{k: v for k, v in tiempos.items() if k in ("t_mov", "t_cal")})
        nodo = NodoNed2(robot, puerto=puerto_robot, sensor_en_robot=(config.SENSOR_PLATAFORMA_EN == "NED2"), log=log)
        threading.Thread(target=nodo.servir, daemon=True).start()
        nodo.listo.wait(5)
    insp = ArduinoInspeccionSim(mundo, celda.recibir_de("INSPECCION"), ciego=ciego, log=log,
                                **{k: v for k, v in tiempos.items() if k in ("t_insp", "semilla")})
    panel = ArduinoPanelSim(mundo, celda.recibir_de("PANEL"), insp, ciego=ciego, log=log)
    return mundo, nodo, panel, insp


def main():
    """Rutina main: monta la celda (real, simulada o mixta) y arranca el bucle."""
    ap = argparse.ArgumentParser(description="Celda OCEANIX - programa principal")
    ap.add_argument("--sim", action="store_true", help="todo simulado")
    ap.add_argument("--sin-arduinos", action="store_true", help="robot real, Arduinos simulados")
    ap.add_argument("--robot-host", default=config.NODO_ROBOT_HOST)
    ap.add_argument("--robot-puerto", type=int, default=config.NODO_ROBOT_PUERTO)
    a = ap.parse_args()

    celda = Celda(carpeta_logs=config.CARPETA_LOGS, mostrar_espejos=not a.sim)
    panel_sim = None
    if a.sim or a.sin_arduinos:
        _, _, panel_sim, insp_sim = montar_simulacion(celda, a.robot_puerto, ciego=a.sin_arduinos)
        celda.nodos["INSPECCION"], celda.nodos["PANEL"] = insp_sim, panel_sim
    else:
        puertos = {"INSPECCION": config.ARDUINO_INSPECCION_PUERTO, "PANEL": config.ARDUINO_PANEL_PUERTO}
        if "AUTO" in puertos.values():
            detectados = detectar_arduinos()
            puertos = {k: (detectados.get(k) if v == "AUTO" else v) for k, v in puertos.items()}
        for nombre, puerto in puertos.items():
            if not puerto:
                sys.exit("No encuentro el Arduino %s. Revisad el cable o poned su puerto en config.py" % nombre)
            celda.nodos[nombre] = EnlaceSerie(puerto, nombre, celda.recibir_de(nombre))
    rob = EnlaceRobot(a.robot_host, a.robot_puerto, celda.recibir_de("ROBOT"), celda.robot_desconectado)
    celda.nodos["ROBOT"] = rob
    for enlace in celda.nodos.values():
        enlace.abrir()

    print(__doc__.split("Teclado")[1].split("=====")[0])
    threading.Thread(target=consola, args=(celda, panel_sim), daemon=True).start()
    try:
        celda.bucle()
    except KeyboardInterrupt:
        pass
    finally:
        celda.terminar()
        for enlace in celda.nodos.values():
            enlace.cerrar()
        celda.informe()


if __name__ == "__main__":
    main()
