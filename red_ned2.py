# -*- coding: utf-8 -*-
"""
==============================================================================
 Módulo   : red_ned2.py
 Propósito: Encontrar la IP del Ned2 cuando el robot y el PC están en la LAN
            de la mesa (la IP la da el router por DHCP y puede cambiar).

 obtener_ip(ip_pedida):
   1) Si hay una IP fija (--ip o config.NED2_IP distinto de "auto"), solo
      comprueba que el robot responde en el puerto 40001 (servidor pyniryo).
   2) Con "auto": prueba la última IP usada (ultima_ip_ned2.txt), las IP
      fijas de Niryo (169.254.200.200 cable directo, 10.10.10.10 hotspot) y,
      si ninguna responde, busca en la red del PC (las 254 direcciones de su
      subred /24) qué equipos tienen abierto el puerto 40001.
   3) Si encuentra varios robots (otros grupos en la misma LAN), pregunta
      cuál es el vuestro: miradlo en Niryo Studio (nombre + IP).

 Solo se abre y se cierra una conexión TCP con cada dirección: no se envía
 ninguna orden, así que no molesta a los robots de otros grupos.
==============================================================================
"""
import ipaddress
import os
import socket
from concurrent.futures import ThreadPoolExecutor

import config

IP_CABLE_DIRECTO = "169.254.200.200"
IP_HOTSPOT = "10.10.10.10"


def responde(ip, espera=0.8):
    """Rutina responde: True si en ip:40001 hay un servidor escuchando (el de pyniryo)."""
    try:
        with socket.create_connection((ip, config.NED2_PUERTO), timeout=espera):
            return True
    except OSError:
        return False


def ips_del_pc():
    """
    --------------------------------------------------------------------------
    Rutina   : ips_del_pc
    Propósito: Direcciones IPv4 del PC (sin 127.x). Usa el truco de "conectar"
               un socket UDP (no envía nada) y el nombre del equipo.
    Salidas  : lista ordenada de IP en texto
    --------------------------------------------------------------------------
    """
    ips = set()
    for destino in ("8.8.8.8", IP_CABLE_DIRECTO, IP_HOTSPOT):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((destino, 80))
            ips.add(s.getsockname()[0])
            s.close()
        except OSError:
            pass
    try:
        ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127.") and ip != "0.0.0.0")


def redes_a_explorar(ips):
    """Rutina redes_a_explorar: la subred /24 de cada IP del PC (no las 169.254.x.x, que son 65 000 direcciones)."""
    redes = []
    for ip in ips:
        if ip.startswith("169.254."):
            continue
        red = ipaddress.ip_network(ip + "/24", strict=False)
        if red not in redes:
            redes.append(red)
    return redes


def explorar(redes, propias=(), espera=0.4, hilos=64):
    """
    --------------------------------------------------------------------------
    Rutina   : explorar
    Propósito: Prueba el puerto 40001 en todas las direcciones de las redes
               (64 a la vez: unos 2 s por red /24).
    Salidas  : lista de IP que responden
    --------------------------------------------------------------------------
    """
    candidatas = [str(h) for red in redes for h in red.hosts() if str(h) not in propias]
    with ThreadPoolExecutor(max_workers=hilos) as ex:
        ok = list(ex.map(lambda ip: responde(ip, espera), candidatas))
    return [ip for ip, si in zip(candidatas, ok) if si]


def leer_ultima():
    """Rutina leer_ultima: IP guardada la última vez (o None)."""
    try:
        with open(config.FICHERO_ULTIMA_IP, encoding="utf-8") as fh:
            ip = fh.read().strip()
            return ip or None
    except OSError:
        return None


def guardar_ultima(ip):
    """Rutina guardar_ultima: recuerda la IP para la próxima vez."""
    try:
        with open(config.FICHERO_ULTIMA_IP, "w", encoding="utf-8") as fh:
            fh.write(ip + "\n")
    except OSError:
        pass


def olvidar_ultima():
    """Rutina olvidar_ultima: borra la IP guardada."""
    if os.path.exists(config.FICHERO_ULTIMA_IP):
        os.remove(config.FICHERO_ULTIMA_IP)


def elegir(encontradas, preguntar=input, log=print):
    """Rutina elegir: con un robot pide confirmación; con varios, que se elija uno."""
    if len(encontradas) == 1:
        r = preguntar("  Robot encontrado en %s. ¿Es el vuestro? (Enter = sí, n = no) " % encontradas[0])
        return encontradas[0] if r.strip().lower() not in ("n", "no") else None
    log("  Hay %d robots en la red (otros grupos). Mirad en Niryo Studio cuál es el vuestro:" % len(encontradas))
    for i, ip in enumerate(encontradas, 1):
        log("    %d) %s" % (i, ip))
    r = preguntar("  Número de vuestro robot (Enter = cancelar): ").strip()
    if r.isdigit() and 1 <= int(r) <= len(encontradas):
        return encontradas[int(r) - 1]
    return None


def obtener_ip(ip_pedida=None, preguntar=input, log=print):
    """
    --------------------------------------------------------------------------
    Rutina   : obtener_ip
    Propósito: Devuelve la IP del Ned2 que hay que usar (ver cabecera).
    Entradas : ip_pedida  IP de --ip (o None = la de config.NED2_IP)
    Salidas  : IP en texto. Lanza RuntimeError si no encuentra el robot.
    --------------------------------------------------------------------------
    """
    pedida = (ip_pedida or config.NED2_IP or "auto").strip()
    if pedida.lower() != "auto":
        if responde(pedida, 2.0):
            guardar_ultima(pedida)
            return pedida
        raise RuntimeError(
            "El Ned2 no responde en %s:%d. Comprobad que está encendido y en la misma red que el PC, "
            "mirad su IP en Niryo Studio o usad --ip auto para buscarlo." % (pedida, config.NED2_PUERTO))

    ultima = leer_ultima()
    if ultima and responde(ultima, 1.0):
        log("Usando la IP de la última vez: %s  (si no es vuestro robot: python buscar_ned2.py --olvidar)" % ultima)
        return ultima
    for ip, nombre in ((IP_CABLE_DIRECTO, "cable directo"), (IP_HOTSPOT, "Wi-Fi del robot")):
        if responde(ip, 0.6):
            log("Robot encontrado por %s: %s" % (nombre, ip))
            guardar_ultima(ip)
            return ip

    propias = ips_del_pc()
    redes = redes_a_explorar(propias)
    log("IP del PC: %s" % (", ".join(propias) or "ninguna (¿está conectado a la red?)"))
    if not redes:
        raise RuntimeError("El PC no tiene ninguna red donde buscar el robot. Conectad el PC a la LAN de la mesa.")
    log("Buscando el Ned2 en %s ..." % ", ".join(str(r) for r in redes))
    encontradas = explorar(redes, propias)
    if not encontradas:
        raise RuntimeError(
            "No hay ningún Ned2 en la red del PC. Comprobad: robot encendido y con el cable en la toma de la mesa, "
            "DHCP activado en el robot (Niryo Studio > ajustes de red) y PC en la misma red. "
            "Si Niryo Studio ve el robot, copiad su IP: python robot_ned2_io.py --ip <IP>")
    ip = elegir(encontradas, preguntar, log)
    if ip is None:
        raise RuntimeError("No se ha elegido ningún robot. Usad --ip <IP> con la IP que da Niryo Studio.")
    guardar_ultima(ip)
    return ip
