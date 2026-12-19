"""Escribe CARPETA/tacto.json: dónde queda cada parte de la gata en cada imagen.

Uso: blender -b --factory-startup -P tacto.py -- CARPETA     (no renderiza: unos segundos)
Cada imagen tiene {zona: [[radio, x1, y1, x2, y2, ...], ...]} en las unidades de main.py.
"""
import glob
import json
import os
import re
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import morgana as G
import renderizar as R

U, V = R.U, G.Vector


def partes(g, estado):
    """{zona: [(radio, puntos 3D)]}. El lomo y el vientre son la columna, desplazada."""
    en = lambda h, p: g.G[h] @ V(p)
    res = {}
    if estado not in ("caminar",) or G.CARICATURA:
        res["cola"] = [(.07, [en(f"cola{i}", G.H[f"cola{i}"][k]) for i in range(7) for k in (1, 2)][::2]
                        + [en("cola6", G.H["cola6"][2])])]
    if estado == "cola":
        return res
    c = G.CAB
    res["cabeza"] = [(.17 * G.CABEZA, [en("cabeza", c), en("cabeza", (c[0] + .06, 0, c[2] + .06))]),
                     (.10, [en("cuello", (.40, 0, .90)), en("cuello", G.H["cuello"][2])])]
    col = [("cadera", -.50), ("cadera", -.25), ("lomo", .02), ("pecho", .28)]
    res["cuerpo"] = [(.17, [en(h, (x, 0, .80)) for h, x in col])]
    res["abdomen"] = [(.07, [en(h, (x, 0, .50)) for h, x in col[1:3]])]
    res["patas"] = []
    for l in "ID":
        res["patas"].append((.06, [en("ante" + l, G.H["ante" + l][k]) for k in (1, 2)] + [en("mano" + l, G.H["mano" + l][2])]))
        res["patas"].append((.06, [en("tarso" + l, G.H["tarso" + l][k]) for k in (1, 2)] + [en("pie" + l, G.H["pie" + l][2])]))
    return res


def main():
    carpeta = sys.argv[sys.argv.index("--") + 1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g = G.Morgana(500)
    cam, luces = G.escena(100, 100, 1)
    datos = {}
    for ruta in sorted(glob.glob(os.path.join(carpeta, "*_*_[di].png"))):
        nombre = os.path.basename(ruta)[:-4]
        e, f, lado = re.fullmatch(r"(\w+)_(\d+)_([di])", nombre).groups()
        az, c = R.camara(e, 1 if lado == "d" else -1)
        pose, op = R.postura(e, int(f), c)
        R.ajustar(e, pose)
        g.posar(pose, **op)
        G.apuntar(cam, luces, az, (0, 0, 0), 1, 6)
        M = cam.rotation_euler.to_matrix()
        der, arr = M @ V((1, 0, 0)), M @ V((0, 1, 0))
        datos[nombre] = {z: [[round(r * U, 1)] + [round(n, 1) for p in pts for n in (50 + p.dot(der) * U, 78 - p.dot(arr) * U)]
                             for r, pts in lista] for z, lista in partes(g, e).items()}
    with open(os.path.join(carpeta, "tacto.json"), "w", encoding="utf-8") as h:
        json.dump(datos, h, separators=(",", ":"))
    print("TACTO", len(datos), "imágenes", flush=True)


if __name__ == "__main__":
    main()
