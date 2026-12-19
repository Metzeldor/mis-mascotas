# -*- coding: utf-8 -*-
"""Pelota que se lanza con el ratón y que los gatos persiguen y devuelven.

- No tiene temporizador propio: la mueve Gato.paso(). Quieta no se redibuja.
- Se arrastra y se suelta para lanzarla; un clic la hace botar.
- Solo rebota en el suelo y en los bordes: no se queda sobre las ventanas.
"""
import json
import math
import random
import time

from PyQt5.QtCore import Qt, QPointF, QRect
from PyQt5.QtGui import (QPainter, QColor, QPen, QPainterPath, QRadialGradient,
                         QRegion)
from PyQt5.QtWidgets import QApplication, QWidget

RADIO_U = 8.0
GRAVEDAD, REBOTE, RODAR = 1.1, 0.62, 0.972       # por fotograma
MAXIMA = 26.0                                    # unidades por fotograma


def dibujar_pelota(p, r, angulo):
    p.save()
    p.rotate(angulo)
    bola = QPainterPath()
    bola.addEllipse(QPointF(0, 0), r, r)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2FA7A0"))
    p.drawPath(bola)
    p.setClipPath(bola)
    p.setBrush(QColor("#FFF3D6"))                # la banda deja ver cómo gira
    p.drawRect(int(-r - 1), int(-r * 0.3), int(2 * r + 2), int(r * 0.62))
    p.setBrush(QColor("#F2684A"))
    p.drawEllipse(QPointF(0, 0), r * 0.36, r * 0.36)
    p.restore()
    luz = QRadialGradient(QPointF(-r * 0.4, -r * 0.5), r * 1.7)   # no gira
    luz.setColorAt(0.0, QColor(255, 255, 255, 130))
    luz.setColorAt(0.4, QColor(255, 255, 255, 0))
    luz.setColorAt(1.0, QColor(0, 20, 30, 120))
    p.setPen(QPen(QColor("#23403F"), max(1.0, r * 0.14)))
    p.setBrush(luz)
    p.drawEllipse(QPointF(0, 0), r, r)


class Pelota(QWidget):
    def __init__(self, cfg, gatos, flags, ruta_config=None):
        super().__init__(None, flags | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("gato-escritorio-pelota")
        self.setCursor(Qt.OpenHandCursor)
        self.gatos, self.ruta = gatos, ruta_config
        self.esc = gatos[0].esc_base
        self.r = RADIO_U * self.esc * float(cfg.get("tamano", 1.0))
        lado = int(2 * self.r + 4)
        self.resize(lado, lado)
        self.setMask(QRegion(QRect(0, 0, lado, lado), QRegion.Ellipse))
        self.activa = bool(cfg.get("activo", True))
        suelo = gatos[0].buscar_suelo(gatos[0].x)
        self.x = suelo[0] + (suelo[1] - suelo[0]) * 0.45
        self.y = suelo[2] - self.r               # centro de la pelota
        self.vx = self.vy = self.angulo = 0.0
        self.quieta = True
        self.portador = None                     # gato que la lleva en la boca
        self.pulsada = None                      # dónde la agarró el ratón
        self.movida = False
        self.rastro = []                         # últimas posiciones del ratón
        self.lanzamiento = 0                     # cada gato decide una vez por tiro
        self.origen = None                       # desde dónde la lanzó el usuario
        self.recolocar()

    # -- para los gatos -------------------------------------------------------------
    def disponible(self, gato):
        return self.isVisible() and self.portador in (None, gato)

    def suelo(self):
        return self.gatos[0].buscar_suelo(self.x)

    def al_alcance(self, gato):
        """¿Está lo bastante baja para darle con la pata?"""
        return gato.y - self.y < 42 * gato.s + self.r

    def golpear(self, lado, fuerza):
        self.vx = lado * fuerza * random.uniform(4.5, 8.0) * self.esc
        self.vy = -random.uniform(3.0, 8.0) * self.esc
        self.quieta = False

    def coger(self, gato):
        self.portador, self.quieta = gato, False
        self.vx = self.vy = 0.0
        self.raise_()

    def soltar(self):
        gato, self.portador = self.portador, None
        if gato is not None:
            self.vx, self.vy, self.quieta = gato.dir * 1.2 * self.esc, 0.0, False

    # -- para el usuario ------------------------------------------------------------
    def lanzar(self, x, y, vx, vy):
        self.portador = None
        self.x, self.y = float(x), float(y)
        v = math.hypot(vx, vy)
        k = min(1.0, MAXIMA * self.esc / v) if v else 1.0
        self.vx, self.vy, self.quieta = vx * k, vy * k, False
        self.origen = self.x
        self.lanzamiento += 1

    def lanzar_desde(self, pos):
        """Orden del menú: sale hacia el lado con más sitio."""
        if not self.isVisible():
            self.mostrar(True)
        self.x = float(pos.x())
        x1, x2 = self.suelo()[:2]
        lado = 1 if self.x < (x1 + x2) / 2 else -1
        self.lanzar(pos.x(), pos.y(), lado * random.uniform(9, 14) * self.esc,
                    -random.uniform(4, 9) * self.esc)

    def mostrar(self, visible):
        self.activa = visible
        self.con_gatos(visible)
        self.guardar()

    def con_gatos(self, visible):
        """Se oculta con los gatos: sin ellos nadie la movería."""
        self.portador = self.pulsada = None
        self.setVisible(visible and self.activa)

    def guardar(self):
        if self.ruta is None:
            return
        try:
            with open(self.ruta, encoding="utf-8") as f:
                cfg = json.load(f)
            cfg.setdefault("pelota", {})["activo"] = self.activa
            with open(self.ruta, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except (OSError, ValueError) as e:
            print(f"[pelota] no pude guardar los ajustes: {e}")

    def mousePressEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        self.pulsada, self.movida, self.portador = ev.globalPos(), False, None
        self.vx = self.vy = 0.0
        self.rastro = [(time.monotonic(), ev.globalPos())]
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev):
        if self.pulsada is None:
            return
        q = ev.globalPos()
        if (q - self.pulsada).manhattanLength() > 5:
            self.movida = True
        if self.movida:
            self.rastro = self.rastro[-12:] + [(time.monotonic(), q)]
            self.x, self.y = float(q.x()), float(q.y())
            self.recolocar()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton or self.pulsada is None:
            return
        self.pulsada = None
        self.setCursor(Qt.OpenHandCursor)
        if not self.movida:                      # un clic: bota
            self.lanzar(self.x, self.y, random.choice((-1, 1)) * 5 * self.esc,
                        -11 * self.esc)
            return
        ahora, q = time.monotonic(), ev.globalPos()
        antes = [(t, a) for t, a in self.rastro if ahora - t < 0.12]
        vx = vy = 0.0
        if antes:
            t, a = antes[0]
            f = 0.06 / max(0.03, ahora - t)      # de segundos a fotogramas
            vx, vy = (q.x() - a.x()) * f, (q.y() - a.y()) * f
        self.lanzar(q.x(), q.y(), vx, vy)

    # -- cada fotograma ---------------------------------------------------------------
    def paso(self):
        if not self.isVisible() or self.pulsada is not None:
            return
        g = self.portador
        if g is not None:
            if g.juego_pelota == "llevar" and not g.agarrado():
                self.x = g.x + g.dir * g.boca[0] * g.s  # en la boca
                self.y = g.y - g.boca[1] * g.s
                self.recolocar()
                return
            self.soltar()
        x1, x2, piso = self.suelo()[:3]
        piso -= self.r
        if self.quieta and abs(self.y - piso) < 1:
            return
        self.vy += GRAVEDAD * self.esc
        self.x += self.vx
        self.y += self.vy
        if self.x < x1 + self.r or self.x > x2 - self.r:
            self.x = min(max(self.x, x1 + self.r), x2 - self.r)
            self.vx *= -0.75
        techo = QApplication.primaryScreen().virtualGeometry().top() + self.r
        if self.y < techo:
            self.y, self.vy = techo, abs(self.vy) * 0.5
        if self.y >= piso:
            self.y = piso
            self.vy = -self.vy * REBOTE if self.vy > 3 * self.esc else 0.0
            self.vx *= RODAR
        self.quieta = (self.y == piso and self.vy == 0.0
                       and abs(self.vx) < 0.25 * self.esc)
        self.angulo = (self.angulo + math.degrees(self.vx / self.r)) % 360
        self.recolocar()
        self.update()

    def recolocar(self):
        self.move(int(round(self.x - self.width() / 2)),
                  int(round(self.y - self.height() / 2)))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        dibujar_pelota(p, self.r, self.angulo)
