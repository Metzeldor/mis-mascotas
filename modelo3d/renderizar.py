"""Genera los fotogramas de Morgana para la app.

blender -b --factory-startup -P renderizar.py -- CARPETA [px_por_unidad] [muestras] [estado[:f[:lado]] ...]
Sin estados, los hace todos; los que ya existen no se repiten. Cada PNG ocupa el mismo lienzo que usa main.py.
"""
import math
import os
import shutil
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import morgana as G

U = 48.0                       # unidades de la app por unidad del modelo
PASO, APOYO = 16, .62
ZANCADA = 1.9 * PASO * APOYO    # 1.9: "velocidad" de config.json; si cambian por separado, patina
LADO = 20                      # la capa de la cola es más ancha, por cada lado
COLETAZO = range(30, 40)       # sentada, tumbada o dormida, mueve la punta de la cola
ALTURAS, VAIVEN = 21, 7        # posiciones de la cola al andar (iguales que en main.py)
COLA_ALTA, COLA_BAJA = (168, 138, 116, 100, 88, 70, 48), (224, 250, 262, 250, 220, 182, 146)
FINO = 4                       # imágenes por fotograma al andar y arañar (igual que en main.py)
FOTOGRAMAS = {"cola": range(ALTURAS * VAIVEN), "caminar": range(16 * FINO), "acecho": range(4), "comer": range(8), "arenero": range(2),
              "sentarse": [*range(6), *range(12, 16), *range(18, 22)],
              "tumbarse": [*range(6), *range(12, 16), *range(18, 22)],
              "jugar": range(4), "mimo": range(16), "ronroneo": range(12), "enfado": range(6), "acicalarse": range(2), "dormir": range(4), "saltar": range(4),
              "frente": [*range(4), *range(8, 12)], "rascar": range(8 * FINO)}
AZIMUT = {"ronroneo": 24, "caminar": 18, "cola": 18, "saltar": 18, "acecho": 24, "comer": 20, "dormir": 12, "tumbarse": 24}
# la cabeza grande y la barriga no caben bajo el suelo: (cuánto sube el cuerpo, cuánto la cabeza)
SUBE = {"comer": (.02, .19), "dormir": (.07, .07), "tumbarse": (.07, 0), "ronroneo": (.07, 0), "acecho": (.03, .06)}
ROTA = ("frente", "rascar", "cola")    # una sola imagen


CON_COLETAZO = ("sentarse", "tumbarse", "dormir")
for e in CON_COLETAZO:
    FOTOGRAMAS[e] = [*FOTOGRAMAS[e], *COLETAZO]


def cola(*ang):
    return {f"cola{i}": a for i, a in enumerate(ang)}


def ciclo(claves, u):
    """Curva periódica que pasa por las claves sin frenarse en cada una (Catmull-Rom)."""
    u, n = u % 1, len(claves)
    i = max(k for k in range(n) if claves[k][0] <= u)
    P = [(claves[(i + k) % n][0] + (i + k) // n, claves[(i + k) % n][1]) for k in (-1, 0, 1, 2)]
    (a, p), (b, q), (c, r), (d, s) = P
    h, t = c - b, (u - b) / (c - b)
    m1, m2 = (r - p) / (c - a) * h, (s - q) / (d - b) * h
    return ((2 * t ** 3 - 3 * t * t + 1) * q + (t ** 3 - 2 * t * t + t) * m1
            + (3 * t * t - 2 * t ** 3) * r + (t ** 3 - t * t) * m2)


def postura(estado, f, c):
    """c: lado de la cámara (-1 cuando mira a la derecha, +1 a la izquierda)."""
    cerca, lejos = ("I", "D") if c > 0 else ("D", "I")
    Y = {"I": 1, "D": -1}
    golpe = math.sin(math.pi * (f - COLETAZO[0] + .5) / len(COLETAZO)) if f in COLETAZO and estado in CON_COLETAZO else 0
    f = 0 if golpe else f
    pose, op = {}, dict(ojos=.82, mirada=(0, 0), lengua=False)
    parp = lambda: op.update(ojos=.04)
    atento = 2 if f >= 18 else 1 if f >= 12 else 0
    v6 = (0, 2, 4, 2, 0, 0)[f % 6]

    def mano(l, x, z=.035, a=-35, y=.10, codo=(-1, 0, -.15)):
        pose["ik_mano" + l] = ((x, Y[l] * y, z), a, codo)

    def pie(l, x, z=.055, a=-70, y=.12, fuera=0):
        """fuera: cuánto se abre la rodilla hacia el lado en vez de subir."""
        pose["ik_tarso" + l] = ((x, Y[l] * y, z), a, (1, Y[l] * fuera, .3 - .3 * fuera))
        pose["pie" + l] = -8

    if estado == "caminar":
        # Paso de gato: trasera, delantera del mismo lado, trasera y delantera del otro.
        # La trasera pisa casi donde acaba de levantarse la delantera.
        t = f / (PASO * FINO)
        z = ZANCADA / U / math.cos(math.radians(AZIMUT[estado]))
        onda = lambda fase, n=1: math.sin(2 * math.pi * (n * t + fase))

        def paso(fase, alza):
            fase %= 1
            if fase < APOYO:
                return z * (.5 - fase / APOYO), 0
            u = (fase - APOYO) / (1 - APOYO)
            m = -(1 - APOYO) / APOYO            # despega y pisa a la velocidad del suelo, sin parones
            s = (3 * u * u - 2 * u ** 3) + m * (2 * u ** 3 - 3 * u * u + u)
            return z * (s - .5), alza * math.sin(math.pi * u ** .85) ** 1.5

        # ángulo del último tramo: talón que se despega, zarpa que cuelga y se estira al llegar
        A_T = [(0, -66), (.20, -74), (.42, -88), (.56, -106), (.66, -126), (.76, -126), (.88, -90)]
        A_D = [(0, -30), (.12, -38), (.40, -46), (.54, -66), (.66, -100), (.76, -116), (.87, -76), (.95, -38)]
        for l, fp in ((cerca, t), (lejos, t + .5)):
            fm = fp - .25
            dx, dz = paso(fp, .050)
            pie(l, -.49 + dx, .055 + dz, ciclo(A_T, fp), .075)
            dx, dz = paso(fm, .060)
            mano(l, .235 + dx, .035 + dz, ciclo(A_D, fm), .060)
        # la grupa y los hombros suben y bajan por turnos; el lomo ondula y la cabeza va firme
        g, h = onda(.12, 2), onda(-.13, 2)
        pose.update(origen=(.004 * onda(.3, 2), 0, -.03 + .010 * g), cadera=(3 + 1.2 * (h - g), 5 * onda(.05)),
                    lomo=(-2 + .8 * h, 1.5 * onda(.0)), pecho=(1 - 1.2 * h, -4 * onda(-.08)),
                    cuello=(23 + 1.8 * onda(.05, 2), -2 * onda(-.08)), cabeza=(c * 24, -5 - 1.0 * onda(.15, 2), 0))
        pose.update(cola(*COLA_ALTA))
        op["parte"] = None if G.CARICATURA else "sin_cola"

    elif estado == "cola":                 # capa aparte: altura (0 baja - 1 alta) y vaivén de la punta
        u, v = f // VAIVEN / (ALTURAS - 1), f % VAIVEN / (VAIVEN - 1) * 2 - 1
        pose.update(origen=(0, 0, -.03), cadera=3, lomo=-2, pecho=1, cuello=23, cabeza=(0, 0, 0))
        pose.update(cola(*((b + (a - b) * u + v * k, v * k * .5)
                           for a, b, k in zip(COLA_ALTA, COLA_BAJA, (0, 2, 6, 12, 20, 29, 38)))))
        op["parte"] = "cola"

    elif estado in ("sentarse", "jugar", "acicalarse", "arenero"):
        pose.update(origen=(.17, 0, -.52), cadera=32, lomo=50, pecho=57, cuello=69, cabeza=(c * 40, 0, 0))
        for l in "ID":
            pie(l, .05, .045, -6, .16, .45)
            mano(l, .31, .035, -42, .075)
        v = v6 if estado == "sentarse" else 1
        pose.update(cola((222, c * 15), (200, c * 45), (182, c * 78), (0, c * 62), (2, c * 26), (4 + v, c * 4), (8 + 5 * v, -c * 10)))
        if estado == "sentarse":
            if atento:
                op["mirada"] = (-c * 14, 16 if atento == 2 else 0)
                pose["cabeza"] = (c * 26, 20 if atento == 2 else 2, 0)
            elif f == 5:
                parp()
        elif estado == "jugar":
            s = (0, 1, 2, 1)[f]
            pose["cabeza"] = (c * 30, -2 - 4 * s, c * 4)
            del pose["ik_mano" + cerca]
            pose.update({"brazo" + cerca: (-28 - 10 * s, c * 12), "ante" + cerca: (62 - 38 * s, c * 8), "mano" + cerca: (30 - 38 * s, c * 5)})
            op["ojos"] = 1
        elif estado == "acicalarse":
            s = f
            del pose["ik_mano" + cerca]
            pose.update({"brazo" + cerca: (-30, c * 16), "ante" + cerca: (60 - 5 * s, c * 4), "mano" + cerca: (112 - 10 * s, -c * 6)})
            pose["cuello"] = 58
            pose["cabeza"] = (c * 34, -16 - 6 * s, c * 8)
            op.update(ojos=.04, lengua=f == 0)
        else:
            t = .006 if f else -.006
            pose.update(origen=(.12 + t, 0, -.43), cadera=26, lomo=38, pecho=42, cuello=58, cabeza=(c * 36, -4, 0))
            for l in "ID":
                pie(l, -.16, .05, -28, .15)
                mano(l, .33 + t, .035, -42, .08)
            pose.update(cola(190, 160, 138, 120, 104, 90 + 200 * t, 74))
            op["ojos"] = .25

    elif estado in ("mimo", "enfado"):     # sentada: pide caricias, o da zarpazos con las orejas atrás
        pose.update(origen=(.17, 0, -.52), cadera=32, lomo=50, pecho=57, cuello=69)
        for l in "ID":
            pie(l, .05, .045, -6, .16, .45)
            mano(l, .31, .035, -42, .075)
        if estado == "mimo":               # ojos cerrados, frotando la cabeza en la mano
            a = 2 * math.pi * f / 16
            s = math.sin(a)
            pose.update(origen=(.17 + .012 * s, 0, -.51), cuello=74 + 3 * s, pecho=59 + 1.5 * s,
                        cabeza=(c * (34 + 12 * s), 20 + 7 * math.cos(a), c * 14 * math.sin(a + .6)))
            v = 2 + 2 * math.sin(a)
            op["ojos"] = .04
        else:
            a = 2 * math.pi * f / 6
            s = 1 + math.sin(a)
            v = 5 * math.sin(a)
            del pose["ik_mano" + cerca]
            pose.update({"brazo" + cerca: (-34 - 14 * s, c * 12), "ante" + cerca: (70 - 46 * s, c * 8), "mano" + cerca: (40 - 46 * s, c * 5)})
            pose.update(cuello=62, cabeza=(c * 32, -8 - 3 * s, 0))
            op.update(ojos=.62, orejas=.95)
        pose.update(cola((222, c * 15), (200, c * 45), (182, c * 78), (0, c * 62), (2, c * 26), (4 + v, c * 4), (8 + 5 * v, -c * 10)))

    elif estado == "ronroneo":             # tumbada, ojos cerrados y amasando con las manos
        a = 2 * math.pi * f / 12
        pose.update(origen=(-.08, 0, -.50 + .004 * math.sin(a)), cadera=2, lomo=5, pecho=20, cuello=56,
                    cabeza=(c * 34, 8 + 2 * math.sin(a), c * (7 + 3 * math.sin(a))))
        for l in "ID":
            s = max(0, math.sin(a + (0 if l == cerca else math.pi)))
            pie(l, -.14, .045, -4, .19, 1.6)
            mano(l, (.58 if l == cerca else .62) - .05 * s, .035 + .05 * s, -3 - 22 * s, .085, (-1, Y[l] * .25, -.6))
        v = 2 + 2 * math.sin(a)
        pose.update(cola((214, c * 12), (190, c * 40), (180, c * 72), (0, c * 66), (0, c * 24), (3 + v, c * 4), (8 + 6 * v, -c * 6)))
        op["ojos"] = .04

    elif estado == "tumbarse":
        pose.update(origen=(-.08, 0, -.50), cadera=2, lomo=5, pecho=20, cuello=58, cabeza=(c * 40, 0, 0))
        for l in "ID":
            pie(l, -.14, .045, -4, .19, 1.6)
            mano(l, .58 if l == cerca else .62, .035, -3, .085, (-1, Y[l] * .25, -.6))
        pose.update(cola((214, c * 12), (190, c * 40), (180, c * 72), (0, c * 66), (0, c * 24), (3 + v6, c * 4), (8 + 6 * v6, -c * 6)))
        if atento:
            op["mirada"] = (-c * 14, 16 if atento == 2 else 0)
            pose["cabeza"] = (c * 26, 20 if atento == 2 else 2, 0)
        elif f == 5:
            parp()

    elif estado == "dormir":
        r = math.sin(f * math.pi / 2)
        # enroscada hacia la cámara, con la barbilla en las manos y la cola alrededor
        pose.update(origen=(.10, -c * .10, -.50 + .006 * r), cadera=(10, -c * 34), lomo=(3 + r, c * 4), pecho=(-12, c * 42),
                    cuello=(-38, c * 52), cabeza=(c * 70, -7, c * 8))
        for l in "ID":
            pie(l, -.06, .045, -4, .19, 1.6)
        y = {cerca: c * .20, lejos: c * .06}
        for l in "ID":
            pose["ik_tarso" + l] = ((.02, -c * .16 + Y[l] * .17, .045), -4, (1, Y[l] * 1.6, -.1))
            pose["ik_mano" + l] = ((.46, y[l], .035), -3, (-1, Y[l] * .3, -.6))
        pose.update(cola((214, c * 25), (198, c * 55), (180, c * 80), (0, c * 50), (0, c * 16), (0, c * 2), (2, -c * 6)))
        op["ojos"] = .04

    elif estado == "acecho":
        m = (0, 1, 0, -1)[f]
        pose.update(origen=(.10, m * .018, -.27), cadera=(-10, m * 3), lomo=-13, pecho=-6, cuello=16, cabeza=(c * 34, 2, 0))
        for l in "ID":
            pie(l, -.26, .055, -38, .13)
            mano(l, .57, .035, -8, .10)
        pose.update(cola((214, c * 10), (214, c * 28), (206, c * 48), (194, c * 64 + 3 * m), (180, c * 74 + 4 * m), (0, c * 74 + 6 * m), (6 + 8 * m, c * 60 + 8 * m)))
        op.update(ojos=1.05)

    elif estado == "comer":
        b = (0, .5, 1, .4)[f % 4]
        pose.update(origen=(-.04, 0, -.20), cadera=-4, lomo=-12, pecho=-16, cuello=-8 - 3 * b, cabeza=(c * 24, -46 - 5 * b, 0))
        for l in "ID":
            pie(l, -.42, .055, -52, .12)
            mano(l, .27, .035, -36, .11)
        pose.update(cola((216, c * 10), (224, c * 28), (220, c * 46), (204, c * 62), (184, c * 74), (0, c * 74), (4 + 8 * b, c * 58)))
        op.update(ojos=.35, lengua=f >= 4 and f % 2 == 0)

    elif estado == "saltar":
        if f == 3:
            pose.update(origen=(.06, 0, .16), cadera=4, lomo=0, pecho=0, cuello=34, cabeza=(c * 36, 0, 0))
            for l in "ID":
                pose.update({"brazo" + l: -100, "ante" + l: -70, "mano" + l: -60, "muslo" + l: -80, "pierna" + l: -115,
                             "tarso" + l: -80, "pie" + l: -50})
        else:
            s = f != 1
            a = 17 if s else -14
            pose.update(origen=(.06, 0, .14 if s else .06), cadera=a - 3, lomo=a, pecho=a + 3, cuello=a + 30,
                        cabeza=(c * 30, 8 if s else -10, 0))
            for k, l in enumerate((cerca, lejos)):
                if s:
                    pose.update({"brazo" + l: -52 + 10 * k, "ante" + l: -8 + 10 * k, "mano" + l: -22, "muslo" + l: -118 + 8 * k,
                                 "pierna" + l: -150 + 6 * k, "tarso" + l: -128, "pie" + l: -142})
                else:
                    pose.update({"brazo" + l: -76 + 9 * k, "ante" + l: -42 + 9 * k, "mano" + l: -30, "muslo" + l: -70 + 8 * k,
                                 "pierna" + l: -168 + 6 * k, "tarso" + l: -100, "pie" + l: -60})
        pose.update(cola(172, 160, 148, 136, 124, 112, 102) if f != 1 else cola(166, 150, 136, 124, 114, 108, 104))
        op["ojos"] = .12 if f >= 2 else 1

    elif estado == "frente":           # en brazos: la cámara está en +X
        v = (0, 1, 0, -1)[f % 4]
        pose.update(origen=(.36, 0, -.30), cadera=(56, v), lomo=(78, v), pecho=(84, -v), cuello=(38, -2 * v), cabeza=(3 * v, -6, 2 * v))
        for l in "ID":                # recogida: rodillas hacia delante y manos colgando ante el pecho
            y = Y[l]
            pose.update({"brazo" + l: (.35, y * .18, -.9), "ante" + l: (.80, -y * .22 + .05 * v, .10), "mano" + l: (.45, 0, -.9),
                         "muslo" + l: (.85, y * .42, .05), "pierna" + l: (-.45, -y * .05 + .04 * v, -.85), "tarso" + l: (.75, .04 * v, -.6),
                         "pie" + l: (.85, y * .1, .3)})
        pose.update(cola((-.4, .4, -.8), (-.2, .6, -.7), (0, .8, -.45), (0, .95, -.1), (0, .8 + .1 * v, .5), (0, .5 + .15 * v, .85), (0, .2 + .2 * v, 1)))
        op["ojos"] = .04 if f >= 8 else .95

    elif estado == "rascar":
        t = f / (8 * FINO)
        pose.update(origen=(.42, 0, -.10), cadera=(86, math.sin(2 * math.pi * t) * 2), lomo=86, pecho=82, cuello=78,
                    cabeza=(0, 26, 2 * math.sin(2 * math.pi * t)))
        for l in "ID":
            y = Y[l]
            x, z, _ = zarpa(t, y)
            pose["ik_mano" + l] = ((.62, y * .20, z), 84, (-.3, y * .4, -1))
            pose["ik_tarso" + l] = ((-.10, y * .13, .06), -62)
            pose["pie" + l] = -6
        o = math.sin(2 * math.pi * t)
        pose.update(cola((-.5, .5, -.7), (-.3, .9, -.35), (0, 1, 0), (0, .8, .6), (0, .4, 1), (0, .1 + .12 * o, 1), (0, -.1 + .2 * o, 1)))
        op.update(ojos=1, mirada=(0, 10))
    if golpe:
        for hueso, k in (("cola4", 10), ("cola5", 30), ("cola6", 58)):
            a, lat = pose[hueso]
            pose[hueso] = (a + k * golpe, lat - c * k * .3 * golpe)
    return pose, op


def zarpa(t, lado):
    """Altura de la zarpa (modelo): baja deprisa arañando y sube más despacio."""
    u = (t + (.5 if lado < 0 else 0)) % 1
    alto, bajo = 1.86, 1.42
    if u < .5:
        return lado, alto + (bajo - alto) * u / .5, True
    return lado, bajo + (alto - bajo) * (u - .5) / .5, False


def camara(estado, lado):
    """(azimut, lado de la cámara visto desde la gata)"""
    if estado in ("frente", "rascar"):
        return 90, -1
    a = AZIMUT.get(estado, 26)
    return (a, -1) if lado > 0 else (180 - a, 1)


def ajustar(estado, pose):
    if G.CARICATURA and estado in SUBE:
        (x, y, z), (cuerpo, cabeza) = pose.get("origen", (0, 0, 0)), SUBE[estado]
        pose.update(origen=(x, y, z + cuerpo), sube_cabeza=cabeza)


def main():
    arg = sys.argv[sys.argv.index("--") + 1:]
    salida = arg[0]
    px, muestras = float(arg[1]) if len(arg) > 1 else 4, int(arg[2]) if len(arg) > 2 else 24
    os.makedirs(salida, exist_ok=True)
    lista = []
    for q in arg[3:] or FOTOGRAMAS:
        e, *r = q.split(":")
        for f in ([int(r[0])] if r and r[0] else FOTOGRAMAS[e]):
            for lado in ([int(r[1])] if len(r) > 1 else [1] if e in ROTA else [1, -1]):
                lista.append((e, f, lado))
    def ruta(e, f, lado):
        return f"{salida}/{e}_{f:02d}_{'d' if lado > 0 else 'i'}.png"
    lista = [q for q in lista if not os.path.exists(ruta(*q))]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g = G.Morgana(int(os.environ.get("PELOS", 150000)))
    cam, luces = G.escena(100, 100, muestras)
    hechas, t0 = {}, time.time()
    for k, (e, f, lado) in enumerate(lista):
        nombre = ruta(e, f, lado)
        az, c = camara(e, lado)
        pose, op = postura(e, f, c)
        ajustar(e, pose)
        clave = repr((e, az, sorted(pose.items(), key=str), op))
        if clave in hechas:                           # fotograma repetido
            shutil.copyfile(hechas[clave], nombre)
            continue
        g.posar(pose, **op)
        extra = 28 if e == "rascar" else 0
        alto = 97 + extra
        r = bpy.context.scene.render
        ancho = 124 + 2 * LADO * (e == "cola")
        r.resolution_x, r.resolution_y = round(ancho * px), round(alto * px)
        G.apuntar(cam, luces, az, (0, 0, 0), ancho / U, 6)
        arriba = cam.rotation_euler.to_matrix() @ G.Vector((0, 1, 0))
        cam.location += arriba * ((90 + extra - alto / 2) / U)      # el suelo queda en y=90
        r.filepath = f"{salida}/.a_medias.png"
        bpy.ops.render.render(write_still=True)
        os.replace(r.filepath, nombre)                # un corte nunca deja un PNG roto
        hechas[clave] = nombre
        print(f"FOTO {k + 1}/{len(lista)} {os.path.basename(nombre)} {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
