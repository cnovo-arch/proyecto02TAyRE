# -*- coding: utf-8 -*-
"""
==============================================================================
 Asignatura: TAyRE
 Programa  : robot_ned2_io.py        (PROGRAMA DEL ROBOT Ned2)
 Proyecto  : Celda robotizada OCEANIX S.A. "Inspección y empaque"
 Realizado por: Laura Alonso, Carlos Novo, Teo Losada y Álvaro Martínez

 Igual que IoTP04E04.py de la práctica 4: se ejecuta en el ORDENADOR conectado
 al Ned2 (cable Ethernet o Wi-Fi del robot, librería pyniryo) y recibe las
 órdenes del ARDUINO SUPERVISOR por cables (entradas digitales DI1-DI3).
 Informa de su estado por las salidas DO1-DO2. En cada acción pone el anillo
 LED de un color y dice en inglés lo que va a hacer.

 Orden (Arduino -> Ned2, DI3 DI2 DI1)        Qué hace
   000  sin orden
   001  m  plataforma -> INSP1                 "Fetching a piece for inspection one"
   010  n  plataforma -> INSP2                 "Fetching a piece for inspection two"
   011  j  INSP1 -> hueco libre del pallet      "Inspection one passed. Packing"
   100  b  INSP1 -> cubo de descarte           "Inspection one rejected. Discarding"
   101  g  INSP2 -> hueco libre del pallet      "Inspection two passed. Packing"
   110  f  INSP2 -> cubo de descarte           "Inspection two rejected. Discarding"
   111  i  calibrar / rearmar e ir a ESPERA    "Calibrating"

 Estado (Ned2 -> Arduino, DO2 DO1)
   00 INICIANDO (espera la orden 111)   01 DISPONIBLE   10 OCUPADO   11 ERROR
 DO3: copia del sensor IR de la plataforma (solo si SENSOR_PLATAFORMA_EN = "NED2")

 Protocolo (como en P04E02): DISPONIBLE -> el Arduino pone la orden -> el
 robot la lee y pasa a OCUPADO -> el Arduino la retira (000) -> el robot
 termina, comprueba que ve 000 y vuelve a DISPONIBLE.

 La cinta: al dejar la 3ª pieza en el pallet, el robot enciende la cinta
 T_EVACUAR_PALLET segundos para sacar el pallet lleno y la para él solo.

 Modelo DES externo (G_R de modelos.py / jflap/2_robot.jff):
   INICIANDO -111-> OCUPADO (calibrando) -fin-> DISPONIBLE
   DISPONIBLE -orden-> OCUPADO -fin-> DISPONIBLE
   OCUPADO -fallo-> ERROR -111-> OCUPADO (rearme)

 Uso:  python robot_ned2_io.py            (IP de config.py; el pallet empieza vacío)
       python robot_ned2_io.py --ip 10.10.10.10
       python robot_ned2_io.py --hueco 2  (si se relanza con el pallet a medias:
                                           el Supervisor dice qué número poner)
==============================================================================
"""
import argparse
import time

import config
from robot_ned2 import RobotNed2Real

# Estados externos (DO2 DO1)
INICIANDO, DISPONIBLE, OCUPADO, ERROR = 0, 1, 2, 3
NOMBRE_ESTADO = {INICIANDO: "00 INICIANDO", DISPONIBLE: "01 DISPONIBLE", OCUPADO: "10 OCUPADO", ERROR: "11 ERROR"}

# Órdenes (DI3 DI2 DI1)
SIN_ORDEN, ORD_M, ORD_N, ORD_J, ORD_B, ORD_G, ORD_F, ORD_INICIAR = range(8)

# Colores del anillo [R, G, B]
BLANCO, AMARILLO, CIAN = [255, 255, 255], [255, 200, 0], [0, 200, 255]
AZUL, VERDE, MAGENTA = [0, 0, 255], [0, 255, 0], [255, 0, 255]
NARANJA, ROJO = [255, 110, 0], [255, 0, 0]

# Orden -> (nombre, color, frase en inglés, fases [(acción, lugar)])
#   acción "coger" / "dejar"; lugar None en "dejar" = hueco libre del pallet
ORDENES = {
    ORD_M: ("m PLAT->INSP1", AZUL, "Fetching a piece for inspection one",
            [("coger", "PLAT"), ("dejar", "INSP1"), ("espera", None)]),
    ORD_N: ("n PLAT->INSP2", AZUL, "Fetching a piece for inspection two",
            [("coger", "PLAT"), ("dejar", "INSP2"), ("espera", None)]),
    ORD_J: ("j INSP1->PALLET", VERDE, "Inspection one passed. Packing",
            [("coger", "INSP1"), ("dejar", None)]),
    ORD_B: ("b INSP1->CUBO", MAGENTA, "Inspection one rejected. Discarding",
            [("coger", "INSP1"), ("dejar", "DESC"), ("espera", None)]),
    ORD_G: ("g INSP2->PALLET", VERDE, "Inspection two passed. Packing",
            [("coger", "INSP2"), ("dejar", None)]),
    ORD_F: ("f INSP2->CUBO", MAGENTA, "Inspection two rejected. Discarding",
            [("coger", "INSP2"), ("dejar", "DESC"), ("espera", None)]),
}
HUECOS = ("PAL1", "PAL2", "PAL3")


class RobotCelda:
    """
    --------------------------------------------------------------------------
    Clase    : RobotCelda
    Propósito: Autómata del robot visto desde fuera (INICIANDO, DISPONIBLE,
               OCUPADO, ERROR) + ejecución de cada orden + cinta + voz.
    Variables: estado   estado externo que se informa por DO2 DO1
               hueco    siguiente hueco del pallet (0, 1, 2)
               fin_cinta instante en que hay que parar la cinta (o None)
    --------------------------------------------------------------------------
    """

    def __init__(self, driver, log=print, voz=config.VOZ):
        self.d = driver
        self.log = log
        self.voz = voz
        self.estado = INICIANDO
        self.hueco = 0
        self.fin_cinta = None
        self._ir = None

    # ----------------------------------------------------------- entradas/salidas
    def informar(self, estado):
        """
        ----------------------------------------------------------------------
        Rutina   : informar
        Propósito: Escribe el estado externo en DO2 (bit 1) y DO1 (bit 0).
                   Los dos pines no cambian a la vez: primero se BAJAN los que
                   pasan a LOW y después se SUBEN los que pasan a HIGH, para
                   que el estado intermedio sea siempre 00 y nunca 11 (ERROR).
        ----------------------------------------------------------------------
        """
        from pyniryo import PinID, PinState
        r = self.d.robot
        bits = ((PinID.DO2, bool(estado & 2)), (PinID.DO1, bool(estado & 1)))
        for pin, alto in bits:
            if not alto:
                r.digital_write(pin, PinState.LOW)
        for pin, alto in bits:
            if alto:
                r.digital_write(pin, PinState.HIGH)
        if estado != self.estado:
            self.log("[NED2] Estado: %s" % NOMBRE_ESTADO[estado])
        self.estado = estado

    def _leer_bits(self):
        """Rutina _leer_bits: lectura de DI3 DI2 DI1 como número 0..7 (bit2*4 + bit1*2 + bit0)."""
        from pyniryo import PinID, PinState
        r = self.d.robot
        return sum(peso for peso, pin in ((4, PinID.DI3), (2, PinID.DI2), (1, PinID.DI1))
                   if r.digital_read(pin) == PinState.HIGH)

    def leer_orden(self):
        """Rutina leer_orden: dos lecturas separadas 50 ms; se repite hasta que coinciden."""
        while True:
            c1 = self._leer_bits()
            time.sleep(config.T_SONDEO_ROBOT)
            c2 = self._leer_bits()
            if c1 == c2:
                return c1

    def copiar_sensor(self):
        """Rutina copiar_sensor: si el IR de la plataforma va al Ned2, lo copia en DO3."""
        if config.SENSOR_PLATAFORMA_EN != "NED2":
            return
        from pyniryo import PinID, PinState
        hay = self.d.sensor_plataforma()
        if hay != self._ir:
            self._ir = hay
            self.d.robot.digital_write(PinID.DO3, PinState.HIGH if hay else PinState.LOW)

    def luz(self, color, parpadeo=False):
        """Rutina luz: color del anillo LED (sin parar el programa si falla)."""
        try:
            if parpadeo:
                self.d.robot.led_ring_flashing(color, 0.5, 0, False)
            else:
                self.d.robot.led_ring_solid(color)
        except Exception as exc:  # noqa: BLE001
            self.log("[NED2] Aviso: anillo LED: %s" % exc)

    def decir(self, frase):
        """
        ----------------------------------------------------------------------
        Rutina   : decir
        Propósito: El Ned2 dice la frase en inglés (say, idioma 0). say usa
                   Google TTS: el ROBOT necesita Internet. Si falla una vez,
                   se avisa y a partir de ahí la frase solo se escribe.
        ----------------------------------------------------------------------
        """
        self.log('[NED2] "%s"' % frase)
        if not self.voz:
            return
        try:
            self.d.robot.say(frase, 0)
        except Exception as exc:  # noqa: BLE001
            self.voz = False
            self.log("[NED2] Aviso: el robot no puede hablar (%s). Necesita Internet; "
                     "las frases seguirán apareciendo aquí." % str(exc).splitlines()[-1][:80])

    # ------------------------------------------------------------------ cinta
    def atender_cinta(self):
        """Rutina atender_cinta: para la cinta cuando ha pasado T_EVACUAR_PALLET."""
        if self.fin_cinta is not None and time.time() >= self.fin_cinta:
            self.fin_cinta = None
            self.d.cinta(False)
            self.decir("Please place an empty pallet")

    def _pallet(self):
        """Rutina _pallet: deja la pieza en el hueco libre; al 3º enciende la cinta."""
        lugar = HUECOS[self.hueco]
        self.d.dejar(lugar)
        self.log("[NED2] Pieza en %s" % lugar)
        self.hueco += 1
        if self.hueco == len(HUECOS):
            self.hueco = 0
            self.d.cinta(True)
            self.fin_cinta = time.time() + config.T_EVACUAR_PALLET
            self.luz(NARANJA)
            self.decir("Pallet full. Conveyor on")

    # ---------------------------------------------------------------- órdenes
    def ejecutar(self, orden):
        """
        ----------------------------------------------------------------------
        Rutina   : ejecutar
        Propósito: Ejecuta una orden ya aceptada (estado OCUPADO): color,
                   frase y movimientos fase a fase. Entre fases atiende la
                   cinta. Las excepciones de pyniryo suben a bucle().
        ----------------------------------------------------------------------
        """
        if orden == ORD_INICIAR:
            self.luz(AMARILLO)
            self.decir("Calibrating")
            try:
                self.d.robot.clear_collision_detected()
            except Exception:  # noqa: BLE001
                pass
            self.d.iniciar()                      # calibrar, pinza, cinta parada, ESPERA
            self.fin_cinta = None
            self.decir("Ready")
            return
        nombre, color, frase, fases = ORDENES[orden]
        self.log("[NED2] Orden %s" % nombre)
        self.luz(color)
        self.decir(frase)
        for accion, lugar in fases:
            if accion == "coger":
                self.d.coger(lugar)
            elif accion == "dejar" and lugar is None:
                self._pallet()
            elif accion == "dejar":
                self.d.dejar(lugar)
            else:
                self.d.ir_espera()                # fuera del detector y de la plataforma
            self.atender_cinta()

    def esperar_sin_orden(self):
        """Rutina esperar_sin_orden: espera a que el Arduino retire la orden (000)."""
        t_aviso = time.time() + 5
        while self.leer_orden() != SIN_ORDEN:
            self.atender_cinta()
            if time.time() > t_aviso:
                self.log("[NED2] Esperando a que el Arduino ponga 000...")
                t_aviso = time.time() + 5

    def paso(self):
        """
        ----------------------------------------------------------------------
        Rutina   : paso
        Propósito: Una vuelta del bucle (como loop() en Arduino):
                   1) cinta y sensor IR   2) leer la orden
                   3) si el estado la admite: OCUPADO, ejecutar, esperar 000,
                      DISPONIBLE (o ERROR si algo ha fallado)
        ----------------------------------------------------------------------
        """
        self.atender_cinta()
        self.copiar_sensor()
        orden = self.leer_orden()
        if orden == SIN_ORDEN:
            return
        if self.estado in (INICIANDO, ERROR) and orden != ORD_INICIAR:
            return                                # sin calibrar o en ERROR solo vale 111
        self.informar(OCUPADO)
        try:
            self.ejecutar(orden)
        except Exception as exc:  # noqa: BLE001
            self.log("[NED2] !!! Fallo: %s" % str(exc).splitlines()[-1][:120])
            self.informar(ERROR)
            self.luz(ROJO, parpadeo=True)
            self.decir("Error. Please restart the cell")
            return
        self.esperar_sin_orden()
        self.copiar_sensor()
        self.informar(DISPONIBLE)
        self.luz(CIAN)

    def bucle(self):
        """Rutina bucle: estado INICIANDO y vueltas hasta Ctrl+C."""
        self.informar(INICIANDO)
        self.luz(BLANCO)
        self.decir("Robot ready. Waiting for start")
        while True:
            self.paso()


def main():
    """Rutina main: conecta con el Ned2 y ejecuta el bucle; al salir deja 00."""
    ap = argparse.ArgumentParser(description="Programa del Ned2 para la celda OCEANIX (órdenes por DI/DO)")
    ap.add_argument("--ip", default=config.NED2_IP)
    ap.add_argument("--sin-voz", action="store_true", help="no intentar hablar")
    ap.add_argument("--hueco", type=int, choices=(1, 2, 3), default=1,
                    help="siguiente hueco libre del pallet (1 = pallet vacío)")
    a = ap.parse_args()
    driver = RobotNed2Real(a.ip)
    print("Conectando con el Ned2 en %s ..." % a.ip)
    driver.conectar()
    celda = RobotCelda(driver, voz=config.VOZ and not a.sin_voz)
    celda.hueco = a.hueco - 1
    print("[NED2] Siguiente hueco del pallet: %s" % HUECOS[celda.hueco])
    try:
        celda.bucle()
    except KeyboardInterrupt:
        print("Programa detenido por el usuario")
    finally:
        try:
            celda.informar(INICIANDO)
            driver.robot.led_ring_turn_off()
        except Exception:  # noqa: BLE001
            pass
        driver.cerrar()


if __name__ == "__main__":
    main()
