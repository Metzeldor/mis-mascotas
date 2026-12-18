#!/usr/bin/env python3
"""Pruebas de comportamiento. No necesitan pantalla ni tocan tu configuración."""
import os
import random
import sys
import tempfile
import unittest
from collections import Counter

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt, qInstallMessageHandler
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtWidgets import QApplication

qInstallMessageHandler(lambda *a: None)      # avisos del modo sin pantalla
import main as M

APP = QApplication([])
PANTALLA = APP.primaryScreen().geometry()
TEMPORAL = tempfile.TemporaryDirectory()


class Reloj:
    t = 1000.0

    @staticmethod
    def monotonic():
        return Reloj.t


class LectorFalso:
    def __init__(self, ventanas):
        self.ventanas, self.ignorar = ventanas, set()

    def leer(self, *_):
        return self.ventanas


M.time = Reloj


def ventana(altura):
    """Ventana cuya barra de título está a esa fracción de pantalla del suelo."""
    return (150, 650, PANTALLA.height() * (1 - altura), 77, 150)


class Caso(unittest.TestCase):
    def mundo(self, semilla, ventanas=(), arbol=False):
        random.seed(semilla)
        cfg = M.cargar_config()
        cfg["sonido"] = False
        gata = M.Gato(cfg, lector=LectorFalso(list(ventanas)))
        gata.arrancar()
        gata.timer.stop()
        gata.timer_ventanas.stop()
        cfg2 = {**cfg, **M.CONFIG_GATITO, **(cfg.get("gatito") or {}), "bebe": True}
        gatito = M.Gatito(cfg2, gata)
        gata.seguidores.append(gatito)
        gatito.arrancar()
        a = None
        if arbol:
            a = M.Arbol({"posicion": 0.85}, gata.esc_base,
                        os.path.join(TEMPORAL.name, "nada.json"), M.FLAGS_BASE)
            a.show()
            a.timer.stop()
            a.gatos = [gata, gatito]
            gata.arbol = gatito.arbol = a
        for w in (gata, gatito, a):
            if w is not None:
                self.addCleanup(w.hide)
        return gata, gatito, a

    def pasar(self, gata, n):
        for i in range(n):
            Reloj.t += 0.06
            gata.paso()
            if i % 9 == 0:
                gata.refrescar_ventanas()
            yield i

    def colocar(self, gato, x, arriba):
        gato.plataforma = (next(p for p in gato.plataformas if p[3] == 77)
                           if arriba else gato.buscar_suelo(x))
        gato.x, gato.y, gato.en_aire = x, gato.plataforma[2], False
        gato.estado = "sentarse"

    def test_personalidades(self):
        c = Counter()
        for s in range(4):
            gata, gatito, _ = self.mundo(s)
            for _ in self.pasar(gata, 15000):
                c["gata", gata.estado] += 1
                c["gatito", gatito.estado] += 1
        self.assertGreater(c["gata", "dormir"], 2 * c["gatito", "dormir"])
        self.assertGreater(c["gatito", "jugar"], 2 * c["gata", "jugar"])
        self.assertGreater(gatito.vel, 1.5 * gata.vel)

    def test_arbol_solo_de_cerca(self):
        golpes = 0
        for s in range(4):
            gata, gatito, a = self.mundo(s, arbol=True)
            for _ in self.pasar(gata, 12000):
                if a.golpes > golpes:
                    cerca = min(abs(g.x - a.x) for g in (gata, gatito))
                    self.assertLess(cerca, 190 * gata.esc_base)
                golpes = a.golpes
            self.assertGreater(a.golpes, 0)
            golpes = 0

    def test_limite_de_salto(self):
        for altura, suben in ((0.33, True), (0.39, True), (0.41, False), (0.7, False)):
            arriba = 0
            for s in range(3):
                gata, gatito, _ = self.mundo(s, [ventana(altura)])
                for _ in self.pasar(gata, 12000):
                    arriba += any(g.plataforma is not None and not g.en_suelo()
                                  for g in (gata, gatito))
            self.assertEqual(arriba > 0, suben, f"ventana al {altura:.0%}")

    def test_arana_si_el_otro_esta_arriba(self):
        for sube_gata in (True, False):
            for s in range(8):
                gata, gatito, _ = self.mundo(s, [ventana(0.6)])
                arriba, abajo = (gata, gatito) if sube_gata else (gatito, gata)
                arriba.pensar = lambda: None
                self.colocar(arriba, 400, True)
                self.colocar(abajo, 300, False)
                if abajo is gatito:
                    gatito.modo, gatito.fin_modo = "libre", Reloj.t + 2
                visto = any([abajo.estado == "rascar" for _ in self.pasar(gata, 400)])
                self.assertTrue(visto)

    def test_no_arana_si_los_dos_estan_en_el_suelo(self):
        gata, gatito, _ = self.mundo(1)
        for _ in self.pasar(gata, 8000):
            self.assertNotIn("rascar", (gata.estado, gatito.estado))

    def test_no_tiembla_bajo_la_gata(self):
        for s in range(8):
            gata, gatito, _ = self.mundo(s, [ventana(0.7)])
            gata.pensar = lambda: None
            self.colocar(gata, 400, True)
            self.colocar(gatito, 300, False)
            giros, antes = 0, gatito.dir
            for _ in self.pasar(gata, 1500):
                giros += gatito.dir != antes
                antes = gatito.dir
            self.assertLess(giros, 60)

    def test_agarrar_mira_de_frente(self):
        def raton(g, tipo, x, y, boton, botones):
            QApplication.sendEvent(g, QMouseEvent(tipo, QPointF(50, 50), QPointF(x, y),
                                                  boton, botones, Qt.NoModifier))
        for g in self.mundo(1)[:2]:
            self.colocar(g, 300, False)
            raton(g, QEvent.MouseButtonPress, 300, 300, Qt.LeftButton, Qt.LeftButton)
            self.assertEqual(g._clave_dibujo[0], "frente")
            raton(g, QEvent.MouseMove, 340, 200, Qt.NoButton, Qt.LeftButton)
            self.assertTrue(g.arrastrando)
            raton(g, QEvent.MouseButtonRelease, 340, 200, Qt.LeftButton, Qt.NoButton)
            self.assertTrue(g.en_aire)
            self.assertFalse(g.agarrado())

    def test_ocultos_no_gastan(self):
        M.CANAL = f"prueba-mascotas-{os.getpid()}"
        M.fijar_siempre_encima = lambda w: None
        gata, gatito, a = self.mundo(1, arbol=True)
        gata.timer.start(60)
        gata.timer_ventanas.start(500)
        mando = M.Mando([gata, gatito], a)
        self.addCleanup(mando.servidor.close)
        mando.ver_gatos(False)
        a.hide()
        for t in (gata.timer, gata.timer_ventanas, a.timer):
            self.assertFalse(t.isActive())
        mando.llamar(QPoint(200, 100))
        self.assertTrue(gata.timer.isActive() and gatito.isVisible())
        mando.ver_gatos(False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
