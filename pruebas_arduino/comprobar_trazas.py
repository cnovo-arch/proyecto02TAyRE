# Comprueba que la traza que escribe supervisor.ino en el Monitor Serie es una
# cadena del lenguaje de cada autómata de modelos.py / jflap (proyección) y que
# los estados que muestra el Arduino coinciden con los del modelo.
import re, sys
import os
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..")); sys.path.insert(0, os.path.join(AQUI, "..", "jflap"))
import automatas_celda as J
LETRA = {"1_alimentador": "A", "2_robot": "R", "3_inspeccion1": "I", "4_inspeccion2": "Q", "5_pallet": "P", "6_lotes": "L", "7_coordinador": "C"}
ok = True
for fich in sys.argv[1:]:
    lineas = open(fich, encoding="utf-8").read().splitlines()
    est = {A["clave"]: A["x0"] for A in J.AUTOMATAS}
    f = {A["clave"]: J.delta(A) for A in J.AUTOMATAS}
    alf = {A["clave"]: set(J.alfabeto(A)) for A in J.AUTOMATAS}
    n = 0
    for l in lineas:
        m = re.match(r"^\[\s*[\d.]+ s\] (\w)(?:,\w)? \|(.*)$", l)
        if not m:
            continue
        e, trans = m.group(1), dict(re.findall(r"([ARIQPLC])\d+->([ARIQPLC]\d+)", m.group(2)))
        n += 1
        for k in est:
            if e not in alf[k]:
                continue
            if (est[k], e) not in f[k]:
                print("%s: evento %s no definido en %s (%s)" % (fich, e, k, est[k])); ok = False; continue
            est[k] = f[k][(est[k], e)]
            if trans.get(LETRA[k]) != est[k]:
                print("%s: el Arduino dice %s y el modelo %s tras %s" % (fich, trans.get(LETRA[k]), est[k], e)); ok = False
    print("%-24s %4d eventos coherentes con modelos.py / JFLAP. Final: %s" % (fich, n, " ".join(est.values())))
print("TRAZAS OK" if ok else "TRAZAS CON ERRORES"); sys.exit(0 if ok else 1)
