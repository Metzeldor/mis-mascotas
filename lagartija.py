# -*- coding: utf-8 -*-
"""Lagartija que cruza el suelo de vez en cuando y que los gatos persiguen.

- No tiene temporizador propio: la mueve Gato.paso(), así que oculta o cerrada
  no gasta nada. Cuenta el tiempo en fotogramas.
- Corre a tirones, huye del gato más cercano y, acorralada contra el borde, se
  cuela entre sus patas. Si la atrapan, forcejea un momento y se escapa ilesa.
- No recibe clics: se pulsa lo que haya detrás.
"""
import math
import random

from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QPainter, QColor, QPen, QPainterPath, QLinearGradient
from PyQt5.QtWidgets import QWidget

# Unidades del dibujo: origen en el suelo, bajo el centro del cuerpo
ANCHO_U, ALTO_U, PIE_U = 84.0, 26.0, 3.0
# Velocidades en unidades por fotograma (el gato mediano corre a 4)
PASEO, HUIDA, REGATE, ESCAPE = 2.2, 4.4, 6.5, 7.5
CONTORNO = QColor("#2F5A2B")


def _pluma(color, ancho):
    pen = QPen(QColor(color), ancho, Qt.SolidLine, Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def dibujar_lagartija(p, fase, corre=True):
    """Mirando a la derecha. 'fase' (radianes) mueve patas y cola."""
    onda = 2.6 if corre else 0.9
    paso = 4.2 if corre else 0.0

    def pata(x, desfase, color):
        pie = x + paso * math.sin(fase + desfase)
        alza = max(0.0, math.cos(fase + desfase)) * 2.2 if corre else 0.0
        ruta = QPainterPath(QPointF(x, -6))
        ruta.quadTo(QPointF(x - 3.5, -4.5), QPointF(pie, -1 - alza))
        ruta.lineTo(QPointF(pie + 2.6, -0.8 - alza))
        p.setBrush(Qt.NoBrush)
        p.setPen(_pluma(CONTORNO, 4.0))
        p.drawPath(ruta)
        p.setPen(_pluma(color, 2.1))
        p.drawPath(ruta)

    pata(11, math.pi, "#4E8F3F")                 # las dos patas del fondo
    pata(-7, 0.0, "#4E8F3F")

    # Cuerpo y cola en una sola silueta que se afina hacia atrás
    arriba, abajo = [], []
    for i in range(25):
        t = i / 24                               # 0 = cuello, 1 = punta de la cola
        x = 15 - 53 * t
        grosor = 4.6 * (1 - t) ** 0.75 + 0.35
        if t < 0.15:
            grosor *= 0.75 + t / 0.6
        y = -7.2 + 3.4 * max(0.0, t - 0.4) + onda * t * math.sin(fase + 7 * t)
        arriba.append(QPointF(x, y - grosor))
        abajo.append(QPointF(x, min(-0.4, y + grosor * 0.8)))
    silueta = QPainterPath(arriba[0])
    for q in arriba[1:] + abajo[::-1]:
        silueta.lineTo(q)
    silueta.closeSubpath()
    verde = QLinearGradient(QPointF(0, -13), QPointF(0, -2))
    verde.setColorAt(0, QColor("#8FD35A"))
    verde.setColorAt(0.6, QColor("#5FB04A"))
    verde.setColorAt(1, QColor("#E6EDA8"))
    cabeza = QPainterPath(QPointF(12, -11))
    cabeza.cubicTo(QPointF(17, -15.5), QPointF(23, -13.5), QPointF(27, -8.6))
    cabeza.cubicTo(QPointF(27.5, -6), QPointF(20, -4), QPointF(12, -4.4))
    cabeza.closeSubpath()
    todo = silueta.united(cabeza)
    p.setPen(_pluma(CONTORNO, 1.5))
    p.setBrush(verde)
    p.drawPath(todo)

    p.setPen(Qt.NoPen)                           # lunares del lomo
    p.setBrush(QColor("#3E7D35"))
    for i in (4, 7, 10, 13):
        q = arriba[i]
        p.drawEllipse(QPointF(q.x(), q.y() + 2.4), 1.5 - i * 0.05, 1.0)

    pata(9, 0.0, "#79C552")                      # las dos patas de delante
    pata(-9, math.pi, "#79C552")

    p.setPen(_pluma(CONTORNO, 0.8))
    p.setBrush(QColor("#FFD75A"))
    p.drawEllipse(QPointF(20.4, -10.6), 2.2, 2.2)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#17170F"))
    p.drawEllipse(QPointF(20.9, -10.6), 1.1, 1.6)
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(QPointF(21.3, -11.4), 0.5, 0.5)
    p.setPen(_pluma(CONTORNO, 0.8))              # sonrisa
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(19.5, -9.5, 7, 4), 200 * 16, 120 * 16)


class Lagartija(QWidget):
    def __init__(self, cfg, gatos, flags, al_mostrar=None):
        super().__init__(None, flags | Qt.WindowDoesNotAcceptFocus
                         | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("gato-escritorio-lagartija")
        self.gatos, self.al_mostrar = gatos, al_mostrar
        self.esc = gatos[0].esc_base             # distancias
        self.s = self.esc * float(cfg.get("tamano", 1.0))
        self.resize(int(ANCHO_U * self.s), int(ALTO_U * self.s))
        self.activa = bool(cfg.get("activo", True))
        self.por_segundo = 1000 / float(gatos[0].cfg.get("intervalo_ms", 60))
        lo = max(5.0, float(cfg.get("cada_min_s", 120)))
        self.cada = (lo, max(lo, float(cfg.get("cada_max_s", 300))))
        self.modo = "fuera"       # "corre", "pausa", "atrapada", "escapa"
        self.x = self.y = 0.0
        self.dir = 1
        self.suelo = None
        self.fase = 0.0
        self.rondas = 0
        self.cuenta = self.vida = self.quieta_giro = self.regate = self.regates = 0
        self.espera = self._fotogramas(20, 45)   # la primera visita tarda poco

    def _fotogramas(self, lo, hi):
        return int(random.uniform(lo, hi) * self.por_segundo)

    def disponible(self):
        """¿Se la puede perseguir?"""
        return self.modo in ("corre", "pausa")

    # -- entrar y salir -----------------------------------------------------------
    def aparecer(self):
        """Entra por el lado de la pantalla más alejado de los gatos."""
        self.suelo = self.gatos[0].buscar_suelo(self.gatos[0].x)
        x1, x2, self.y = self.suelo[:3]
        izq = min(abs(g.x - x1) for g in self.gatos)
        der = min(abs(g.x - x2) for g in self.gatos)
        self.dir = 1 if izq >= der else -1
        self.x = float(x1 if self.dir > 0 else x2)
        self.modo, self.cuenta = "corre", self._fotogramas(1.5, 2.5)
        self.vida = self._fotogramas(22, 35)
        self.rondas = random.randint(2, 4)       # veces que se deja atrapar antes de irse
        self.quieta_giro = self.regate = self.regates = 0
        self.recolocar()
        self.show()
        self.raise_()
        if self.al_mostrar is not None:
            self.al_mostrar(self)

    def irse(self):
        self.modo = "fuera"
        self.espera = self._fotogramas(*self.cada)
        self.hide()

    def atrapar(self, gato):
        """Un gato le pone la pata encima. False si se le escurre."""
        if not self.disponible() or self.regate > 0:
            return False
        if random.random() < 0.45:               # se escurre entre las patas
            self.regate, self.cuenta = int(150 / REGATE), 12
            return False
        self.modo, self.cuenta = "atrapada", self._fotogramas(1.6, 2.6)
        self.rondas -= 1
        self.vida = max(self.vida, self._fotogramas(9, 13))     # tiempo para otra ronda
        self.dir = 1 if self.x >= gato.x else -1
        # se queda justo delante de las patas, sin salirse de la pantalla
        self.x = min(max(gato.x + self.dir * 34 * self.esc, self.suelo[0]), self.suelo[1])
        return True

    # -- cada fotograma ---------------------------------------------------------------
    def paso(self):
        if self.modo == "fuera":
            if self.activa:
                self.espera -= 1
                if self.espera <= 0:
                    self.aparecer()
            return
        self.cuenta -= 1
        self.vida -= 1
        self.y = self.gatos[0].buscar_suelo(min(max(self.x, self.suelo[0]),
                                                self.suelo[1]))[2]
        if self.modo == "atrapada":
            self.fase += 1.3
            if self.cuenta <= 0 and self.rondas > 0:     # se suelta y sigue el juego
                self.modo, self.cuenta = "corre", random.randint(16, 26)
                self.regate = int(150 / REGATE)
            elif self.cuenta <= 0:
                self.modo = "escapa"
        elif self.modo == "escapa":
            self.avanzar(ESCAPE)
        else:
            self.correr()
        if self.modo != "fuera":
            self.recolocar()
            self.update()

    def correr(self):
        cerca = [g for g in self.gatos if g.isVisible() and g.en_suelo()
                 and abs(g.x - self.x) < 210 * self.esc]
        self.quieta_giro -= 1
        if self.vida <= 0 and self.regate <= 0:  # ya ha tenido bastante
            self.dir = 1 if self.x > (self.suelo[0] + self.suelo[1]) / 2 else -1
            self.modo = "escapa"
            return
        if self.regate > 0:                      # colándose entre las patas
            self.regate -= 1
            self.modo = "corre"
            self.avanzar(REGATE)
            return
        if cerca and self.quieta_giro <= 0:
            g = min(cerca, key=lambda g: abs(g.x - self.x))
            lado = 1 if self.x >= g.x else -1
            if lado != self.dir:
                self.dir = lado
                self.quieta_giro = 10            # sin esto giraría sin parar
        if self.cuenta <= 0:                     # corre a tirones, como las de verdad
            if self.modo == "corre":
                self.modo = "pausa"
                self.cuenta = random.randint(6, 11) if cerca else random.randint(10, 35)
            else:
                self.modo = "corre"
                self.cuenta = random.randint(14, 28)
        if self.modo == "corre":
            self.avanzar(HUIDA if cerca else PASEO)
        else:
            self.fase += 0.12

    def avanzar(self, vel):
        self.x += self.dir * vel * self.esc
        self.fase += 0.45 + vel * 0.09
        x1, x2 = self.suelo[:2]
        fuera = self.x < x1 if self.dir < 0 else self.x > x2
        if not fuera:
            return
        if self.modo != "escapa" and self.regates < 3:
            self.regates += 1                    # acorralada: media vuelta y a correr
            self.dir = -self.dir
            self.x = float(min(max(self.x, x1), x2))
            self.modo, self.cuenta = "corre", 20
            self.regate = int(260 / REGATE)
        elif abs(self.x - (x1 if self.dir < 0 else x2)) > 45 * self.s:
            self.irse()

    # -- dibujo -------------------------------------------------------------------------
    def recolocar(self):
        self.move(int(round(self.x - self.width() / 2)),
                  int(round(self.y - (ALTO_U - PIE_U) * self.s)))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, (ALTO_U - PIE_U) * self.s)
        p.scale(self.s * self.dir, self.s)
        p.translate(5, 0)                        # la cola pesa más: se centra
        dibujar_lagartija(p, self.fase, self.modo != "pausa")


def soltar(lagartija):
    """Orden del menú: que salga ahora."""
    if lagartija.modo == "fuera":
        lagartija.aparecer()
