#!/usr/bin/env python3
"""Pruebas de comportamiento. No necesitan pantalla ni tocan tu configuración."""
import os
import random
import sys
import tempfile
import time as espera
import unittest
from collections import Counter

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt, qInstallMessageHandler
from PyQt5.QtGui import QBitmap, QImage, QMouseEvent, QPainter, QRegion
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

    def lagartija(self, gata, gatito):
        lag = M.Lagartija({}, [gata, gatito], M.FLAGS_BASE)
        gata.lagartija = gatito.lagartija = lag
        self.addCleanup(lag.hide)
        return lag

    def test_persiguen_a_la_lagartija(self):
        caza, atrapadas = Counter(), 0
        for s in range(30):
            gata, gatito, _ = self.mundo(s, [ventana(0.33)])
            lag = self.lagartija(gata, gatito)
            lag.aparecer()
            giros, antes, vista = 0, (gata.dir, gatito.dir, lag.dir), False
            for _ in self.pasar(gata, 1500):
                if lag.modo == "fuera":
                    break
                for g, n in ((gata, "gata"), (gatito, "gatito")):
                    caza[n, s] += g.cazando
                vista |= lag.modo == "atrapada"
                ahora = (gata.dir, gatito.dir, lag.dir)
                giros += sum(a != b for a, b in zip(antes, ahora))
                antes = ahora
            self.assertEqual(lag.modo, "fuera", "la lagartija no se fue")
            self.assertLess(giros, 90)
            atrapadas += vista
            for _ in self.pasar(gata, 3):
                pass
            self.assertFalse(gata.cazando or gatito.cazando)
        print("atrapadas", atrapadas, "de 30; persiguen gata/gatito:",
              *(sum(v > 0 for (k, _), v in caza.items() if k == n)
                for n in ("gata", "gatito")))
        self.assertGreater(sum(v > 0 for (n, _), v in caza.items() if n == "gatito"), 25)
        self.assertGreater(sum(v > 0 for (n, _), v in caza.items() if n == "gata"), 15)
        self.assertGreater(atrapadas, 5)

    def muebles(self, gata, gatito):
        res = []
        for clase, pos in ((M.Comedero, 0.6), (M.Arenero, 0.1)):
            m = clase({"posicion": pos}, gata.esc_base,
                      os.path.join(TEMPORAL.name, "nada.json"), M.FLAGS_BASE)
            m.gatos = [gata, gatito]
            m.show()
            self.addCleanup(m.hide)
            for g in m.gatos:
                setattr(g, clase.CLAVE, m)
                g.prox_comida = Reloj.t + random.uniform(40, 100)
            res.append(m)
        return res

    def test_comen_beben_y_luego_arenero(self):
        for s in range(5):
            gata, gatito, _ = self.mundo(s, [ventana(0.33)], arbol=True)
            comedero, arenero = self.muebles(gata, gatito)
            lag = self.lagartija(gata, gatito)
            pasos = {gata: [], gatito: []}
            for _ in self.pasar(gata, 20000):    # 20 minutos
                for g, lista in pasos.items():
                    if g.rutina and (not lista or lista[-1] != g.rutina):
                        lista.append(g.rutina)
                    if g.rutina == "comer" and g.estado == "comer":
                        self.assertLess(g.x, comedero.x)
                    if g.rutina == "beber" and g.estado == "beber":
                        self.assertGreater(g.x, comedero.x)
                for paso in ("comer", "beber"):
                    self.assertFalse(gata.rutina == gatito.rutina == paso)
                self.assertFalse(gata.en_la_arena() and gatito.en_la_arena())
                if arenero.montones >= 3:
                    arenero.accion()
            for lista in pasos.values():
                comidas, aliviado = lista.count("beber"), lista.count("tapar")
                self.assertTrue(2 <= comidas <= 8, lista)
                self.assertGreater(aliviado, 0)
                self.assertLessEqual(aliviado, comidas)
                self.assertLess(lista.index("beber"), lista.index("cavar"))

    def test_come_al_despertar_de_la_siesta(self):
        gata, gatito, _ = self.mundo(1)
        self.muebles(gata, gatito)
        gata.ESTADOS, gata.PESOS = ["dormir"], [1]      # encadenaría siestas
        gata.prox_comida = 0.0
        gatito.prox_comida = float("inf")        # que no le ocupe el plato
        gata.reaccionar_juego = lambda bebe: None   # ni la despierte
        gata.cambiar_estado("dormir")
        despierta = gata.proximo_cambio
        for _ in self.pasar(gata, 1500):
            if gata.rutina:
                break
        self.assertIn(gata.rutina, ("ir_comida", "comer"))   # ya junto al plato
        self.assertGreaterEqual(Reloj.t, despierta)

    def test_arenero_y_comedero_al_clic(self):
        gata, gatito, _ = self.mundo(1)
        comedero, arenero = self.muebles(gata, gatito)
        for _ in range(9):
            arenero.ensuciar()
        self.assertEqual(arenero.montones, arenero.MAX_MONTONES)
        arenero.accion()
        self.assertEqual(arenero.montones, 0)
        comedero.consumir("comida", 1)
        self.assertFalse(comedero.queda("comida"))
        comedero.accion()
        self.assertTrue(comedero.queda("comida"))

    def test_lagartija_es_ocasional(self):
        gata, gatito, _ = self.mundo(2)
        lag = self.lagartija(gata, gatito)
        visitas, fuera, visible = 0, True, 0
        for _ in self.pasar(gata, 60000):        # una hora
            visitas += fuera and lag.modo != "fuera"
            fuera = lag.modo == "fuera"
            visible += not fuera
        print("visitas por hora", visitas, "visible", f"{visible / 60000:.0%}")
        self.assertTrue(8 <= visitas <= 30)

    def test_dormir_manda_sobre_la_caza(self):
        gata, gatito, _ = self.mundo(3)
        lag = self.lagartija(gata, gatito)
        lag.aparecer()
        for g in (gata, gatito):
            g.ordenar("dormir")
        for _ in self.pasar(gata, 50):
            self.assertFalse(gata.cazando or gatito.cazando)

    def test_ocultos_no_gastan(self):
        M.CANAL = f"prueba-mascotas-{os.getpid()}"
        M.fijar_siempre_encima = lambda w: None
        gata, gatito, a = self.mundo(1, arbol=True)
        gata.timer.start(60)
        gata.timer_ventanas.start(500)
        mando = M.Mando([gata, gatito], a)
        self.addCleanup(mando.servidor.close)
        lag = self.lagartija(gata, gatito)
        lag.aparecer()
        mando.ver_gatos(False)
        a.hide()
        self.assertFalse(lag.isVisible())
        for t in (gata.timer, gata.timer_ventanas, a.timer):
            self.assertFalse(t.isActive())
        mando.llamar(QPoint(200, 100))
        self.assertTrue(gata.timer.isActive() and gatito.isVisible())
        mando.ver_gatos(False)

    def pelota(self, gata, gatito):
        b = M.Pelota({}, [gata, gatito], M.FLAGS_BASE)
        b.con_gatos(True)
        self.addCleanup(b.hide)
        gata.pelota = gatito.pelota = b
        return b

    def test_la_pelota_se_para_y_no_se_sale(self):
        gata, gatito, _ = self.mundo(1)
        b = self.pelota(gata, gatito)
        for g in (gata, gatito):                 # solo la física
            g.GUSTO_PELOTA, g.prox_pelota = 0.0, float("inf")
        for vx, vy in ((300, -300), (-90, 5), (0, 0), (4, -60)):
            b.lanzar(400, 100, vx, vy)
            for _ in self.pasar(gata, 400):
                self.assertTrue(PANTALLA.left() <= b.x <= PANTALLA.right())
                self.assertTrue(PANTALLA.top() <= b.y <= PANTALLA.bottom())
            self.assertTrue(b.quieta)

    def test_lanzar_con_el_raton(self):
        gata, gatito, _ = self.mundo(2)
        b = self.pelota(gata, gatito)

        def raton(tipo, x, y, boton=Qt.LeftButton):
            q = QPointF(x, y)
            ev = QMouseEvent(tipo, QPointF(b.mapFromGlobal(q.toPoint())), q, boton,
                             Qt.LeftButton, Qt.NoModifier)
            APP.sendEvent(b, ev)

        x = int(b.x)
        raton(QEvent.MouseButtonPress, b.x, b.y)
        raton(QEvent.MouseMove, x, 250, Qt.NoButton)
        gata.paso()
        self.assertEqual((b.x, b.y), (x, 250))       # en la mano no se cae
        espera.sleep(0.15)                       # la sostiene antes de lanzarla
        for i in range(5):                       # tirón hacia la derecha y arriba
            espera.sleep(0.015)
            raton(QEvent.MouseMove, x + i * 12, 300 - i * 6, Qt.NoButton)
        self.assertEqual((b.x, b.y), (x + 48, 276))
        raton(QEvent.MouseButtonRelease, x + 48, 276)
        self.assertGreater(b.vx, 5 * b.esc)
        self.assertLess(b.vy, -2 * b.esc)
        self.assertEqual((b.lanzamiento, b.origen), (1, x + 48))
        raton(QEvent.MouseButtonPress, b.x, b.y)     # un clic: bota
        raton(QEvent.MouseButtonRelease, b.x, b.y)
        self.assertEqual(b.lanzamiento, 2)
        self.assertLess(b.vy, 0)

    def test_traen_la_pelota(self):
        fue, traida = Counter(), 0
        for s in range(40):
            gata, gatito, _ = self.mundo(s, [ventana(0.33)])
            b = self.pelota(gata, gatito)
            gata.prox_pelota = gatito.prox_pelota = float("inf")
            b.lanzar(PANTALLA.width() * 0.3, 200, 15, -6)
            jugo, giros, antes = set(), 0, (gata.dir, gatito.dir)
            for _ in self.pasar(gata, 900):
                for g, n in ((gata, "gata"), (gatito, "gatito")):
                    if g.juego_pelota:
                        jugo.add(n)
                        giros += g.dir != antes[g is gatito]
                if b.portador is not None:
                    self.assertEqual(b.portador.juego_pelota, "llevar")
                    cerca = abs(b.portador.x - PANTALLA.width() * 0.3)
                    traida += b.portador is gatito and s not in fue and cerca < 60
                    if cerca < 60:
                        fue[s] = 1
                antes = (gata.dir, gatito.dir)
            self.assertIsNone(b.portador)
            self.assertIsNone(gatito.juego_pelota)
            self.assertLess(giros, 60, "tiembla con la pelota")
            fue.update(jugo)
        print("van a por la pelota gata/gatito:", fue["gata"], fue["gatito"],
              "de 40; el gatito la trae", traida)
        self.assertGreater(fue["gatito"], 30)
        self.assertLess(fue["gata"], fue["gatito"])
        self.assertGreater(traida, 10)

    def test_suelta_la_pelota_si_lo_interrumpen(self):
        gata, gatito, _ = self.mundo(3)
        b = self.pelota(gata, gatito)
        b.origen = 100.0
        for corte in (lambda: gatito.ordenar("sentarse"),
                      lambda: setattr(gatito, "pulsado", QPoint(0, 0))):
            self.colocar(gatito, 500, False)
            gatito.juego_pelota, gatito.fin_pelota = "llevar", Reloj.t + 25
            b.coger(gatito)
            corte()
            for _ in self.pasar(gata, 3):
                pass
            self.assertIsNone(b.portador)

    def mover_raton(self, gata, x, y):
        gata.raton.leer = lambda: (x, y)

    def test_siguen_el_raton_sin_taparlo(self):
        siguio = Counter()
        for s in range(20):
            gata, gatito, _ = self.mundo(s)
            for g in (gata, gatito):
                self.colocar(g, 300, False)
                g.prox_comida = float("inf")
            encima = juntos = giros = 0
            antes = (gata.dir, gatito.dir)
            for i in self.pasar(gata, 400):
                x = 400 + 150 * M.math.sin(i / 25)
                self.mover_raton(gata, x, gata.suelos()[0][2] - 50)
                for j, (g, n) in enumerate(((gata, "gata"), (gatito, "gatito"))):
                    if g.siguiendo:
                        siguio[n, s] += 1
                        giros += g.dir != antes[j]
                        if g.estado == "jugar":
                            juntos += 1
                            encima += abs(g.x - x) < 30 * g.s
                antes = (gata.dir, gatito.dir)
            self.assertLess(giros, 60, "tiembla siguiendo el ratón")
            self.assertLessEqual(encima, juntos * 0.1)
            for _ in self.pasar(gata, 60):       # quieto: lo dejan
                pass
            self.assertFalse(gata.siguiendo or gatito.siguiendo)
        n = Counter(k for (k, _) in siguio)
        print("siguen el ratón gata/gatito:", n["gata"], n["gatito"], "de 20")
        self.assertGreater(n["gatito"], 10)
        self.assertGreater(n["gata"], 0)

    def test_miran_el_raton_y_se_puede_desactivar(self):
        gata, gatito, _ = self.mundo(5)
        for activo in (True, False):
            for g in (gata, gatito):
                g.cfg["raton"] = {"activo": activo}
            visto = set()
            for i in self.pasar(gata, 40):
                self.colocar(gata, 600, False)
                gata.proximo_cambio = float("inf")
                self.mover_raton(gata, 600 + 8 * (i % 5), 300)
                visto.add(gata.atento)
            self.assertEqual("arriba" in visto, activo)

    def test_pelota_oculta_con_los_gatos(self):
        gata, gatito, a = self.mundo(6, arbol=True)
        b = self.pelota(gata, gatito)
        M.CANAL = "prueba-pelota-%d" % os.getpid()
        mando = M.Mando([gata, gatito], a)
        mando.ver_gatos(False)
        self.assertFalse(b.isVisible())
        mando.lanzar_pelota(QPoint(300, 200))
        self.assertTrue(b.isVisible() and gata.timer.isActive())
        mando.ver_gatos(False)
        mando.servidor.close()

    def test_nada_se_recorta(self):
        """Todo lo dibujado cabe en su zona visible, también orejas y cola."""
        cfg = M.cargar_config()
        gatito = {**cfg, **M.CONFIG_GATITO, **(cfg.get("gatito") or {}), "bebe": True}
        k, o = 3, 50
        for nombre, c in (("gata", cfg), ("gatito", gatito)):
            pal = M.Paleta(c)
            for estado, (x, y, w, h) in M.ZONAS.items():
                im = QImage(200 * k, 200 * k, QImage.Format_ARGB32_Premultiplied)
                im.fill(0)
                p = QPainter(im)
                p.scale(k, k)
                p.translate(o, o)
                for f in range(22):
                    M.dibujar_gato(p, pal, estado, f)
                p.end()
                b = QRegion(QBitmap.fromImage(im.createAlphaMask())).boundingRect()
                with self.subTest(gato=nombre, pose=estado):
                    self.assertGreaterEqual(b.left() / k - o, x - 0.5)
                    self.assertGreaterEqual(b.top() / k - o, y - 0.5)
                    self.assertLessEqual((b.right() + 1) / k - o, x + w + 0.5)
                    self.assertLessEqual((b.bottom() + 1) / k - o, y + h + 0.5)

    def test_solo_la_gata_es_calico(self):
        cfg = M.cargar_config()
        self.assertTrue(M.Paleta(cfg).calico)
        self.assertFalse(M.Paleta({**cfg, **M.CONFIG_GATITO,
                                   **(cfg.get("gatito") or {})}).calico)


if __name__ == "__main__":
    unittest.main(verbosity=2)
