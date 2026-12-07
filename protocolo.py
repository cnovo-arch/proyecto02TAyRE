# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : protocolo.py
 Propósito: LENGUAJE de intercambio de información de la celda OCEANIX
            (PC <-> nodo del Ned2 por TCP, PC <-> Arduinos por USB-serie).

 Regla única: una línea de texto ASCII por mensaje

        <código>[,<dato1>,<dato2>...]\\n

   - Si <código> es UNA LETRA MINÚSCULA, es un EVENTO del alfabeto de los
     autómatas (modelos.EVENTOS), la misma letra que en JFLAP.
       ej.  "m"            PC -> robot   : llevar la pieza de la plataforma a INSP1
            "j,PAL2"       PC -> robot   : llevar la pieza válida de INSP1 al hueco 2 del pallet
            "z,METAL"      insp. -> PC   : INSP1 rechaza la pieza: metal (tras >= 7 s)
            "v,CALIDAD"    insp. -> PC   : INSP2 rechaza la pieza: fallo aleatorio de calidad
            "d,1"          panel -> PC   : sensor de la plataforma activo
   - Si <código> es una PALABRA EN MAYÚSCULAS, es una orden auxiliar que no
     es un evento de ningún autómata (actuadores, consultas):
            "CINTA,ON|OFF"  PC -> robot   : motor de la cinta (sacar el pallet lleno)
            "LUZ,<modo>"    PC -> panel   : baliza (OFF MARCHA ESPERA PALLET PARO FALLO)
            "PITIDO"        PC -> panel   : pitido corto (pieza rechazada)
            "PROB,<0..100>" PC -> insp.   : % de fallos aleatorios de calidad
            "?"             PC -> todos   : identificación -> "ID,<nodo>,<estado>"
   - Las líneas que empiezan por '#' son mensajes de depuración (se muestran
     pero no se procesan).
==============================================================================
"""

# Órdenes auxiliares
CINTA = "CINTA"
LUZ = "LUZ"
PITIDO = "PITIDO"
PROB = "PROB"
CONSULTA = "?"
ID = "ID"

MODOS_LUZ = ("OFF", "MARCHA", "ESPERA", "PALLET", "PARO", "FALLO")
NODOS = ("ROBOT", "INSPECCION", "PANEL")

# Lugares de la celda (posiciones.json)
PLAT, INSP1, INSP2, DESC, ESPERA = "PLAT", "INSP1", "INSP2", "DESC", "ESPERA"
PALLET = ("PAL1", "PAL2", "PAL3")

# Causas de rechazo (dato de z / v)
CAUSA_METAL, CAUSA_CALIDAD = "METAL", "CALIDAD"

# Códigos de error
ERR_MOVIMIENTO = "MOVIMIENTO"
ERR_CALIBRACION = "CALIBRACION"
ERR_ORDEN = "ORDEN_INVALIDA"
ERR_ESTADO = "ESTADO_INCORRECTO"
ERR_TIMEOUT = "TIMEOUT"
ERR_ENLACE = "ENLACE"


class Mensaje:
    """
    --------------------------------------------------------------------------
    Clase    : Mensaje
    Propósito: Mensaje decodificado: código (letra de evento o palabra) y
               lista de datos.
    --------------------------------------------------------------------------
    """

    def __init__(self, codigo, datos=None):
        self.codigo = codigo
        self.datos = list(datos or [])

    def es_evento(self):
        """Rutina es_evento: True si el código es una letra minúscula (evento)."""
        return len(self.codigo) == 1 and self.codigo.islower()

    def __repr__(self):
        return "Mensaje(%s)" % ",".join([self.codigo] + self.datos)

    def __eq__(self, otro):
        return isinstance(otro, Mensaje) and (self.codigo, self.datos) == (otro.codigo, otro.datos)


def codificar(codigo, *datos):
    """
    --------------------------------------------------------------------------
    Rutina   : codificar
    Propósito: Construye la línea a enviar: "codigo,dato1,dato2\\n".
    Errores  : ValueError si algún campo está vacío o lleva ',' o saltos.
    --------------------------------------------------------------------------
    """
    campos = [str(codigo)] + [str(d) for d in datos]
    for c in campos:
        if c == "" or any(r in c for r in ",\n\r"):
            raise ValueError("Campo no válido: %r" % c)
    return ",".join(campos) + "\n"


def decodificar(linea):
    """
    --------------------------------------------------------------------------
    Rutina   : decodificar
    Propósito: Convierte una línea recibida en Mensaje.
    Salidas  : Mensaje, o None si la línea está vacía o es de depuración ('#').
    --------------------------------------------------------------------------
    """
    linea = linea.strip()
    if not linea or linea.startswith("#"):
        return None
    campos = [c.strip() for c in linea.split(",")]
    return Mensaje(campos[0], campos[1:])
