# -*- coding: utf-8 -*-
"""Comedero (comida y agua) y arenero de los gatos.

- Se apoyan en el suelo y se arrastran a los lados; recuerdan su sitio.
- Clic: rellena el comedero o limpia el arenero. Clic derecho: menú.
- Sin temporizador propio: los mueve Gato.paso(). En reposo no se redibujan.
"""
import json
import os
import random

from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF, QRect
from PyQt5.QtGui import (QPainter, QColor, QPen, QPainterPath, QLinearGradient,
                         QRegion)
from PyQt5.QtWidgets import QApplication, QWidget, QMenu


def _pluma(color, ancho):
    pen = QPen(QColor(color), ancho, Qt.SolidLine, Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


class Mueble(QWidget):
    CLAVE = ""                  # apartado de config.json
    NOMBRE = ""                 # para el menú; si falta, la clave
    ANCHO_U, ALTO_U = 80.0, 24.0
    MARGEN_BORDE = 50.0         # distancia mínima al borde de la pantalla
    ACCION = ""                 # lo que hace un clic

    def __init__(self, cfg, esc, ruta_config, flags):
        super().__init__(None, flags | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("gato-escritorio-" + self.CLAVE)
        self.ruta_config = ruta_config
        self.s = esc * float(cfg.get("tamano", 1.0))
        self.resize(int(self.ANCHO_U * self.s), int(self.ALTO_U * self.s))
        self.gatos = []
        self.pulsado = None
        self.arrastrando = False
        zona = QApplication.primaryScreen().availableGeometry()
        pos = min(1.0, max(0.0, float(cfg.get("posicion", 0.2))))
        self.x, self.y = zona.left() + pos * zona.width(), 0.0
        self.apoyar()

    # -- posición -------------------------------------------------------------
    def _pantalla(self):
        for sc in QApplication.screens():
            if sc.geometry().left() <= self.x <= sc.geometry().right():
                return sc
        return QApplication.primaryScreen()

    def apoyar(self):
        pantalla = self._pantalla()
        g, m = pantalla.geometry(), self.MARGEN_BORDE * self.s
        self.x = min(max(self.x, g.left() + m), g.right() - m)
        self.y = float(pantalla.availableGeometry().bottom() + 1)
        self.move(int(round(self.x - self.width() / 2)),
                  int(round(self.y - self.height())))

    def disponible(self, gato):
        """¿Puede usarlo este gato? (a la vista y en su misma pantalla)"""
        suelo = gato.buscar_suelo(gato.x)
        return (self.isVisible() and not self.arrastrando
                and suelo[0] <= self.x <= suelo[1] and abs(suelo[2] - self.y) < 2)

    def paso(self):
        if self.isVisible() and not self.arrastrando:
            if self._pantalla().availableGeometry().bottom() + 1 != self.y:
                self.apoyar()                    # cambió la barra de tareas
            self.animar()

    def animar(self):
        pass

    def accion(self):
        pass

    def mostrar(self, visible):
        self.setVisible(visible)
        if visible:
            self.apoyar()
            QTimer.singleShot(80, self.ordenar_capas)
        self.guardar()

    def ordenar_capas(self):
        """Los gatos van delante, salvo el que esté metido en el arenero."""
        for g in self.gatos:
            if not g.en_la_arena():
                g.raise_()

    # -- dibujo y ratón ---------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height())
        p.scale(self.s, self.s)
        p.translate(0, -1.5)
        self.dibujar(p)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.pulsado = ev.globalPos()
            self.agarre = self.x - ev.globalX()
        elif ev.button() == Qt.RightButton:
            m = QMenu()
            m.addAction(self.ACCION, self.accion)
            m.addAction("Ocultar " + (self.NOMBRE or self.CLAVE), lambda: self.mostrar(False))
            m.exec_(ev.globalPos())
        QTimer.singleShot(80, self.ordenar_capas)

    def mouseMoveEvent(self, ev):
        if self.pulsado is None or not ev.buttons() & Qt.LeftButton:
            return
        if (ev.globalPos() - self.pulsado).manhattanLength() > 8:
            self.arrastrando = True
        if self.arrastrando:
            self.x = ev.globalX() + self.agarre
            self.apoyar()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton or self.pulsado is None:
            return
        self.pulsado = None
        if self.arrastrando:
            self.arrastrando = False
            self.guardar()
        else:
            self.accion()

    def encendido(self):
        """Lo que se guarda como "activo"."""
        return self.isVisible()

    def guardar(self):
        zona = QApplication.primaryScreen().availableGeometry()
        try:
            with open(self.ruta_config, encoding="utf-8") as f:
                cfg = json.load(f)
            datos = dict(cfg.get(self.CLAVE) or {})
            datos.update(activo=self.encendido(),
                         posicion=round((self.x - zona.left()) / zona.width(), 4))
            cfg[self.CLAVE] = datos
            tmp = self.ruta_config + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.ruta_config)
        except (OSError, ValueError) as e:
            print(f"[{self.CLAVE}] no pude guardar la posición: {e}")


class Comedero(Mueble):
    """Dos cuencos: comida a la izquierda y agua a la derecha."""
    CLAVE = "comedero"
    ANCHO_U, ALTO_U = 76.0, 22.0
    MARGEN_BORDE = 92.0         # cabe un gato a cada lado
    ACCION = "Rellenar"
    CUENCO_U = 18.0             # del centro del comedero al de cada cuenco

    def __init__(self, *a):
        self.nivel = {"comida": 1.0, "agua": 1.0}
        self.relleno = 0
        self.cada = (240, 480)  # segundos entre comidas
        super().__init__(*a)

    def sitio(self, gato, que):
        """Dónde se pone el gato, y hacia dónde mira."""
        lado = -1 if que == "comida" else 1
        return self.x + lado * (self.CUENCO_U * self.s + 36 * gato.s), -lado

    def queda(self, que):
        return self.nivel[que] > 0.05

    def consumir(self, que, cantidad):
        self.nivel[que] = max(0.0, self.nivel[que] - cantidad)
        self.update()

    def accion(self):
        self.nivel = {"comida": 1.0, "agua": 1.0}
        self.relleno = 0
        self.update()

    def animar(self):
        if self.queda("comida") and self.queda("agua"):
            return
        self.relleno += 1                        # vacío: se rellena solo al rato
        if self.relleno > 500:
            self.accion()

    def dibujar(self, p):
        p.setPen(_pluma("#5A4632", 1.2))
        p.setBrush(QColor("#B98B5E"))
        p.drawRoundedRect(QRectF(-36, -4, 72, 4), 2, 2)
        for x, que, color in ((-self.CUENCO_U, "comida", "#E2574C"),
                              (self.CUENCO_U, "agua", "#4E9BE6")):
            n = self.nivel[que]
            p.setPen(_pluma("#4A3B33", 1.2))
            p.setBrush(QColor(color).darker(170))
            p.drawEllipse(QRectF(x - 14, -15, 28, 5))          # boca del cuenco
            if que == "comida" and n > 0.05:
                p.setPen(_pluma("#5E3A1C", 0.8))
                for i in range(int(3 + 12 * n)):               # croquetas
                    fila = 0 if i < 7 else 1 if i < 12 else 2
                    k = i - (0, 7, 12)[fila]
                    cx = x + (k - (3, 2, 1)[fila]) * 3.2
                    p.setBrush(QColor("#B9783F" if (i % 2) else "#9C5F2E"))
                    p.drawEllipse(QPointF(cx, -12.4 - fila * 2.1), 1.9, 1.5)
            elif que == "agua" and n > 0.05:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#A9DCF7"))
                p.drawEllipse(QPointF(x, -12.3), 5 + 7.5 * n, 0.9 + 0.9 * n)
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(x - 3, -12.6), 2.4, 0.5)
            g = QLinearGradient(QPointF(0, -13), QPointF(0, -3))
            g.setColorAt(0, QColor(color).lighter(120))
            g.setColorAt(1, QColor(color).darker(115))
            cuenco = QPainterPath(QPointF(x - 14, -12.5))
            cuenco.quadTo(QPointF(x, -8.2), QPointF(x + 14, -12.5))
            cuenco.lineTo(QPointF(x + 16, -3))
            cuenco.lineTo(QPointF(x - 16, -3))
            cuenco.closeSubpath()
            p.setPen(_pluma("#4A3B33", 1.2))
            p.setBrush(g)
            p.drawPath(cuenco)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 230))
            if que == "comida":                                # pececito
                p.drawEllipse(QPointF(x - 0.8, -6.2), 3.6, 1.7)
                cola = QPainterPath(QPointF(x + 2, -6.2))
                cola.lineTo(QPointF(x + 5, -8))
                cola.lineTo(QPointF(x + 5, -4.4))
                p.drawPath(cola)
            else:                                              # gota
                gota = QPainterPath(QPointF(x, -9.4))
                gota.cubicTo(QPointF(x + 3.6, -5), QPointF(x + 1.6, -3.8), QPointF(x, -3.9))
                gota.cubicTo(QPointF(x - 1.6, -3.8), QPointF(x - 3.6, -5), QPointF(x, -9.4))
                p.drawPath(gota)


class Arenero(Mueble):
    """Bandeja vista de lado: se pone delante del gato y le tapa las patas."""
    CLAVE = "arenero"
    ANCHO_U, ALTO_U = 108.0, 56.0
    CAJA_U = 24.0               # alto de la bandeja; encima solo vuela la arena
    MARGEN_BORDE = 56.0
    ACCION = "Limpiar"
    MAX_MONTONES = 4

    def __init__(self, *a):
        self.montones = 0
        self.granos = []        # [x, y, vx, vy] de la arena que salta
        super().__init__(*a)
        self._recortar()

    def _recortar(self):
        """Sin arena en el aire solo la bandeja ocupa pantalla y recibe clics."""
        alto = self.height() if self.granos else int(self.CAJA_U * self.s)
        self.setMask(QRegion(QRect(0, self.height() - alto, self.width(), alto)))

    def salpicar(self, direccion):
        for _ in range(4):
            self.granos.append([random.uniform(-6, 16) * direccion, -15.0,
                                -direccion * random.uniform(0.6, 2.6),
                                random.uniform(-4.2, -2.2)])
        self._recortar()

    def ensuciar(self):
        self.montones = min(self.MAX_MONTONES, self.montones + 1)
        self.update()

    def accion(self):
        self.montones = 0
        self.update()

    def animar(self):
        if not self.granos:
            return
        for g in self.granos:
            g[0] += g[2]
            g[1] += g[3]
            g[3] += 0.55
        self.granos = [g for g in self.granos if g[1] < -13 and abs(g[0]) < 50]
        if not self.granos:
            self._recortar()
        self.update()

    def dibujar(self, p):
        arena = QPainterPath(QPointF(-45, -12))
        arena.cubicTo(QPointF(-25, -19), QPointF(-12, -14), QPointF(0, -16))
        arena.cubicTo(QPointF(15, -19), QPointF(28, -14), QPointF(45, -12))
        arena.closeSubpath()
        p.setPen(_pluma("#A88F62", 1.0))
        p.setBrush(QColor("#EBD9AE"))
        p.drawPath(arena)
        for x in (-31, 30, -17, 17)[:self.montones]:           # montoncitos tapados
            m = QPainterPath(QPointF(x - 7, -13))
            m.quadTo(QPointF(x, -25), QPointF(x + 7, -13))
            p.setPen(_pluma("#8C7448", 1.0))
            p.setBrush(QColor("#D2BA86"))
            p.drawPath(m)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#8A6239"))
            p.drawEllipse(QPointF(x + 0.5, -17.6), 1.7, 1.1)
        g = QLinearGradient(QPointF(0, -14), QPointF(0, 0))
        g.setColorAt(0, QColor("#7FC4C9"))
        g.setColorAt(1, QColor("#4C969E"))
        p.setPen(_pluma("#2E5C63", 1.4))
        p.setBrush(g)
        caja = QPainterPath(QPointF(-48, -12))
        caja.lineTo(QPointF(48, -12))
        caja.lineTo(QPointF(43, 0))
        caja.lineTo(QPointF(-43, 0))
        caja.closeSubpath()
        p.drawPath(caja)
        p.setBrush(QColor("#A5DDE0"))
        p.drawRoundedRect(QRectF(-51, -14.5, 102, 4.4), 2.2, 2.2)
        p.setPen(Qt.NoPen)                                     # huella
        p.setBrush(QColor(255, 255, 255, 200))
        p.drawEllipse(QPointF(0, -4), 2.3, 1.7)
        for dx, dy in ((-2.9, -6), (-1, -7.4), (1, -7.4), (2.9, -6)):
            p.drawEllipse(QPointF(dx, dy), 0.9, 1.0)
        p.setBrush(QColor("#DCC48F"))
        for x, y, _vx, _vy in self.granos:
            p.drawEllipse(QPointF(x, y), 1.1, 1.1)
