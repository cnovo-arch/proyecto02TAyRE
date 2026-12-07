# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : supervisor.py
 Proyecto : Celda robotizada OCEANIX S.A. "Inspección y empaque" - TAyRE
 Propósito: PROGRAMA PRINCIPAL DE LA CELDA (PC). Ejecuta los autómatas de
            modelos.py, los sincroniza mediante un BUS DE EVENTOS y decide
            qué orden da al robot (CONTROL SUPERVISOR):

              autómata        dónde se ejecuta         en el PC
              G_C  coordinador          PC                    real
              G_A  alimentador (PLAT)   PC                    real
              G_P  pallet + cinta       PC (cinta vía Ned2)   real
              G_L  lotes                PC                    real
              G_R  robot                nodo_ned2.py          espejo (copia)
              G_I1 puesto INSP1         Arduino 1             espejo (copia)
              G_I2 puesto INSP2         Arduino 1             espejo (copia)

            Cada evento (una letra) se aplica a TODOS los autómatas que lo
            tienen en su alfabeto (composición síncrona). Después se ejecutan
            las salidas de los estados en los que se ha entrado (máquinas de
            Moore) y los eventos que son entrada de otro nodo se le envían.

            Política (v3, inspección en paralelo): cuando el robot está libre
            y la celda en MARCHA, se elige la primera orden POSIBLE de:
              1) sacar el resultado más antiguo (j/g al pallet si es válida y
                 hay hueco, b/f al cubo si es rechazada)
              2) llevar la pieza de la plataforma a INSP1 (m) o a INSP2 (n)
            Así, mientras INSP1 mide 7 s, si llega otra pieza va a INSP2; y si
            no llega ninguna, el robot recoge INSP1 en cuanto tiene resultado.

            Arduino 1 (INSPECCION): INSP1 e INSP2, detector de metales
                                    (>= 7 s) + fallo aleatorio de calidad.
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

# Eventos que cada nodo remoto recibe como ENTRADA (se le reenvían si su copia los acepta)
ENTRADAS_REMOTAS = {"ROBOT": set("imnjbgf"), "INSPECCION": set("imnqajbgf")}
# Avisos informativos (no cambian su autómata): el Arduino de inspección sabe así
# cuándo el robot está cerca del detector (de p a q/a y de j/b/g/f a t/u)
AVISOS_REMOTOS = {"INSPECCION": set("ptu")}
ESPEJO = {"ROBOT": ("robot",), "INSPECCION": ("inspeccion1", "inspeccion2")}
PUESTO_DE = {"m": "1", "q": "1", "y": "1", "z": "1", "j": "1", "b": "1",
             "n": "2", "a": "2", "k": "2", "v": "2", "g": "2", "f": "2"}
MOVIMIENTO = ("R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10")


class Celda:
    """
    --------------------------------------------------------------------------
    Clase    : Celda
    Propósito: Bus de eventos + autómatas del PC + política de órdenes +
               acciones de cada estado.
    Variables: sensor_plat   último valor del sensor de la plataforma
               puesto        {"1"/"2": pieza que hay en ese puesto}
               resultados    puestos con resultado, del más antiguo al más nuevo
               en_mano       puesto de la pieza que lleva el robot al pallet/cubo
               traza / trazas eventos aceptados (global y por autómata)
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
        self.puesto, self.resultados, self.en_mano = {}, [], None
        self.traza, self.trazas, self.ignorados = [], {n: [] for n in self.G}, []
        self.empacados = self.descartados = self.desc_ferroso = self.desc_calidad = self.pallets = 0
        self.n_piezas, self.ultimo_fallo = 0, ""
        self.t_marcha, self.tiempos = None, []
        self._t_entrada = {n: time.time() for n in self.G}
        self._timeout_dado = None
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
                self._csv_prod.writerow(["hora", "pieza", "puesto", "resultado", "causa", "destino", "t_ciclo_s"])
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
                   s / x -> START / STOP: solo si el coordinador los admite
                   c     -> PALLET: solo cuando la cinta ya ha sacado el lleno
                   letra -> evento del alfabeto
        ----------------------------------------------------------------------
        """
        c, d = msg.codigo, msg.datos
        if c == "d":
            self.sensor_plat = bool(d) and d[0] == "1"
            self.emitir()                               # reevalúa las condiciones
        elif c in ("s", "x"):
            if self.G["coordinador"].acepta(c):
                self.emitir(c, origen=origen)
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
                   los que generen las acciones, las condiciones y la
                   política) de uno en uno, para que cada evento sea atómico.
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

    def habilitado(self, e):
        """Rutina habilitado: True si TODOS los autómatas con 'e' en su alfabeto lo admiten."""
        return all(g.acepta(e) for g in self.G.values() if e in g.alfabeto)

    def _procesar(self, e, datos, origen):
        """
        ----------------------------------------------------------------------
        Rutina   : _procesar
        Propósito: Composición síncrona de un evento:
                   1) transita en todos los autómatas que lo tienen
                   2) lo reenvía a los nodos remotos que lo usan
                   3) usa los datos del evento (contadores, resultados)
                   4) ejecuta las salidas de los estados en los que se entra
        ----------------------------------------------------------------------
        """
        entrados, aceptado_por = [], set()
        for n, g in self.G.items():
            if e not in g.alfabeto:
                continue
            x = g.estado
            y = g.transitar(e)
            if y is None:
                self.ignorados.append((n, e, x, origen))
                continue
            self.trazas[n].append(e)
            aceptado_por.add(n)
            if y != x:
                entrados.append((n, y))
                self._t_entrada[n] = time.time()
            if self._csv_traza:
                self._csv_traza.writerow([time.strftime("%H:%M:%S"), n, x, e, y, origen])
        if not aceptado_por:
            return
        self.traza.append(e)
        for nodo in self.nodos:
            if origen == nodo:
                continue
            if (e in ENTRADAS_REMOTAS.get(nodo, ()) and aceptado_por & set(ESPEJO.get(nodo, ()))) \
                    or e in AVISOS_REMOTOS.get(nodo, ()):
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
        Propósito: Eventos que genera el PC cuando no queda nada pendiente:
                   d : plataforma VACIA y sensor IR activo (nivel)
                   orden del robot elegida por la política (si hay alguna)
        ----------------------------------------------------------------------
        """
        if self.G["alimentador"].estado == "A0" and self.sensor_plat:
            self._pend.append(("d", (), "SENSOR"))
            return
        orden = self._politica()
        if orden:
            self._pend.append(orden + ("SUPERVISOR",))

    def _politica(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _politica
        Propósito: Elige la orden del robot entre las HABILITADAS en la
                   composición (robot libre, celda en MARCHA, puesto y pallet
                   en el estado adecuado):
                   1) sacar el resultado más antiguo: pallet (j/g) si es
                      válida y hay hueco; cubo (b/f) si es rechazada
                   2) cargar INSP1 (m) y, si está ocupado, INSP2 (n)
        Salidas  : (evento, datos) o None
        ----------------------------------------------------------------------
        """
        if self.G["coordinador"].estado != "C2" or self.G["robot"].estado != "R2":
            return None
        for k in self.resultados:
            e = modelos.ORDEN_SACAR[k][self.puesto[k]["res"]]
            if self.habilitado(e):
                if e in "jg":
                    return e, (P.PALLET[int(self.G["pallet"].estado[1])],)
                return e, ()
        for e in modelos.ORDEN_CARGAR:
            if self.habilitado(e):
                return e, ()
        return None

    def _datos_evento(self, e, datos, origen):
        """Rutina _datos_evento: usa los datos y el significado de algunos eventos."""
        k = PUESTO_DE.get(e)
        if e == "p":
            self.sensor_plat = False                 # el robot se ha llevado la pieza
        elif e in "mn":
            self.n_piezas += 1
            self.puesto[k] = {"n": self.n_piezas, "t0": time.time(), "res": None, "causa": ""}
            self.log("[PC] Pieza %d: plataforma -> INSP%s" % (self.n_piezas, k))
        elif e in "yzkv":
            pieza = self.puesto.setdefault(k, {"n": 0, "t0": time.time()})
            pieza["res"] = "VALIDA" if e in "yk" else "RECHAZO"
            pieza["causa"] = "" if e in "yk" else (datos[0] if datos else P.CAUSA_METAL)
            self.resultados.append(k)
            self.log("[PC] INSP%s: pieza %d %s" % (k, pieza["n"], "VÁLIDA" if e in "yk"
                                                   else "RECHAZADA (%s)" % pieza["causa"]))
            if e in "zv":
                self._enviar("PANEL", P.PITIDO)
        elif e in "jbgf":
            self.resultados.remove(k)
            self.en_mano = k
        elif e == "t":
            self.empacados += 1
            self._registrar("OK", datos[0] if datos else "PALLET")
        elif e == "u":
            self.descartados += 1
            causa = self.puesto.get(self.en_mano, {}).get("causa", "")
            self.desc_ferroso += causa == P.CAUSA_METAL
            self.desc_calidad += causa == P.CAUSA_CALIDAD
            self._registrar("NOK", P.DESC)
        elif e == "i":
            self.puesto, self.resultados, self.en_mano = {}, [], None
        elif e == "e" and self.G["coordinador"].estado == "C4":
            self.ultimo_fallo = "%s (%s)" % (",".join(datos) or "error", origen)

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

    def _vigilar(self):
        """
        ----------------------------------------------------------------------
        Rutina   : _vigilar
        Propósito: Temporizadores del PC:
                   - fin de la evacuación del pallet (12 s) -> evento w
                   - watchdog: calibración, movimiento del robot o medida de
                     un puesto que duran más de config.TIMEOUTS -> evento e
        ----------------------------------------------------------------------
        """
        ahora = time.time()
        if self._fin_evacuacion and ahora >= self._fin_evacuacion:
            self._fin_evacuacion = None
            self.emitir("w", origen="TEMPORIZADOR")
        if self.G["coordinador"].estado not in ("C1", "C2", "C3"):
            return
        vigilados = [("robot", "R1", "R1"), ("robot", MOVIMIENTO, "MOVIMIENTO"),
                     ("inspeccion1", "I2", "MEDIDA"), ("inspeccion2", "Q2", "MEDIDA")]
        for n, estados, clave in vigilados:
            x = self.G[n].estado
            marca = (n, x, self._t_entrada[n])
            if x in estados and ahora - self._t_entrada[n] > config.TIMEOUTS[clave] and marca != self._timeout_dado:
                self._timeout_dado = marca
                self.log("[PC] TIMEOUT en %s" % self.G[n].nombre_estado())
                self.emitir("e", [P.ERR_TIMEOUT], "WATCHDOG")
                return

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
        modo = {"C4": "FALLO", "C3": "PARO", "C0": "OFF", "C1": "ESPERA"}.get(gc)
        if modo is None:
            modo = "PALLET" if gp in ("P3", "P4") else "MARCHA"
        if modo != self._luz_actual:
            self._luz_actual = modo
            self._luz(modo)

    def _coordinador_C1(self):
        """C1 INICIANDO: calibrar el robot y vaciar los puestos (orden i)."""
        self._enviar("INSPECCION", P.PROB, config.PROB_FALLO_CALIDAD)
        self.emitir("i")

    def _coordinador_C2(self):
        """C2 MARCHA: el supervisor da órdenes en cuanto el robot queda libre."""
        if self.t_marcha is None:
            self.t_marcha = time.time()
        self.estado_celda()

    def _coordinador_C3(self):
        """C3 PARADA: no se dan órdenes nuevas (el robot acaba la que tenga)."""
        self.log("[PC] Celda PARADA: el robot termina el movimiento en curso. Pulse START para continuar.")
        self.informe()

    def _coordinador_C4(self):
        """C4 FALLO: se espera rearme con START."""
        self.log("[PC] !!! FALLO: %s. Retire las piezas de la pinza, INSP1 e INSP2 y pulse START para rearmar."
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
        self.log("[PC] >>> OBJETIVO CUMPLIDO: %d pallets con %d piezas descartadas <<<"
                 % (modelos.OBJETIVO_PALLETS, self.descartados))

    # ==================================================================
    #  REGISTRO DE PRODUCCIÓN
    # ==================================================================
    def _registrar(self, resultado, destino):
        """Rutina _registrar: anota cada pieza terminada en produccion.csv."""
        pieza = self.puesto.pop(self.en_mano, None) or {"n": 0, "t0": time.time(), "causa": ""}
        t = time.time() - pieza["t0"]
        self.tiempos.append(t)
        self.log("[PC] Pieza %d de INSP%s -> %s" % (pieza["n"], self.en_mano, destino))
        if self._csv_prod:
            self._csv_prod.writerow([time.strftime("%H:%M:%S"), pieza["n"], "INSP%s" % self.en_mano, resultado,
                                     pieza["causa"] or "-", destino, "%.1f" % t])
            self._f_prod.flush()
        self.en_mano = None

    def estado_celda(self):
        """Rutina estado_celda: una línea con el estado de todos los autómatas."""
        self.log("[PC] %s | %s | %s | INSP1 %s | INSP2 %s | %s | empacadas=%d descartadas=%d pallets=%d/%d" % (
            self.G["coordinador"].nombre_estado(), self.G["alimentador"].nombre_estado(),
            self.G["robot"].nombre_estado(), self.G["inspeccion1"].nombre_estado(),
            self.G["inspeccion2"].nombre_estado(), self.G["pallet"].nombre_estado(), self.empacados,
            self.descartados, self.pallets, modelos.OBJETIVO_PALLETS))

    def informe(self):
        """
        ----------------------------------------------------------------------
        Rutina   : informe
        Propósito: Resumen del lote: pallets, empacados, DESCARTADOS (y causa),
                   tiempo medio por pieza y productividad.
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
        self.log("  Tiempo medio/pieza  : %.1f s   Productividad: %.2f piezas/min"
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
