# -*- coding: utf-8 -*-
"""
==============================================================================
 Programa : generar_doc_estados.py
 Propósito: Genera DIAGRAMAS_DE_ESTADOS.md (método, alfabeto, tablas de cada
            autómata, clasificación DFA/NFA, guía JFLAP 7.1 y cadenas de
            prueba), los .jff, los PNG, los ficheros de prueba y un mosaico
            con todos los diagramas.
 Uso      : python generar_doc_estados.py
==============================================================================
"""
import os

from PIL import Image, ImageDraw

import automatas_celda as M

CALIDADES = ["OK", "OK", "METAL", "OK", "CALIDAD", "OK", "OK", "OK"]


def mosaico(rutas, salida, ancho=2400):
    """Rutina mosaico: apila los diagramas en una sola imagen (vista general)."""
    imgs = [Image.open(r).convert("RGB") for r in rutas]
    filas = []
    for grupo in ([imgs[0], imgs[4], imgs[5]], [imgs[2], imgs[3]], [imgs[1]], [imgs[6]]):
        alto = 520 if len(grupo) == 3 else (700 if len(grupo) == 2 else None)
        piezas = []
        for im in grupo:
            w = ancho // len(grupo) - 20
            esc = min(w / im.width, (alto or 10 ** 6) / im.height)
            piezas.append(im.resize((int(im.width * esc), int(im.height * esc))))
        h = max(p.height for p in piezas)
        fila = Image.new("RGB", (ancho, h + 30), "white")
        x = 10
        for p in piezas:
            fila.paste(p, (x + (ancho // len(grupo) - 20 - p.width) // 2, 15))
            x += ancho // len(grupo)
        filas.append(fila)
    total = Image.new("RGB", (ancho, sum(f.height for f in filas) + 90), "white")
    d = ImageDraw.Draw(total)
    try:
        from PIL import ImageFont
        fuente = ImageFont.truetype("DejaVuSans-Bold.ttf", 40)
    except OSError:
        fuente = None
    d.text((20, 15), "Celda OCEANIX - diagramas de estados de todos los procesos", fill="black", font=fuente)
    y = 70
    for f in filas:
        total.paste(f, (0, y))
        d.line([(20, y), (ancho - 20, y)], fill="#BBBBBB", width=2)
        y += f.height
    total.save(salida)


def tabla(cab, filas):
    """Rutina tabla: tabla Markdown (escapa las barras verticales)."""
    lim = lambda s: str(s).replace("|", "\\|")      # noqa: E731
    return ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + \
           ["| " + " | ".join(lim(c) for c in f) + " |" for f in filas]


def documento(traza):
    """Rutina documento: escribe DIAGRAMAS_DE_ESTADOS.md."""
    L = ["# Celda OCEANIX · Diagramas de estados de todos los procesos", "",
         "Generado por `generar_doc_estados.py` a partir de `automatas_celda.py`. Los ficheros `.jff` de esta "
         "carpeta se abren directamente con **JFLAP 7.1**.", "",
         "## 1. Método: cómo se hace el diagrama de estados de un proceso", "",
         "1. **Divide la celda en procesos**, uno por componente de la rúbrica: alimentador, robot, los dos puestos "
         "de inspección y pallet. Añade el **coordinador**, que es la sincronización, y los lotes para el objetivo de 2 pallets.",
         "2. **Eventos de cada proceso.** Son lo que le llega: sensores, pulsadores, órdenes del coordinador y "
         "condiciones de tiempo (por ejemplo, «t ≥ 7 s», como `EventoTiempo` en el semáforo). Asigna **una letra a cada "
         "evento**, porque JFLAP lee caracteres.",
         "3. **Estados.** Cada estado es lo que el proceso está haciendo o esperando. La regla es esta: si un mismo evento "
         "debe provocar reacciones distintas según lo que haya pasado antes, necesitas estados distintos.",
         "4. **Salidas de cada estado**: LEDs, motor, órdenes. Es lo que hará `LanzarAccionesEstado()`. Las salidas dependen "
         "solo del estado, así que es una **máquina de Moore**, como el semáforo.",
         "5. **Transiciones.** Desde cada estado, dibuja una flecha por cada evento que importe ahí. Los eventos que no "
         "importan no se dibujan, porque el programa los ignora (en el semáforo, el botón en NARANJA no hace nada).",
         "6. **x0** es el estado al arrancar (`setup()`). **Xm** (estados marcados, los «finales» de JFLAP) son los de "
         "tarea completada o reposo seguro.",
         "7. **Comprueba** tres cosas: que nunca salen dos flechas con la misma letra de un mismo estado (determinismo), que "
         "todo estado es alcanzable y que desde cualquier estado se puede volver a uno marcado.",
         "8. **Contadores.**",
         "   - Si están acotados (pallet 0–3), se **despliegan en estados**: P0, P1, P2, P3.",
         "   - Si no tienen límite (piezas descartadas), son **variables** del programa. Como estados harían falta "
         "infinitos y ya no sería un autómata finito.", "",
         "### Cómo se sincronizan los procesos", "",
         "- **Composición síncrona.** Cada letra se aplica a la vez a todos los autómatas que la tienen en su "
         "alfabeto, y solo puede ocurrir si **todos** la admiten en su estado actual.",
         "- **Órdenes controlables** (`m n j b g f`). Las da el supervisor, pero cada una necesita el permiso de "
         "varios autómatas:",
         "  - `m` (plataforma → INSP1): pieza en la plataforma (G_A en A1), robot libre (G_R en R2), INSP1 libre "
         "(G_I1 en I0) y celda en marcha (G_C en C2);",
         "  - `n` (plataforma → INSP2): igual, con INSP2 libre;",
         "  - `j` / `g` (INSP1 / INSP2 → pallet): pieza VÁLIDA en ese puesto y **hueco en el pallet** (G_P en P0, P1 o "
         "P2, que tienen un bucle `j`/`g`);",
         "  - `b` / `f` (INSP1 / INSP2 → cubo): pieza RECHAZADA en ese puesto.",
         "- **Política del supervisor.** Entre las órdenes posibles elige, por este orden: sacar el resultado más "
         "antiguo y después cargar INSP1 y luego INSP2. Así, mientras INSP1 mide sus 7 s, si llega otra pieza va a INSP2, "
         "y si no llega ninguna el robot recoge INSP1 en cuanto tiene resultado (no se queda esperando al sensor IR).",
         "- **Respuestas del robot** (`o p q a t u e`): `p` vacía la plataforma; `q` y `a` ponen a medir INSP1 e "
         "INSP2; `t` suma una pieza al pallet; `u` la suma a los descartes.",
         "- **Resultados de los puestos** (`y z k v`): `z` y `v` llevan como dato la causa del rechazo "
         "(`METAL` o `CALIDAD`), que el supervisor usa para el informe de descartados.",
         "- La **cinta es la salida de los pallets llenos**. Cuando el pallet se llena (P3), la cinta funciona 12 s; al "
         "terminar llega el evento `w` y el operador pone un pallet vacío y pulsa PALLET (`c`).",
         "- **STOP** (`x`) deja la celda en PARADA: el robot acaba el movimiento que tenga y no recibe más órdenes; "
         "los puestos terminan su medida. **START** (`s`) reanuda. Tras un FALLO, START rearma: se calibra el robot y "
         "la orden `i` vacía los dos puestos.",
         "- **Optimización:** mientras la cinta saca el pallet lleno o falta pallet, la celda sigue inspeccionando "
         "(las piezas válidas esperan en su puesto y las rechazadas van al cubo).", "",
         "## 2. Alfabeto de eventos (común a todos los autómatas)", ""]
    L += tabla(["Letra", "Evento", "Significado", "Lo genera", "Lo usan"],
               [(e, n, d, o, ", ".join(A["clave"].split("_", 1)[1] for A in M.AUTOMATAS if e in M.alfabeto(A)))
                for e, (n, d, o) in M.EVENTOS.items()])
    L.append("")
    for A in M.AUTOMATAS:
        r = M.analizar(A)
        L += ["## %s" % A["titulo"], "",
              "**X** = {%s} · **E** = {%s} · **x0** = %s · **Xm** = {%s}" % (
                  ", ".join(A["estados"]), ", ".join(M.alfabeto(A)), A["x0"], ", ".join(A["xm"])), "",
              "![%s](diagramas/estados_%s.png)" % (A["clave"], A["clave"]), ""]
        L += tabla(["Estado", "Nombre", "Significado", "Salidas (Moore)"],
                   [(x + (" (inicial)" if x == A["x0"] else "") + (" (marcado)" if x in A["xm"] else ""),
                     n, d, s) for x, (n, d, s) in A["estados"].items()])
        L.append("")
        L += tabla(["Estado", "Evento", "Siguiente estado"],
                   [(o, "%s (%s)" % (e, M.EVENTOS[e][0]), dd) for o, e, dd in A["trans"]])
        L += ["", "Fichero JFLAP: `%s.jff` · %d estados, %d símbolos, %d transiciones." % (
            A["clave"], r["n_x"], r["n_e"], r["n_f"]), ""]
    L += ["## 3. ¿DFA, NFA...? Clasificación", ""]
    filas = []
    for A in M.AUTOMATAS:
        r = M.analizar(A)
        filas.append((A["clave"].split("_", 1)[1], "DFA", "Sí" if r["completo"] else "No (parcial)",
                      "; ".join("=".join(g) for g in r["equiv_fa"]) or "ninguno",
                      "Sí" if not r["equiv_moore"] else "No"))
    L += tabla(["Autómata", "Tipo", "¿Completo?", "Estados que JFLAP fusionaría al minimizar",
                "¿Mínimo como máquina de Moore?"], filas)
    L += ["",
          "- **Son DFA (AFD, autómatas finitos deterministas).** No hay transiciones λ y desde ningún estado salen "
          "dos flechas con la misma letra. Para cada estado y cada evento hay como mucho un siguiente estado. Lo "
          "comprueba `automatas_celda.py` y en JFLAP lo ves con *Test → Highlight Nondeterminism*, que no resalta nada.",
          "- **No son NFA ni NFA-λ.** Un NFA permite varias flechas con la misma letra o flechas λ. Una celda real no "
          "puede «estar en dos estados a la vez»: el programa tiene que saber siempre qué hacer. (Técnicamente todo DFA es "
          "un caso particular de NFA, pero aquí no hay ningún no determinismo).",
          "- **Son parciales (incompletos).** No todos los eventos están definidos en todos los estados, salvo en LOTES. "
          "Hay dos lecturas, y conviene que sepáis explicar la diferencia:",
          "  - **JFLAP**: un evento no definido **rechaza** la cadena. Sirve para comprobar qué secuencias son válidas. "
          "Para tener un DFA completo de libro se añade un **estado trampa** al que van todos los eventos no definidos.",
          "  - **Programa (Arduino)**: un evento no definido **se ignora**. Es como tener un bucle sobre el mismo estado; "
          "lo mismo que el botón del semáforo en ROJO.",
          "- **Son máquinas de Moore** (DFA con salidas). Las luces y las órdenes dependen solo del estado, igual que en "
          "el semáforo (`LanzarAccionesEstado(Estado)`). Serían de Mealy si la salida dependiera de la transición.",
          "- **Lenguajes regulares.** No hace falta pila ni cinta: no son autómatas de pila ni máquinas de Turing.",
          "- **Minimización: ¡no la apliquéis a ciegas!** JFLAP minimiza el autómata como aceptador, sin mirar las salidas. "
          "Por eso fusionaría estados que solo se diferencian en ellas:",
          "  - R0 y R11 (anillo blanco / rojo);",
          "  - R7 y R9, y R8 y R10 (llevar desde INSP1 o desde INSP2: mismas transiciones, distinto movimiento);",
          "  - C0 y C4 (baliza apagada / fallo).",
          "  Como **máquinas de Moore todos son mínimos**: no sobra ningún estado.", "",
          "## 4. JFLAP 7.1 paso a paso", "",
          "**A) Abrir los ficheros hechos:** *File → Open* → `7_coordinador.jff` (y los demás). Cada estado lleva "
          "su nombre (C2) y una etiqueta con el significado y las salidas.", "",
          "**B) Hacerlo a mano**:", "",
          "1. *File → New → Finite Automaton*.",
          "2. Herramienta **State Creator** (el círculo «q»): un clic por estado.",
          "3. Clic derecho en un estado:",
          "   - **Initial** para x0;",
          "   - **Final** para cada estado de Xm;",
          "   - **Change Label** para poner el significado y las salidas;",
          "   - **Set Name**, si vuestra versión lo tiene, para llamarlo C0, C1...",
          "4. Herramienta **Transition Creator** (la flecha): arrastrad de un estado a otro, escribid **una sola letra** y "
          "pulsad Enter. Para un bucle sobre el mismo estado, haced clic en el propio estado. **No dejéis ninguna "
          "transición vacía**, porque JFLAP la toma como λ y el autómata pasa a ser NFA.",
          "5. Con la herramienta de selección (la flecha de puntero) colocad los estados como en los PNG.",
          "6. *File → Save As* → `nombre.jff`.", "",
          "**C) Comprobar:**", "",
          "- *Test → Highlight Nondeterminism*: no debe resaltar nada, lo que confirma que es un **DFA**.",
          "- *Test → Highlight λ-Transitions*: no debe resaltar nada.",
          "- *Input → Multiple Run*: pegad las cadenas de la sección 5 (o pulsad *Load Inputs* y elegid "
          "`pruebas_<autómata>.txt`) → *Run Inputs*. Comparad la columna Result con la tabla.",
          "- *Input → Step by State*: escribid una cadena y avanzad paso a paso viendo qué estado se ilumina. Va muy bien "
          "para la defensa.",
          "- *Convert → Minimize DFA*: solo para comentarlo en el informe (ver sección 3). Os pedirá completar el "
          "autómata con un estado trampa.", "",
          "**D) Con salidas (opcional):** *File → New → Moore Machine*. Al crear cada estado JFLAP pide su salida; poned, "
          "por ejemplo, `V` (verde), `A` (ámbar) o `R` (rojo). Las transiciones son las mismas letras. Al simular veréis la "
          "secuencia de luces.", "",
          "**E) Limitación:** JFLAP no calcula la **composición síncrona** de varios autómatas. *Convert → Combine "
          "Automata* solo los pone juntos en el mismo lienzo, sin sincronizarlos. Por eso cada proceso va en su propio "
          "`.jff`; la sincronización la hace el coordinador en el programa, y `automatas_celda.py` la comprueba con "
          "una ejecución completa de la celda.", "",
          "## 5. Cadenas de prueba (Input → Multiple Run)", ""]
    for A in M.AUTOMATAS:
        L += ["### %s" % A["titulo"], ""]
        L += tabla(["Cadena", "Resultado esperado", "Qué representa"],
                   [("`%s`" % c, "Accept" if ok else "Reject", d) for c, d, ok in M.cadenas_prueba(A, traza)])
        L.append("")
    L += ["La última cadena de cada tabla es la **misma ejecución de la celda** vista desde cada proceso. Es la "
          "traza global (8 piezas inspeccionadas en paralelo en INSP1 e INSP2: 6 válidas, 1 con metal y 1 con fallo de "
          "calidad; 2 pallets y STOP) quedándose solo con las letras "
          "de ese autómata:", "", "```", traza, "```", "",
          "## 6. Del diagrama al programa (estructura del semáforo)", "",
          "Para cada autómata se escribe lo mismo que en el ejemplo del semáforo:", "",
          "- `String Estado`, con los valores de la columna Estado de las tablas;",
          "- en `loop()`, leer las entradas y calcular los eventos (`EventoTiempo`, sensores, órdenes recibidas...);",
          "- `TransicionEstado(Estado, eventos)`, que es la tabla de transiciones: un `if` por estado y, dentro, un `if` "
          "por evento;",
          "- `LanzarAccionesEstado(Estado)`, que es la columna «Salidas»;",
          "- si `NuevoEstado != Estado`, guardar el instante (`TimeInicioEstado`) y lanzar las acciones.", ""]
    with open("DIAGRAMAS_DE_ESTADOS.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs("diagramas", exist_ok=True)
    traza, _ = M.ejecutar_celda(CALIDADES)
    rutas = []
    for A in M.AUTOMATAS:
        rutas.append(M.png(A, "diagramas"))
        M.jff(A, ".")
        with open("pruebas_%s.txt" % A["clave"], "w", encoding="utf-8") as fh:
            fh.write("\n".join(c for c, _, _ in M.cadenas_prueba(A, traza)) + "\n")
    mosaico(rutas, os.path.join("diagramas", "todos_los_automatas.png"))
    documento(traza)
    print("OK: DIAGRAMAS_DE_ESTADOS.md, %d .jff, %d PNG + mosaico, ficheros de prueba" % (len(rutas), len(rutas)))
