# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : automata.py
 Propósito: Implementación genérica de un AUTÓMATA DE ESTADOS FINITOS
            DETERMINISTA para modelar sistemas de eventos discretos:

                    G = (X, E, f, x0, Xm)

            X  : conjunto de estados
            E  : conjunto de eventos
            f  : función de transición  f: X x E -> X  (parcial)
            x0 : estado inicial
            Xm : conjunto de estados marcados

            La misma clase la usan el Supervisor, el nodo del robot Ned2 y el
            simulador de la estación de inspección, de forma que el código
            ejecuta EXACTAMENTE el modelo formal que aparece en el informe.
==============================================================================
"""
import csv
import os
import threading
import time


class Automata:
    """
    --------------------------------------------------------------------------
    Clase    : Automata
    Propósito: Autómata determinista con acciones de entrada a estado y
               registro (traza) de todas las transiciones en CSV.
    Entradas : nombre       -> nombre del autómata (str)
               estados      -> dict {id_estado: (nombre, significado[, salidas])}
               eventos      -> dict {id_evento: descripción}
               transiciones -> lista de tuplas (origen, evento, destino[, acción])
               inicial      -> id del estado inicial x0
               marcados     -> iterable con los estados marcados Xm
               fichero_traza-> ruta CSV donde se registra la traza (opcional)
    --------------------------------------------------------------------------
    """

    def __init__(self, nombre, estados, eventos, transiciones, inicial,
                 marcados, fichero_traza=None, log=print):
        self.nombre = nombre
        self.estados = dict(estados)
        self.eventos = dict(eventos)
        self.transiciones = list(transiciones)
        self.inicial = inicial
        self.marcados = set(marcados)
        self.f = {}
        for t in self.transiciones:
            x, e, y = t[0], t[1], t[2]
            if (x, e) in self.f:
                raise ValueError("%s: transición no determinista en (%s,%s)" % (nombre, x, e))
            self.f[(x, e)] = y
        self.alfabeto = {e for (_, e) in self.f}
        self.validar()
        self.estado = inicial
        self.avisar_ignorados = False   # True: muestra los eventos ignorados
        self.al_entrar = {}          # {estado: función()} acciones de entrada
        self._lock = threading.RLock()
        self._log = log
        self._traza = None
        if fichero_traza:
            nuevo = not os.path.exists(fichero_traza)
            self._traza = open(fichero_traza, "a", newline="", encoding="utf-8")
            self._csv = csv.writer(self._traza)
            if nuevo:
                self._csv.writerow(["hora", "automata", "origen", "evento", "destino"])

    # ------------------------------------------------------------------
    def validar(self):
        """
        ----------------------------------------------------------------------
        Rutina   : validar
        Propósito: Comprueba la coherencia del modelo formal (estados y
                   eventos declarados, x0 y Xm contenidos en X, todos los
                   estados alcanzables desde x0).
        Errores  : ValueError si el modelo no es coherente.
        ----------------------------------------------------------------------
        """
        if self.inicial not in self.estados:
            raise ValueError("%s: estado inicial desconocido" % self.nombre)
        if not self.marcados <= set(self.estados):
            raise ValueError("%s: estados marcados desconocidos" % self.nombre)
        for (x, e), y in self.f.items():
            if x not in self.estados or y not in self.estados:
                raise ValueError("%s: estado desconocido en (%s,%s)->%s" % (self.nombre, x, e, y))
            if e not in self.eventos:
                raise ValueError("%s: evento desconocido %s" % (self.nombre, e))
        alcanzables, pila = {self.inicial}, [self.inicial]
        while pila:
            x = pila.pop()
            for (o, e), y in self.f.items():
                if o == x and y not in alcanzables:
                    alcanzables.add(y)
                    pila.append(y)
        no_alc = set(self.estados) - alcanzables
        if no_alc:
            raise ValueError("%s: estados no alcanzables %s" % (self.nombre, sorted(no_alc)))

    # ------------------------------------------------------------------
    def habilitados(self, estado=None):
        """
        ----------------------------------------------------------------------
        Rutina   : habilitados
        Propósito: Devuelve los eventos activos Γ(x) en el estado indicado.
        Entradas : estado (opcional, por defecto el actual).
        Salidas  : lista de ids de evento.
        ----------------------------------------------------------------------
        """
        x = self.estado if estado is None else estado
        return [e for (o, e) in self.f if o == x]

    def acepta(self, evento):
        """Rutina acepta: True si f(estado_actual, evento) está definida."""
        return (self.estado, evento) in self.f

    def salidas(self, x=None):
        """Rutina salidas: texto de las salidas (Moore) del estado."""
        x = self.estado if x is None else x
        return self.estados[x][2] if len(self.estados[x]) > 2 else ""

    def nombre_estado(self, x=None):
        """Rutina nombre_estado: texto 'Sx NOMBRE' del estado (actual por defecto)."""
        x = self.estado if x is None else x
        return "%s %s" % (x, self.estados[x][0])

    def en_marcado(self):
        """Rutina en_marcado: True si el estado actual pertenece a Xm."""
        return self.estado in self.marcados

    # ------------------------------------------------------------------
    def transitar(self, evento):
        """
        ----------------------------------------------------------------------
        Rutina   : transitar
        Propósito: Aplica f(x, e) SIN ejecutar la acción de entrada (la
                   ejecuta quien llama, cuando todos los autómatas que
                   comparten el evento ya han transitado).
        Salidas  : nuevo estado, o None si el evento se ignora.
        ----------------------------------------------------------------------
        """
        with self._lock:
            x = self.estado
            if (x, evento) not in self.f:
                if self.avisar_ignorados:
                    self._log("[%s] evento '%s' ignorado en %s" % (self.nombre, evento, self.nombre_estado()))
                return None
            y = self.f[(x, evento)]
            self.estado = y
            if x != y:
                self._log("[%s] %s --%s--> %s" % (self.nombre, self.nombre_estado(x), evento, self.nombre_estado(y)))
            if self._traza:
                self._csv.writerow([time.strftime("%H:%M:%S"), self.nombre, x, evento, y])
                self._traza.flush()
            return y

    def entrar(self, estado=None):
        """Rutina entrar: ejecuta la acción de entrada (salidas Moore) del estado."""
        accion = self.al_entrar.get(self.estado if estado is None else estado)
        if accion:
            accion()

    def disparar(self, evento):
        """
        ----------------------------------------------------------------------
        Rutina   : disparar
        Propósito: Aplica la función de transición f(x, e). Si la transición
                   existe, cambia de estado, la registra en la traza y ejecuta
                   la acción de entrada del nuevo estado.
        Entradas : evento (id de evento).
        Salidas  : True si hubo transición, False si el evento no está
                   habilitado en el estado actual (se ignora y se avisa).
        ----------------------------------------------------------------------
        """
        with self._lock:
            x = self.estado
            if (x, evento) not in self.f:
                # Igual que en el semáforo: un evento que no importa en este
                # estado se ignora y el autómata sigue donde estaba.
                if self.avisar_ignorados:
                    self._log("[%s] evento '%s' ignorado en %s" % (self.nombre, evento, self.nombre_estado()))
                return False
            y = self.f[(x, evento)]
            self.estado = y
            self._log("[%s] %s --%s--> %s" % (self.nombre, self.nombre_estado(x), evento, self.nombre_estado(y)))
            if self._traza:
                self._csv.writerow([time.strftime("%H:%M:%S"), self.nombre, x, evento, y])
                self._traza.flush()
            accion = self.al_entrar.get(y)
        if accion:
            accion()
        return True

    def reiniciar(self):
        """Rutina reiniciar: vuelve al estado inicial x0 sin ejecutar acciones."""
        with self._lock:
            self.estado = self.inicial

    def cerrar(self):
        """Rutina cerrar: cierra el fichero de traza."""
        if self._traza:
            self._traza.close()
            self._traza = None
