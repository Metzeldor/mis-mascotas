# -*- coding: utf-8 -*-
"""Portátil que aparece mientras Claude Code trabaja, para que los gatos reaccionen.

- Claude Code ejecuta avisos (hooks) que escriben una palabra en
  $XDG_RUNTIME_DIR/gato-escritorio/<pid de Claude>: trabaja, espera, termina o
  reposo. Nada más: ni mensajes ni archivos. Los instala conectar_claude.py.
- La carpeta solo existe con el programa abierto; cerrado, los avisos no hacen nada.
- Sin temporizador propio: lo mueve Gato.paso(), que lee la carpeta 3 veces por segundo.
"""
import os
import time

from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QColor, QPolygonF, QPainterPath

from muebles import Mueble, _pluma

CADUCA_S = 30 * 60          # sin noticias de Claude, se da por parado
FIESTA = 170                # fotogramas que dura "terminado"
RENGLONES = ((0, 14), (3, 20), (3, 11), (6, 17), (6, 9), (3, 15), (0, 7), (0, 18))
COLORES = ("#E58F6B", "#8FD0C8", "#E9D8A6", "#9DB7F0")


def carpeta_avisos():
    base = os.environ.get("XDG_RUNTIME_DIR")
    return os.path.join(base, "gato-escritorio") if base else None


class Portatil(Mueble):
    CLAVE = "portatil"
    NOMBRE = "el portátil"
    ANCHO_U, ALTO_U = 60.0, 42.0
    MARGEN_BORDE = 95.0         # cabe un gato a cada lado
    ACCION = "Llamar al gato"

    def __init__(self, cfg, esc, ruta_config, flags, carpeta=None, al_mostrar=None):
        super().__init__(cfg, esc, ruta_config, flags)
        self.activo = bool(cfg.get("activo", True))
        self.carpeta, self.al_mostrar = carpeta, al_mostrar
        self.sesiones = {}      # pid de Claude -> última palabra
        self.aviso = None       # "trabaja", "espera", "termina" o None
        self.numero = 0         # cambia con cada aviso: los gatos reaccionan una vez
        self.fiesta = self.tick = 0
        if carpeta:
            try:
                os.makedirs(carpeta, mode=0o700, exist_ok=True)
            except OSError as e:
                print(f"[portatil] sin avisos de Claude Code: {e}")
                self.carpeta = None

    def cerrar(self):
        """Al salir quita la carpeta: los avisos dejan de escribir."""
        if self.carpeta:
            try:
                for nombre in os.listdir(self.carpeta):
                    if nombre.isdigit():
                        os.remove(os.path.join(self.carpeta, nombre))
                os.rmdir(self.carpeta)
            except OSError:
                pass

    # -- avisos -----------------------------------------------------------------
    def leer(self):
        """Última palabra de cada sesión de Claude Code que siga abierta."""
        res = {}
        try:
            entradas = list(os.scandir(self.carpeta)) if self.carpeta else []
        except OSError:
            entradas = []
        for e in entradas:
            if not e.name.isdigit():
                continue
            try:
                if not os.path.exists("/proc/" + e.name):
                    os.remove(e.path)            # esa sesión ya se cerró
                    continue
                if time.time() - e.stat().st_mtime > CADUCA_S:
                    continue
                with open(e.path, encoding="ascii", errors="ignore") as f:
                    palabra = f.read(20).strip()
            except OSError:
                continue
            # vacío: lo están escribiendo en este instante
            res[e.name] = palabra or self.sesiones.get(e.name)
        return res

    def atender(self):
        nuevas = self.leer()
        for pid, palabra in nuevas.items():
            if palabra == "termina" and self.sesiones.get(pid) in ("trabaja", "espera"):
                self.fiesta = FIESTA
        self.sesiones = nuevas
        palabras = set(nuevas.values())
        aviso = ("espera" if "espera" in palabras else "termina" if self.fiesta > 0
                 else "trabaja" if "trabaja" in palabras else None)
        self.poner(aviso if self.activo else None)

    def poner(self, aviso):
        if aviso == self.aviso:
            return
        self.aviso = aviso
        self.numero += 1
        self.update()
        if (aviso is not None) != self.isVisible():
            self.setVisible(aviso is not None)
            if aviso is not None:
                self.apoyar()
                if self.al_mostrar:
                    self.al_mostrar(self)

    def paso(self):
        self.tick += 1
        self.fiesta = max(0, self.fiesta - 1)
        if self.tick % 5 == 0:
            self.atender()
        super().paso()

    def animar(self):
        if self.aviso in ("trabaja", "espera") and self.tick % 5 == 0:
            self.update()

    # -- para los gatos y el menú ---------------------------------------------------
    def sitio(self, gato, lado):
        """Dónde se pone el gato a ese lado, y hacia dónde mira."""
        return self.x + lado * (23 * self.s + 30 * gato.s), -lado

    def encendido(self):
        return self.activo

    def mostrar(self, visible):
        """Activa o desactiva las reacciones; solo se ve si Claude hace algo."""
        self.activo = visible
        self.atender()
        self.guardar()

    def accion(self):
        self.numero += 1

    # -- dibujo -------------------------------------------------------------------
    def dibujar(self, p):
        p.setPen(_pluma("#3B3F4A", 1.2))
        p.setBrush(QColor("#AEB4C0"))
        p.drawRoundedRect(QRectF(-21, -37, 42, 30), 2.5, 2.5)
        fondo = {"espera": "#F2B33D", "termina": "#3FA66B"}.get(self.aviso, "#20242E")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(fondo))
        p.drawRect(QRectF(-19, -35, 38, 26))
        if self.aviso == "espera":
            if self.tick // 10 % 3:              # parpadea despacio
                p.setPen(_pluma("#3A2A08", 3.0))
                p.setBrush(Qt.NoBrush)
                interrogante = QPainterPath(QPointF(-4.5, -27.5))
                interrogante.cubicTo(QPointF(-4.5, -34), QPointF(5, -34),
                                     QPointF(5, -28))
                interrogante.cubicTo(QPointF(5, -24), QPointF(0, -24), QPointF(0, -19))
                p.drawPath(interrogante)
                p.drawPoint(QPointF(0, -13.5))
        elif self.aviso == "termina":
            p.setPen(_pluma("#FFFFFF", 3.4))
            p.drawPolyline(QPolygonF([QPointF(-8, -22), QPointF(-2, -16),
                                      QPointF(9, -29)]))
        else:                                    # código que va subiendo
            t = self.tick // 5
            for fila in range(6):
                i = t // 8 + fila
                x, largo = RENGLONES[i % len(RENGLONES)]
                if fila == 5:
                    largo *= (t % 8 + 1) / 8
                p.setPen(_pluma(COLORES[i * 3 % len(COLORES)], 1.5))
                y = -32 + fila * 4
                p.drawLine(QPointF(-16 + x, y), QPointF(-16 + x + largo, y))
        p.setPen(_pluma("#3B3F4A", 1.2))         # teclado
        p.setBrush(QColor("#D3D7DF"))
        p.drawPolygon(QPolygonF([QPointF(-21, -7), QPointF(21, -7),
                                 QPointF(26, 0), QPointF(-26, 0)]))
        p.setPen(_pluma("#7C8290", 1.0))
        for y, x in ((-5, 17), (-2.8, 19)):
            p.drawLine(QPointF(-x, y), QPointF(x, y))
