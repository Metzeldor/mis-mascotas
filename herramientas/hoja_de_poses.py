#!/usr/bin/env python3
"""Dibuja todas las poses de los dos gatos en un PNG: hoja_de_poses.py [salida.png]"""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication
import main as M

POSES = [("caminar", 3), ("sentarse", 0), ("jugar", 1), ("tumbarse", 0),
         ("dormir", 0), ("acecho", 0), ("saltar", 0), ("acicalarse", 0),
         ("frente", 1), ("rascar", 3), ("comer", 1), ("comer", 4), ("arenero", 0)]

app = QApplication([])
cfg = M.cargar_config()
gatito = {**cfg, **M.CONFIG_GATITO, **(cfg.get("gatito") or {}), "bebe": True}
hoja = QPixmap(1500, 1850)
hoja.fill(QColor("#6C86B0"))
p = QPainter(hoja)
p.setRenderHint(QPainter.Antialiasing)
for j, c in enumerate((cfg, gatito)):
    for i, (pose, f) in enumerate(POSES):
        p.save()
        p.translate(30 + (i % 5) * 296, 90 + (i // 5 + 3 * j) * 305)
        p.scale(2.3, 2.3)
        M.dibujar_gato(p, M.Paleta(c), pose, f)
        p.restore()
p.end()
salida = sys.argv[1] if len(sys.argv) > 1 else "poses.png"
sys.exit(0 if hoja.save(salida) else f"no pude guardar {salida}")
