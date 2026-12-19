#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mis mascotas: una gata tranquila y un gato mediano juguetón en tu escritorio X11.

- Caminan por la barra de tareas, suben a las ventanas cercanas y bajan de ellas.
- Si uno está sobre una ventana y el otro debajo, el de abajo araña la pantalla.
- Juegan con el árbol de Navidad (arbol.py) solo cuando pasan a su lado.
- Clic izquierdo: saltan. Al agarrarlos te miran de frente. Clic derecho: menú.

Requiere PyQt5, wmctrl, xdotool, xprop y xwininfo. Ajustes en config.json.
Para modificar el código, lee antes AGENTS.md.
"""
import glob
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import time
import wave

# ---------------------------------------------------------------------------
# Wayland: hay que comprobarlo ANTES de crear la QApplication.
# ---------------------------------------------------------------------------
ES_WAYLAND = (os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
              or bool(os.environ.get("WAYLAND_DISPLAY")))
if ES_WAYLAND:
    # Forzamos XWayland para que Qt pueda posicionar la ventana; aun así,
    # wmctrl solo verá las ventanas que también corran en XWayland.
    os.environ["QT_QPA_PLATFORM"] = "xcb"

from PyQt5.QtCore import Qt, QElapsedTimer, QTimer, QPoint, QPointF, QRectF, QRect, QProcess
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtGui import (QCursor, QImage, QPainter, QColor, QPen, QPixmap, QPolygonF, QRegion,
                         QFont, QFontMetrics, QPainterPath, QBrush,
                         QRadialGradient, QLinearGradient)
from PyQt5.QtWidgets import QApplication, QWidget, QMenu, QMessageBox

from arbol import Arbol, MEDIO_U
from lagartija import Lagartija, soltar
from muebles import Arenero, Comedero
from pelota import Pelota
from portatil import Portatil, carpeta_avisos

DIR_APP = os.path.dirname(os.path.abspath(__file__))
CONFIG_INCLUIDA = os.path.join(DIR_APP, "config.json")
if os.access(DIR_APP, os.W_OK):
    RUTA_CONFIG = CONFIG_INCLUIDA
else:       # instalada en el sistema: cada usuario guarda la suya
    RUTA_CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME")
                               or os.path.expanduser("~/.config"),
                               "gato-escritorio", "config.json")
    if not os.path.exists(RUTA_CONFIG) and os.path.exists(CONFIG_INCLUIDA):
        os.makedirs(os.path.dirname(RUTA_CONFIG), exist_ok=True)
        shutil.copyfile(CONFIG_INCLUIDA, RUTA_CONFIG)

CONFIG_POR_DEFECTO = {
    "mostrar_texto": True,
    "texto": "POV: tu escritorio cuando de verdad amas a los gatos",
    "posicion_texto": "arriba",          # "arriba", "centro" o "abajo"
    "tamano_texto": 30,
    "color_texto": "#FFFFFF",
    "escala": 0,                          # 0 = automática según la pantalla
    "color_pelaje": "#F5F2EE",
    "color_panza": "#FFFFFF",
    "color_ojos": "#A8B356",              # verde oliva
    "calico": True,                       # tricolor, como Morgana
    "modelo_3d": True,                    # imágenes de morgana/; False: dibujo de siempre
    "color_naranja": "#C4692B",
    "color_canela": "#D9A066",
    "color_contorno": "",                 # vacío = automático
    "rayas": False,                       # true = gato atigrado
    "color_rayas": "",                    # vacío = se calcula del pelaje
    "parche_ojo": True,
    "color_parche": "#1E1E22",
    "peludo": True,
    "mancha_cola": True,                  # mancha negra en la cola
    "gatito": {"activo": True},           # ver CONFIG_GATITO
    "arbol": {"activo": True, "posicion": 0.85, "tamano": 1.0,
              "luces": "parpadeo"},
    "lagartija": {"activo": True, "tamano": 1.0,
                  "cada_min_s": 120, "cada_max_s": 300},   # entre visitas
    "comedero": {"activo": True, "posicion": 0.27, "tamano": 1.0,
                 "cada_min_s": 240, "cada_max_s": 480},    # entre comidas
    "arenero": {"activo": True, "posicion": 0.07, "tamano": 1.0},
    "pelota": {"activo": True, "tamano": 1.0},
    "portatil": {"activo": True, "posicion": 0.45, "tamano": 1.0},   # Claude Code
    "raton": {"activo": True},            # mirar y perseguir el puntero
    "caricias": {"activo": True},         # reaccionar al tocarla con el puntero
    "velocidad": 1.9,                     # largo del paso (el de las imágenes 3D)
    "cadencia": 0.9,                      # ritmo de las patas: un ciclo, ~1 s
    "calma": True,                        # párpados relajados
    "mancha_cuerpo": False,
    "sonido": True,
    "archivo_sonido": "",                 # vacío = maullido generado
    "intervalo_ms": 60,
    "estilo": "realista",                 # o "caricatura"
    "fluida": True,                       # la gata 3D se mueve entre paso y paso
    "cpu_max": 50,                        # tope de CPU, en % de un núcleo
    "refresco_ventanas_ms": 500,
    "cambio_estado_min_s": 7,
    "cambio_estado_max_s": 15,
    "ajuste_barra_titulo_px": 1,
    "subir_a_ventanas": True,
    "altura_max_salto": 0.40,             # desde el suelo, en fracción de pantalla
}

# Valores del gatito (se mezclan con los del gato y con config["gatito"])
CONFIG_GATITO = {
    "activo": True,
    "tamano": 0.7,                        # respecto al gato adulto
    "color_pelaje": "#F7F4F0",
    "color_panza": "#FFFFFF",
    "color_ojos": "#8FD3F2",
    "calico": False,
    "parche_ojo": False,
    "oreja_negra": False,
    "mancha_cola": "negra",               # "negra" (entera), "punta", true o false
    "delgadez": 0.76,                     # grosor del cuerpo (1 = como la gata)
    "mancha_frente": True,                # del ojo derecho a media oreja derecha
    "mancha_cuerpo": True,                # manchita negra en el lomo
    "velocidad": 1.9,
    "cadencia": 1.5,
    "calma": False,
    "cambio_estado_min_s": 2,
    "cambio_estado_max_s": 5,
    "tono_maullido": 1.6,
}

# Caja del sprite en "unidades" (se escala con config.escala).
# El gato se dibuja en 100x80 unidades; el lienzo añade un margen para que la
# cola y las orejas nunca se corten.
MARGEN_U = 12.0
ANCHO_U, ALTO_U = 100.0 + 2 * MARGEN_U, 80.0 + MARGEN_U + 5
PIES_U = 78.0 + MARGEN_U
EXTRA_U = {"rascar": 28.0}      # altura añadida al lienzo cuando se pone de pie
# PNG hechos con modelo3d/, uno por estilo
DIR_ESTILO = {"realista": os.path.join(DIR_APP, "morgana"),
              "caricatura": os.path.join(DIR_APP, "caricatura")}
LADO_U = 20.0                                    # sitio extra para la cola, a cada lado
COLETAZO = range(30, 40)                         # mover la punta de la cola, quieta
ALTURAS, VAIVEN = 21, 7                          # imágenes de la cola (ver renderizar.py)
SUBE_3D = {"dormir": 4.5, "tumbarse": 3.5}       # las patas cercanas bajan del suelo


def cargar_config():
    cfg = dict(CONFIG_POR_DEFECTO)
    try:
        with open(RUTA_CONFIG, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        with open(RUTA_CONFIG, "w", encoding="utf-8") as f:
            json.dump(CONFIG_POR_DEFECTO, f, ensure_ascii=False, indent=2)
    except Exception as e:  # JSON roto: seguimos con los valores por defecto
        print(f"[gato] config.json no válido ({e}); uso valores por defecto",
              file=sys.stderr)
    return cfg


# ---------------------------------------------------------------------------
# Dibujo del gato con QPainter (sin imágenes externas)
# ---------------------------------------------------------------------------
class Paleta:
    def __init__(self, cfg):
        self.pelo = QColor(cfg["color_pelaje"])
        self.panza = QColor(cfg["color_panza"])
        self.ojos = QColor(cfg["color_ojos"])
        self.rayas = None
        if cfg.get("rayas", True):
            self.rayas = (QColor(cfg["color_rayas"]) if cfg.get("color_rayas")
                          else self.pelo.darker(145))
        if cfg.get("color_contorno"):
            self.contorno = QColor(cfg["color_contorno"])
        elif self.pelo.lightness() > 200:      # pelaje claro: gris cálido
            self.contorno = QColor("#6F6862")
        else:
            self.contorno = self.pelo.darker(300)
        self.parche = (QColor(cfg.get("color_parche") or "#1E1E22")
                       if cfg.get("parche_ojo") else None)
        self.peludo = bool(cfg.get("peludo", True))
        mancha = cfg.get("mancha_cola", True)
        self.mancha_cola = (QColor(cfg.get("color_parche") or "#1E1E22")
                            if mancha else None)
        self.mancha_modo = mancha if mancha in ("punta", "negra") else "mancha"
        self.mancha_cuerpo = (QColor(cfg.get("color_parche") or "#1E1E22")
                              if cfg.get("mancha_cuerpo") else None)
        self.mancha_frente = (QColor(cfg.get("color_parche") or "#1E1E22")
                              if cfg.get("mancha_frente") else None)
        # Al mirar a la izquierda el dibujo se refleja: las marcas de la cara se
        # pintan en el lado opuesto para que sigan en el mismo ojo del gato.
        self.espejo = False
        self.calma = bool(cfg.get("calma"))
        self.oreja_negra = (QColor(cfg.get("color_parche") or "#1E1E22")
                            if cfg.get("oreja_negra") else None)
        # Calicó: naranja y canela además del negro (cabeza, grupa y cola)
        self.calico = bool(cfg.get("calico"))
        self.naranja = QColor(cfg.get("color_naranja") or "#C4692B")
        self.canela = QColor(cfg.get("color_canela") or "#D9A066")
        self.negro = QColor(cfg.get("color_parche") or "#1E1E22")
        # Proporciones de bebé: cabezota, ojazos, cola corta, patitas grandes
        self.bebe = bool(cfg.get("bebe"))
        self.k_cabeza = 1.18 if self.bebe else 1.0
        self.fino = float(cfg.get("delgadez", 1.0))   # cuerpo
        self.fino_pata = (1 + self.fino) / 2          # las patas, la mitad
        self.k_ojos = 1.22 if self.bebe else 1.0
        self.k_cola = (0.72, 0.8) if self.bebe else (1.0, 1.0)   # largo, grosor
        self.k_pies = 1.18 if self.bebe else 1.0
        # Distancia que recorre el gato mientras una pata está apoyada (en
        # unidades del sprite): así la pata en el suelo no "patina".
        self.zancada = float(cfg.get("velocidad", 2.2)) * PASO_FRAMES * APOYO
        self.lejos = self.pelo.darker(112)      # patas del lado de atrás
        self.sombra = self.pelo.darker(110)
        self.rosa = QColor("#F4A3AE")
        self.rubor = QColor(244, 150, 165, 110)
        self.lengua = QColor("#E8607A")


def _pluma(color, ancho, cap=Qt.RoundCap):
    pen = QPen(color, ancho, Qt.SolidLine, cap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _relleno(pal, cx, cy, rx, ry, color=None):
    """Degradado suave para dar volumen (luz arriba a la izquierda)."""
    base = color or pal.pelo
    g = QRadialGradient(QPointF(cx - rx * 0.3, cy - ry * 0.45), max(rx, ry) * 1.35)
    g.setColorAt(0.0, base.lighter(106))
    g.setColorAt(0.65, base)
    g.setColorAt(1.0, base.darker(112))
    return QBrush(g)


def forma_peluda(cx, cy, rx, ry, mechones, amp, peludo=True, giro_fase=0.0):
    """Elipse con borde de mechones (pelo) en lugar de una curva lisa."""
    path = QPainterPath()
    if not peludo or amp <= 0:
        path.addEllipse(QPointF(cx, cy), rx, ry)
        return path
    paso = 2 * math.pi / mechones

    def pt(a, k):
        return QPointF(cx + rx * k * math.cos(a), cy + ry * k * math.sin(a))

    a = giro_fase
    path.moveTo(pt(a, 1 - amp * 0.4))
    for _ in range(mechones):
        # mechón curvado: sube hasta una punta desplazada y vuelve a la base
        path.quadTo(pt(a + paso * 0.25, 1 + amp * 0.9), pt(a + paso * 0.62, 1 + amp))
        path.quadTo(pt(a + paso * 0.78, 1 + amp * 0.1), pt(a + paso, 1 - amp * 0.4))
        a += paso
    path.closeSubpath()
    return path


def mancha_pelo(puntos, amp=0.9, paso=2.1):
    """Mancha cerrada por `puntos` (en sentido horario) con borde de mechones."""
    path = QPainterPath(QPointF(*puntos[0]))
    for (x0, y0), (x1, y1) in zip(puntos, puntos[1:] + puntos[:1]):
        largo = math.hypot(x1 - x0, y1 - y0)
        if not largo:
            continue
        n = max(1, round(largo / paso))
        nx, ny = (y1 - y0) / largo * amp, (x0 - x1) / largo * amp
        for i in range(n):
            a, b = (i + 0.65) / n, (i + 1) / n
            path.lineTo(QPointF(x0 + (x1 - x0) * a + nx, y0 + (y1 - y0) * a + ny))
            path.lineTo(QPointF(x0 + (x1 - x0) * b, y0 + (y1 - y0) * b))
    path.closeSubpath()
    return path


def manchas_grupa(p, pal, silueta, x, y, k=1.0):
    """Las manchas naranjas de la grupa, justo antes de la cola."""
    p.save()
    p.setClipPath(silueta)
    p.setPen(Qt.NoPen)
    p.setBrush(pal.naranja)
    p.drawPath(forma_peluda(x, y, 5.4 * k, 4.6 * k, 10, 0.16, True, 0.4))
    p.drawPath(forma_peluda(x + 10.5 * k, y - 5.6 * k, 4.2 * k, 2.5 * k, 9, 0.18, True, 0.2))
    p.setBrush(pal.naranja.darker(128))
    p.drawPath(forma_peluda(x - 2.2 * k, y + 1.2 * k, 2.8 * k, 2.5 * k, 8, 0.2, True))
    p.restore()


def dibujar_bola(p, pal, cx, cy, rx, ry, mechones=22, amp=0.07, color=None,
                 giro=0.0):
    if pal.fino != 1.0:            # caderas más finas, apoyadas igual
        cy += ry * (1 - pal.fino_pata)
        rx, ry = rx * pal.fino_pata, ry * pal.fino_pata
    p.save()
    p.translate(cx, cy)
    p.rotate(giro)
    p.setPen(_pluma(pal.contorno, 1.5))
    p.setBrush(_relleno(pal, 0, 0, rx, ry, color))
    silueta = forma_peluda(0, 0, rx, ry, mechones, amp, pal.peludo)
    p.drawPath(silueta)
    if pal.calico:                 # la cadera: ahí lleva las manchas naranjas
        manchas_grupa(p, pal, silueta, -rx * 0.74, -ry * 0.42, 0.9)
    p.restore()


def oreja_grande(p, pal, sx, borde):
    """Oreja alta y abierta, rosada por dentro y con pelitos claros."""
    oreja = QPainterPath(QPointF(sx * 3.8, -10.5))
    oreja.quadTo(QPointF(sx * 10.5, -23), QPointF(sx * 16.2, -24.6))
    oreja.quadTo(QPointF(sx * 18.6, -13), QPointF(sx * 15.4, -3))
    oreja.closeSubpath()
    p.setPen(borde)
    p.setBrush(pal.pelo)
    p.drawPath(oreja)
    dentro = QPainterPath(QPointF(sx * 7.0, -10))
    dentro.quadTo(QPointF(sx * 11.5, -20), QPointF(sx * 15.2, -21.8))
    dentro.quadTo(QPointF(sx * 16.6, -13), QPointF(sx * 14.2, -5.5))
    dentro.closeSubpath()
    g = QLinearGradient(QPointF(sx * 15, -21), QPointF(sx * 9, -7))
    g.setColorAt(0.0, QColor("#F3C3AE"))
    g.setColorAt(1.0, pal.rosa)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(dentro)
    p.setPen(_pluma(pal.pelo.lighter(103), 0.9))
    for k in range(4):
        p.drawLine(QPointF(sx * (9 + k * 1.2), -8.5),
                   QPointF(sx * (9.2 + k * 1.7), -14 - k * 1.3))


def marcas_calico(p, pal, cara, c, lado):
    """Negro de la coronilla a su ojo izquierdo y dos toques naranjas."""
    contorno = [(-6.2, -16), (19, -16), (19, -2.5), (14.6, 1.6), (11.4, 0.4),
                (3.0, -0.2), (1.9, -4.2), (-0.6, -7.2), (-0.9, -10.6), (-4.6, -11.6)]
    p.save()
    p.setClipPath(cara)
    p.setPen(Qt.NoPen)
    p.translate(c, 0)
    p.scale(lado, 1)
    p.setBrush(pal.parche)
    p.drawPath(mancha_pelo(contorno))
    p.setBrush(pal.canela.darker(108))
    p.drawPath(forma_peluda(5.4, -11.9, 3.1, 2.1, 9, 0.16, True, 0.3))
    p.setBrush(pal.canela.lighter(108))
    p.drawPath(forma_peluda(-5.4, -9.9, 1.9, 1.5, 8, 0.2, True, 0.5))
    p.restore()


def ojo_almendra(p, pal, ex, sx, sobre_parche, frente, mirada):
    """Ojo rasgado verde oliva; la punta de fuera (sx) queda más alta."""
    alto = 8.2 if frente else (5.6 if pal.calma else 7.4)
    y = -1.5
    ojo = QPainterPath(QPointF(ex - sx * 4.0, y + 1.3))
    ojo.cubicTo(QPointF(ex - sx * 2.6, y - alto * 0.62),
                QPointF(ex + sx * 2.2, y - alto * 0.78), QPointF(ex + sx * 4.3, y - 1.2))
    ojo.cubicTo(QPointF(ex + sx * 3.0, y + 4.4),
                QPointF(ex - sx * 1.6, y + 4.8), QPointF(ex - sx * 4.0, y + 1.3))
    iris = QRadialGradient(QPointF(ex, y + 0.6), 4.6)
    iris.setColorAt(0.0, pal.ojos.lighter(128))
    iris.setColorAt(0.6, pal.ojos)
    iris.setColorAt(1.0, pal.ojos.darker(150))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(iris))
    p.drawPath(ojo)
    p.save()
    p.setClipPath(ojo, Qt.IntersectClip)
    p.setBrush(QColor(22, 20, 16))
    if frente or mirada != (0.0, 0.0):     # pupilas dilatadas: atenta
        p.drawEllipse(QPointF(ex + mirada[0], y + 0.1 + mirada[1]), 2.1, 2.8)
    else:
        p.drawEllipse(QPointF(ex + 0.3, y), 1.15, 3.3)
    p.restore()
    p.setBrush(Qt.white)
    p.drawEllipse(QPointF(ex + 1.3, y - 1.1), 0.85, 0.85)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pluma(QColor(8, 8, 10) if sobre_parche else pal.contorno, 1.1))
    p.drawPath(ojo)


def dibujar_cabeza(p, pal, cx, cy, ojos="abiertos", giro=0.0, lengua=False,
                   frente=False, mirada=(0.0, 0.0)):
    """Cabeza en tres cuartos; con frente=True es simétrica y te mira a ti."""
    ojo_izq, ojo_der, nx = (-6.8, 6.8, 0.0) if frente else (-5.0, 8.0, 1.5)
    lado = -1 if pal.espejo else 1      # dónde cae el lado izquierdo del gato
    p.save()
    p.translate(cx, cy)
    p.rotate(giro)
    if pal.k_cabeza != 1.0:
        p.translate(0, -2.5)
        p.scale(pal.k_cabeza, pal.k_cabeza)
    borde = _pluma(pal.contorno, 1.5)
    # Orejas (redondeadas, con mechón interior)
    for sx in (-1, 1):
        if pal.calico:
            oreja_grande(p, pal, sx, borde)
            continue
        oreja = QPainterPath(QPointF(sx * 3.5, -10.5))
        oreja.quadTo(QPointF(sx * 10, -23), QPointF(sx * 13.5, -21))
        oreja.quadTo(QPointF(sx * 16, -12), QPointF(sx * 15, -4))
        oreja.closeSubpath()
        negra = pal.oreja_negra is not None and sx == lado
        p.setPen(borde)
        p.setBrush(pal.oreja_negra if negra else pal.pelo)
        p.drawPath(oreja)
        media = None                # mitad interior de la oreja, de la punta a la base
        if pal.mancha_frente is not None and sx == -lado:
            media = QPainterPath()
            media.addPolygon(QPolygonF([QPointF(sx * 13.2, -23), QPointF(sx * 8.8, -4),
                                        QPointF(0, -4), QPointF(0, -23)]))
            media.closeSubpath()
            p.fillPath(oreja.intersected(media), pal.mancha_frente)
            p.setBrush(Qt.NoBrush)
            p.drawPath(oreja)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.rosa.darker(160) if negra else pal.rosa)
        dentro = QPainterPath(QPointF(sx * 6.5, -10.5))
        dentro.quadTo(QPointF(sx * 10.5, -19), QPointF(sx * 12.6, -18))
        dentro.quadTo(QPointF(sx * 13.8, -12), QPointF(sx * 13.4, -7))
        dentro.closeSubpath()
        p.drawPath(dentro)
        if media is not None:
            p.fillPath(dentro.intersected(media), pal.rosa.darker(190))
        if pal.peludo:  # pelitos saliendo de la oreja
            p.setPen(_pluma(pal.pelo.lighter(103), 0.9))
            for k in range(3):
                p.drawLine(QPointF(sx * (10.5 + k), -8.5 - k * 0.6),
                           QPointF(sx * (8.2 + k * 1.3), -14.5 - k * 1.5))
    # Mofletes peludos a los lados
    p.setPen(borde)
    p.setBrush(pal.pelo)
    for sx in (-1, 1):
        mof = QPolygonF([QPointF(sx * 13, -1), QPointF(sx * 20.5, 3),
                         QPointF(sx * 15.5, 4.5), QPointF(sx * 19.5, 8.5),
                         QPointF(sx * 12, 9)])
        if pal.peludo:
            p.drawPolygon(mof)
    # Cara redonda y gordita
    cara = forma_peluda(0, 0, 17, 14.2, 18, 0.05, pal.peludo, 0.3)
    p.setBrush(_relleno(pal, 0, 0, 17, 14))
    p.drawPath(cara)
    # Parche negro alrededor de un ojo
    if pal.parche is not None and pal.calico:
        marcas_calico(p, pal, cara, (ojo_der if lado > 0 else ojo_izq) - 6.8 * lado, lado)
    elif pal.parche is not None:
        p.save()
        p.setClipPath(cara)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.parche)
        p.drawPath(forma_peluda((ojo_der if lado > 0 else ojo_izq) + 0.8 * lado, -3.0, 8.0, 7.6, 13, 0.08, True, 1.0))
        p.restore()
    # La mancha de la oreja baja por la frente hasta su ojo derecho
    if pal.mancha_frente is not None:
        p.save()
        p.setClipPath(cara)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.mancha_frente)
        p.drawPath(forma_peluda(-6.9 * lado, -10.6, 4.3, 4.6, 10, 0.10, True, 0.5))
        p.restore()
    # Rayas de la frente (solo si el gato es atigrado)
    if pal.rayas is not None:
        p.setPen(_pluma(pal.rayas, 1.9))
        for dx in (-4, 0, 4):
            p.drawLine(QPointF(dx + 1, -13.5), QPointF(dx * 0.75 + 1, -9))
    # Hocico claro y rubor
    p.setPen(Qt.NoPen)
    p.setBrush(pal.panza)
    p.drawEllipse(QPointF(nx, 5.8), 7.2, 5.0)
    if pal.calico:                 # puente de la nariz rosado
        p.setBrush(QColor(246, 196, 200, 120))
        p.drawEllipse(QPointF(nx, 1.6), 2.3, 3.0)
    p.setBrush(pal.rubor)
    p.drawEllipse(QPointF(nx - 11.2, 5), 3.2, 2.0)
    p.drawEllipse(QPointF(nx + 11.2, 5), 3.2, 2.0)
    # Ojos grandes
    for ex in (ojo_izq, ojo_der):
        sobre_parche = pal.parche is not None and ex * lado > 0
        trazo = _pluma(QColor(15, 15, 18) if sobre_parche else pal.contorno, 1.3)
        p.setPen(trazo)
        if ojos == "abiertos" and pal.calico:
            ojo_almendra(p, pal, ex, -1 if ex < 0 else 1, sobre_parche, frente, mirada)
        elif ojos == "abiertos":
            k = pal.k_ojos
            p.setBrush(pal.ojos)
            p.drawEllipse(QPointF(ex, -1.8), 3.4 * k, 3.8 * k)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(25, 20, 15))
            if frente:     # pupilas dilatadas y centradas: te mira
                p.drawEllipse(QPointF(ex + mirada[0], -1.6 + mirada[1]),
                              2.2 * k, (2.8 - abs(mirada[1]) * 0.4) * k)
            elif pal.bebe:   # pupilas redondas y grandes
                p.drawEllipse(QPointF(ex + 0.3 + mirada[0], -1.4 + mirada[1]), 2.3,
                              2.8 - abs(mirada[1]) * 0.4)
            else:
                p.drawEllipse(QPointF(ex + 0.3, -1.6), 1.3, 3.0)
            p.setBrush(Qt.white)
            p.drawEllipse(QPointF(ex + 1.3, -3.2), 1.0, 1.0)
            p.drawEllipse(QPointF(ex - 1.0, 0.2), 0.5, 0.5)
            if pal.calma and not frente:   # párpado a media asta: mirada serena
                p.save()
                ojo = QPainterPath()
                ojo.addEllipse(QPointF(ex, -1.8), 3.9 * k, 4.3 * k)
                p.setClipPath(ojo, Qt.IntersectClip)
                p.setBrush(pal.parche if sobre_parche else pal.pelo)
                parpado = QPainterPath(QPointF(ex - 5, -9))
                parpado.lineTo(QPointF(ex + 5, -9))
                parpado.lineTo(QPointF(ex + 4.2, -2.2))
                parpado.quadTo(QPointF(ex, -5.8), QPointF(ex - 4.2, -2.2))
                p.drawPath(parpado)
                p.restore()
                p.setPen(_pluma(QColor(120, 120, 128) if sobre_parche
                                else pal.contorno, 1.3))
                linea = QPainterPath(QPointF(ex - 3.9, -2.3))
                linea.quadTo(QPointF(ex, -5.8), QPointF(ex + 3.9, -2.3))
                p.setBrush(Qt.NoBrush)
                p.drawPath(linea)
        else:
            if sobre_parche:
                trazo = _pluma(QColor(200, 200, 205), 1.3)
                p.setPen(trazo)
            p.setBrush(Qt.NoBrush)
            path = QPainterPath(QPointF(ex - 3.2, -1.6))
            if ojos == "felices":        # ^ ^
                path.quadTo(QPointF(ex, -5.4), QPointF(ex + 3.2, -1.6))
            else:                         # cerrados ‿ ‿
                path.quadTo(QPointF(ex, 1.4), QPointF(ex + 3.2, -1.6))
            p.drawPath(path)
    # Nariz, boca y lengua
    p.setPen(_pluma(pal.contorno, 0.9))
    p.setBrush(pal.rosa)
    p.drawPolygon(QPolygonF([QPointF(nx - 1.9, 3.4), QPointF(nx + 1.9, 3.4),
                             QPointF(nx, 5.2)]))
    if lengua:
        p.setBrush(pal.lengua)
        p.drawEllipse(QPointF(nx, 8.6), 1.7, 2.0)
    p.setBrush(Qt.NoBrush)
    boca = QPainterPath(QPointF(nx - 3.2, 6.5))
    boca.quadTo(QPointF(nx - 1.6, 8.1), QPointF(nx, 5.3))
    boca.quadTo(QPointF(nx + 1.6, 8.1), QPointF(nx + 3.2, 6.5))
    p.drawPath(boca)
    # Bigotes
    p.setPen(_pluma(pal.contorno.lighter(120), 0.6))
    for lado in (-1, 1):
        for k in (-1, 1):
            p.drawLine(QPointF(nx + lado * 6, 5 + k * 0.6),
                       QPointF(nx + lado * 18, 4 + k * 2.6))
    p.restore()


# Franjas de la cola de la base a la punta: (hasta dónde, color de la paleta)
FRANJAS_COLA = ((0.20, "naranja"), (0.34, "negro"), (0.52, "canela"),
                (0.68, "negro"), (0.83, "canela"), (1.01, "negro"))


def dibujar_cola_calico(p, pal, a, c1, c2, b):
    """Cola muy tupida, que se ensancha, a franjas naranja, canela y negro."""
    n, pts = 44, []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x, y = (u ** 3 * a[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k]
                + t ** 3 * b[k] for k in (0, 1))
        r = 4.3 + 3.5 * math.sin(math.pi * min(1.0, t * 1.1) * 0.62)
        if t > 0.86:               # la punta se afina
            r *= 1 - (t - 0.86) * 1.9
        pts.append((t, x, y, r))
    pelos = []                     # mechones cortos a los dos lados
    for i in range(3, n, 3):
        t, x, y, r = pts[i]
        dx, dy = pts[i + 1][1] - pts[i - 1][1], pts[i + 1][2] - pts[i - 1][2]
        d = math.hypot(dx, dy) or 1.0
        dx, dy = dx / d, dy / d
        for s in (-1, 1):
            nx, ny = -dy * s, dx * s
            pelos.append((t, QPolygonF([
                QPointF(x + nx * r * 0.9 - dx * 1.5, y + ny * r * 0.9 - dy * 1.5),
                QPointF(x + nx * (r + 0.9) + dx * 2.0, y + ny * (r + 0.9) + dy * 2.0),
                QPointF(x + nx * r * 0.8 + dx * 1.2, y + ny * r * 0.8 + dy * 1.2)])))
    _, x, y, r = pts[-1]
    punta = forma_peluda(x, y, r + 0.8, r + 0.8, 7, 0.24, True)
    p.setBrush(pal.contorno)
    p.setPen(Qt.NoPen)
    for _, x, y, r in pts:
        p.drawEllipse(QPointF(x, y), r + 1.3, r + 1.3)
    p.setPen(_pluma(pal.contorno, 2.4))
    for _, pelo in pelos:
        p.drawPolygon(pelo)
    p.drawPath(punta)

    def color(t):
        return getattr(pal, next(c for hasta, c in FRANJAS_COLA if t < hasta))

    p.setPen(Qt.NoPen)
    for t, x, y, r in pts:
        p.setBrush(color(t))
        p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(pal.negro)
    p.drawPath(punta)
    for t, pelo in pelos:
        p.setBrush(color(t))
        p.drawPolygon(pelo)


def dibujar_cola(p, pal, a, c1, c2, b):
    """Cola esponjosa: círculos solapados a lo largo de una curva."""
    if pal.calico:
        dibujar_cola_calico(p, pal, a, c1, c2, b)
        return
    largo, grosor = pal.k_cola
    if largo != 1.0:
        c1, c2, b = [(a[0] + (q[0] - a[0]) * largo, a[1] + (q[1] - a[1]) * largo)
                     for q in (c1, c2, b)]
    pts = []
    for i in range(15):
        t = i / 14
        u = 1 - t
        x = u ** 3 * a[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * b[0]
        y = u ** 3 * a[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * b[1]
        r = (4.0 + 3.2 * math.sin(math.pi * min(1.0, t * 1.15)) + 0.8 * t) * grosor
        pts.append((x, y, r))
    p.setPen(Qt.NoPen)
    p.setBrush(pal.contorno)
    for x, y, r in pts:
        p.drawEllipse(QPointF(x, y), r + 1.3, r + 1.3)
    negra = pal.mancha_cola is not None and pal.mancha_modo == "negra"
    base = pal.mancha_cola if negra else pal.pelo
    p.setBrush(base)
    for x, y, r in pts:
        p.drawEllipse(QPointF(x, y), r, r)
    if pal.peludo:   # brillo suave a lo largo de la cola
        p.setBrush(QColor("#3A3A42") if negra else pal.pelo.lighter(104))
        for x, y, r in pts[1:-1]:
            p.drawEllipse(QPointF(x - r * 0.25, y - r * 0.25), r * 0.5, r * 0.5)
    if pal.mancha_cola is not None and not negra:    # mancha negra irregular
        p.setBrush(pal.mancha_cola)
        for i, (x, y, r) in enumerate(pts):
            if pal.mancha_modo == "punta":
                if i >= 11:
                    p.drawEllipse(QPointF(x, y), r, r)
                continue
            if i in (8, 9):
                p.drawEllipse(QPointF(x + 0.6, y), r * 0.92, r * 0.92)
            elif i in (7, 10):
                p.drawEllipse(QPointF(x + 1.2, y - 0.4), r * 0.55, r * 0.6)
    if pal.rayas is not None:
        p.setBrush(pal.rayas)
        for x, y, r in pts[3::3]:
            p.drawEllipse(QPointF(x, y), r * 0.75, r * 0.55)
    if pal.peludo:   # mechones en la punta
        x, y, r = pts[-1]
        p.setPen(_pluma(pal.contorno, 1.1))
        p.setBrush(pal.mancha_cola if (pal.mancha_cola is not None
                                       and pal.mancha_modo == "punta") else base)
        p.drawPath(forma_peluda(x, y, r + 0.6, r + 0.6, 7, 0.22, True))


PASO_FRAMES = 16     # fotogramas de un ciclo de paso (~1 s a 60 ms): paso pausado
APOYO = 0.62         # fracción del ciclo con la pata en el suelo
SUELO_U = 78.0
PIE_Y = SUELO_U - 2.4   # centro de los deditos cuando la pata apoya


def _curva(claves, u):
    """Interpola suavemente (coseno) entre fotogramas clave [(u, valor), ...]."""
    u %= 1.0
    for (u0, v0), (u1, v1) in zip(claves, claves[1:]):
        if u0 <= u <= u1:
            k = (u - u0) / (u1 - u0) if u1 > u0 else 0.0
            k = (1 - math.cos(math.pi * k)) / 2
            return v0 + (v1 - v0) * k
    return claves[-1][1]


# Ángulo del tramo final (metatarso / metacarpo) respecto a la vertical, en
# radianes; positivo = la patita por delante de la articulación.
# Fase 0 = la pata toca el suelo; APOYO = despega.
ANG_TRASERA = [(0.0, 0.30), (0.30, 0.05), (0.55, -0.35), (0.62, -0.60),
               (0.74, -1.15), (0.86, -0.55), (0.95, 0.22), (1.0, 0.30)]
ANG_DELANTERA = [(0.0, 0.12), (0.30, 0.0), (0.52, -0.15), (0.62, -0.65),
                 (0.71, -1.85), (0.80, -1.25), (0.90, 0.45), (1.0, 0.12)]


def pie_en_ciclo(fase, cadera_x, zancada, alza):
    """Posición de la patita: en apoyo queda clavada mientras el cuerpo avanza;
    en vuelo describe un arco hacia delante."""
    fase %= 1.0
    if fase < APOYO:
        u = fase / APOYO
        return cadera_x + zancada * (0.5 - u), PIE_Y
    u = (fase - APOYO) / (1 - APOYO)
    suave = u * u * (3 - 2 * u)
    return (cadera_x - zancada * 0.5 + zancada * suave,
            PIE_Y - alza * math.sin(math.pi * min(1.0, u * 1.08)))


def _ik(ax, ay, bx, by, l1, l2, hacia_delante):
    """Articulación intermedia entre (ax,ay) y (bx,by) con tramos l1 y l2."""
    dx, dy = bx - ax, by - ay
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 0.05))
    a = math.atan2(dy, dx)
    alfa = math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
    ang = a - alfa if hacia_delante else a + alfa
    return ax + l1 * math.cos(ang), ay + l1 * math.sin(ang)


def dibujar_pata_felina(p, pal, hx, hy, fase, zancada, trasera, color=None):
    """Pata digitígrada de gato.
    Trasera: muslo -> rodilla (hacia delante) -> corvejón (hacia atrás) -> metatarso.
    Delantera: hombro -> codo (hacia atrás) -> muñeca -> metacarpo corto."""
    color = color or pal.pelo
    if trasera:
        l1, l2, l3, alza = 8.0, 8.8, 7.0, 3.6
        theta = _curva(ANG_TRASERA, fase)
    else:
        l1, l2, l3, alza = 8.0, 13.2, 4.2, 4.6
        theta = _curva(ANG_DELANTERA, fase)
    px, py = pie_en_ciclo(fase, hx, zancada, alza)
    jx, jy = px - l3 * math.sin(theta), py - l3 * math.cos(theta)   # corvejón / muñeca
    kx, ky = _ik(hx, hy, jx, jy, l1, l2, hacia_delante=trasera)     # rodilla / codo
    apoyada = (fase % 1.0) < APOYO
    giro_pie = 0.0 if apoyada else math.degrees(-theta) * 0.8

    # Formas de la pata: (tipo, datos, grosor)
    formas = []
    if trasera:
        # muslo grueso y peludo que se funde con la cadera
        mx, my = (hx + kx) / 2, (hy + ky) / 2
        ang = math.degrees(math.atan2(ky - hy, kx - hx))
        formas.append(("elipse", (mx, my, l1 / 2 + 3.5, 6.2 * pal.fino, ang)))
        formas.append(("trazo", [(kx, ky), (jx, jy)], 7.4))
        formas.append(("trazo", [(jx, jy), (px, py)], 5.6))
    else:
        formas.append(("trazo", [(hx, hy), (kx, ky)], 8.6, "sin_contorno"))
        formas.append(("trazo", [(kx, ky), (jx, jy)], 7.0))
        formas.append(("trazo", [(jx, jy), (px, py)], 6.0))
    formas.append(("pie", (px, py, giro_pie)))

    def pintar(contorno):
        extra = 2.8 if contorno else 0.0
        col = pal.contorno if contorno else color
        for f in formas:
            if contorno and f[-1] == "sin_contorno":
                continue
            if f[0] == "trazo":
                path = QPainterPath(QPointF(*f[1][0]))
                for pt in f[1][1:]:
                    path.lineTo(QPointF(*pt))
                p.setPen(_pluma(col, f[2] * pal.fino_pata + extra))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            else:
                x, y, rx_, ry_, ang = (f[1] if f[0] == "elipse"
                                       else (f[1][0] + 1.0, f[1][1], 4.6 * pal.k_pies,
                                             2.6 * pal.k_pies, f[1][2]))
                p.save()
                p.translate(x, y)
                p.rotate(ang)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(0, 0), rx_ + extra / 2, ry_ + extra / 2)
                p.restore()

    pintar(True)
    pintar(False)
    # detalles de la patita: deditos y, con la muñeca doblada, almohadillas rosas
    p.save()
    p.translate(px + 1.0, py)
    p.rotate(giro_pie)
    p.setPen(_pluma(pal.contorno, 0.8))
    for ddx in (-0.4, 2.4):
        p.drawLine(QPointF(ddx, 2.4), QPointF(ddx, 0.6))
    if not apoyada and theta < -1.0:
        p.setPen(Qt.NoPen)
        p.setBrush(pal.rosa)
        p.drawEllipse(QPointF(1.0, 1.6), 2.2, 1.0)
    p.restore()
    if pal.peludo and trasera:   # mechones en la parte de atrás del muslo
        p.setPen(_pluma(pal.contorno, 1.0))
        ang = math.atan2(ky - hy, kx - hx) + math.pi / 2
        for k in (0.3, 0.6):
            bx = hx + (kx - hx) * k + math.cos(ang) * 6.6
            by = hy + (ky - hy) * k + math.sin(ang) * 6.6
            p.drawLine(QPointF(bx, by), QPointF(bx - 1.6, by + 1.4))


def dibujar_pata(p, pal, x, y, largo, angulo=0.0, color=None):
    """Pata corta y regordeta que cuelga desde (x, y); angulo>0 = hacia atrás."""
    p.save()
    p.translate(x, y)
    p.rotate(angulo)
    p.scale(pal.fino_pata, 1.0)
    p.setPen(_pluma(pal.contorno, 1.4))
    p.setBrush(color or pal.pelo)
    p.drawRoundedRect(QRectF(-4.3, -3, 8.6, largo + 3), 4.2, 4.2)
    p.drawEllipse(QPointF(0.8, largo - 1.6), 5.2, 3.3)       # patita
    p.setPen(_pluma(pal.contorno, 0.8))
    for dx in (-1.2, 2.2):                                    # deditos
        p.drawLine(QPointF(dx, largo - 0.2), QPointF(dx, largo - 2.4))
    p.restore()


def dibujar_cuerpo(p, pal, cx, cy, rx, ry, giro=0.0, rayas=3,
                   mancha=(-0.34, -0.42), grupa=False):
    if pal.bebe:
        rx, ry = rx * 0.94, ry * 1.04
    if pal.fino != 1.0:
        if rx > ry:                # tumbado o andando: menos barriga
            if cy + ry > 76:       # apoyado: sigue tocando el suelo
                cy += ry * (1 - pal.fino)
            ry *= pal.fino
        else:                      # sentado o de frente: más estrecho
            rx *= pal.fino
    p.save()
    p.translate(cx, cy)
    p.rotate(giro)
    p.setPen(_pluma(pal.contorno, 1.5))
    p.setBrush(_relleno(pal, 0, 0, rx, ry))
    cuerpo = forma_peluda(0, 0, rx, ry, 26, 0.055, pal.peludo, 0.15)
    p.drawPath(cuerpo)
    p.save()
    p.setClipPath(cuerpo)
    p.setPen(Qt.NoPen)
    p.setBrush(pal.panza)          # barriguita clara y redonda
    p.drawEllipse(QPointF(rx * 0.08, ry * 0.62), rx * 0.66, ry * 0.5)
    p.restore()
    if pal.rayas is not None:
        p.setPen(_pluma(pal.rayas, 2.4))
        for i in range(rayas):
            x = -rx * 0.45 + i * rx * 0.38
            p.drawLine(QPointF(x, -ry * 0.98), QPointF(x - 1.2, -ry * 0.4))
    if pal.peludo:                 # trazos de pelo para dar textura
        p.setPen(_pluma(pal.sombra, 0.8))
        for i in range(5):
            x = -rx * 0.6 + i * rx * 0.3
            p.drawLine(QPointF(x, -ry * 0.55), QPointF(x - 1.8, -ry * 0.3))
    if pal.calico and grupa:
        manchas_grupa(p, pal, cuerpo, -rx * 0.82, -ry * 0.38)
    if pal.mancha_cuerpo is not None:
        p.setClipPath(cuerpo)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.mancha_cuerpo)
        p.drawPath(forma_peluda(rx * mancha[0], ry * mancha[1], 5.6, 4.4, 10,
                                0.10, True, 0.7))
    p.restore()


def dibujar_pechera(p, pal, cx, cy, rx, ry):
    """Mechón de pelo en el pecho."""
    rx, ry = rx * pal.fino, ry * pal.fino_pata
    p.setPen(Qt.NoPen)
    p.setBrush(pal.panza)
    p.drawPath(forma_peluda(cx, cy, rx, ry, 9, 0.16 if pal.peludo else 0,
                            pal.peludo, 0.4))


def dibujar_frente(p, pal, f):
    """En brazos: cuerpo y cara de frente, mirándote, con las patas colgando."""
    v = (0.0, 1.0, 0.0, -1.0)[f % 4]               # balanceo suave
    k = pal.fino_pata * (0.94 if pal.bebe else 1.0)
    # la cola asoma por detrás, hacia un lado
    dibujar_cola(p, pal, (59, 66), (76, 72), (84 + v, 60), (80 + 3 * v, 45 + v))
    # patas traseras, abiertas, con las almohadillas hacia ti
    for lado in (-1, 1):
        dibujar_pata(p, pal, 50 + lado * 10 * k, 64, 13, -lado * 14 + v * 4)
    dibujar_cuerpo(p, pal, 50, 53, 17.5, 18.5, rayas=0, mancha=(0.28, 0.56))
    for lado in (-1, 1):
        ang = math.radians(-lado * 14 + v * 4)
        x = 50 + lado * 10 * k - 12 * math.sin(ang)
        y = 64 + 12 * math.cos(ang)
        p.setPen(_pluma(pal.contorno, 1.2))
        p.setBrush(pal.pelo)
        p.drawEllipse(QPointF(x, y), 5.6, 4.8)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.rosa)
        p.drawEllipse(QPointF(x, y + 1.2), 2.3, 1.7)
        for d in (-2.7, 0.0, 2.7):
            p.drawEllipse(QPointF(x + d, y - 1.9 + abs(d) * 0.25), 0.95, 0.95)
    dibujar_pechera(p, pal, 50, 45, 9, 9)
    # patas delanteras recogidas delante del pecho
    for lado in (-1, 1):
        dibujar_pata(p, pal, 50 + lado * 10.5 * k, 46, 13, lado * 8 + v * 5)
    dibujar_cabeza(p, pal, 50, 27, giro=v * 2, frente=True,
                   ojos="cerrados" if f >= 8 else "abiertos")


def dibujar_marcas(p, x, y, baja, k, alto, bajo):
    """Marcas en el cristal: crecen al bajar la zarpa y se borran al subir."""
    fin = y if baja else bajo
    alfa = 1.0 if baja else max(0.0, 1 - k * 1.15)
    for d in (-3.4, 0.0, 3.4):
        a, b = QPointF(x + d + 1.4, alto - 8 + abs(d)), QPointF(x + d, fin - 3)
        p.setPen(_pluma(QColor(20, 24, 34, int(150 * alfa)), 2.2))
        p.drawLine(a, b)
        p.setPen(_pluma(QColor(255, 255, 255, int(235 * alfa)), 1.1))
        p.drawLine(a, b)


def marcas_morgana(p, f):
    """Las marcas, donde tiene las zarpas el modelo 3D (zarpa() de renderizar.py)."""
    alto, bajo = -7.7, 13.6
    for lado in (-1, 1):
        u = (f / 8 + (0.5 if lado < 0 else 0.0)) % 1.0
        k = u % 0.5 / 0.5
        y = alto + (bajo - alto) * k if u < 0.5 else bajo + (alto - bajo) * k
        dibujar_marcas(p, 50 + lado * 9.6, y, u < 0.5, k, alto, bajo)


def dibujar_rascar(p, pal, f):
    """De pie contra la pantalla, mirando hacia arriba y arañando el cristal."""
    t = (f % 8) / 8
    alto, bajo = -19.0, 5.0                         # recorrido de las zarpas

    def zarpa(lado):
        """(x, y, bajando): baja deprisa arañando y sube más despacio."""
        u = (t + (0.5 if lado > 0 else 0.0)) % 1.0
        if u < 0.5:
            return lado * 22, alto + (bajo - alto) * (u / 0.5), True, u / 0.5
        return lado * 22, bajo + (alto - bajo) * ((u - 0.5) / 0.5), False, (u - 0.5) / 0.5

    vaiven = math.sin(2 * math.pi * t)
    zarpas = [(50 + x, y, baja, k, lado) for lado in (-1, 1)
              for x, y, baja, k in (zarpa(lado),)]
    for x, y, baja, k, lado in zarpas:
        dibujar_marcas(p, x, y, baja, k, alto, bajo)
    ancho = pal.fino_pata * (0.94 if pal.bebe else 1.0)
    dibujar_cola(p, pal, (57, 68), (74, 76), (84, 66), (82 + 2.5 * vaiven, 50))
    for lado in (-1, 1):                            # de puntillas
        dibujar_pata(p, pal, 50 + lado * 9.5 * ancho, 62, 15, -lado * 5)
    dibujar_cuerpo(p, pal, 50 + vaiven * 0.6, 49, 16, 23, giro=vaiven * 1.5,
                   rayas=0, mancha=(0.30, 0.42))
    dibujar_pechera(p, pal, 50, 42, 9, 10)
    dibujar_cabeza(p, pal, 50 + vaiven * 0.8, 20, giro=vaiven * 2, frente=True,
                   mirada=(0.0, -1.3))
    # brazos estirados, con las almohadillas contra el cristal
    for x, y, baja, k, lado in zarpas:
        hombro = QPointF(50 + lado * 12 * ancho, 40)
        codo = QPointF(50 + lado * 23, 26 + (y - alto) * 0.3)
        brazo = QPainterPath(hombro)
        brazo.quadTo(codo, QPointF(x, y))
        p.setBrush(Qt.NoBrush)
        g = 8.2 * pal.fino_pata
        p.setPen(_pluma(pal.contorno, g + 2.8))
        p.drawPath(brazo)
        p.setPen(_pluma(pal.pelo, g))
        p.drawPath(brazo)
        for d in (-3.0, 0.0, 3.0):                  # uñas
            p.setPen(_pluma(pal.contorno, 1.5))
            p.drawLine(QPointF(x + d, y - 3.5), QPointF(x + d * 1.15, y - 7.2))
        p.setPen(_pluma(pal.contorno, 1.3))
        p.setBrush(pal.pelo)
        p.drawEllipse(QPointF(x, y), 5.9, 5.2)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.rosa)
        p.drawEllipse(QPointF(x, y + 1.3), 2.4, 1.8)
        for d in (-2.8, 0.0, 2.8):
            p.drawEllipse(QPointF(x + d, y - 2.1 + abs(d) * 0.25), 1.0, 1.0)


def mirada_atenta(f):
    """Fotogramas 12-15: mira al frente; 18-21: mira hacia arriba."""
    return (1.1, -1.1) if f >= 18 else (1.2, 0.0) if f >= 12 else (0.0, 0.0)


def dibujar_gato(p, pal, estado, f):
    """Dibuja el gato mirando a la derecha en la caja de 100x80 unidades."""
    if estado == "frente":
        dibujar_frente(p, pal, f)

    elif estado == "rascar":
        dibujar_rascar(p, pal, f)

    elif estado == "caminar":
        t = (f % PASO_FRAMES) / PASO_FRAMES
        z = pal.zancada
        # Paso lateral del gato: trasera izq (0) -> delantera izq (1/4) ->
        # trasera der (1/2) -> delantera der (3/4).
        fases = {"tras_cerca": t, "del_cerca": t + 0.25,
                 "tras_lejos": t + 0.5, "del_lejos": t + 0.75}

        def empuje(fase):
            """Cuánto sube la cintura/hombro: máximo a mitad del apoyo."""
            fase %= 1.0
            return math.sin(math.pi * fase / APOYO) if fase < APOYO else -0.3

        # Omóplatos y caderas suben y bajan por separado: el lomo "rueda".
        hombro = 0.9 * (empuje(fases["del_cerca"]) + empuje(fases["del_lejos"])) / 2
        cadera = 0.8 * (empuje(fases["tras_cerca"]) + empuje(fases["tras_lejos"])) / 2
        inclin = (cadera - hombro) * 1.6           # cabeceo del cuerpo (grados)
        bob = (hombro + cadera) / 2
        osc = math.sin(2 * math.pi * t)

        def pata(nombre, lejos):
            tras = nombre.startswith("tras")
            if tras:
                hx, hy = (33 if lejos else 29), 57 - cadera
            else:
                hx, hy = (63 if lejos else 59), 51 - hombro
            dibujar_pata_felina(p, pal, hx, hy, fases[nombre], z, tras,
                                pal.lejos if lejos else None)

        pata("tras_lejos", True)
        pata("del_lejos", True)
        # Cola alta con la punta curvada en gancho, meciéndose despacio
        dibujar_cola(p, pal, (22, 47 - cadera), (8, 40 + osc),
                     (8 + 2 * osc, 14), (18 + 3 * osc, 9))
        dibujar_cuerpo(p, pal, 47, 51 - bob, 28, 16.5, giro=inclin, grupa=True)
        # Omóplato que asoma en el lomo al apoyar la pata delantera
        p.setPen(Qt.NoPen)
        p.setBrush(pal.pelo)
        p.drawEllipse(QPointF(60, 39.5 - hombro * 1.4), 6.5, 3.2)
        pata("tras_cerca", False)
        pata("del_cerca", False)
        dibujar_pechera(p, pal, 68, 51 - hombro, 7, 9)
        # La cabeza se mantiene estable, como hacen los gatos al acechar
        dibujar_cabeza(p, pal, 77, 37 - hombro * 0.35, giro=osc * 1.2 - 2)

    elif estado == "acecho":
        meneo = (0.0, 1.6, 0.0, -1.6)[f % 4]
        dibujar_cola(p, pal, (24, 64), (12, 63), (5, 61 + meneo * 1.5),
                     (-1, 57 + meneo * 2.5))
        dibujar_pata(p, pal, 64, 70, 16, -90, pal.lejos)
        dibujar_bola(p, pal, 30 + meneo * 0.6, 62, 14, 12.5, 16, 0.07)   # trasero en alto
        dibujar_cuerpo(p, pal, 50, 67, 27, 11, giro=-7)
        dibujar_pata(p, pal, 60, 73, 18, -90)
        dibujar_cabeza(p, pal, 78, 58)

    elif estado == "comer":          # f 0-3 come, 4-7 bebe a lengüetazos
        baja = (0.0, 1.6, 2.6, 1.2)[f % 4]
        dibujar_cola(p, pal, (25, 66), (12, 74), (4, 72), (-1, 64 + baja * 0.6))
        dibujar_pata(p, pal, 64, 65, 12, -8, pal.lejos)
        dibujar_bola(p, pal, 33, 63, 17, 14.5, 18, 0.06)
        dibujar_cuerpo(p, pal, 49, 60, 24, 14, giro=8)
        dibujar_pata(p, pal, 57, 66, 11, 0)
        dibujar_cabeza(p, pal, 76, 50 + baja, ojos="cerrados", giro=20,
                       lengua=f >= 4 and f % 2 == 0)

    elif estado == "arenero":        # agachado, concentrado y temblando un poco
        tiembla = 0.5 if f % 2 else -0.5
        dibujar_cola(p, pal, (30, 66), (14, 62), (8, 50), (4 + tiembla, 38))
        dibujar_bola(p, pal, 38, 62, 20, 14, 20, 0.06)
        dibujar_cuerpo(p, pal, 48 + tiembla, 56, 20, 18, giro=4, rayas=2,
                       mancha=(-0.42, 0.14))
        dibujar_pata(p, pal, 61, 64, 13, 0, pal.lejos)
        dibujar_pata(p, pal, 53, 64, 13, 0)
        dibujar_cabeza(p, pal, 57 + tiembla, 36, ojos="cerrados")

    elif estado in ("sentarse", "acicalarse", "jugar"):
        vaiven = (0, 2, 4, 2, 0, 0)[f % 6] if estado == "sentarse" else 1
        dibujar_cola(p, pal, (30, 70), (10, 75), (4, 67 - vaiven),
                     (10, 54 - vaiven))
        dibujar_bola(p, pal, 39, 64, 20, 14, 20, 0.06)       # cadera gordita
        dibujar_cuerpo(p, pal, 48, 52, 18, 21, giro=6, rayas=2, mancha=(-0.42, 0.14))
        dibujar_pechera(p, pal, 56, 50, 9, 14)
        dibujar_pata(p, pal, 62, 63, 14, 0, pal.lejos)
        if estado == "sentarse":
            dibujar_pata(p, pal, 53, 63, 14, 0)
            dibujar_cabeza(p, pal, 55, 27, mirada=mirada_atenta(f),
                           ojos="cerrados" if f % 6 == 5 else "abiertos")
        elif estado == "jugar":      # zarpazos al aire
            dibujar_cabeza(p, pal, 56, 28, giro=-4)
            dibujar_pata(p, pal, 57, 55, 15, (-125, -100, -70, -100)[f % 4])
        else:
            arriba = f % 2 == 0
            dibujar_cabeza(p, pal, 58, 30, ojos="cerrados", giro=14,
                           lengua=arriba)
            dibujar_pata(p, pal, 57, 56, 14, -165 if arriba else -178)

    elif estado == "tumbarse":
        vaiven = (0, 2, 4, 2, 0, 0)[f % 6]
        dibujar_cola(p, pal, (20, 68), (7, 73), (5, 69),
                     (8 + vaiven * 0.5, 59 - vaiven))
        dibujar_bola(p, pal, 28, 65, 15, 13, 16, 0.07)
        dibujar_cuerpo(p, pal, 48, 66, 30, 12.5)
        for dy, col in ((-3, pal.lejos), (1.5, None)):
            dibujar_pata(p, pal, 62, 72 + dy, 17, -90, col)
        dibujar_cabeza(p, pal, 76, 52, mirada=mirada_atenta(f),
                       ojos="cerrados" if f % 6 == 5 else "abiertos")

    elif estado == "dormir":
        resp = math.sin(f * math.pi / 2) * 0.9
        dibujar_cuerpo(p, pal, 47, 64 - resp / 2, 29, 14.5 + resp, rayas=3, grupa=True)
        dibujar_cola(p, pal, (24, 66), (22, 73), (56, 72), (82, 68))
        dibujar_cabeza(p, pal, 70, 60, ojos="cerrados", giro=18)

    else:  # "saltar" (f=0 subiendo, 1 bajando, 2 subiendo feliz, 3 colgando)
        sube = f in (0, 2)
        giro = -12 if sube else 8
        if f == 3:
            giro = 0
        dibujar_pata(p, pal, 35, 56, 16, 35, pal.lejos)
        dibujar_pata(p, pal, 63, 53, 16, -40, pal.lejos)
        dibujar_cola(p, pal, (23, 47), (12, 44), (5, 38), (2, 27))
        dibujar_cuerpo(p, pal, 47, 48, 28, 16, giro=giro, grupa=True)
        dibujar_pata(p, pal, 30, 57, 16, 45)
        dibujar_pata(p, pal, 59, 55, 16, -50 if f != 3 else -10)
        dibujar_cabeza(p, pal, 77, 33 if sube else 39,
                       ojos="felices" if f in (2, 3) else "abiertos")


def dibujar_zzz(p, f, direccion):
    """Las zetas se dibujan sin espejo para que no salgan al revés."""
    p.setPen(_pluma(QColor(40, 40, 60, 220), 1.0))
    for i in range(3):
        fuente = QFont("Sans Serif")
        fuente.setBold(True)
        fuente.setPixelSize(7 + i * 2)
        p.setFont(fuente)
        sube = ((f + i) % 4) * 1.5
        x = 79 + i * 6 if direccion > 0 else 100 - 86 - i * 6
        p.drawText(QPointF(x, 42 - i * 9 - sube), "z")


# Zona clicable de cada estado (unidades, mirando a la derecha)
ZONAS = {
    "caminar": (-6, -1, 109, 82), "saltar": (-8, 4, 111, 76),
    "sentarse": (-3, -3, 84, 83), "acicalarse": (-3, -3, 86, 83),
    "tumbarse": (-4, 22, 106, 59), "dormir": (12, 8, 88, 74),
    "jugar": (-3, -3, 97, 83), "acecho": (-11, 28, 115, 53),
    "comer": (-11, 14, 114, 68), "arenero": (-7, 6, 91, 74),
    "frente": (14, -12, 80, 96),
    "rascar": (14, -40, 80, 124),
}


def cargar_zonas_morgana(carpeta):
    """{(estado, dirección): zona}, o {} si el juego de imágenes no está completo.

    herramientas/zonas_morgana.py escribe zonas.json solo si no falta ninguna.
    """
    try:
        with open(os.path.join(carpeta, "zonas.json"), encoding="utf-8") as f:
            return {(e, d): (x, y - SUBE_3D.get(e, 0.0), w, h)
                    for e, lados in json.load(f).items()
                    for n, d in (("d", 1), ("i", -1)) if n in lados
                    for x, y, w, h in (lados[n],)}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------------------
# Lectura de ventanas con wmctrl / xprop / xwininfo / xdotool
# ---------------------------------------------------------------------------
def _ejecutar(cmd, timeout=0.4):
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout).stdout
    except Exception:
        return ""


class LectorVentanas:
    """
    Devuelve segmentos visibles de las barras de título: (x1, x2, y, id, x_ventana)
    en píxeles reales de X11.

    wmctrl -lG da la geometría del área cliente con un desplazamiento extra en
    muchos gestores (Muffin/Cinnamon, Mutter...). Lo corregimos una sola vez por
    ventana (y tamaño) con xwininfo + _NET_FRAME_EXTENTS, y lo guardamos en caché.
    """

    def __init__(self):
        self.hay_wmctrl = shutil.which("wmctrl") is not None
        self.hay_xdotool = shutil.which("xdotool") is not None
        self.hay_xprop = shutil.which("xprop") is not None
        self.hay_xwininfo = shutil.which("xwininfo") is not None
        self.cache = {}       # (id, w, h) -> (dx, dy, izq, der, arr, aba)
        self.ignorar = set()  # ids de nuestras propias ventanas

    def _correccion(self, wid, x, y, w, h):
        clave = (wid, w, h)
        if clave in self.cache:
            return self.cache[clave]
        dx = dy = 0
        izq = der = arr = aba = 0
        if self.hay_xwininfo:
            info = _ejecutar(["xwininfo", "-id", str(wid)])
            mx = re.search(r"Absolute upper-left X:\s+(-?\d+)", info)
            my = re.search(r"Absolute upper-left Y:\s+(-?\d+)", info)
            if mx and my:
                dx, dy = x - int(mx.group(1)), y - int(my.group(1))
        if self.hay_xprop:
            props = _ejecutar(["xprop", "-id", str(wid), "_NET_FRAME_EXTENTS",
                               "_GTK_FRAME_EXTENTS"])
            for linea in props.splitlines():
                nums = [int(n) for n in re.findall(r"-?\d+", linea.split("=")[-1])]
                if "=" not in linea or len(nums) != 4:
                    continue
                if linea.startswith("_NET_FRAME_EXTENTS"):
                    izq, der, arr, aba = nums
                elif linea.startswith("_GTK_FRAME_EXTENTS"):
                    # Ventanas con decoración del cliente: la sombra es invisible
                    izq, der, arr, aba = (-nums[0], -nums[1], -nums[2], -nums[3])
        res = (dx, dy, izq, der, arr, aba)
        if len(self.cache) > 300:
            self.cache.clear()
        self.cache[clave] = res
        return res

    def leer(self, ancho_raiz, alto_raiz):
        if not self.hay_wmctrl:
            return []
        salida = _ejecutar(["wmctrl", "-lG"])
        if not salida:
            return []
        escritorio, orden = None, []
        if self.hay_xprop:
            raiz = _ejecutar(["xprop", "-root", "_NET_CURRENT_DESKTOP",
                              "_NET_CLIENT_LIST_STACKING"])
            for linea in raiz.splitlines():
                if linea.startswith("_NET_CURRENT_DESKTOP"):
                    m = re.search(r"=\s*(\d+)", linea)
                    escritorio = int(m.group(1)) if m else None
                elif linea.startswith("_NET_CLIENT_LIST_STACKING"):
                    orden = [int(h, 16) for h in re.findall(r"0x[0-9a-fA-F]+", linea)]
        visibles = None
        if self.hay_xdotool:
            txt = _ejecutar(["xdotool", "search", "--onlyvisible", "--name", ""])
            if txt.strip():
                visibles = {int(n) for n in txt.split() if n.isdigit()}

        ventanas = {}
        for linea in salida.splitlines():
            partes = linea.split(None, 7)
            if len(partes) < 7:
                continue
            try:
                wid = int(partes[0], 16)
                desk = int(partes[1])
                x, y, w, h = (int(v) for v in partes[2:6])
            except ValueError:
                continue
            titulo = partes[7] if len(partes) > 7 else ""
            if wid in self.ignorar or w < 50 or h < 30:
                continue
            if escritorio is not None and desk not in (escritorio, -1):
                continue
            if visibles is not None and wid not in visibles:
                continue           # minimizada u oculta
            if titulo in ("Escritorio", "Desktop", "nemo-desktop"):
                continue
            dx, dy, izq, der, arr, aba = self._correccion(wid, x, y, w, h)
            ax, ay = x - dx, y - dy            # esquina real del área cliente
            L, T = ax - izq, ay - arr
            R, B = ax + w + der, ay + h + aba
            if L <= 0 and T <= 0 and R >= ancho_raiz and B >= alto_raiz:
                continue           # fondo de escritorio o pantalla completa
            ventanas[wid] = (L, T, R, B)

        # Orden de apilado (de abajo a arriba) para saber qué tapa a qué
        ids = [i for i in orden if i in ventanas]
        ids += [i for i in ventanas if i not in ids]
        segmentos = []
        for n, wid in enumerate(ids):
            L, T, R, B = ventanas[wid]
            tramos = [(L, R)]
            for otro in ids[n + 1:]:
                oL, oT, oR, oB = ventanas[otro]
                if oT <= T <= oB:
                    nuevos = []
                    for a, b in tramos:
                        if oR <= a or oL >= b:
                            nuevos.append((a, b))
                        else:
                            if oL > a:
                                nuevos.append((a, oL))
                            if oR < b:
                                nuevos.append((oR, b))
                    tramos = nuevos
            for a, b in tramos:
                segmentos.append((a, b, T, wid, L))
        return segmentos


# ---------------------------------------------------------------------------
# Sonido: maullido sintetizado una vez y reproducido con paplay/aplay
# ---------------------------------------------------------------------------
def _ronroneo(tasa):
    """Dos segundos de ronroneo: ruido grave que late 24 veces por segundo."""
    azar, grave, n = random.Random(1), 0.0, 2 * tasa
    for i in range(n):
        t = i / tasa
        grave += (azar.uniform(-1, 1) - grave) * 0.09
        latido = (0.5 + 0.5 * math.sin(2 * math.pi * 24 * t)) ** 2
        borde = min(1, t / 0.25, (2 - t) / 0.25)
        yield borde * latido * (1.6 * grave + 0.35 * math.sin(2 * math.pi * 52 * t))


def _bufido(tasa):
    azar, antes, n = random.Random(2), 0.0, int(0.55 * tasa)
    for i in range(n):
        t, r = i / n, azar.uniform(-1, 1)
        yield min(1, t / 0.08) * (1 - t) ** 1.2 * (r - antes) * 0.45
        antes = r


def preparar_efecto(cfg, nombre, generador):
    """Como preparar_sonido(), para el ronroneo y el bufido."""
    base = preparar_sonido(cfg)
    if base is None:
        return None
    carpeta = os.path.join(os.path.expanduser("~/.cache"), "gato-escritorio")
    archivo = os.path.join(carpeta, nombre + ".wav")
    if not os.path.exists(archivo):
        os.makedirs(carpeta, exist_ok=True)
        tasa = 22050
        datos = b"".join(struct.pack("<h", int(12000 * max(-1, min(1, m)))) for m in generador(tasa))
        with wave.open(archivo, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(tasa)
            w.writeframes(datos)
    return base[0], base[1][:-1] + [archivo]


def preparar_sonido(cfg):
    if not cfg.get("sonido"):
        return None
    reproductor = next((shutil.which(r) for r in ("paplay", "pw-play", "aplay")
                        if shutil.which(r)), None)
    if not reproductor:
        return None
    archivo = os.path.expanduser(cfg.get("archivo_sonido") or "")
    if not archivo:
        carpeta = os.path.join(os.path.expanduser("~/.cache"), "gato-escritorio")
        tono = float(cfg.get("tono_maullido", 1.0))
        archivo = os.path.join(carpeta, f"miau_{tono:.2f}.wav")
        if not os.path.exists(archivo):
            os.makedirs(carpeta, exist_ok=True)
            tasa, dur = 22050, 0.5 / tono ** 0.5
            n = int(tasa * dur)
            datos, fase = bytearray(), 0.0
            for i in range(n):
                t = i / n
                frec = (520 + 420 * math.sin(math.pi * min(1, t * 1.25)) ** 0.8) * tono
                frec *= 1 + 0.015 * math.sin(2 * math.pi * 6 * i / tasa)
                fase += 2 * math.pi * frec / tasa
                env = min(1, t / 0.06) * (1 - t) ** 1.3
                muestra = sum(math.sin(k * fase) / k ** 1.1 for k in range(1, 6))
                datos += struct.pack("<h", int(9000 * env * muestra))
            with wave.open(archivo, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(tasa)
                w.writeframes(bytes(datos))
    if not os.path.exists(archivo):
        return None
    args = (["-q", archivo] if os.path.basename(reproductor) == "aplay"
            else [archivo])
    return reproductor, args


# ---------------------------------------------------------------------------
# Ventanas Qt
# ---------------------------------------------------------------------------
FLAGS_BASE = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool


def fijar_siempre_encima(widget):
    """Refuerza 'encima, en todos los escritorios, sin barra de tareas'."""
    if shutil.which("wmctrl"):
        QProcess.startDetached("wmctrl", ["-i", "-r", hex(int(widget.winId())),
                                          "-b", "add,above,sticky"])
        QProcess.startDetached("wmctrl", ["-i", "-r", hex(int(widget.winId())),
                                          "-b", "add,skip_taskbar,skip_pager"])


class TextoSuperpuesto(QWidget):
    def __init__(self, cfg):
        super().__init__(None, FLAGS_BASE | Qt.WindowTransparentForInput
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("gato-escritorio-texto")
        self.cfg = cfg
        self.fuente = QFont("Sans Serif")
        self.fuente.setBold(True)
        self.fuente.setPixelSize(int(cfg.get("tamano_texto", 30)))
        self.recolocar()

    def recolocar(self):
        zona = QApplication.primaryScreen().availableGeometry()
        fm = QFontMetrics(self.fuente)
        maximo = int(zona.width() * 0.8)
        lineas, actual = [], ""
        for palabra in str(self.cfg.get("texto", "")).split():
            prueba = (actual + " " + palabra).strip()
            if fm.horizontalAdvance(prueba) > maximo and actual:
                lineas.append(actual)
                actual = palabra
            else:
                actual = prueba
        if actual:
            lineas.append(actual)
        self.lineas = lineas
        ancho = max([fm.horizontalAdvance(l) for l in lineas] + [10]) + 24
        alto = fm.height() * max(1, len(lineas)) + 16
        pos = self.cfg.get("posicion_texto", "arriba")
        if pos == "abajo":
            y = zona.bottom() - alto - int(zona.height() * 0.18)
        elif pos == "centro":
            y = zona.center().y() - alto // 2
        else:
            y = zona.top() + int(zona.height() * 0.06)
        self.setGeometry(zona.center().x() - ancho // 2, y, ancho, alto)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fm = QFontMetrics(self.fuente)
        camino = QPainterPath()
        for i, linea in enumerate(self.lineas):
            x = (self.width() - fm.horizontalAdvance(linea)) / 2
            y = 8 + fm.ascent() + i * fm.height()
            camino.addText(QPointF(x, y), self.fuente, linea)
        p.setPen(_pluma(QColor(0, 0, 0, 210), max(3.0, self.fuente.pixelSize() / 7)))
        p.setBrush(Qt.NoBrush)
        p.drawPath(camino)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.cfg.get("color_texto", "#FFFFFF")))
        p.drawPath(camino)


class Raton:
    """Dónde está el puntero y cuánto se mueve. Lo lee la gata una vez por paso."""
    def __init__(self):
        self.x = self.y = None
        self.rapidez = 0.0                # píxeles por fotograma, suavizada
        self.quieto = 10 ** 6             # fotogramas sin moverse

    def leer(self):
        q = QCursor.pos()
        return q.x(), q.y()

    def paso(self):
        x, y = self.leer()
        d = 0 if self.x is None else math.hypot(x - self.x, y - self.y)
        self.x, self.y = x, y
        self.rapidez = 0.7 * self.rapidez + 0.3 * d
        self.quieto = 0 if d > 2 else self.quieto + 1


def _a_segmento(x, y, x1, y1, x2, y2):
    """Distancia de un punto a un segmento."""
    dx, dy = x2 - x1, y2 - y1
    u = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(x - x1 - u * dx, y - y1 - u * dy)


def _signo(v):
    return 1 if v >= 0 else -1


class Cola:
    """Cola de la gata al andar: casi siempre baja y relajada; a ratos la levanta.

    La mueve paso(); la altura va de 0 (baja) a 1 (alta) y el vaivén, de -1 a 1.
    """
    def __init__(self):
        self.altura = self.meta = random.uniform(0.0, 0.3)
        self.rapidez = self.vaiven = 0.0
        self.fase = random.uniform(0, 6)
        self.gana = self.gana_meta = 0.3         # cuánto la menea
        self.espera = random.randint(60, 160)    # pasos hasta cambiar de idea

    def paso(self):
        self.espera -= 1
        if self.espera <= 0:
            self.espera = random.randint(80, 260)
            self.meta = random.choices((random.uniform(0.0, 0.25), random.uniform(0.35, 0.6),
                                        random.uniform(0.85, 1.0)), (60, 28, 12))[0]
            self.gana_meta = random.choice((0.15, 0.25, 0.4, 0.8))
        # muelle amortiguado: arranca y frena con suavidad
        self.rapidez += (self.meta - self.altura) * 0.006 - self.rapidez * 0.15
        self.altura = min(1.0, max(0.0, self.altura + self.rapidez))
        self.gana += (self.gana_meta - self.gana) * 0.03
        self.fase += 0.10
        self.vaiven = self.gana * (0.75 * math.sin(self.fase) + 0.25 * math.sin(self.fase * 0.37 + 1))

    def imagen(self, altura, vaiven):
        a = round(min(1.0, max(0.0, altura)) * (ALTURAS - 1))
        v = round((min(1.0, max(-1.0, vaiven)) + 1) / 2 * (VAIVEN - 1))
        return a * VAIVEN + v


class Freno:
    """Reparte la CPU: baja los fotogramas por segundo si el programa pasa del tope.

    Cuenta también los procesos auxiliares (wmctrl, xprop...) que ya terminaron.
    """
    RAPIDO, LENTO = 16, 60                    # ms entre fotogramas

    def __init__(self, tope):
        self.tope = min(100.0, max(5.0, float(tope))) / 100
        self.ms = self.RAPIDO
        self.antes = self.medir()

    @staticmethod
    def medir():
        t = os.times()
        return t.elapsed, sum(t[:4])

    def ajustar(self):
        """Cada segundo revisa el gasto. Devuelve los ms hasta el próximo fotograma."""
        ahora = self.medir()
        pasado = ahora[0] - self.antes[0]
        if pasado >= 1.0:
            uso = (ahora[1] - self.antes[1]) / pasado
            self.antes = ahora
            if uso > self.tope * 0.9:
                self.ms = min(self.LENTO, math.ceil(self.ms * max(1.1, uso / (self.tope * 0.8))))
            elif uso < self.tope * 0.7:
                self.ms = max(self.RAPIDO, self.ms - 2)
        return self.ms


class Gato(QWidget):
    ESTADOS = ["caminar", "sentarse", "tumbarse", "dormir", "acicalarse"]
    # La gata es tranquila: duerme mucho y a ratos largos
    PESOS = [22, 18, 18, 32, 10]
    SIESTA = (25, 60)                  # segundos
    DESCANSO_ARBOL = (30, 60)
    GUSTO_ARBOL = [30, 12, 58]         # zarpazos, salto, mirar
    DESCANSO_RASCAR = (15, 35)
    RITMO_RASCAR = 3                   # fotogramas por imagen: más = más lento
    GANAS_SUBIR, GANAS_BAJAR = 0.45, 0.5   # cada vez que sale a pasear
    PROB_SUBIR = 0.010                 # saltar a una ventana, por fotograma
    VISTA_CAZA = 1400                  # a qué distancia ve la lagartija
    ACECHA = True                      # se agacha a mirarla antes de correr
    PROB_SALTO_CAZA = 0.06             # abalanzarse sobre ella, por fotograma
    GUSTO_PELOTA = 0.45                # ir a por ella cuando la lanzas
    DESPERTAR_PELOTA = 0.05            # ídem, si está dormida
    CADA_PELOTA = (180, 400)           # jugar con ella por su cuenta, segundos
    TRAER_PELOTA = 0.15                # devolvértela en vez de darle zarpazos
    GANAS_RATON = 0.02                 # perseguir el puntero, por fotograma
    DESCANSO_RATON = (60, 140)
    LADO_CLAUDE = 1                    # a qué lado del portátil se pone
    GUSTO_CLAUDE = {"trabaja": 0.12, "espera": 1.0, "termina": 1.0}
    DESPERTAR_CLAUDE = {"trabaja": 0.0, "espera": 0.3, "termina": 0.0}

    def __init__(self, cfg, texto=None, lector=None, titulo="gato-escritorio"):
        super().__init__(None, FLAGS_BASE | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(titulo)
        self.cfg, self.texto = cfg, texto
        self.pal = Paleta(cfg)

        pantalla = QApplication.primaryScreen()
        self.dpr = pantalla.devicePixelRatio()
        esc = float(cfg.get("escala") or 0)
        if esc <= 0:
            esc = max(1.0, pantalla.geometry().height() / 900.0)
        self.esc_base = esc
        self.s = esc * float(cfg.get("tamano", 1.0))
        self.w_px = int(ANCHO_U * self.s)
        self.h_px = int(ALTO_U * self.s)
        self.resize(self.w_px, self.h_px)

        self.cadencia = float(cfg.get("cadencia", 1.0))
        self.vel = float(cfg.get("velocidad", 1.9)) * self.cadencia * self.s
        self.g = 1.6 * esc
        self.cache = {}
        # zonas de las imágenes 3D; vacío = se dibuja como siempre
        self.caricatura = cfg.get("estilo") == "caricatura"
        self.dir_3d = DIR_ESTILO["caricatura" if self.caricatura else "realista"]
        self.zonas_3d = (cargar_zonas_morgana(self.dir_3d)
                         if cfg.get("modelo_3d") and self.pal.calico else {})
        # andar y arañar pueden traer varias imágenes por fotograma
        self.fino = {e: max(1, len(glob.glob(os.path.join(self.dir_3d, e + "_*_d.png"))) // n)
                     for e, n in (("caminar", PASO_FRAMES), ("rascar", 8))}
        self.cola = (Cola() if self.zonas_3d and
                     os.path.exists(os.path.join(self.dir_3d, "cola_00_d.png")) else None)
        self.lado = int(LADO_U * self.s) if self.cola is not None else 0
        self.con_coletazo = os.path.exists(os.path.join(self.dir_3d, "sentarse_30_d.png"))
        self.prox_coletazo = 150                 # en pasos (self.tick)
        self.resize(self.w_px + 2 * self.lado, self.h_px)
        self.boca = ((40, 38) if self.caricatura else (43, 37)) if self.zonas_3d else (31, 31)   # la pelota
        try:                                     # qué parte hay en cada punto
            with open(os.path.join(self.dir_3d, "tacto.json"), encoding="utf-8") as f:
                self.tacto = json.load(f) if self.zonas_3d else {}
        except (OSError, ValueError):
            self.tacto = {}
        self.sonido = preparar_sonido(cfg)
        self.son_ronroneo = preparar_efecto(cfg, "ronroneo", _ronroneo)
        self.son_bufido = preparar_efecto(cfg, "bufido", _bufido)
        self.setMouseTracking(True)
        self.caricia = None           # "mimo", "ronroneo", "pide" o "enfado"
        self.tumbada = False
        self.fin_caricia = self.ultima_caricia = self.prox_ronroneo = 0.0
        self.molesta_hasta = 0.0
        self.roce = 0.0               # cuánto la han acariciado seguido (unidades)
        self.roce_grupo = self.roce_punto = None
        self.roce_desde = self.roce_ultimo = 0.0
        self.zona_pulsada = None
        self.inicio_caricia = 0.0
        self.lector = lector or LectorVentanas()
        self.seguidores = []          # gatitos que dependen de este gato

        # Estado físico
        zona = pantalla.availableGeometry()
        self.x = random.uniform(zona.left() + 150, zona.right() - 150)
        self.y = float(zona.bottom() + 1)
        self.vx = self.vy = 0.0
        self.en_aire = False
        self.plataforma = None    # (x1, x2, y, clave, x_ventana)
        self.plataformas = []
        self.atravesar = None     # plataforma que ignora al dejarse caer
        self.dir = random.choice((-1, 1))
        self.feliz = False
        self.arrastrando = False
        self.pulsado = None

        # Comportamiento
        self.estado = "caminar"
        self.proximo_cambio = 0.0
        self.persiguiendo = False
        self.fin_persecucion = 0.0
        self.arbol = None
        self.juego_arbol = None       # "ir", "zarpazos", "salto" o "mirar"
        self.fin_arbol = 0.0
        self.descanso_arbol = 0.0     # hasta cuándo no le apetece el árbol
        self.golpe_dado = False
        self.meta = None              # ventana a la que quiere subir, o "bajar"
        self.rascando = None          # "ir" o "rascar" (el otro está arriba)
        self.fin_rascar = 0.0
        self.descanso_rascar = 0.0
        self.lagartija = None
        self.cazando = False
        self.descanso_caza = 0.0
        self.fin_acecho = 0.0         # hasta cuándo la mira agachada
        self.pelota = None
        self.juego_pelota = None      # "ir" o "llevar" (en la boca)
        self.fin_pelota = 0.0
        self.prox_pelota = time.monotonic() + random.uniform(*self.CADA_PELOTA)
        self.tiro_visto = 0           # último lanzamiento sobre el que decidió
        self.pausa_pelota = 0         # fotogramas con la pata en alto
        self.portatil = None
        self.con_claude = None        # "ir", "teclear" o "avisar"
        self.fin_claude = self.descanso_claude = 0.0
        self.claude_visto = 0         # último aviso sobre el que decidió
        self.raton = Raton()
        self.siguiendo = False        # persigue el puntero
        self.fin_raton = self.descanso_raton = 0.0
        self.atento = None            # "frente" o "arriba": mira el puntero
        self.ultimo_giro = 0
        self.comedero = self.arenero = None
        self.rutina = None            # ver rutina_diaria()
        self.fin_rutina = 0.0
        self.prox_comida = time.monotonic() + random.uniform(40, 100)
        self.prox_arenero = None      # solo tiene ganas después de comer
        self.tick = 0
        self.fase_paso = 0
        self._clave_dibujo = None
        self._zona_actual = None
        self._pos_actual = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.paso)
        self.timer_fluido = QTimer(self)      # solo dibuja; lo enciende paso()
        self.timer_fluido.setTimerType(Qt.PreciseTimer)
        self.timer_fluido.timeout.connect(self.cuadro)
        self.fluida = bool(self.zonas_3d and cfg.get("fluida", True))
        self.freno = Freno(cfg.get("cpu_max", 50)) if self.fluida else None
        self.reloj = QElapsedTimer()          # desde el último paso()
        self.reloj.start()
        self._desde = (self.x, self.y, self.fase_paso, self.tick)
        self._cola_desde, self._f_cola = (0.0, 0.0), 0
        self._mezcla = 1.0
        self._forma = (1.0, 1.0)              # cuánto se estira: ancho, alto
        self._aplaste = 0.0                   # rebote al aterrizar
        self.timer_ventanas = QTimer(self)
        self.timer_ventanas.timeout.connect(self.refrescar_ventanas)

    # -- arranque ----------------------------------------------------------
    def arrancar(self):
        self.show()
        self.lector.ignorar.add(int(self.winId()))
        if self.texto is not None:
            self.lector.ignorar.add(int(self.texto.winId()))
        QTimer.singleShot(400, lambda: fijar_siempre_encima(self))
        self.refrescar_ventanas()
        self.plataforma = self.buscar_suelo(self.x)
        self.cambiar_estado()
        self.timer.start(int(self.cfg.get("intervalo_ms", 60)))
        self.timer_ventanas.start(int(self.cfg.get("refresco_ventanas_ms", 500)))

    # -- plataformas ---------------------------------------------------------
    def suelos(self):
        res = []
        for i, sc in enumerate(QApplication.screens()):
            g, a = sc.geometry(), sc.availableGeometry()
            res.append((g.left(), g.right(), a.bottom() + 1, f"suelo{i}", g.left()))
        return res

    def buscar_suelo(self, x):
        suelos = self.suelos()
        for s in suelos:
            if s[0] <= x <= s[1]:
                return s
        return suelos[0]

    def refrescar_ventanas(self):
        """Lee las ventanas una sola vez y las reparte a todos los gatos."""
        virt = QApplication.primaryScreen().virtualGeometry()
        d = self.dpr
        ajuste = float(self.cfg.get("ajuste_barra_titulo_px", 1))
        tope = virt.top() + self.h_px * 0.8
        plats = []
        for a, b, y, wid, wx in self.lector.leer(virt.width() * d, virt.height() * d):
            a, b, y, wx = a / d, b / d, y / d + ajuste, wx / d
            if b - a >= 60 * self.esc_base and y > tope:
                plats.append((a, b, y, wid, wx))
        plats += self.suelos()
        for gato in [self] + self.seguidores:
            gato.aplicar_plataformas(plats)

    def aplicar_plataformas(self, plats):
        self.plataformas = plats
        if self.en_aire or self.arrastrando or self.plataforma is None:
            return
        clave = self.plataforma[3]
        mismas = [p for p in self.plataformas if p[3] == clave]
        if not mismas:
            self.caer()                         # su ventana desapareció
            return
        dx = mismas[0][4] - self.plataforma[4]  # la ventana se movió: lo lleva
        x = self.x + dx
        for p in mismas:
            if p[0] <= x <= p[1]:
                self.x, self.y, self.plataforma = x, p[2], p
                return
        self.x = x
        self.caer()                             # algo tapó su sitio

    def en_suelo(self):
        return self.plataforma is not None and str(self.plataforma[3]).startswith("suelo")

    def misma_plataforma(self, otro):
        return (self.plataforma is not None and otro.plataforma is not None
                and self.plataforma[3] == otro.plataforma[3])

    def caer(self, vx=0.0, atravesar=False):
        if atravesar and self.plataforma is not None:
            self.atravesar = self.plataforma[3]
        self.en_aire = True
        self.vy = 0.0
        self.vx = vx
        self.plataforma = None

    def saltar_a(self, x_dest, y_dest, extra):
        """Salto parabólico que cae en (x_dest, y_dest), subiendo 'extra' de más."""
        altura = max(0.0, self.y - y_dest) + extra
        # g/2 compensa el avance a saltos: sin eso, los saltos altos se quedan cortos
        self.vy = -(self.g / 2 + math.sqrt(self.g ** 2 / 4 + 2 * self.g * altura))
        t = -self.vy / self.g + math.sqrt(2 * extra / self.g)
        self.vx = max(-14 * self.s, min(14 * self.s, (x_dest - self.x) / max(t, 1)))
        if abs(self.vx) > 0.3:
            self.dir = _signo(self.vx)
        self.en_aire = True
        self.plataforma = None

    def saltito(self, feliz=True):
        if self.en_aire:
            return
        self.feliz = feliz
        self.saltar_a(self.x, self.y, 26 * self.esc_base)

    def dejar_juegos(self):
        self.juego_arbol = self.rascando = self.juego_pelota = None
        self.siguiendo = False
        self.con_claude = None

    def agarrado(self):
        return self.arrastrando or self.pulsado is not None

    # -- comportamiento --------------------------------------------------------
    def cambiar_estado(self, estado=None):
        if estado is None and self.seguidores and random.random() < 0.05:
            bebe = self.seguidores[0]
            if (self.misma_plataforma(bebe) and not bebe.en_aire
                    and bebe.rutina is None
                    and abs(bebe.x - self.x) < 600 * self.s):
                self.persiguiendo = True           # ¡a perseguir al gatito!
                self.fin_persecucion = time.monotonic() + random.uniform(3, 5)
                self.estado = "caminar"
                return
        self.meta = None
        paseo = estado is None
        self.estado = estado or random.choices(self.ESTADOS, self.PESOS)[0]
        if self.estado == "caminar" and random.random() < 0.4:
            self.dir = -self.dir
        lo = float(self.cfg.get("cambio_estado_min_s", 4))
        hi = float(self.cfg.get("cambio_estado_max_s", 10))
        if self.estado == "dormir":
            lo, hi = self.SIESTA
        self.proximo_cambio = time.monotonic() + random.uniform(lo, hi)
        if paseo and self.estado == "caminar" and self.plataforma is not None:
            self.planear_ventana()

    def planear_ventana(self):
        """Al salir a pasear puede decidir subir a una ventana, o bajar de ella."""
        if not self.cfg.get("subir_a_ventanas", True):
            return
        if not self.en_suelo():
            if random.random() < self.GANAS_BAJAR:
                self.meta = "bajar"
            return
        if random.random() >= self.GANAS_SUBIR:
            return
        ms = float(self.cfg.get("intervalo_ms", 60)) / 1000
        opciones = []
        for p in self.plataformas:
            if str(p[3]).startswith("suelo") or not self.alcanzable(p):
                continue
            tarda = abs(self.x_bajo(p) - self.x) / self.vel * ms
            if tarda < 25:
                opciones.append((p[3], tarda))
        if opciones:
            self.meta, tarda = random.choice(opciones)
            self.proximo_cambio = max(self.proximo_cambio, time.monotonic() + tarda + 2)

    def alcanzable(self, p):
        """¿Está por encima de mí y no demasiado alta respecto al suelo?"""
        pantalla = QApplication.primaryScreen().geometry().height()
        tope = float(self.cfg.get("altura_max_salto", 0.40)) * pantalla
        return (p[2] < self.y - 15 * self.s
                and self.buscar_suelo(self.x)[2] - p[2] <= tope)

    def x_bajo(self, p):
        """Punto más cercano desde el que se puede saltar a la plataforma p."""
        m = min(30 * self.s, (p[1] - p[0]) * 0.3)
        return min(max(self.x, p[0] + m), p[1] - m)

    def seguir_meta(self):
        if self.meta == "bajar":
            self.meta = None
            if not self.en_suelo():
                self.caer(self.dir * self.vel, atravesar=True)
            return
        tramos = [p for p in self.plataformas if p[3] == self.meta and self.alcanzable(p)]
        if not tramos:                              # la ventana ya no está
            self.meta = None
            return
        p = min(tramos, key=lambda q: abs(self.x_bajo(q) - self.x))
        dx = self.x_bajo(p) - self.x
        if abs(dx) <= self.vel * 1.5:
            self.meta = None
            self.saltar_a(self.x + dx, p[2], 18 * self.esc_base)
            return
        self.dir = _signo(dx)
        if self.andar():
            self.meta = None

    def intentar_subir(self):
        """De vez en cuando salta a una barra de título que tenga encima."""
        candidatas = [p for p in self.plataformas
                      if self.alcanzable(p)
                      and p[0] + 20 * self.s < self.x < p[1] - 20 * self.s]
        if not candidatas:
            return False
        destino = random.choice(candidatas)
        self.saltar_a(self.x + self.dir * self.vel * 6, destino[2], 18 * self.esc_base)
        return True

    def andar(self, corriendo=False):
        """Avanza en self.dir. Devuelve True si llegó al borde de su plataforma."""
        paso = 2 if corriendo else 1           # al correr, el ciclo va al doble
        self.estado = "caminar"
        self.fase_paso += paso * self.cadencia
        self.x += self.dir * self.vel * paso
        x1, x2 = self.plataforma[0], self.plataforma[1]
        margen = min(30 * self.s, (x2 - x1) * 0.3)
        if self.x < x1 + margen or self.x > x2 - margen:
            self.x = min(max(self.x, x1 + margen), x2 - margen)
            return True
        return False

    def paso(self):
        self._desde = (self.x, self.y, self.fase_paso, self.tick)
        if self.cola is not None:
            self._cola_desde = self.cola.altura, self.cola.vaiven
            self.cola.paso()
        self.reloj.restart()
        if self.fluida and self.timer.isActive() and not self.timer_fluido.isActive():
            self.timer_fluido.start(self.freno.ms)
        volaba = self.en_aire
        self.tick += 1
        self.raton.paso()
        if self.agarrado():
            pass
        elif self.en_aire:
            self.mover_en_aire()
        elif self.plataforma:
            self.pensar()
        self._aplaste = 1.0 if volaba and not self.en_aire else self._aplaste * 0.72
        self.mirar_raton()
        self._mezcla = 0.0 if self.timer_fluido.isActive() else 1.0
        if self.caricia:
            self.update()
        self.actualizar_dibujo()
        for bebe in self.seguidores:          # un solo temporizador para todos
            bebe.paso()
        for cosa in (self.lagartija, self.pelota, self.comedero, self.arenero,
                     self.portatil):
            if cosa is not None:
                cosa.paso()

    # -- caricias ----------------------------------------------------------------
    def zona_tocada(self, px, py):
        """Parte del cuerpo bajo un punto de su ventana, o None: "cabeza", "cuerpo",
        "abdomen", "patas" o "cola"."""
        if self._clave_dibujo is None:
            return None
        estado, f, lado = self._clave_dibujo
        x = (px - self.lado) / self.s - MARGEN_U
        y = py / self.s - MARGEN_U - EXTRA_U.get(estado, 0.0)
        letra = "d" if lado > 0 else "i"
        partes = self.tacto.get(f"{estado}_{f:02d}_{letra}")
        if partes is None:                       # dibujada por código
            zx, zy, zw, zh = ZONAS.get(estado, ZONAS["sentarse"])
            u = ((x if lado > 0 else 100 - x) - zx) / zw
            v = (y - zy) / zh
            if not (0 <= u <= 1 and 0 <= v <= 1):
                return None
            return ("patas" if v > 0.82 else "cabeza" if u > 0.58 and v < 0.6 else
                    "cola" if u < 0.18 else "abdomen" if v > 0.68 else "cuerpo")
        y += SUBE_3D.get(estado, 0.0)
        mejor, zona = 4.0, None                  # hasta 4 unidades fuera del cuerpo
        capas = [(partes, x)]
        if estado == "caminar" and self.cola is not None:    # la cola va aparte, reflejada
            capas.append((self.tacto.get(f"cola_{self._f_cola:02d}_d", {}), x if lado > 0 else 100 - x))
        for capa, cx in capas:
            for nombre, lineas in capa.items():
                for radio, *n in lineas:
                    d = min(_a_segmento(cx, y, *n[k:k + 4]) for k in range(0, len(n) - 2, 2)) - radio
                    if d < mejor:
                        mejor, zona = d, nombre
        return zona

    def con_caricias(self):
        return ((self.cfg.get("caricias") or {}).get("activo", True)
                and not self.en_aire and not self.agarrado() and self.plataforma is not None
                and self.caricia != "enfado" and time.monotonic() >= self.molesta_hasta)

    def rozar(self, px, py, gx, gy):
        """El puntero pasa por encima de ella sin pulsar. Cruzarla deprisa no cuenta."""
        ahora, antes = time.monotonic(), self.roce_punto
        self.roce_punto = gx, gy
        zona = self.zona_tocada(px, py) if self.con_caricias() else None
        if zona is None:
            return
        grupo = zona if zona in ("cabeza", "cuerpo") else "mala"
        if antes is None or ahora - self.roce_ultimo > 0.6:
            self.roce, self.roce_desde, antes = 0.0, ahora, (gx, gy)
        if grupo != self.roce_grupo:
            self.roce, self.roce_grupo = 0.0, grupo
        self.roce_ultimo = ahora
        self.roce += min(12.0, math.hypot(gx - antes[0], gy - antes[1]) / self.s)
        contenta = self.caricia in ("mimo", "ronroneo")
        if contenta and grupo != "mala":
            self.ultima_caricia = ahora
        # contenta tiene más paciencia, y al cambiar de postura no se lo tiene en cuenta
        tope = 30.0 if grupo != "mala" else 80.0 if contenta else 32.0
        if contenta and grupo == "mala" and ahora - self.inicio_caricia < 1.0:
            self.roce = 0.0
        if self.roce >= tope and ahora - self.roce_desde >= 0.35:
            self.roce = 0.0
            self.tocar(zona)

    def tocar(self, zona):
        """Reacciona según dónde la tocan."""
        ahora = time.monotonic()
        nueva = {"cabeza": "mimo", "cuerpo": "ronroneo"}.get(zona, "enfado")
        self.ultima_caricia = ahora
        if nueva == self.caricia:
            return
        if self.caricia not in ("mimo", "ronroneo"):
            self.tumbada = self.estado in ("tumbarse", "dormir")
            self.inicio_caricia = ahora
        self.caricia = nueva
        self.cazando = self.persiguiendo = False
        self.meta = None
        self.cancelar_rutina()
        self.dejar_juegos()
        if nueva == "mimo":
            self.sonar(self.sonido)
        elif nueva == "ronroneo":
            self.prox_ronroneo = ahora
        else:
            self.inicio_caricia = ahora
            self.fin_caricia = ahora + 0.95
            if self.raton.x is not None and abs(self.raton.x - self.x) > 12 * self.s:
                self.dir = _signo(self.raton.x - self.x)     # se encara con la mano
            self.sonar(self.son_bufido)

    def sonar(self, sonido):
        if sonido:
            QProcess.startDetached(sonido[0], sonido[1])

    def pose(self, estado, si_no):
        """La pose 3D de las caricias, u otra parecida si no existe."""
        return estado if (estado, self.dir) in self.zonas_3d else si_no

    def atender_caricia(self):
        """Devuelve True mientras disfruta, pide más o se enfada."""
        ahora = time.monotonic()
        if self.caricia is None:
            return False
        if self.caricia in ("mimo", "ronroneo"):
            if ahora - self.ultima_caricia > 1.6:
                if self.caricia == "mimo":       # ¿ya está? ¡más!
                    self.caricia, self.fin_caricia = "pide", ahora + random.uniform(6, 9)
                    self.tumbada = False
                    self.sonar(self.sonido)
                else:
                    self.caricia = None
                    self.reposar("tumbarse" if self.tumbada else "sentarse", random.uniform(4, 8))
                return True
            self.estado = (self.pose("ronroneo", "tumbarse") if self.tumbada
                           else self.pose("mimo", "sentarse"))
            if self.caricia == "ronroneo" and ahora >= self.prox_ronroneo:
                self.prox_ronroneo = ahora + 1.9
                self.sonar(self.son_ronroneo)
            return True
        if self.caricia == "pide":
            if ahora >= self.fin_caricia:
                self.caricia = None
                self.reposar("sentarse", random.uniform(3, 6))
                return True
            dx = (self.raton.x if self.raton.x is not None else self.x) - self.x
            if abs(dx) > 20 * self.s:
                self.dir = _signo(dx)
            if 85 * self.s < abs(dx) and self.raton_cerca(450):
                self.andar()                     # va detrás de la mano, sin taparla
            else:                                # y la llama con la pata
                self.estado = "jugar" if self.tick // 24 % 2 else "sentarse"
            return True
        if ahora < self.fin_caricia:             # enfado: zarpazos...
            self.estado = self.pose("enfado", "jugar")
            return True
        self.caricia = None                      # ...y salto para apartarse
        self.molesta_hasta = ahora + 4
        self.descanso_raton = max(self.descanso_raton, ahora + 15)
        lejos = -self.dir
        x1, x2 = self.plataforma[0] + 30 * self.s, self.plataforma[1] - 30 * self.s
        destino = self.x + lejos * 130 * self.s
        if not x1 <= destino <= x2:              # acorralada: salta por encima
            destino = min(max(self.x - lejos * 130 * self.s, min(x1, x2)), max(x1, x2))
        self.reposar("caminar", random.uniform(1.2, 2.2))
        self.feliz = False
        self.saltar_a(destino, self.y, 42 * self.s)
        return True

    def dibujar_caricia(self, p):
        """Corazones, ronroneo o arañazos, por encima de la gata."""
        t = self.entre(3, self.tick)
        if self.caricia == "enfado":
            if self.raton.x is None:
                return
            k = (time.monotonic() - self.inicio_caricia - 0.25) / 0.6
            if 0 <= k <= 1:
                q = self.mapFromGlobal(QPoint(int(self.raton.x), int(self.raton.y)))
                p.scale(self.s, self.s)
                x, y = q.x() / self.s, q.y() / self.s
                alto, bajo = y - 12, y + 12
                baja = k < 0.5
                dibujar_marcas(p, x, alto + (bajo - alto) * k * 2 if baja else bajo,
                               baja, 0.0 if baja else k * 2 - 1, alto + 8, bajo)
            return
        if self.caricia not in ("mimo", "ronroneo"):
            return
        estado, f, lado = self._clave_dibujo
        partes = self.tacto.get(f"{estado}_{f:02d}_{'d' if lado > 0 else 'i'}", {})
        cab = partes.get("cabeza", [[0, 50 + 18 * lado, 30]])[0]
        p.translate(self.lado, 0)
        p.scale(self.s, self.s)
        p.translate(MARGEN_U + cab[1], MARGEN_U + cab[2] - SUBE_3D.get(estado, 0.0))
        for i in range(3):
            k = (t / 26 + i / 3) % 1
            alfa = int(235 * min(1, k * 6) * (1 - k))
            x, y = lado * (3 + 6 * i) + 1.5 * math.sin(6 * k + i) - 4 * lado, -11 - 12 * k
            if self.caricia == "mimo":
                r = 1.6 + 1.1 * min(1, k * 3)
                c = QPainterPath(QPointF(x, y + r * 1.5))
                c.cubicTo(x - r * 2.4, y - r * 0.2, x - r * 1.1, y - r * 1.9, x, y - r * 0.5)
                c.cubicTo(x + r * 1.1, y - r * 1.9, x + r * 2.4, y - r * 0.2, x, y + r * 1.5)
                p.setPen(_pluma(QColor(255, 255, 255, alfa // 2), 0.7))
                p.setBrush(QColor(232, 60, 92, alfa))
                p.drawPath(c)
            else:
                fuente = QFont("Sans Serif")
                fuente.setBold(True)
                fuente.setItalic(True)
                fuente.setPixelSize(6 + i)
                p.setFont(fuente)
                p.setPen(QColor(40, 40, 60, alfa))
                p.drawText(QPointF(x, y), "r")

    def pensar(self):
        if self.atender_caricia():
            return
        if self.cazar():
            return
        if self.persiguiendo:
            self.dejar_juegos()
            self.perseguir()
            return
        if (self.rutina_diaria() or self.atender_claude(urgente=True)
                or self.jugar_con_pelota() or self.atender_claude()
                or self.seguir_raton() or self.rascar_pantalla() or self.jugar_con_arbol()):
            return
        self.pensar_libre()

    def pensar_libre(self):
        if time.monotonic() >= self.proximo_cambio:
            self.cambiar_estado()
            if self.persiguiendo:
                return
        if self.estado == "caminar":
            if self.meta is not None:
                self.seguir_meta()
            elif self.andar():
                if not self.en_suelo() and random.random() < 0.3:
                    self.caer(self.dir * self.vel)       # se tira al vacío
                else:
                    self.dir = -self.dir
            elif (self.cfg.get("subir_a_ventanas", True)
                  and random.random() < self.PROB_SUBIR):
                self.intentar_subir()

    # -- cazar la lagartija --------------------------------------------------------
    def ve_lagartija(self):
        lag = self.lagartija
        if lag is None or not lag.disponible() or not self.isVisible():
            return False
        if self.buscar_suelo(self.x)[3] != lag.suelo[3]:     # está en otra pantalla
            return False
        if self.cazando:
            return True
        # dormido solo se entera si le pasa al lado
        vista = 130 if self.estado == "dormir" else self.VISTA_CAZA
        return (time.monotonic() >= self.descanso_caza
                and abs(lag.x - self.x) < vista * self.esc_base)

    def cazar(self):
        """Devuelve True mientras persigue a la lagartija."""
        if not self.ve_lagartija():
            if self.cazando:
                self.terminar_caza("sentarse", random.uniform(2, 4))
            return False
        if not self.cazando:
            self.cazando = True
            self.persiguiendo = False
            self.dejar_juegos()
            self.meta = None
            self.cancelar_rutina()               # ya volverá a comer luego
            if self.ACECHA and abs(self.lagartija.x - self.x) > 120 * self.esc_base:
                self.fin_acecho = time.monotonic() + random.uniform(0.9, 1.8)
        if not self.en_suelo():                  # baja de la ventana
            self.caer(self.dir * self.vel, atravesar=True)
            return True
        lag = self.lagartija
        dx = lag.x - self.x
        if time.monotonic() < self.fin_acecho and abs(dx) > 90 * self.esc_base:
            self.dir = _signo(dx)                # agachada, meneando la grupa
            self.estado = "acecho"
            return True
        if abs(dx) < 30 * self.esc_base and lag.atrapar(self):
            self.dir = lag.dir
            self.terminar_caza("jugar", random.uniform(2.5, 3.5))
            return True
        if abs(dx) > self.vel * 2.5:             # con margen: si no, tiembla
            self.dir = _signo(dx)
        if (50 < abs(dx) / self.esc_base < 120
                and random.random() < self.PROB_SALTO_CAZA):
            self.feliz = False
            self.saltar_a(lag.x, self.y, 22 * self.esc_base)
            return True
        if self.andar(corriendo=True):           # está pegada al borde: la acecha
            self.estado = "acecho"
        return True

    def terminar_caza(self, estado, segundos):
        self.cazando = False
        self.reposar(estado, segundos)

    def reposar(self, estado, segundos):
        """Se queda un rato en esa pose antes de decidir otra cosa."""
        self.cambiar_estado(estado)
        self.proximo_cambio = time.monotonic() + segundos

    # -- la pelota ---------------------------------------------------------------
    def quiere_pelota(self):
        b, ahora = self.pelota, time.monotonic()
        dormido = self.estado == "dormir"
        if b.lanzamiento != self.tiro_visto:     # la acaban de lanzar
            self.tiro_visto = b.lanzamiento
            return random.random() < (self.DESPERTAR_PELOTA if dormido
                                      else self.GUSTO_PELOTA)
        return (not dormido and ahora >= self.prox_pelota and b.quieta
                and self.en_suelo() and abs(b.x - self.x) < 900 * self.esc_base)

    def jugar_con_pelota(self):
        """Va a por la pelota, le da zarpazos o la trae en la boca.
        Devuelve True mientras juega con ella."""
        b, ahora = self.pelota, time.monotonic()
        if (b is None or not b.disponible(self) or not self.isVisible()
                or b.suelo()[3] != self.buscar_suelo(self.x)[3]):
            if self.juego_pelota is not None:
                self.terminar_pelota()
                return True
            return False
        if self.juego_pelota is None:
            if not self.quiere_pelota():
                return False
            self.dejar_juegos()
            self.meta = None
            self.juego_pelota = "ir"
            self.fin_pelota = ahora + random.uniform(9, 15)
        if ahora >= self.fin_pelota:
            self.terminar_pelota()
            return True
        if not self.en_suelo():                  # baja de la ventana
            self.caer(self.dir * self.vel, atravesar=True)
            return True
        if self.juego_pelota == "llevar":
            dx = b.origen - self.x
            if abs(dx) > self.vel * 2.5:
                self.dir = _signo(dx)
                if not self.andar(corriendo=abs(dx) > 200 * self.esc_base):
                    return True
            b.soltar()                           # ahí la tienes
            b.origen = None
            self.terminar_pelota()
            return True
        dx = b.x - self.x
        if abs(dx) > self.vel * 2.5:             # con margen: si no, tiembla
            self.dir = _signo(dx)
        if b.pulsada is not None:                # la tienes tú: no le quita ojo
            self.estado = "acecho"
            return True
        if self.tick < self.pausa_pelota:
            self.estado = "jugar"
            return True
        if abs(dx) > 36 * self.s:
            if self.andar(corriendo=True):       # pegada al borde
                self.estado = "acecho"
            return True
        if not b.al_alcance(self):               # espera a que baje
            self.estado = "acecho"
            return True
        if b.origen is not None and random.random() < self.TRAER_PELOTA:
            self.juego_pelota = "llevar"
            self.fin_pelota = ahora + 25
            b.coger(self)
            return True
        b.origen = None                          # prefiere jugar él
        b.golpear(self.dir, 1.0)
        self.estado = "jugar"
        self.pausa_pelota = self.tick + 8
        return True

    def terminar_pelota(self):
        self.juego_pelota = None
        self.prox_pelota = time.monotonic() + random.uniform(*self.CADA_PELOTA)
        self.reposar("sentarse", random.uniform(2, 4))

    # -- Claude Code ---------------------------------------------------------------
    def atender_claude(self, urgente=False):
        """Teclea mientras Claude trabaja, te avisa si espera una respuesta y salta
        cuando termina. Devuelve True mientras está en ello."""
        p, ahora = self.portatil, time.monotonic()
        aviso = p.aviso if p is not None and p.disponible(self) else None
        if aviso is None:
            if self.con_claude is None:
                return False
            self.terminar_claude()               # se acabó, o se han llevado el portátil
            return True
        if urgente != (aviso != "trabaja"):
            return False
        if p.numero != self.claude_visto:        # acaba de cambiar
            self.claude_visto = p.numero
            self.con_claude = None
            gusto = (self.DESPERTAR_CLAUDE if self.estado == "dormir"
                     else self.GUSTO_CLAUDE)[aviso]
            self.descanso_claude = 0.0 if random.random() < gusto else float("inf")
        if self.con_claude is None:
            if ahora < self.descanso_claude or not self.isVisible():
                return False
            self.dejar_juegos()
            self.meta = None
            if aviso == "termina":               # ¡listo!
                self.descanso_claude = float("inf")
                self.reposar("sentarse", random.uniform(2, 4))
                self.feliz = True
                self.saltar_a(self.x, self.y, 55 * self.s)
                return True
            self.con_claude = "ir"
            self.fin_claude = ahora + 25
        if ahora >= self.fin_claude:
            self.terminar_claude()
            return True
        if not self.en_suelo():                  # baja de la ventana
            self.caer(self.dir * self.vel, atravesar=True)
            return True
        x, mira = p.sitio(self, self.LADO_CLAUDE)
        if self.con_claude == "ir":
            if self.ir_a(x):
                self.con_claude = "teclear" if aviso == "trabaja" else "avisar"
                self.fin_claude = ahora + (random.uniform(15, 30)
                                           if aviso == "trabaja" else 6)
            return True
        if abs(self.x - x) > self.vel * 3:       # han movido el portátil
            self.con_claude, self.fin_claude = "ir", ahora + 25
            return True
        self.dir = mira
        if self.con_claude == "avisar":          # araña la pantalla mirándote
            self.estado = "rascar"
        else:                                    # teclea y a ratos se lo piensa
            self.estado = "jugar" if self.tick % 110 < 75 else "sentarse"
        return True

    def terminar_claude(self):
        self.con_claude = None
        self.descanso_claude = time.monotonic() + random.uniform(25, 50)
        self.reposar("sentarse", random.uniform(2, 4))

    # -- el puntero del ratón -------------------------------------------------------
    def raton_cerca(self, alcance):
        """¿El puntero anda por encima de mi suelo y a poca altura?"""
        r = self.raton
        return (r.x is not None and (self.cfg.get("raton") or {}).get("activo", True)
                and self.isVisible() and self.plataforma is not None
                and self.plataforma[0] <= r.x <= self.plataforma[1]
                and -10 * self.esc_base < self.y - r.y < 170 * self.esc_base
                and abs(r.x - self.x) < alcance * self.esc_base)

    def seguir_raton(self):
        """Persigue el puntero un ratito. Se queda a su lado, sin taparlo."""
        r, ahora = self.raton, time.monotonic()
        if not self.siguiendo:
            if (self.estado == "dormir" or ahora < self.descanso_raton
                    or r.quieto > 4 or r.rapidez < 3 * self.esc_base
                    or not self.raton_cerca(420) or ahora - self.roce_ultimo < 2
                    or random.random() >= self.GANAS_RATON):
                return False
            self.dejar_juegos()
            self.meta = None
            self.siguiendo = True
            self.fin_raton = ahora + random.uniform(4, 8)
        if ahora >= self.fin_raton or r.quieto > 40 or not self.raton_cerca(700):
            self.siguiendo = False
            self.descanso_raton = ahora + random.uniform(*self.DESCANSO_RATON)
            self.reposar("sentarse", random.uniform(2, 4))
            return True
        lado = 1 if self.x >= r.x else -1
        dx = r.x + lado * 62 * self.s - self.x
        if abs(dx) > max(self.vel * 2.5, 8 * self.s):
            self.dir = _signo(dx)
            if not self.andar(corriendo=abs(dx) > 50 * self.s):
                return True
        self.dir = -lado
        self.estado = "jugar" if self.y - r.y < 90 * self.s else "acecho"
        return True

    def mirar_raton(self):
        """Sentado o tumbado sigue el puntero con la mirada."""
        r, antes = self.raton, self.atento
        self.atento = None
        if (self.estado not in ("sentarse", "tumbarse") or self.en_aire
                or self.agarrado() or self.rutina or self.juego_arbol or self.con_claude
                or self.rascando or r.x is None or r.quieto > 45
                or not (self.cfg.get("raton") or {}).get("activo", True)):
            return
        dx, alto = r.x - self.x, self.y - 50 * self.s - r.y
        if math.hypot(dx, alto) > 520 * self.esc_base:
            return
        if (dx * self.dir < -45 * self.s         # se gira, pero no a cada rato
                and self.tick - self.ultimo_giro > 12):
            self.dir = -self.dir
            self.ultimo_giro = self.tick
        margen = 0.45 if antes == "arriba" else 0.6
        self.atento = "arriba" if alto > abs(dx) * margen else "frente"

    # -- comer, beber y arenero ------------------------------------------------------
    def rutina_diaria(self):
        """Come, bebe y al rato va al arenero. Devuelve True mientras está en ello.
        Pasos: ir_comida > comer > ir_agua > beber ... ir_arenero > cavar >
        necesidad > tapar."""
        ahora = time.monotonic()
        if self.rutina is None:
            # al acabar la siesta come antes de echarse otra
            if (not self.isVisible()
                    or self.estado == "dormir" and ahora < self.proximo_cambio):
                return False
            if (self.prox_arenero is not None and ahora >= self.prox_arenero
                    and self.arenero is not None and self.arenero.disponible(self)):
                self.empezar("ir_arenero", 90)
            elif (ahora >= self.prox_comida and self.comedero is not None
                    and self.comedero.disponible(self)
                    and self.comedero.queda("comida")):
                self.empezar("ir_comida", 90)
            else:
                return False
            self.dejar_juegos()
            self.meta = None
        paso = self.rutina
        mueble = (self.arenero if paso in ("ir_arenero", "cavar", "necesidad", "tapar")
                  else self.comedero)
        if (not mueble.disponible(self)
                or (paso.startswith("ir_") and ahora >= self.fin_rutina)):
            self.cancelar_rutina()               # no puede: lo intenta más tarde
            self.prox_comida = max(self.prox_comida, ahora + 45)
            if self.prox_arenero is not None:
                self.prox_arenero = ahora + 30
            self.reposar("sentarse", 2)
            return True
        if not self.en_suelo():
            self.caer(self.dir * self.vel, atravesar=True)
            return True

        if mueble is self.comedero:
            que = "comida" if paso in ("ir_comida", "comer") else "agua"
            comiendo = "comer" if que == "comida" else "beber"
            x, mira = mueble.sitio(self, que)
            if paso.startswith("ir_"):
                if self.ir_a(x, ocupado=self.otro_en(comiendo)):
                    self.dir = mira
                    self.empezar(comiendo, random.uniform(4, 7))
                return True
            if abs(self.x - x) > self.vel * 3:   # le han movido el plato
                self.empezar("ir_" + que, 90)
                return True
            self.dir, self.estado = mira, paso
            mueble.consumir(que, 0.0024 * self.s / self.esc_base)
            if ahora >= self.fin_rutina or not mueble.queda(que):
                if paso == "comer":
                    self.empezar("ir_agua", 90)
                else:
                    self.prox_comida = ahora + random.uniform(*mueble.cada)
                    self.prox_arenero = ahora + random.uniform(6, 18)
                    self.rutina = None
                    self.reposar("acicalarse", random.uniform(3, 5))   # se relame
            return True

        if paso == "ir_arenero":
            if self.ir_a(mueble.x, self.otro_en("cavar", "necesidad", "tapar")):
                self.empezar("cavar", 1.8)
                mueble.raise_()                  # la bandeja le tapa las patas
            return True
        if abs(self.x - mueble.x) > self.vel * 3:
            self.empezar("ir_arenero", 90)
            return True
        self.estado = "arenero" if paso == "necesidad" else "jugar"
        if paso != "necesidad" and self.tick % 6 == 0:
            mueble.salpicar(self.dir)
        if ahora >= self.fin_rutina:
            if paso == "cavar":
                self.empezar("necesidad", random.uniform(3, 4.5))
            elif paso == "necesidad":
                mueble.ensuciar()
                self.prox_arenero = None         # hecho, aunque no llegue a taparlo
                self.dir = -self.dir             # se da la vuelta para taparlo
                self.empezar("tapar", 2.2)
            else:
                self.prox_arenero = None
                self.cancelar_rutina()
                self.reposar("caminar", 4)       # y se va tan tranquilo
        return True

    def empezar(self, paso, segundos):
        self.rutina = paso
        self.fin_rutina = time.monotonic() + segundos

    def cancelar_rutina(self):
        if self.en_la_arena():
            self.raise_()
        self.rutina = None

    def en_la_arena(self):
        return self.rutina in ("cavar", "necesidad", "tapar")

    def otro_en(self, *pasos):
        o = self.companero()
        return o is not None and o.isVisible() and o.rutina in pasos

    def ir_a(self, x, ocupado=False):
        """Camina hasta x. Si el sitio está ocupado, espera sentado cerca."""
        dx = x - self.x
        if ocupado and abs(dx) < 130 * self.esc_base:
            self.estado = "sentarse"
            if abs(dx) > self.vel * 3:
                self.dir = _signo(dx)
            return False
        if abs(dx) <= self.vel * 2.5:
            self.x = x
            return True
        self.dir = _signo(dx)
        self.andar(corriendo=abs(dx) > 200 * self.esc_base)
        return False

    # -- arañar la pantalla cuando el otro gato está arriba ------------------------
    def companero(self):
        return self.seguidores[0] if self.seguidores else None

    def otro_arriba(self, alcance):
        """¿Está el otro gato subido a una ventana y yo debajo de ella?"""
        o = self.companero()
        if (o is None or o.plataforma is None or o.en_aire or o.agarrado()
                or o.en_suelo() or not o.isVisible() or not self.isVisible()):
            return False
        p = o.plataforma
        return (o.y < self.y - 60 * self.esc_base and p[0] <= self.x <= p[1]
                and abs(o.x - self.x) < alcance * self.esc_base)

    def rascar_pantalla(self):
        """Devuelve True mientras va hacia el otro gato o araña la pantalla."""
        ahora = time.monotonic()
        if not self.otro_arriba(450 if self.rascando is None else 650):
            if self.rascando is not None:
                self.terminar_rascar()
            return False
        if self.rascando is None:
            if ahora < self.descanso_rascar or self.estado == "dormir":
                return False
            self.juego_arbol = None
            self.rascando = "ir"
            self.fin_rascar = ahora + 12
        if ahora >= self.fin_rascar:
            self.terminar_rascar()
            return False
        if self.rascando == "ir":                # se coloca justo debajo
            dx = self.companero().x - self.x
            if abs(dx) > 45 * self.esc_base:
                self.dir = _signo(dx)
                if not self.andar():
                    return True
            self.rascando = "rascar"
            self.fin_rascar = ahora + random.uniform(4, 8)
        self.estado = "rascar"
        return True

    def terminar_rascar(self):
        self.rascando = None
        self.descanso_rascar = time.monotonic() + random.uniform(*self.DESCANSO_RASCAR)
        self.cambiar_estado("sentarse")

    # -- árbol de Navidad ------------------------------------------------------
    def cerca_del_arbol(self, factor=1.0):
        a = self.arbol
        return (a is not None and a.disponible() and self.isVisible()
                and self.en_suelo()
                and abs(self.y - a.y) < 2
                and abs(a.x - self.x) < (MEDIO_U * a.s + 65 * self.esc_base) * factor)

    def jugar_con_arbol(self):
        """Si pasa junto al árbol, juega con él. Nunca va a buscarlo de lejos.
        Devuelve True mientras el árbol lo tiene entretenido."""
        ahora = time.monotonic()
        if not self.cerca_del_arbol(1.0 if self.juego_arbol is None else 1.5):
            if self.juego_arbol is not None:
                self.terminar_arbol()
            return False
        a = self.arbol
        if self.juego_arbol is None:
            if ahora < self.descanso_arbol or self.estado == "dormir":
                return False
            self.juego_arbol = "ir"
            self.fin_arbol = ahora + 7
        if ahora >= self.fin_arbol:
            self.terminar_arbol()
            return False

        if self.juego_arbol == "ir":            # se coloca al lado de las ramas
            dist = MEDIO_U * a.s * 0.72 + 20 * self.s
            lado = 1 if self.x >= a.x else -1
            x1, x2 = self.plataforma[0] + 32 * self.s, self.plataforma[1] - 32 * self.s
            if not x1 <= a.x + lado * dist <= x2:
                lado = -lado
            dx = a.x + lado * dist - self.x
            if abs(dx) > self.vel * 1.5:
                self.dir = _signo(dx)
                self.andar()
                return True
            self.dir = -lado
            self.juego_arbol = random.choices(["zarpazos", "salto", "mirar"],
                                              self.GUSTO_ARBOL)[0]
            self.golpe_dado = False
            self.fin_arbol = ahora + random.uniform(3.5, 7)
            if self.juego_arbol == "salto":
                self.feliz = True
                self.saltar_a(self.x + self.dir * 6 * self.s, self.y, 62 * self.esc_base)
            return True

        self.dir = _signo(a.x - self.x)
        if self.juego_arbol == "zarpazos":
            self.estado = "jugar"
            if self.tick % 12 == 6:              # la pata llega a las ramas
                a.golpear(self.dir, 38 * self.s, self.s / self.esc_base)
        else:                                    # mira cómo se mueven las bolas
            self.estado = "sentarse"
        return True

    def terminar_arbol(self):
        self.juego_arbol = None
        self.descanso_arbol = time.monotonic() + random.uniform(*self.DESCANSO_ARBOL)
        self.cambiar_estado()

    def ordenar(self, estado):
        """Orden del menú: deja lo que hace y obedece."""
        self.cazando = False
        self.caricia = None
        self.descanso_caza = time.monotonic() + 20
        self.cancelar_rutina()
        self.dejar_juegos()
        self.descanso_rascar = time.monotonic() + 20
        self.descanso_arbol = self.descanso_raton = time.monotonic() + 20
        self.prox_pelota = max(self.prox_pelota, time.monotonic() + 20)
        self.cambiar_estado(estado)

    def perseguir(self):
        bebe = self.seguidores[0] if self.seguidores else None
        if (bebe is None or time.monotonic() > self.fin_persecucion
                or not self.misma_plataforma(bebe)):
            self.persiguiendo = False
            self.cambiar_estado("sentarse")
            return
        dx = bebe.x - self.x
        self.dir = _signo(dx)
        if abs(dx) < 40 * self.esc_base:           # ¡atrapado!
            self.persiguiendo = False
            self.cambiar_estado("jugar")
            self.proximo_cambio = time.monotonic() + random.uniform(2.5, 4)
            bebe.atrapado()
            return
        if self.andar(corriendo=True):
            self.persiguiendo = False
            self.cambiar_estado("sentarse")

    def reaccionar_juego(self, bebe):
        """El gatito se le ha abalanzado."""
        if (self.en_aire or self.arrastrando or self.persiguiendo or self.rutina
                or self.juego_pelota or self.siguiendo or self.con_claude):
            return
        ahora = time.monotonic()
        if self.estado == "dormir":
            if random.random() < 0.10:              # casi siempre sigue durmiendo
                self.cambiar_estado("sentarse")
            return
        r = random.random()
        if r < 0.08:
            self.saltito()                          # ¡susto!
        elif r < 0.45:
            self.dir = _signo(bebe.x - self.x)      # le devuelve los zarpazos
            self.cambiar_estado("jugar")
            self.proximo_cambio = ahora + random.uniform(2.5, 4.5)
        elif r < 0.55 and self.misma_plataforma(bebe):
            self.persiguiendo = True
            self.fin_persecucion = ahora + random.uniform(3, 5)

    def al_aterrizar(self):
        if self.feliz:
            self.feliz = False
            self.cambiar_estado("sentarse")

    def mover_en_aire(self):
        y0 = self.y
        self.vy = min(self.vy + self.g, 40 * self.esc_base)
        self.y += self.vy
        self.x += self.vx
        virt = QApplication.primaryScreen().virtualGeometry()
        self.x = min(max(self.x, virt.left() + 20), virt.right() - 20)
        if self.vy <= 0:
            return
        if self.juego_arbol == "salto" and not self.golpe_dado:
            self.golpe_dado = True               # en lo más alto, manotazo
            if self.arbol.disponible():
                self.arbol.golpear(self.dir, self.arbol.y - self.y + 40 * self.s,
                                   1.8 * self.s / self.esc_base)
        debajo = [p for p in self.plataformas
                  if p[0] <= self.x <= p[1] and y0 - 1 <= p[2] <= self.y
                  and p[3] != self.atravesar]
        if not debajo:
            if self.y > virt.bottom() + 300:
                debajo = [self.buscar_suelo(self.x)]
            else:
                return
        destino = min(debajo, key=lambda p: p[2])
        self.y, self.plataforma = destino[2], destino
        self.en_aire, self.vx, self.vy = False, 0.0, 0.0
        self.atravesar = None
        self.al_aterrizar()

    # -- dibujo ---------------------------------------------------------------
    def cuadro(self):
        """Fotograma intermedio: solo dibuja, no decide nada."""
        if not self.timer.isActive():            # oculta: no gasta nada
            self.timer_fluido.stop()
            self._mezcla = 1.0
            return
        ms = self.freno.ajustar()
        if ms != self.timer_fluido.interval():
            self.timer_fluido.setInterval(ms)
        self._mezcla = min(1.0, self.reloj.elapsed() / max(1, self.timer.interval()))
        forma = self.deformar()
        if max(abs(a - b) for a, b in zip(forma, self._forma)) > 0.0015:
            self._forma = forma
            self.update()
        elif self.caricia:                       # corazones y demás, siempre en marcha
            self.update()
        self.actualizar_dibujo()

    def entre(self, i, actual):
        """Valor intermedio entre el paso anterior y el actual."""
        antes = self._desde[i]
        if abs(actual - antes) > 60 * self.esc_base:     # la han cambiado de sitio
            return actual
        return antes + (actual - antes) * self._mezcla

    def deformar(self):
        """Respira, bota al andar y se aplasta al caer, como en los dibujos."""
        t = self.entre(3, self.tick)
        if self.estado == "rascar" and not self.en_aire:
            return 1.0, 1.0                      # las marcas del cristal no se mueven
        if self.agarrado():
            alto = 1 + 0.025 * math.sin(t * 0.35)
        elif self.en_aire:
            alto = 1 + min(0.05, abs(self.vy) / self.esc_base * 0.004)
        else:
            if self.estado == "caminar":
                fase = self.entre(2, self.fase_paso) / PASO_FRAMES
                alto = 1 + 0.018 * math.sin(4 * math.pi * fase)
            elif self.estado == "dormir":
                alto = 1 + 0.032 * math.sin(t * 0.10)
            else:
                alto = 1 + 0.014 * math.sin(t * 0.16)
            alto -= 0.13 * self._aplaste
            if self.caricia == "ronroneo":       # tiembla un poco
                alto += 0.012 * math.sin(t * 4.5)
        if not self.caricatura:                  # la realista, mucho más discreta
            alto = 1 + (alto - 1) * (0.0 if self.estado == "caminar" and not self._aplaste > 0.05 else 0.4)
        return 1 - (alto - 1) * 0.7, alto

    def frame_actual(self):
        if self.agarrado():
            f = (self.tick // 5) % 4
            return "frente", f + 8 if self.tick % 60 < 3 else f     # parpadea
        if self.en_aire:
            if self.feliz:
                return "saltar", 2
            return "saltar", 0 if self.vy < 0 else 1
        t = self.tick
        if self.estado == "caminar":
            return "caminar", int(self.fase_paso) % PASO_FRAMES
        if self.con_coletazo and not self.atento and self.estado in ("sentarse", "tumbarse", "dormir"):
            k = (t - self.prox_coletazo) // 3
            if k >= len(COLETAZO):               # a veces repite; dormida, casi nunca
                calma = 3 if self.estado == "dormir" else 1
                self.prox_coletazo = t + (8 if random.random() < 0.3 else random.randint(70, 260) * calma)
            elif k >= 0:
                return self.estado, COLETAZO[k]
        if self.estado == "dormir":
            return "dormir", (t // 10) % 4
        if self.estado == "acicalarse":
            return "acicalarse", (t // 5) % 2
        if self.estado == "mimo":
            return "mimo", (t // 2) % 16
        if self.estado == "ronroneo":
            return "ronroneo", (t // 3) % 12
        if self.estado == "enfado":
            return "enfado", t % 6
        if self.estado == "jugar":
            return "jugar", (t // 3) % 4
        if self.estado == "rascar":
            return "rascar", (t // self.RITMO_RASCAR) % 8
        if self.estado == "acecho":
            return "acecho", (t // 2) % 4
        if self.estado in ("comer", "beber"):
            return "comer", (t // 3) % 4 + (4 if self.estado == "beber" else 0)
        if self.estado == "arenero":
            return "arenero", (t // 2) % 2
        if self.atento:
            return self.estado, (18 if self.atento == "arriba" else 12) + (t // 7) % 4
        return self.estado, (t // 7) % 6

    def foto(self, estado, f, direccion):
        """Imagen 3D del fotograma, o None para dibujarlo. Los dos lados son
        imágenes distintas: las manchas de Morgana no se reflejan."""
        if (estado, direccion) not in self.zonas_3d and estado != "cola":
            return None
        lado = "d" if direccion > 0 or estado == "cola" else "i"
        img = QImage(os.path.join(self.dir_3d, f"{estado}_{f:02d}_{lado}.png"))
        if img.isNull():
            return None
        if estado == "cola" and direccion < 0:   # la cola sí se refleja: es igual por los dos lados
            img = img.mirrored(True, False)
        return img.convertToFormat(QImage.Format_ARGB32_Premultiplied)

    def pixmap(self, estado, f, direccion):
        clave = (estado, f, direccion)
        pm = self.cache.get(clave)
        if pm is None:
            extra = EXTRA_U.get(estado, 0.0)
            lado = self.lado if estado == "cola" else 0
            pm = QPixmap(int((self.w_px + 2 * lado) * self.dpr),
                         int((self.h_px + int(extra * self.s)) * self.dpr))
            pm.setDevicePixelRatio(self.dpr)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.save()
            foto = self.foto(estado, f, direccion)
            if foto is None:
                if direccion < 0:
                    p.translate(self.w_px, 0)
                    p.scale(-1, 1)
                p.scale(self.s, self.s)
                p.translate(MARGEN_U, MARGEN_U + extra)
                self.pal.espejo = direccion < 0
                dibujar_gato(p, self.pal, estado, f)
            else:
                p.scale(self.s, self.s)
                if estado == "rascar":
                    p.save()
                    p.translate(MARGEN_U, MARGEN_U + extra)
                    marcas_morgana(p, f / self.fino["rascar"])
                    p.restore()
                # reducir antes de pintar: Qt, al pintar, reduce con peor calidad
                alto = ALTO_U + extra
                q = self.s * self.dpr
                ancho = ANCHO_U + (2 * LADO_U if lado else 0)
                p.drawImage(QRectF(0, -SUBE_3D.get(estado, 0.0), ancho, alto),
                            foto.scaled(round(ancho * q), round(alto * q),
                                        Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            p.restore()
            if estado == "dormir":
                p.scale(self.s, self.s)
                # la gata 3D duerme más aplastada: las zetas, más abajo
                p.translate(MARGEN_U, MARGEN_U + (14 if foto is not None else 0))
                dibujar_zzz(p, f, direccion)
            p.end()
            self.cache[clave] = pm
        return pm

    def actualizar_dibujo(self):
        estado, f = self.frame_actual()
        lado = 1 if estado in ("frente", "rascar") else self.dir
        if (estado, lado) in self.zonas_3d:      # andar y arañar tienen más imágenes
            if estado == "caminar":
                f = int(self.entre(2, self.fase_paso) * self.fino[estado]) % (PASO_FRAMES * self.fino[estado])
            elif estado == "rascar":
                f = int(self.entre(3, self.tick) * self.fino[estado] / self.RITMO_RASCAR) % (8 * self.fino[estado])
            if estado == "caminar" and self.cola is not None:
                a, b = (p + (q - p) * self._mezcla
                        for p, q in zip(self._cola_desde, (self.cola.altura, self.cola.vaiven)))
                f_cola = self.cola.imagen(a, b)
                if f_cola != self._f_cola:
                    self._f_cola = f_cola
                    self.update()
        # al arrastrarla va pegada al ratón
        px = self.x if self.agarrado() else self.entre(0, self.x)
        py = self.y if self.agarrado() else self.entre(1, self.y)
        # dentro del arenero pisa la arena, no el suelo
        y = py - (6 * self.esc_base if self.en_la_arena() else 0)
        # de frente no se refleja: parche y manchas siempre en el mismo lado
        clave = (estado, f, lado)
        extra = EXTRA_U.get(estado, 0.0)
        if clave != self._clave_dibujo:
            self._clave_dibujo = clave
            propia = self.zonas_3d.get((estado, clave[2]))
            zx, zy, zw, zh = propia or ZONAS[estado]
            zx, zy = zx + MARGEN_U, zy + MARGEN_U + extra
            if propia and self.fluida:           # sitio para estirarse
                zx, zy, zw, zh = zx - 4, zy - 6, zw + 8, zh + 7
            if clave[2] < 0 and not propia:      # las de 3D ya son de su lado
                zx = ANCHO_U - zx - zw
            zona = (estado, clave[2])
            if zona != self._zona_actual:
                self._zona_actual = zona
                s = self.s
                alto = self.h_px + int(extra * s)
                if alto != self.height():
                    self._pos_actual = None
                    self.setGeometry(int(round(px - self.w_px / 2)) - self.lado,
                                     int(round(y - PIES_U * s)) - int(extra * s),
                                     self.w_px + 2 * self.lado, alto)
                self.setMask(QRegion(QRect(int(zx * s) + self.lado, int(zy * s),
                                           int(zw * s), int(zh * s))))
            self.update()
        pos = (int(round(px - self.w_px / 2)) - self.lado,
               int(round(y - PIES_U * self.s)) - int(extra * self.s))
        if pos != self._pos_actual:
            self._pos_actual = pos
            self.move(*pos)

    def paintEvent(self, _):
        if self._clave_dibujo:
            p = QPainter(self)
            ancho, alto = self._forma
            if self._mezcla < 1.0 or self._forma != (1.0, 1.0):     # desde los pies
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                cx = self.w_px / 2 + self.lado
                cy = (PIES_U + EXTRA_U.get(self._clave_dibujo[0], 0.0)) * self.s
                p.translate(cx, cy)
                p.scale(ancho, alto)
                p.translate(-cx, -cy)
            estado, f, lado = self._clave_dibujo
            if estado == "caminar" and self.cola is not None and (estado, lado) in self.zonas_3d:
                p.drawPixmap(0, 0, self.pixmap("cola", self._f_cola, lado))     # detrás del cuerpo
            p.drawPixmap(self.lado, 0, self.pixmap(estado, f, lado))
            if self.caricia:
                p.resetTransform()
                p.setRenderHint(QPainter.Antialiasing)
                self.dibujar_caricia(p)

    # -- ratón ------------------------------------------------------------------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.zona_pulsada = (self.zona_tocada(ev.x(), ev.y())
                                 if self.con_caricias() else None)
            self.pulsado = ev.globalPos()
            self.actualizar_dibujo()             # se gira a mirarte al instante
        elif ev.button() == Qt.RightButton:
            self.menu(ev.globalPos())

    def mouseMoveEvent(self, ev):
        if ev.buttons() == Qt.NoButton:
            self.rozar(ev.x(), ev.y(), ev.globalX(), ev.globalY())
            return
        if self.pulsado is None or not (ev.buttons() & Qt.LeftButton):
            return
        if not self.arrastrando and (ev.globalPos() - self.pulsado).manhattanLength() > 8:
            self.arrastrando = True
            self.caricia = None
            self.en_aire = False
            self.plataforma = None
            self.persiguiendo = False
            self.cancelar_rutina()
            self.dejar_juegos()
            self.descanso_rascar = 0.0
            if self.companero() is not None:     # te lo llevas: el otro reacciona
                self.companero().descanso_rascar = 0.0
        if self.arrastrando:
            self.x = ev.globalPos().x()
            self.y = ev.globalPos().y() + 45 * self.s
            self.actualizar_dibujo()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        if self.arrastrando:
            self.arrastrando = False
            self.caer()
        elif self.pulsado is not None:
            if self.zona_pulsada:
                self.tocar(self.zona_pulsada)
            elif self.caricia is None and time.monotonic() >= self.molesta_hasta:
                self.saltar_contento()
        self.pulsado = None

    def saltar_contento(self):
        if self.en_aire:
            return
        self.feliz = True
        self.saltar_a(self.x, self.y, 65 * self.s)
        if self.sonido:
            QProcess.startDetached(self.sonido[0], self.sonido[1])

    def menu(self, pos):
        m = QMenu()
        m.addAction("Caminar", lambda: self.ordenar("caminar"))
        m.addAction("Sentarse", lambda: self.ordenar("sentarse"))
        m.addAction("Dormir", lambda: self.ordenar("dormir"))
        if self.texto is not None:
            m.addAction("Mostrar/ocultar texto",
                        lambda: self.texto.setVisible(not self.texto.isVisible()))
        if self.arbol is not None:
            m.addAction("Mostrar/ocultar árbol",
                        lambda: alternar_arbol(self.arbol))
        m.addSeparator()
        m.addAction("Salir", QApplication.quit)
        m.exec_(pos)


class Gatito(Gato):
    """Gatito bebé que juega con su mamá: la sigue, la acecha, se le abalanza,
    le da zarpazos, corretea y duerme acurrucado a su lado."""
    ESTADOS = ["caminar", "sentarse", "tumbarse", "acicalarse", "jugar"]
    # Inquieto: cambia de idea enseguida y casi no para
    PESOS = [34, 8, 5, 7, 46]
    SIESTA = (8, 15)
    DESCANSO_ARBOL = (6, 14)
    GUSTO_ARBOL = [50, 42, 8]
    DESCANSO_RASCAR = (5, 12)
    RITMO_RASCAR = 2
    GANAS_SUBIR, GANAS_BAJAR = 0.35, 0.4
    PROB_SUBIR = 0.020
    VISTA_CAZA = 1400
    ACECHA = False
    PROB_SALTO_CAZA = 0.10
    GUSTO_PELOTA, DESPERTAR_PELOTA = 0.95, 0.8
    CADA_PELOTA = (50, 120)
    TRAER_PELOTA = 0.75
    GANAS_RATON = 0.08
    DESCANSO_RATON = (20, 50)
    LADO_CLAUDE = -1
    GUSTO_CLAUDE = {"trabaja": 1.0, "espera": 1.0, "termina": 1.0}
    DESPERTAR_CLAUDE = {"trabaja": 0.5, "espera": 1.0, "termina": 0.0}

    def __init__(self, cfg, mama):
        super().__init__(cfg, lector=mama.lector, titulo="gato-escritorio-gatito")
        self.raton = mama.raton
        self.mama = mama
        self.modo = "libre"
        self.plan = None
        self.fin_modo = 0.0

    def arrancar(self):
        self.show()
        self.lector.ignorar.add(int(self.winId()))
        QTimer.singleShot(400, lambda: fijar_siempre_encima(self))
        m = self.mama
        self.plataformas = m.plataformas
        self.plataforma = m.plataforma or self.buscar_suelo(m.x)
        x1, x2 = self.plataforma[0] + 40, self.plataforma[1] - 40
        self.x = min(max(m.x + random.choice((-1, 1)) * 140 * self.esc_base, x1), x2)
        self.y = self.plataforma[2]
        self.decidir()

    def companero(self):
        return self.mama

    def terminar_rascar(self):
        super().terminar_rascar()
        self.decidir()

    def terminar_arbol(self):
        super().terminar_arbol()
        self.decidir()

    def ordenar(self, estado):
        super().ordenar(estado)
        self.modo, self.fin_modo = "quieto", self.proximo_cambio
        if estado == "caminar":
            self.modo = "libre"

    # -- decisiones -----------------------------------------------------------
    def decidir(self):
        m, ahora = self.mama, time.monotonic()
        if m.estado == "dormir" and not m.en_aire and random.random() < 0.10:
            self.plan = "dormir_junto"
        else:
            self.plan = random.choices(
                ["abalanzarse", "jugar", "corretear", "libre"], [34, 14, 34, 18])[0]
        if self.plan == "corretear":
            self.modo = "corretear"
            self.dir = random.choice((-1, 1))
            self.fin_modo = ahora + random.uniform(2, 4)
        elif self.plan == "libre":
            self.modo = "libre"
            self.cambiar_estado()
            self.fin_modo = ahora + random.uniform(3, 6)
            if self.meta is not None:            # que le dé tiempo a llegar
                self.fin_modo = max(self.fin_modo, self.proximo_cambio)
        else:
            self.modo = "acercarse"
            self.fin_modo = ahora + 14

    def reposar(self, estado, segundos):
        super().reposar(estado, segundos)
        self.modo = "libre" if estado == "caminar" else "quieto"
        self.fin_modo = self.proximo_cambio

    def atrapado(self):
        """Mamá lo alcanzó: se tumba panza arriba a jugar."""
        self.modo = "quieto"
        self.estado = "tumbarse"
        self.dir = _signo(self.mama.x - self.x)
        self.fin_modo = time.monotonic() + random.uniform(2.5, 4)

    def al_aterrizar(self):
        if self.modo == "saltando":            # cayó junto a mamá tras abalanzarse
            self.feliz = False
            self.mama.reaccionar_juego(self)
            self.modo = "quieto"
            self.estado = "jugar"
            self.dir = _signo(self.mama.x - self.x)
            self.fin_modo = time.monotonic() + random.uniform(2, 4)
            return
        self.feliz = False

    # -- cada fotograma ----------------------------------------------------------
    def paso(self):
        self.tick += 1
        if self.agarrado():
            pass
        elif self.en_aire:
            self.mover_en_aire()
        elif self.plataforma:
            self.pensar()
        self.mirar_raton()
        self.actualizar_dibujo()

    def pensar(self):
        m, ahora = self.mama, time.monotonic()
        if self.atender_caricia():
            return
        if self.cazar():
            return
        if m.persiguiendo and self.misma_plataforma(m):   # ¡huye!
            self.dejar_juegos()
            self.dir = _signo(self.x - m.x)
            if self.andar(corriendo=True):
                self.dir = -self.dir
            return
        if ((self.rutina or self.modo in ("libre", "corretear", "acercarse", "quieto"))
                and self.rutina_diaria()):
            return
        if ((self.juego_pelota or self.con_claude
                or self.modo in ("libre", "corretear", "acercarse", "quieto",
                                 "dormir_junto"))
                and (self.atender_claude(urgente=True) or self.jugar_con_pelota()
                     or self.atender_claude())):
            return
        if ((self.siguiendo or self.modo in ("libre", "corretear", "quieto"))
                and self.seguir_raton()):
            return
        if (self.modo in ("libre", "corretear", "acercarse", "quieto")
                and self.rascar_pantalla()):
            return
        if (self.modo in ("libre", "corretear", "acercarse")
                and self.jugar_con_arbol()):
            return
        if ahora >= self.fin_modo and self.modo != "saltando":
            if self.modo == "acecho":
                self.abalanzarse()
                return
            self.decidir()

        if self.modo == "acercarse":
            self.acercarse()
        elif self.modo == "corretear":
            if self.andar(corriendo=True):
                self.dir = -self.dir
            elif random.random() < 0.05:
                self.saltito(feliz=False)
        elif self.modo == "acecho":
            self.dir = _signo(m.x - self.x)
            self.estado = "acecho"
            if not self.misma_plataforma(m):
                self.modo = "libre"
        elif self.modo == "dormir_junto":
            if m.estado != "dormir" or not self.misma_plataforma(m):
                self.fin_modo = min(self.fin_modo, ahora + random.uniform(0.5, 2))
                self.modo = "quieto"
        elif self.modo == "libre":
            self.pensar_libre()
        # "quieto": mantiene la pose hasta fin_modo

    def acercarse(self):
        m, ahora = self.mama, time.monotonic()
        if m.en_aire or m.arrastrando or m.plataforma is None:
            self.estado = "sentarse"
            return
        if self.misma_plataforma(m):
            lado = 1 if self.x >= m.x else -1
            dist = 62 * self.esc_base
            if self.plan == "dormir_junto":      # pegado a la espalda de mamá
                lado, dist = -m.dir, 50 * self.esc_base
            x1, x2 = self.plataforma[0] + 25 * self.s, self.plataforma[1] - 25 * self.s
            objetivo = m.x + lado * dist
            if not x1 <= objetivo <= x2:
                objetivo = m.x - lado * dist
            dx = objetivo - self.x
            if abs(dx) <= self.vel * 2.5:
                self.llegar()
                return
            self.dir = _signo(dx)
            if self.andar(corriendo=abs(dx) > 150 * self.esc_base):
                self.llegar()
        elif m.y < self.y - 15 * self.s:                 # mamá está más arriba
            p = m.plataforma
            if (p[0] + 15 * self.s < self.x < p[1] - 15 * self.s
                    and self.alcanzable(p)):
                self.saltar_a(min(max(m.x, p[0] + 30), p[1] - 30), p[2],
                              22 * self.esc_base)
                return
            objetivo = min(max(m.x, p[0] + 40 * self.s), p[1] - 40 * self.s)
            if abs(objetivo - self.x) <= max(30 * self.s, self.vel * 2.5):
                # ya está debajo y no llega de un salto: se sienta a mirarla
                # (antes daba media vuelta en cada fotograma y parecía temblar)
                self.modo, self.fin_modo = "quieto", ahora + random.uniform(2, 4)
                self.estado = "sentarse"
                return
            self.dir = _signo(objetivo - self.x)
            if self.andar(corriendo=True):
                self.modo, self.fin_modo = "quieto", ahora + 2
                self.estado = "sentarse"                 # no llega: se sienta a mirar
        else:                                            # mamá está más abajo
            dx = m.x - self.x
            self.dir = _signo(dx)
            if abs(dx) < 25 * self.s and not self.en_suelo():
                self.caer(0.0, atravesar=True)           # se deja caer
                return
            if self.andar(corriendo=True):
                if self.en_suelo():
                    self.modo, self.fin_modo = "quieto", ahora + 2
                    self.estado = "sentarse"
                else:
                    self.caer(self.dir * self.vel * 1.5)

    def llegar(self):
        m, ahora = self.mama, time.monotonic()
        self.dir = _signo(m.x - self.x)
        if self.plan == "abalanzarse":
            self.modo, self.estado = "acecho", "acecho"   # se agazapa y menea el trasero
            self.fin_modo = ahora + random.uniform(1.2, 2.4)
        elif self.plan == "dormir_junto":
            self.modo, self.estado = "dormir_junto", "dormir"
            self.dir = m.dir
            self.fin_modo = ahora + random.uniform(*self.SIESTA)
        else:
            self.modo, self.estado = "quieto", "jugar"
            self.fin_modo = ahora + random.uniform(3, 6)

    def abalanzarse(self):
        m = self.mama
        if not self.misma_plataforma(m) or m.en_aire:
            self.decidir()
            return
        self.modo = "saltando"
        self.feliz = True
        destino = m.x - _signo(m.x - self.x) * 22 * self.esc_base
        self.saltar_a(destino, self.y, 40 * self.esc_base)


def alternar_arbol(arbol):
    """Muestra u oculta el árbol, el comedero o el arenero."""
    arbol.mostrar(not arbol.isVisible())
    if arbol.isVisible():
        QTimer.singleShot(300, lambda: fijar_siempre_encima(arbol))
        QTimer.singleShot(900, getattr(arbol, "traer_gatos", None)
                          or arbol.ordenar_capas)


# ---------------------------------------------------------------------------
# Botón "Mis mascotas": si el programa ya está abierto, abre este menú
# ---------------------------------------------------------------------------
CANAL = f"gato-escritorio-{os.getuid()}"


def avisar_al_abierto():
    """True si ya había un programa abierto (y le pide que muestre el menú)."""
    s = QLocalSocket()
    s.connectToServer(CANAL)
    if not s.waitForConnected(400):
        return False
    s.write(b"menu")
    s.waitForBytesWritten(400)
    s.disconnectFromServer()
    return True


class Mando:
    """Escucha al botón y muestra el menú de las mascotas junto al ratón."""

    def __init__(self, gatos, arbol):
        self.gatos, self.arbol, self.abierto = gatos, arbol, False
        QLocalServer.removeServer(CANAL)         # restos de un cierre brusco
        self.servidor = QLocalServer()
        self.servidor.setSocketOptions(QLocalServer.UserAccessOption)
        self.servidor.newConnection.connect(self.llamada)
        if not self.servidor.listen(CANAL):
            print("[gato] el botón no podrá abrir el menú: "
                  + self.servidor.errorString(), file=sys.stderr)

    def llamada(self):
        while self.servidor.hasPendingConnections():
            self.servidor.nextPendingConnection().deleteLater()
        QTimer.singleShot(150, self.menu)

    def ver_gatos(self, visible):
        for g in self.gatos:
            g.setVisible(visible)
            if visible:
                QTimer.singleShot(300, lambda g=g: fijar_siempre_encima(g))
        lag = self.gatos[0].lagartija
        if lag is not None and not visible:
            lag.irse()
        if self.gatos[0].pelota is not None:
            self.gatos[0].pelota.con_gatos(visible)
        if self.gatos[0].portatil is not None and not visible:
            self.gatos[0].portatil.poner(None)
        # Ocultos no gastan nada: se paran el movimiento y la lectura de ventanas
        # (el primer gato lleva los temporizadores de todos)
        for t in (self.gatos[0].timer, self.gatos[0].timer_ventanas):
            if not visible:
                t.stop()
            elif not t.isActive():
                t.start()

    def llamar(self, pos):
        """Los gatos caen junto al ratón."""
        self.ver_gatos(True)
        for i, g in enumerate(self.gatos):
            g.ordenar("sentarse")
            g.descanso_arbol = 0.0
            g.persiguiendo = False
            g.x, g.y = float(pos.x() + i * 110 * g.esc_base), float(pos.y())
            g.caer()

    def todos(self, estado):
        self.ver_gatos(True)
        for g in self.gatos:
            g.ordenar(estado)

    def dar_de_comer(self):
        self.ver_gatos(True)
        comedero = self.gatos[0].comedero
        if not comedero.isVisible():
            alternar_arbol(comedero)
        comedero.accion()
        for g in self.gatos:
            g.prox_comida = 0.0
            if g.estado == "dormir":
                g.ordenar("sentarse")

    def soltar_lagartija(self, lag):
        self.ver_gatos(True)
        for g in self.gatos:
            g.descanso_caza = 0.0
        soltar(lag)

    def lanzar_pelota(self, pos):
        self.ver_gatos(True)
        self.gatos[0].pelota.lanzar_desde(pos)

    def alternar_raton(self):
        """Los gatos hacen caso del puntero, o no. Se recuerda en config.json."""
        valor = not (self.gatos[0].cfg.get("raton") or {}).get("activo", True)
        for g in self.gatos:
            g.cfg["raton"] = {"activo": valor}
        try:
            with open(RUTA_CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["raton"] = {"activo": valor}
            with open(RUTA_CONFIG, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except (OSError, ValueError) as e:
            print(f"[gato] no pude guardar los ajustes: {e}", file=sys.stderr)

    def menu(self):
        if self.abierto:
            return
        self.abierto = True
        pos = QCursor.pos()
        visibles = self.gatos[0].isVisible()
        m = QMenu()
        m.addAction("Llamar a los gatos aquí", lambda: self.llamar(pos))
        m.addAction("A pasear", lambda: self.todos("caminar"))
        m.addAction("A dormir", lambda: self.todos("dormir"))
        lag = self.gatos[0].lagartija
        if lag is not None:
            m.addAction("Soltar la lagartija", lambda: self.soltar_lagartija(lag))
        pelota = self.gatos[0].pelota
        if pelota is not None:
            m.addAction("Lanzar la pelota", lambda: self.lanzar_pelota(pos))
        if self.gatos[0].comedero is not None:
            m.addAction("Darles de comer", self.dar_de_comer)
        m.addSeparator()
        m.addAction("Ocultar gatos" if visibles else "Mostrar gatos",
                    lambda: self.ver_gatos(not visibles))
        m.addAction("Ocultar árbol" if self.arbol.isVisible() else "Mostrar árbol",
                    lambda: alternar_arbol(self.arbol))
        for mueble in (self.gatos[0].comedero, self.gatos[0].arenero):
            if mueble is not None:
                m.addAction(("Ocultar " if mueble.isVisible() else "Mostrar ")
                            + mueble.CLAVE, lambda mu=mueble: alternar_arbol(mu))
        if pelota is not None:
            m.addAction("Ocultar pelota" if pelota.activa else "Mostrar pelota",
                        lambda: pelota.mostrar(not pelota.activa))
        portatil = self.gatos[0].portatil
        if portatil is not None:
            m.addAction("No reaccionar a Claude Code" if portatil.activo
                        else "Reaccionar a Claude Code",
                        lambda: portatil.mostrar(not portatil.activo))
        sigue = (self.gatos[0].cfg.get("raton") or {}).get("activo", True)
        m.addAction("No seguir el ratón" if sigue else "Seguir el ratón",
                    self.alternar_raton)
        m.addSeparator()
        m.addAction("Cerrar mascotas", QApplication.quit)
        m.exec_(pos)
        self.abierto = False


def main():
    cfg = cargar_config()
    app = QApplication(sys.argv)
    app.setApplicationName("gato-escritorio")
    app.setQuitOnLastWindowClosed(False)
    if avisar_al_abierto():                      # no duplicar los gatos
        return

    avisos = []
    if ES_WAYLAND:
        avisos.append(
            "Tu sesión es Wayland. wmctrl/xdotool no ven las ventanas nativas de "
            "Wayland, así que el gato solo podrá caminar sobre la barra de tareas "
            "(y quizá no quede siempre encima).\n\nPara la experiencia completa "
            "inicia sesión en X11 (rueda dentada en la pantalla de acceso) o usa "
            "una extensión de GNOME que exponga las ventanas.")
    if not shutil.which("wmctrl"):
        avisos.append("No encuentro wmctrl: el gato solo caminará sobre la barra "
                      "de tareas.\nInstálalo con: sudo apt install wmctrl xdotool")
    elif not shutil.which("xdotool"):
        print("[gato] xdotool no instalado: no se distinguirán las ventanas "
              "minimizadas (sudo apt install xdotool)", file=sys.stderr)
    for aviso in avisos:
        print("[gato] " + aviso.replace("\n", " "), file=sys.stderr)
        QMessageBox.warning(None, "Gato de escritorio", aviso)

    texto = None
    if cfg.get("mostrar_texto") and str(cfg.get("texto", "")).strip():
        texto = TextoSuperpuesto(cfg)
        texto.show()
        QTimer.singleShot(400, lambda: fijar_siempre_encima(texto))

    gato = Gato(cfg, texto)
    gato.arrancar()

    opciones = cfg.get("gatito") or {}
    if opciones.get("activo", True):
        cfg_bebe = dict(cfg)
        cfg_bebe.update(CONFIG_GATITO)
        cfg_bebe.update(opciones)
        cfg_bebe["bebe"] = True
        gatito = Gatito(cfg_bebe, gato)
        gato.seguidores.append(gatito)
        gatito.arrancar()

    # El árbol se crea siempre (aunque esté oculto) para poder mostrarlo del menú
    cfg_arbol = dict(CONFIG_POR_DEFECTO["arbol"])
    cfg_arbol.update(cfg.get("arbol") or {})
    arbol = Arbol(cfg_arbol, gato.esc_base, RUTA_CONFIG, FLAGS_BASE)
    gato.lector.ignorar.add(int(arbol.winId()))
    arbol.gatos = [gato] + gato.seguidores
    for g in arbol.gatos:
        g.arbol = arbol
    if cfg_arbol.get("activo", True):
        arbol.show()
        arbol.traer_gatos()
    QTimer.singleShot(400, lambda: fijar_siempre_encima(arbol))
    QTimer.singleShot(1200, arbol.traer_gatos)

    for clase in (Comedero, Arenero):
        datos = dict(CONFIG_POR_DEFECTO[clase.CLAVE])
        datos.update(cfg.get(clase.CLAVE) or {})
        mueble = clase(datos, gato.esc_base, RUTA_CONFIG, FLAGS_BASE)
        mueble.gatos = arbol.gatos
        if clase is Comedero:
            lo = max(30.0, float(datos["cada_min_s"]))
            mueble.cada = (lo, max(lo, float(datos["cada_max_s"])))
        gato.lector.ignorar.add(int(mueble.winId()))
        for g in arbol.gatos:
            setattr(g, clase.CLAVE, mueble)
        if datos.get("activo", True):
            mueble.show()
        QTimer.singleShot(400, lambda m=mueble: fijar_siempre_encima(m))
        QTimer.singleShot(1300, mueble.ordenar_capas)

    cfg_lag = dict(CONFIG_POR_DEFECTO["lagartija"])
    cfg_lag.update(cfg.get("lagartija") or {})
    lagartija = Lagartija(cfg_lag, arbol.gatos, FLAGS_BASE,
                          lambda w: QTimer.singleShot(
                              100, lambda: fijar_siempre_encima(w)))
    gato.lector.ignorar.add(int(lagartija.winId()))
    for g in arbol.gatos:
        g.lagartija = lagartija
    cfg_pelota = dict(CONFIG_POR_DEFECTO["pelota"])
    cfg_pelota.update(cfg.get("pelota") or {})
    pelota = Pelota(cfg_pelota, arbol.gatos, FLAGS_BASE, RUTA_CONFIG)
    gato.lector.ignorar.add(int(pelota.winId()))
    for g in arbol.gatos:
        g.pelota = pelota
    pelota.con_gatos(True)
    QTimer.singleShot(400, lambda: fijar_siempre_encima(pelota))

    cfg_portatil = dict(CONFIG_POR_DEFECTO["portatil"])
    cfg_portatil.update(cfg.get("portatil") or {})
    portatil = Portatil(cfg_portatil, gato.esc_base, RUTA_CONFIG, FLAGS_BASE,
                        carpeta_avisos(), lagartija.al_mostrar)
    portatil.gatos = arbol.gatos
    gato.lector.ignorar.add(int(portatil.winId()))
    for g in arbol.gatos:
        g.portatil = portatil
    app.aboutToQuit.connect(portatil.cerrar)

    app.mando = Mando(arbol.gatos, arbol)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
