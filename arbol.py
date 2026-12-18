# -*- coding: utf-8 -*-
"""Árbol de Navidad para el gato de escritorio.

- Se apoya en el suelo (barra de tareas) y se puede arrastrar a los lados.
- Clic izquierdo: cambia las luces (parpadeo, fijas, apagadas).
- Clic derecho: menú. Los gatos lo mueven con golpear().
"""
import json
import math
import os
import random

from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF
from PyQt5.QtGui import (QPainter, QColor, QPen, QPixmap, QPolygonF, QRegion,
                         QPainterPath, QLinearGradient, QRadialGradient)
from PyQt5.QtWidgets import QApplication, QWidget, QMenu

# Unidades del dibujo: origen en el centro de la base, "y" negativa hacia arriba
ANCHO_U, ALTO_U, PIE_U = 156.0, 208.0, 5.0
MEDIO_U = 54.0                      # media anchura de las ramas de abajo
CONTORNO = QColor("#173D2A")
# Pisos de ramas: (y de abajo, y de arriba, media anchura)
PISOS = [(-24, -92, 54), (-60, -124, 44), (-95, -152, 33), (-127, -174, 21)]
# Bolas: (x, y de donde cuelga, radio, color)
BOLAS = [(-42, -27, 5.6, "#E23B3B"), (-15, -23, 5.6, "#F2B632"),
         (16, -23, 5.6, "#4E9BE6"), (43, -27, 5.6, "#E23B3B"),
         (-33, -62, 5.2, "#4E9BE6"), (0, -58, 5.2, "#E23B3B"),
         (33, -62, 5.2, "#F2B632"), (-23, -97, 4.7, "#F2B632"),
         (23, -97, 4.7, "#E23B3B"), (0, -125, 4.2, "#4E9BE6")]
COLORES_LUZ = ["#FFD84D", "#FF6B6B", "#6BD5FF", "#FF9DE2", "#9DFF8A"]
MODOS = ["parpadeo", "fijas", "apagadas"]


def _pluma(color, ancho):
    pen = QPen(QColor(color), ancho, Qt.SolidLine, Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _guirnalda(piso):
    """Puntos de la guirnalda que cruza un piso de ramas."""
    yb, yt, w = piso
    ancho, y = w * 0.62, yb + (yt - yb) * 0.36
    return [(ancho * t, y + 8 * (1 - t * t)) for t in (i / 6 - 1 for i in range(13))]


LUCES = [(x, y, COLORES_LUZ[(i + n) % len(COLORES_LUZ)])
         for n, piso in enumerate(PISOS)
         for i, (x, y) in enumerate(_guirnalda(piso)[1::2 if n < 3 else 4])]


def dibujar_fijo(p):
    """Maceta, tronco, ramas y guirnaldas (lo que no cambia)."""
    p.setPen(_pluma("#3F2716", 1.5))
    p.setBrush(QColor("#7A4E2D"))
    p.drawRect(QRectF(-6, -34, 12, 20))
    p.setPen(_pluma("#6B1717", 1.5))
    p.setBrush(QColor("#C43434"))
    p.drawPolygon(QPolygonF([QPointF(-17, -15), QPointF(17, -15),
                             QPointF(13, 0), QPointF(-13, 0)]))
    p.setBrush(QColor("#E9C25A"))
    p.drawRoundedRect(QRectF(-19, -19, 38, 6), 2, 2)
    for yb, yt, w in PISOS:
        path = QPainterPath(QPointF(0, yt))
        path.quadTo(QPointF(w * 0.38, yb + (yt - yb) * 0.42), QPointF(w, yb - 3))
        n = 6
        for i in range(n):                    # borde de abajo ondulado
            x1, x2 = w - 2 * w * i / n, w - 2 * w * (i + 1) / n
            caida = 3 * (1 - abs(x2) / w)
            path.quadTo(QPointF((x1 + x2) / 2, yb + 9), QPointF(x2, yb - 3 + caida))
        path.quadTo(QPointF(-w * 0.38, yb + (yt - yb) * 0.42), QPointF(0, yt))
        g = QLinearGradient(QPointF(-w, yt), QPointF(w, yb))
        g.setColorAt(0, QColor("#4CAF6E"))
        g.setColorAt(1, QColor("#1F6E41"))
        p.setPen(_pluma(CONTORNO, 1.6))
        p.setBrush(g)
        p.drawPath(path)
    p.setBrush(Qt.NoBrush)
    for piso in PISOS:
        pts = _guirnalda(piso)
        path = QPainterPath(QPointF(*pts[0]))
        for q in pts[1:]:
            path.lineTo(QPointF(*q))
        p.setPen(_pluma("#E9C25A", 1.5))
        p.drawPath(path)


def dibujar_estrella(p, encendida):
    cy = -179
    if encendida:
        g = QRadialGradient(QPointF(0, cy), 20)
        g.setColorAt(0, QColor(255, 225, 110, 170))
        g.setColorAt(1, QColor(255, 225, 110, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(0, cy), 20, 20)
    puntos = []
    for i in range(10):
        r, a = (11.5 if i % 2 == 0 else 5), -math.pi / 2 + i * math.pi / 5
        puntos.append(QPointF(r * math.cos(a), cy + r * math.sin(a)))
    p.setPen(_pluma("#8A6410", 1.4))
    p.setBrush(QColor("#FFD84D" if encendida else "#D9B446"))
    p.drawPolygon(QPolygonF(puntos))


class Arbol(QWidget):
    def __init__(self, cfg, esc, ruta_config, flags):
        super().__init__(None, flags | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("gato-escritorio-arbol")
        self.ruta_config = ruta_config
        self.s = esc * float(cfg.get("tamano", 1.0))
        self.dpr = QApplication.primaryScreen().devicePixelRatio()
        self.resize(int(ANCHO_U * self.s), int(ALTO_U * self.s))
        # Solo el contorno del árbol recibe clics; alrededor se pulsa lo de detrás
        self.setMask(QRegion(QPolygonF([
            self._px(x, y) for x, y in ((-22, 5), (-72, -8), (-72, -34), (-24, -200),
                                        (24, -200), (72, -34), (72, -8), (22, 5))
        ]).toPolygon()))

        self.angulo = self.vel = 0.0           # inclinación de todo el árbol
        self.bolas = [[0.0, 0.0] for _ in BOLAS]   # [ángulo, velocidad]
        self.agujas = []                       # hojitas que caen
        self.golpes = 0
        self.tick = 0
        self.modo = cfg.get("luces") if cfg.get("luces") in MODOS else MODOS[0]
        self.arrastrando = False
        self.pulsado = None
        self.gatos = []

        zona = QApplication.primaryScreen().availableGeometry()
        pos = min(1.0, max(0.0, float(cfg.get("posicion", 0.85))))
        self.x = zona.left() + pos * zona.width()
        self.y, self.vy = 0.0, 0.0
        self.fijo = self._pintar_fijo()
        self.apoyar()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.paso)
        self.timer.setInterval(450)

    # Oculto no gasta nada: el temporizador solo corre mientras se ve
    def showEvent(self, ev):
        self.timer.start()
        super().showEvent(ev)

    def hideEvent(self, ev):
        self.timer.stop()
        super().hideEvent(ev)

    def _px(self, x, y):
        return QPointF((x + ANCHO_U / 2) * self.s, (y + ALTO_U - PIE_U) * self.s)

    def _pintar_fijo(self):
        pm = QPixmap(int(self.width() * self.dpr), int(self.height() * self.dpr))
        pm.setDevicePixelRatio(self.dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.s, self.s)
        p.translate(ANCHO_U / 2, ALTO_U - PIE_U)
        dibujar_fijo(p)
        p.end()
        return pm

    # -- posición ---------------------------------------------------------------
    def _pantalla(self):
        for sc in QApplication.screens():
            if sc.geometry().left() <= self.x <= sc.geometry().right():
                return sc
        return QApplication.primaryScreen()

    def suelo(self):
        return self._pantalla().availableGeometry().bottom() + 1

    def apoyar(self):
        g, m = self._pantalla().geometry(), MEDIO_U * self.s
        self.x = min(max(self.x, g.left() + m), g.right() - m)
        self.y = float(self.suelo())
        self.recolocar()

    def recolocar(self):
        self.move(int(round(self.x - self.width() / 2)),
                  int(round(self.y - (ALTO_U - PIE_U) * self.s)))

    def disponible(self):
        """¿Pueden jugar con él? (visible y apoyado en el suelo)"""
        return (self.isVisible() and not self.arrastrando
                and abs(self.y - self.suelo()) < 2)

    # -- movimiento ---------------------------------------------------------------
    def golpear(self, direccion, altura_px, fuerza=1.0):
        """Un gato le da un zarpazo a 'altura_px' del suelo, hacia 'direccion'."""
        self.golpes += 1
        self.vel += direccion * 0.011 * fuerza
        h = altura_px / self.s
        for bola, (bx, by, _, _) in zip(self.bolas, BOLAS):
            cerca = max(0.0, 1 - abs(-by - h) / 45)
            if bx * direccion > 12:            # las del otro lado se mueven menos
                cerca *= 0.35
            bola[1] += direccion * fuerza * (0.05 + 0.32 * cerca) * random.uniform(0.7, 1.2)
        for _ in range(random.randint(1, 3)):
            self.agujas.append([-direccion * random.uniform(8, 42),
                                -min(150, max(30, h + random.uniform(-5, 15))),
                                random.uniform(-0.4, 0.4), random.uniform(0.8, 1.6)])
        self.timer.setInterval(45)

    def paso(self):
        self.tick += 1
        if not self.isVisible():
            return
        if not self.arrastrando:
            suelo = self.suelo()
            if self.y < suelo - 0.5:           # lo han soltado en el aire
                self.vy += 3.0 * self.s
                self.y = min(suelo, self.y + self.vy)
                if self.y >= suelo:
                    self.vy = 0.0
                    self.apoyar()
                    self.guardar()
                    self.golpear(random.choice((-1, 1)), 60 * self.s, 1.5)
                self.recolocar()
            elif self.y > suelo + 0.5:         # cambió la barra de tareas
                self.apoyar()
        self.vel = (self.vel - 0.09 * self.angulo) * 0.92
        self.angulo = max(-0.07, min(0.07, self.angulo + self.vel))
        for b in self.bolas:
            b[1] = (b[1] - 0.14 * b[0] - 0.6 * self.vel) * 0.94
            b[0] = max(-1.3, min(1.3, b[0] + b[1]))
        for a in self.agujas:
            a[0] += a[2] + 0.4 * math.sin(a[1] / 6)
            a[1] += a[3]
        self.agujas = [a for a in self.agujas if a[1] < 0][-25:]
        quieto = (abs(self.angulo) + abs(self.vel) < 0.002 and not self.agujas
                  and all(abs(a) + abs(v) < 0.02 for a, v in self.bolas)
                  and not self.arrastrando and abs(self.y - self.suelo()) < 1)
        if quieto:
            self.angulo = self.vel = 0.0
            self.bolas = [[0.0, 0.0] for _ in BOLAS]
        intervalo = 450 if quieto else 45      # en reposo apenas gasta CPU
        if self.timer.interval() != intervalo:
            self.timer.setInterval(intervalo)
        self.update()

    # -- dibujo ---------------------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        base = (ALTO_U - PIE_U) * self.s
        p.translate(self.width() / 2, base)
        p.shear(-self.angulo, 0)               # la base queda quieta, la punta oscila
        p.drawPixmap(QPointF(-self.width() / 2, -base), self.fijo)
        p.scale(self.s, self.s)
        fase = self.tick if self.timer.interval() > 100 else self.tick // 10
        for i, (x, y, color) in enumerate(LUCES):
            viva = self.modo == "fijas" or (self.modo == "parpadeo" and (i + fase) % 3)
            c = QColor(color)
            p.setPen(Qt.NoPen)
            if viva:
                halo = QColor(c)
                halo.setAlpha(80)
                p.setBrush(halo)
                p.drawEllipse(QPointF(x, y), 4.6, 4.6)
                p.setBrush(c)
            else:
                p.setBrush(c.darker(230))
            p.drawEllipse(QPointF(x, y), 2.1, 2.1)
        for (x, y, r, color), (ang, _v) in zip(BOLAS, self.bolas):
            p.save()
            p.translate(x, y)
            p.rotate(-math.degrees(ang))
            p.setPen(_pluma("#E9C25A", 0.9))
            p.drawLine(QPointF(0, 0), QPointF(0, 4))
            c = QColor(color)
            g = QRadialGradient(QPointF(-r * 0.35, 4 + r * 0.6), r * 1.6)
            g.setColorAt(0, c.lighter(150))
            g.setColorAt(0.5, c)
            g.setColorAt(1, c.darker(150))
            p.setPen(_pluma(c.darker(220), 1.0))
            p.setBrush(g)
            p.drawEllipse(QPointF(0, 4 + r), r, r)
            p.restore()
        dibujar_estrella(p, self.modo != "apagadas")
        p.setPen(_pluma("#4CAF6E", 1.3))
        for x, y, dx, _v in self.agujas:
            p.drawLine(QPointF(x, y), QPointF(x + 2 + dx, y + 2))

    # -- ratón -----------------------------------------------------------------------
    def traer_gatos(self):
        """Al pulsar el árbol el gestor lo sube: los gatos vuelven delante."""
        for g in self.gatos:
            g.raise_()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.pulsado = ev.globalPos()
            self.agarre = (self.x - ev.globalX(), self.y - ev.globalY())
        elif ev.button() == Qt.RightButton:
            self.menu(ev.globalPos())
        QTimer.singleShot(80, self.traer_gatos)

    def mouseMoveEvent(self, ev):
        if self.pulsado is None or not ev.buttons() & Qt.LeftButton:
            return
        if (ev.globalPos() - self.pulsado).manhattanLength() > 8:
            self.arrastrando = True
        if self.arrastrando:
            self.x = ev.globalX() + self.agarre[0]
            self.y = min(float(self.suelo()), ev.globalY() + self.agarre[1])
            self.recolocar()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton or self.pulsado is None:
            return
        self.pulsado = None
        if self.arrastrando:
            self.arrastrando = False
            if self.y >= self.suelo() - 0.5:
                self.apoyar()
                self.guardar()
            self.timer.setInterval(45)
        else:
            self.poner_luces(MODOS[(MODOS.index(self.modo) + 1) % len(MODOS)])

    def poner_luces(self, modo):
        self.modo = modo
        self.guardar()
        self.update()

    def mostrar(self, visible):
        self.setVisible(visible)
        if visible:
            self.apoyar()
            QTimer.singleShot(80, self.traer_gatos)
        self.guardar()

    def menu(self, pos):
        m = QMenu()
        for modo in MODOS:
            a = m.addAction("Luces: " + modo, lambda modo=modo: self.poner_luces(modo))
            a.setCheckable(True)
            a.setChecked(modo == self.modo)
        m.addSeparator()
        m.addAction("Ocultar árbol", lambda: self.mostrar(False))
        m.exec_(pos)

    def guardar(self):
        """Recuerda posición, luces y si está visible en config.json."""
        zona = QApplication.primaryScreen().availableGeometry()
        try:
            with open(self.ruta_config, encoding="utf-8") as f:
                cfg = json.load(f)
            datos = dict(cfg.get("arbol") or {})
            datos.update(activo=self.isVisible(), luces=self.modo,
                         posicion=round((self.x - zona.left()) / zona.width(), 4))
            cfg["arbol"] = datos
            tmp = self.ruta_config + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.ruta_config)
        except (OSError, ValueError) as e:
            print(f"[arbol] no pude guardar la posición: {e}")
