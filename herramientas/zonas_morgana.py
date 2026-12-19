#!/usr/bin/env python3
"""Comprueba las imágenes de un estilo y escribe zonas.json (zona clicable de cada pose).

Uso: zonas_morgana.py [carpeta]   (por defecto, morgana)

Sin ese archivo la app usa el dibujo de siempre, así que solo se escribe si están todas.
"""
import glob
import json
import os
import sys

from PyQt5.QtGui import QImage

DIR = (os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else
       os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "morgana"))
# los mismos que pide frame_actual(); FOTOGRAMAS de modelo3d/renderizar.py
ATENTO = [*range(6), *range(12, 16), *range(18, 22)]
FOTOGRAMAS = {"caminar": range(64), "acecho": range(4), "comer": range(8), "arenero": range(2),
              "sentarse": ATENTO, "tumbarse": ATENTO, "jugar": range(4), "acicalarse": range(2),
              "dormir": range(4), "saltar": range(4), "frente": [*range(4), *range(8, 12)],
              "rascar": range(len(glob.glob(os.path.join(DIR, "rascar_*_d.png"))) or 8)}
LADO = 20.0                                           # la capa de la cola es más ancha
COLA = range(21 * 7) if os.path.exists(os.path.join(DIR, "cola_00_d.png")) else ()   # capa al andar
MARGEN, ANCHO, ALTO, EXTRA = 12.0, 124.0, 97.0, {"rascar": 28.0}
# lo que la app añade al dibujo: zetas al dormir, marcas en el cristal
ADORNOS = {("dormir", "d"): (77, 8, 99, 40), ("dormir", "i"): (1, 8, 23, 40), ("rascar", "d"): (34, -18, 66, 14),
           # corazones y ronroneo; los arañazos van donde esté el puntero
           ("mimo", "d"): (42, -11, 92, 20), ("mimo", "i"): (8, -11, 58, 20),
           ("ronroneo", "d"): (50, 8, 99, 40), ("ronroneo", "i"): (1, 8, 50, 40),
           ("enfado", "d"): (-8, 0, 108, 78), ("enfado", "i"): (-8, 0, 108, 78)}
UMBRAL = 40


def caja(img):
    """(x1, y1, x2, y2) de lo visible, en píxeles."""
    img = img.convertToFormat(QImage.Format_Alpha8)
    w, h, paso = img.width(), img.height(), img.bytesPerLine()
    b = img.constBits()
    b.setsize(h * paso)
    datos = bytes(b)
    filas = [datos[y * paso:y * paso + w] for y in range(h)]
    ys = [y for y, fila in enumerate(filas) if max(fila) > UMBRAL]
    col = [max(c) for c in zip(*filas)]
    xs = [x for x, v in enumerate(col) if v > UMBRAL]
    return (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1) if xs and ys else None


if os.path.exists(os.path.join(DIR, "sentarse_30_d.png")):         # coletazos
    for e in ("sentarse", "tumbarse", "dormir"):
        FOTOGRAMAS[e] = [*FOTOGRAMAS[e], *range(30, 40)]

if os.path.exists(os.path.join(DIR, "mimo_00_d.png")):             # caricias
    FOTOGRAMAS.update(mimo=range(16), ronroneo=range(12), enfado=range(6))


def main():
    destino = os.path.join(DIR, "zonas.json")
    if os.path.exists(destino):
        os.remove(destino)
    zonas, fallos = {}, []
    for e, fs in FOTOGRAMAS.items():
        extra = EXTRA.get(e, 0.0)
        for lado in ("d",) if e in ("frente", "rascar") else ("d", "i"):
            cajas = [ADORNOS[e, lado]] if (e, lado) in ADORNOS else []
            for pose, f in [(e, f) for f in fs] + [("cola", f) for f in COLA if e == "caminar"]:
                nombre = f"{pose}_{f:02d}_{'d' if pose == 'cola' else lado}.png"
                img = QImage(os.path.join(DIR, nombre))
                if pose == "cola" and lado == "i":
                    img = img.mirrored(True, False)
                c = None if img.isNull() else caja(img)
                if c is None:
                    fallos.append(f"falta o está vacía: {nombre}")
                    continue
                w, h = img.width(), img.height()
                lados = LADO if pose == "cola" else 0.0
                if abs(w / h - (ANCHO + 2 * lados) / (ALTO + extra)) > .01:
                    fallos.append(f"tamaño raro ({w}x{h}): {nombre}")
                if c[0] == 0 or c[1] == 0 or c[2] == w or c[3] == h:
                    fallos.append(f"toca el borde: {nombre}")
                q = w / (ANCHO + 2 * lados)
                cajas.append((c[0] / q - MARGEN - lados, c[1] / q - MARGEN - extra, c[2] / q - MARGEN - lados, c[3] / q - MARGEN - extra))
            if cajas:
                x1, y1 = (min(c[i] for c in cajas) - 1 for i in (0, 1))
                x2, y2 = (max(c[i] for c in cajas) + 1 for i in (2, 3))
                zonas.setdefault(e, {})[lado] = [round(v, 1) for v in (x1, y1, x2 - x1, y2 - y1)]
    if fallos:
        sys.exit("\n".join(fallos))
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(zonas, f, indent=1)
    print("completo:", destino)


if __name__ == "__main__":
    main()
