"""Modelo 3D de Morgana para Blender: malla, esqueleto, ojos y pelo.

Uso: blender -b --factory-startup -P morgana.py -- SALIDA ANCHO MUESTRAS pose[:f[:camara]] ...
Mira hacia +X, su izquierda es +Y y el suelo está en z=0. Altura de la cruz: ~1.
"""
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

rng = np.random.default_rng(7)
CARICATURA = os.environ.get("ESTILO") == "caricatura"   # dibujo animado; si no, pelo realista
GORDURA, PATAS, COLA = (1.95, 1.65, 1.75) if CARICATURA else (1.15, 1.38, 1.45)    # 0, 1 y 1: delgada
CABEZA = 1.72 if CARICATURA else 1.0                # aumento de la cabeza al posar
OJOS = 1.72 if CARICATURA else 1.0                  # aumento de los ojos
CONTORNO = .015                                     # grosor de la línea negra
CAB = np.array((.60, 0, 1.03))                      # centro de la cabeza en reposo
K = 1.17                                            # tamaño de la cabeza

# -- esqueleto: hueso -> (padre, inicio, fin) -------------------------------------------
H = {
    "cadera": (None, (-.52, 0, .74), (-.25, 0, .77)),
    "lomo": ("cadera", (-.25, 0, .77), (.02, 0, .77)),
    "pecho": ("lomo", (.02, 0, .77), (.28, 0, .78)),
    "cuello": ("pecho", (.28, 0, .78), (.50, 0, .96)),
    "cabeza": ("cuello", (.50, 0, .96), (.74, 0, 1.0)),
}
P = np.array((-.57, 0, .80))
for i in range(7):
    a = math.radians(-38 - 5 * i)
    q = P + .135 * np.array((-math.cos(a), 0, math.sin(a)))
    H[f"cola{i}"] = (f"cola{i-1}" if i else "cadera", tuple(P), tuple(q))
    P = q
for l, y in (("I", 1), ("D", -1)):
    H["brazo" + l] = ("pecho", (.23, .10 * y, .66), (.15, .115 * y, .41))
    H["ante" + l] = ("brazo" + l, (.15, .115 * y, .41), (.235, .105 * y, .12))
    H["mano" + l] = ("ante" + l, (.235, .105 * y, .12), (.31, .105 * y, .035))
    H["muslo" + l] = ("cadera", (-.43, .09 * y, .68), (-.27, .135 * y, .43))
    H["pierna" + l] = ("muslo" + l, (-.27, .135 * y, .43), (-.53, .115 * y, .25))
    H["tarso" + l] = ("pierna" + l, (-.53, .115 * y, .25), (-.47, .11 * y, .06))
    H["pie" + l] = ("tarso" + l, (-.47, .11 * y, .06), (-.37, .11 * y, .035))


def mat_plano(nombre, color, atributo=False, sombra=True):
    """Color plano con una sola sombra de borde nítido, sin depender de las luces."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    em, sal = n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
    l.new(em.outputs[0], sal.inputs["Surface"])
    mez = n.new("ShaderNodeMix")
    mez.data_type, mez.blend_type = "RGBA", "MULTIPLY"
    mez.inputs["Factor"].default_value = 1
    a, b = [q for q in mez.inputs if q.type == "RGBA"][:2]
    a.default_value, b.default_value = (*color, 1), (1, 1, 1, 1)
    if atributo:
        at = n.new("ShaderNodeAttribute")
        at.attribute_name = "col"
        l.new(at.outputs["Color"], a)
    if sombra:
        geo, luz, ram = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeVectorMath"), n.new("ShaderNodeValToRGB")
        luz.name, luz.operation = "luz", "DOT_PRODUCT"
        l.new(geo.outputs["Normal"], luz.inputs[0])
        l.new(luz.outputs["Value"], ram.inputs[0])
        e = ram.color_ramp.elements
        e[0].position, e[0].color = .02, (.50, .50, .70, 1)
        e[1].position, e[1].color = .07, (1, 1, 1, 1)
        l.new(ram.outputs["Color"], b)
    l.new([q for q in mez.outputs if q.type == "RGBA"][0], em.inputs["Color"])
    return m


def mat_contorno():
    """Solo se ve la cara interior de la cáscara: queda una línea alrededor."""
    m = bpy.data.materials.new("contorno")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    geo, mez, sal = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeOutputMaterial")
    em, tr = n.new("ShaderNodeEmission"), n.new("ShaderNodeBsdfTransparent")
    em.inputs["Color"].default_value = (.022, .012, .012, 1)
    l.new(geo.outputs["Backfacing"], mez.inputs[0])
    l.new(em.outputs[0], mez.inputs[1])
    l.new(tr.outputs[0], mez.inputs[2])
    l.new(mez.outputs[0], sal.inputs["Surface"])
    return m


def contornear(o, grosor):
    o.data.materials.append(MAT["contorno"])
    k = o.modifiers.new("contorno", "SOLIDIFY")
    k.thickness, k.offset, k.use_flip_normals, k.use_rim = grosor, 1, True, False
    k.material_offset = len(o.data.materials) - 1


def mat_color(nombre, color, rug=.6, atributo=False, pelo=False):
    if CARICATURA:
        return mat_plano(nombre, color, atributo, nombre in ("piel", "oreja", "parpado"))
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rug
    b.inputs["Base Color"].default_value = (*color, 1)
    if atributo:
        a = n.new("ShaderNodeAttribute")
        a.attribute_name = "col"
        if pelo:
            h = n.new("ShaderNodeBsdfHairPrincipled")
            h.inputs["Roughness"].default_value = .38
            h.inputs["Radial Roughness"].default_value = .55
            l.new(a.outputs["Color"], h.inputs["Color"])
            l.new(h.outputs[0], n["Material Output"].inputs["Surface"])
        else:
            l.new(a.outputs["Color"], b.inputs["Base Color"])
    return m


def objeto(nombre, v, caras, mat, suave=True):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(x) for x in v], [], caras)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [suave] * len(me.polygons))
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def poner_color(me, col):
    a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[col, np.ones(len(col))].astype(np.float32).ravel())


# -- cuerpo: elipsoides fundidos ----------------------------------------------------------
def cuerpo():
    bm = bmesh.new()

    def bola(c, r):
        r = (r, r, r) if np.isscalar(r) else r
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1,
                                   matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)))

    def tubo(pts, rs, n=9):
        pts = [np.array(p, float) for p in pts]
        for a, b, ra, rb in zip(pts, pts[1:], rs, rs[1:]):
            for t in np.linspace(0, 1, n):
                ra_, rb_ = np.broadcast_to(ra, 3), np.broadcast_to(rb, 3)
                bola(a + (b - a) * t, tuple(ra_ + (rb_ - ra_) * t))

    g = GORDURA
    tubo([(-.50, 0, .72), (-.28, 0, .70 - .05 * g), (-.02, 0, .69 - .07 * g), (.22, 0, .70 - .03 * g), (.33, 0, .72)],
         [(.13, .135 + .05 * g, .165 + .02 * g), (.14, .155 + .075 * g, .205 + .035 * g),
          (.14, .16 + .08 * g, .205 + .045 * g), (.13, .145 + .06 * g, .205 + .03 * g), (.11, .115 + .04 * g, .15 + .02 * g)])
    tubo([(.28, 0, .78), (.42, 0, .90), (.55, 0, 1.0)], [.145 + .03 * g, .12 + .025 * g, .105 + .015 * g])
    c = lambda x, y, z: tuple(CAB + K * np.array((x, y, z)))
    bola(c(-.01, 0, .01), tuple(K * np.array((.142, .128, .118))))
    for s in (-1, 1):
        bola(c(.045, s * .052, -.035), K * .078)
        bola(c(.135, s * .025, -.058), K * .037)
    tubo([c(.06, 0, .035), c(.145, 0, -.028)], [K * .058, K * .034])
    tubo([c(.06, 0, -.07), c(.128, 0, -.084)], [K * .05, K * .027])
    for s in (-1, 1):                                   # arco de la ceja, bajo junto a la nariz
        tubo([c(.104, s * .030, .040), c(.084, s * .074, .064)], [K * .019 * GRUNONA + .001, K * .017 * GRUNONA + .001], 7)
    if CARICATURA:                                      # mechones de las mejillas
        for s in (-1, 1):
            tubo([c(.0, s * .10, -.03), c(-.045, s * .178, -.062)], [K * .052, K * .008], 10)
            tubo([c(-.01, s * .09, -.065), c(-.045, s * .145, -.115)], [K * .045, K * .008], 10)
    grosor_cola = (.048, .056, .062, .064, .062, .054, .040, .008) if CARICATURA else (.062, .058, .052, .050, .048, .045, .040, .028)
    for i in range(7):
        _, a, b = H[f"cola{i}"]
        tubo([a, b], [COLA * grosor_cola[j] for j in (i, i + 1)], 7)
    for l, s in (("I", 1), ("D", -1)):
        j = lambda h, k: H[h + l][k]
        tubo([(.22, .085 * s, .70), j("brazo", 2), j("ante", 2)], [(.10, .07, .13), .062 * PATAS, .04 * PATAS])
        tubo([j("ante", 2), (.265, .105 * s, .05)], [.04 * PATAS, .045 * PATAS], 5)
        bola((.285, .105 * s, .042), (.066, .062, .046))
        tubo([(-.42, .075 * s, .67), j("muslo", 2), (-.40, .125 * s, .34), j("pierna", 2)],
             [(.14, .09, .16), (.105, .075, .10), .058 * PATAS, .036 * PATAS])
        tubo([j("tarso", 1), j("tarso", 2)], [.036 * PATAS, .038 * PATAS], 6)
        bola((-.415, .11 * s, .04), (.076, .062, .045))
    me = bpy.data.meshes.new("cuerpo")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("cuerpo", me)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size = "VOXEL", .0125
    s = o.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = .5, 9
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    nueva = bpy.data.meshes.new_from_object(ev)
    o.modifiers.clear()
    o.data = nueva
    nueva.materials.clear()
    nueva.materials.append(mat_color("piel", (1, 1, 1), .8, True))
    nueva.polygons.foreach_set("use_smooth", [True] * len(nueva.polygons))
    return o


# -- pelaje: color y largo según la posición en reposo --------------------------------------
BLANCO, NEGRO = np.array((.945, .93, .905)), np.array((.010, .009, .010))
NARANJA, CANELA = np.array((.47, .15, .035)), np.array((.66, .37, .16))
CREMA, ROSA = np.array((.80, .60, .38)), np.array((.80, .42, .38))
if CARICATURA:
    BLANCO, NEGRO = np.array((.97, .94, .90)), np.array((.030, .026, .034))
    NARANJA, CANELA = np.array((.84, .25, .035)), np.array((.90, .46, .14))
    CREMA, ROSA = np.array((.95, .72, .42)), np.array((.95, .38, .38))


def ruido(p, e, s=0.0):
    x, y, z = (p * e).T
    return (np.sin(x * 1.7 + 2.1 * np.sin(y * 1.3 + s)) + np.sin(y * 2.1 + 1.7 * np.sin(z * 1.9 + s))
            + np.sin(z * 1.5 + 1.9 * np.sin(x * 1.1 + s))) / 3


def en_cola(p):
    """Recorrido (0 base - 1 punta) y distancia al eje de la cola."""
    mejor, t = np.full(len(p), 9.0), np.zeros(len(p))
    for i in range(7):
        a, b = (np.array(H[f"cola{i}"][k]) for k in (1, 2))
        u = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        d = np.linalg.norm(p - a - u[:, None] * (b - a), axis=1)
        m = d < mejor
        mejor[m], t[m] = d[m], (i + u[m]) / 7
    return t, mejor


def pelaje(p):
    n = len(p)
    col, largo = np.tile(BLANCO, (n, 1)), np.full(n, .075)
    x, y, z = p.T
    nz = ruido(p, 22) * .5 + ruido(p, 55, 2) * .5
    h = (p - CAB) / K
    cab = (h[:, 0] > -.17) & (z > .86)
    # largos: cara y patas cortas, vientre y pecho largos
    largo += .035 * np.clip((.62 - z) / .12, 0, 1) * (np.abs(x + .05) < .45)
    largo += .03 * np.clip((x - .22) / .15, 0, 1) * (z < .88)
    cara = np.clip((h[:, 0] + .16) / .20, 0, 1) * np.clip((z - .84) / .08, 0, 1)
    largo = largo * (1 - cara) + (.030 - .019 * np.clip((h[:, 0] - .0) / .13, 0, 1)) * cara
    pata = np.clip((.46 - z) / .14, 0, 1)
    largo = largo * (1 - pata) + .026 * pata
    largo = np.where(z < .10, .014, largo)

    def mancha(d, c, filo=.006):
        k = np.clip(.5 - (d + nz * .012) / filo, 0, 1)[:, None]
        col[:] = col * (1 - k) + c * k
    # cabeza: parche del ojo izquierdo a la coronilla y la nuca
    e = lambda c, r: (np.sqrt((((h - c) / r) ** 2).sum(1)) - 1) * min(r)
    mancha(np.where(cab, np.minimum(e((.078, .078, .050), (.085, .062, .062)),
                                    e((-.02, .034, .125), (.085, .058, .065))), 9), NEGRO)
    mancha(np.where(z > .88, e((-.125, .005, .085), (.085, .085, .085)), 9), NEGRO)
    mancha(np.where(cab, e((-.005, .050, .128), (.034, .026, .03)), 9), CANELA * .55 + NARANJA * .45)
    mancha(np.where(cab, e((.045, -.037, .108), (.024, .019, .03)), 9), CANELA)
    # grupa
    for c, r in (((-.40, .02, .93), (.075, .085, .07)), ((-.53, -.01, .90), (.06, .10, .07)),
                 ((-.47, -.10, .86), (.045, .05, .04))):
        r = np.array(r) * (1.75 if CARICATURA else 1)       # la gordura aleja la piel del centro
        d = (np.sqrt((((p - c) / r) ** 2).sum(1)) - 1) * min(r)
        mancha(d, NARANJA, .012)
    # cola tupida a franjas, con la punta blanca como en las fotos
    t, d = en_cola(p)
    cola = (d < .062 * COLA + .03) & (x < -.575)
    tt = t + nz * .018
    franjas = ((-1, NARANJA), (.17, NEGRO), (.27, NARANJA * .6 + CANELA * .4), (.42, NEGRO),
               (.64, CANELA), (.74, CREMA), (.82, BLANCO))
    for desde, c in franjas:
        k = (np.clip((tt - desde) / .03, 0, 1) * cola)[:, None]
        col[:] = col * (1 - k) + c * k
    largo = np.where(cola, .09 + .085 * np.clip(t * 2.2, 0, 1), largo)
    # nariz, ojos y almohadillas sin pelo
    nar = np.linalg.norm((h - (.176, 0, -.036)) / (.016, .018, .013), axis=1) < 1
    col[nar], largo[nar] = ROSA, 0
    for s in (-1, 1):
        largo[np.linalg.norm(h - OJO * (1, s, 1), axis=1) < .041] = 0
    largo[(z < .014)] = 0
    return col, largo


OJO, R_OJO = np.array((.088, .057, .012)), .036 * OJOS
if CARICATURA:
    OJO = np.array((.068, .064, .012))
OREJA_ALTO, OREJA_ANCHO = .122, .062                 # alto y medio ancho de la oreja
GRUNONA = 1.0                                       # 0: cara neutra; 1: ceño fruncido

# -- piezas rígidas de la cabeza -----------------------------------------------------------
def base_cara(yaw, pitch):
    return Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-pitch), 4, "Y")


def ojo(s, abierto, mirada):
    c = Vector(CAB + K * OJO * (1, s, 1))
    M0 = Matrix.Translation(c) @ base_cara(s * 27, 8)
    # globo: dirección +X local
    nu, nv = 72, 56
    th = np.linspace(0, math.radians(100), nv)
    ph = np.linspace(0, 2 * math.pi, nu, endpoint=False)
    T, F = np.meshgrid(th, ph, indexing="ij")
    v = np.c_[np.cos(T).ravel(), (np.sin(T) * np.cos(F)).ravel(), (np.sin(T) * np.sin(F)).ravel()]
    caras = [(i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j)
             for i in range(nv - 1) for j in range(nu)]
    r = np.degrees(T).ravel()
    ang = F.ravel()
    fib = .5 + .5 * np.sin(ang * 23 + 3 * np.sin(ang * 7)) * np.sin(r * .5)
    oliva, ambar = np.array((.36, .38, .10)), np.array((.47, .34, .08))
    col = oliva * (.75 + .5 * fib[:, None])
    k = np.clip(1 - (r - 14) / 16, 0, 1)[:, None] * .6
    col = col * (1 - k) + ambar * k
    col *= np.clip((58 - r) / 9, .04, 1)[:, None]
    pup = np.hypot(v[:, 1] / math.sin(math.radians(12)), v[:, 2] / math.sin(math.radians(38))) < 1
    if CARICATURA:                                   # iris liso, pupila grande y dos brillos
        col[:] = np.array((.50, .60, .07))
        col[r < 30] = (.66, .70, .12)
        col[r > 50] = (.16, .20, .02)
        pup = np.hypot(v[:, 1] / .36, v[:, 2] / .56) < 1
    col[pup] = .002
    if CARICATURA:
        col[np.hypot(v[:, 1] + .20, v[:, 2] - .24) < .17] = 1
        col[np.hypot(v[:, 1] - .20, v[:, 2] + .26) < .08] = 1
    o = objeto("ojo", v * R_OJO * K, caras, MAT["ojo"])
    poner_color(o.data, col)
    o.matrix_world = M0 @ base_cara(mirada[0], mirada[1])
    # párpados: casquete con hueco almendrado
    nu, nv = 96, 14
    ph = np.linspace(0, 2 * math.pi, nu, endpoint=False)
    a, b = math.radians(57), math.radians(38) * abierto
    incl = math.radians(13 + 4 * GRUNONA) * s      # rabillo del ojo hacia arriba
    vs, cs = [], []
    for i in range(nv):
        f = i / (nv - 1)
        cx, cz = np.cos(ph), np.sin(ph)
        alm = np.sign(cz) * np.abs(cz) ** 1.25 * np.where(cz > 0, .80, .92)
        # ceño: el párpado de arriba cae recto hacia la nariz
        tope = np.maximum(0, .30 + .34 * cx * s) + .5 * (1 - GRUNONA)
        alm = np.where(cz > 0, np.minimum(alm, tope), alm)
        y0, z0 = a * cx, b * alm
        y1, z1 = math.radians(92) * cx, math.radians(92) * cz
        yy, zz = y0 + (y1 - y0) * f ** 1.2, z0 + (z1 - z0) * f ** 1.2
        yy, zz = yy * math.cos(incl) - zz * math.sin(incl), yy * math.sin(incl) + zz * math.cos(incl)
        g = np.hypot(yy, zz) + 1e-9
        rr = R_OJO * K * (1.035 + .05 * math.sin(math.pi * min(1, f * 2.5)))
        vs.append(np.c_[np.cos(g), np.sin(g) * yy / g, np.sin(g) * zz / g] * rr)
        borde = np.array((.02, .012, .012)) if s > 0 else np.array((.42, .20, .18))
        fuera = NEGRO if s > 0 else BLANCO
        w = min(1, f * 4)
        if CARICATURA:                               # línea del ojo bien marcada
            borde, w = np.array((.015, .010, .010)), float(f > .22)
        cs.append(np.tile(borde * (1 - w) + fuera * w, (nu, 1)))
    caras = [(i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j)
             for i in range(nv - 1) for j in range(nu)]
    q = objeto("parpado", np.vstack(vs), caras, MAT["parpado"])
    poner_color(q.data, np.vstack(cs))
    q.matrix_world = M0
    return [o, q]


def oreja(s):
    """Lámina en forma de cucurucho abierto hacia delante y hacia fuera."""
    nu, nv = 25, 30
    v, col = [], []
    for capa in (0, 1):
        for i in range(nv):
            t = i / (nv - 1)
            an = OREJA_ANCHO * (1 - t ** 1.35) ** .72 * (1 + .10 * t) + .002    # triangular, de punta suave
            for j in range(nu):
                u = j / (nu - 1) * 2 - 1
                fondo = .74 * OREJA_ANCHO * (1 - t) ** .7 * (1 - u * u)
                v.append((-fondo - capa * .006 + .012 * t, an * u, OREJA_ALTO * t))
                rosa = ROSA * .9 + BLANCO * .1 if not capa else BLANCO
                orilla = np.clip((abs(u) - .72) / .2, 0, 1)
                col.append(rosa * (1 - orilla) + BLANCO * orilla)
    idx = lambda c, i, j: c * nu * nv + i * nu + j
    caras = []
    for c in (0, 1):
        for i in range(nv - 1):
            for j in range(nu - 1):
                q = (idx(c, i, j), idx(c, i, j + 1), idx(c, i + 1, j + 1), idx(c, i + 1, j))
                caras.append(q if c == 0 else q[::-1])
    for i in range(nv - 1):
        for j, g in ((0, 1), (nu - 1, -1)):
            q = (idx(0, i, j), idx(0, i + 1, j), idx(1, i + 1, j), idx(1, i, j))
            caras.append(q[::g])
    o = objeto("oreja", np.array(v) * K, caras, MAT["oreja"])
    poner_color(o.data, np.array(col))
    c = Vector(CAB + K * np.array((-.012, s * .078, .062)))
    o.matrix_world = (Matrix.Translation(c) @ Matrix.Rotation(-s * math.radians(24 + 7 * GRUNONA), 4, "X")
                      @ Matrix.Rotation(s * math.radians(26), 4, "Z") @ Matrix.Rotation(math.radians(-4), 4, "Y"))
    return o


def hilo(nombre, tiras, radio, mat):
    c = bpy.data.curves.new(nombre, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", radio, 2
    for t in tiras:
        s = c.splines.new("POLY")
        s.points.add(len(t) - 1)
        for k, q in enumerate(t):
            s.points[k].co = (*q, 1)
            s.points[k].radius = 1 - .8 * k / (len(t) - 1) if nombre == "bigotes" else 1
    c.materials.append(mat)
    o = bpy.data.objects.new(nombre, c)
    bpy.context.scene.collection.objects.link(o)
    return o


def detalles(lengua):
    c = lambda q: CAB + K * np.array(q)
    ob = []
    tiras = []
    for s in (-1, 1):
        for i in ((0, 2, 4) if CARICATURA else range(8)):
            b = np.array((.138, s * .045, -.052 - .012 * (i % 3)))
            d = np.array((.25 - .10 * (i // 3), s * 1.0, .28 - .13 * i + .1 * (i % 2)))
            d /= np.linalg.norm(d)
            L = (.20 + .03 * (i % 3)) * (.72 if CARICATURA else 1)
            tiras.append([c(b + d * L * t + np.array((-.05, 0, -.06)) * t * t) for t in np.linspace(0, 1, 9)])
        for i in range(0 if CARICATURA else 3):
            b = np.array((.085, s * .05, .062))
            d = np.array((.3, s * (.25 + .2 * i), .9))
            tiras.append([c(b + d * .10 * t + np.array((-.04, 0, 0)) * t * t) for t in np.linspace(0, 1, 6)])
    ob.append(hilo("bigotes", tiras, .0042 if CARICATURA else .0011, MAT["bigote"]))
    boca = [[c((.1765 - .012 * t, 0, -.050 - .018 * t)) for t in (0, .5, 1)]]
    for s in (-1, 1):
        boca.append([c((.166 - .036 * t * t, s * .040 * t, -.068 - .013 * math.sin(math.pi * t * .8) - .012 * GRUNONA * t * t))
                     for t in np.linspace(0, 1, 8)])
    ob.append(hilo("boca", boca, .0062 if CARICATURA else .0022, MAT["boca"]))
    # nariz: elipsoide rosado con las aletas hundidas
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
    for v in bm.verts:
        x, y, z = v.co
        an = 1.0 if z > 0 else 1 + .75 * z
        v.co = (x * .011, y * .0175 * an, z * .0125)
    me = bpy.data.meshes.new("nariz")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MAT["nariz"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    n = bpy.data.objects.new("nariz", me)
    bpy.context.scene.collection.objects.link(n)
    n.matrix_world = Matrix.Translation(c((.176, 0, -.037))) @ Matrix.Scale(K * (1.45 if CARICATURA else 1), 4)
    ob.append(n)
    if lengua:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        me = bpy.data.meshes.new("lengua")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(MAT["lengua"])
        g = bpy.data.objects.new("lengua", me)
        bpy.context.scene.collection.objects.link(g)
        g.matrix_world = Matrix.Translation(c((.165, 0, -.088))) @ Matrix.Rotation(.9, 4, "Y") @ Matrix.Diagonal((.034, .018, .006, 1))
        ob.append(g)
    return ob


# -- pelo: mechones calculados sobre la malla ya posada -------------------------------------
class Pelo:
    """Raíces fijas en la malla en reposo: no parpadea de un fotograma a otro."""

    def __init__(self, o, n, color_largo, peinado, seg=5, grosor=.0017):
        me = o.data
        me.calc_loop_triangles()
        tri = np.empty(len(me.loop_triangles) * 3, int)
        me.loop_triangles.foreach_get("vertices", tri)
        self.tri, self.seg, self.grosor = tri.reshape(-1, 3), seg, grosor
        v = self.vert(me)
        A, B, C = (v[self.tri[:, k]] for k in range(3))
        area = np.linalg.norm(np.cross(B - A, C - A), axis=1)
        f = rng.choice(len(self.tri), n, p=area / area.sum())
        r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
        bar = np.c_[1 - r1, r1 * (1 - r2), r1 * r2]
        raiz = (v[self.tri[f]] * bar[:, :, None]).sum(1)
        col, largo = color_largo(raiz, f)
        ok = largo > 0
        self.f, self.bar, raiz = f[ok], bar[ok], raiz[ok]
        self.raiz = raiz
        n = ok.sum()
        self.col = np.clip(col[ok] * (1 + .10 * rng.standard_normal((n, 1))), 0, .985)
        self.largo = largo[ok] * rng.uniform(.65, 1.15, n)
        E = self.marco(v)
        nor = E[:, :, 2]
        d = peinado(raiz)
        d = d - (d * nor).sum(1)[:, None] * nor
        d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
        w = np.c_[ruido(raiz, 30, 1), ruido(raiz, 30, 4), ruido(raiz, 30, 7)] * .34
        w += rng.normal(0, .13, (n, 3))
        self.d = np.einsum("nij,ni->nj", E, d + w)          # en coordenadas del triángulo
        self.alza = rng.uniform(.16, .36, n)

    @staticmethod
    def vert(me):
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        return v.reshape(-1, 3).astype(float)

    def marco(self, v):
        A, B, C = (v[self.tri[self.f, k]] for k in range(3))
        e = B - A
        e /= np.linalg.norm(e, axis=1)[:, None] + 1e-12
        n = np.cross(e, C - A)
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        return np.stack((e, np.cross(n, e), n), 2)

    def crear(self, me, mat, M=None, suelo=True, solo=None):
        """solo: máscara de los pelos que se crean."""
        v = self.vert(me)
        if M is not None:
            R = np.array(M)
            v = v @ R[:3, :3].T + R[:3, 3]
        raiz = (v[self.tri[self.f]] * self.bar[:, :, None]).sum(1)
        E = self.marco(v)
        nor = E[:, :, 2]
        d = np.einsum("nij,nj->ni", E, self.d)
        t = np.linspace(0, 1, self.seg)[None, :, None]
        L = self.largo[:, None, None]
        p = raiz[:, None] + L * (d[:, None] * t * (.75 + .25 * t)
                                 + nor[:, None] * (self.alza[:, None, None] * t * (1.25 - .75 * t)))
        p[:, :, 2] -= (L * .14 * t * t)[:, :, 0]             # peso
        if suelo:
            p[:, :, 2] = np.maximum(p[:, :, 2], .002)
        color = self.col
        if solo is not None:
            p, color = p[solo], color[solo]
        n = len(p)
        h = bpy.data.hair_curves.new("pelo")
        h.add_curves([self.seg] * n)
        h.attributes["position"].data.foreach_set("vector", p.astype(np.float32).ravel())
        r = h.attributes.get("radius") or h.attributes.new("radius", "FLOAT", "POINT")
        g = self.grosor * np.linspace(1, .15, self.seg)
        r.data.foreach_set("value", np.tile(g, n).astype(np.float32))
        c = h.attributes.new("col", "FLOAT_COLOR", "CURVE")
        c.data.foreach_set("color", np.c_[color, np.ones(n)].astype(np.float32).ravel())
        h.materials.append(mat)
        o = bpy.data.objects.new("pelo", h)
        bpy.context.scene.collection.objects.link(o)
        return o


def peinado(p):
    """Hacia atrás y hacia abajo; en la cara, del hocico hacia la nuca."""
    n = len(p)
    d = np.tile((-1.0, 0, -.35), (n, 1))
    d[:, 2] -= .9 * (p[:, 2] < .62)
    d[(p[:, 0] > .25) & (p[:, 2] < .86)] = (-.25, 0, -1)
    h = p - CAB
    c = (h[:, 0] > -.13) & (p[:, 2] > .88)
    v = h[c] - np.array((.19, 0, -.04))
    v[:, 0] -= .05
    d[c] = v / (np.linalg.norm(v, axis=1)[:, None] + 1e-6)
    return d


MAT = {}


class Morgana:
    def __init__(self, densidad=150000):
        MAT.update(ojo=mat_color("ojo", (1, 1, 1), .06, True), parpado=mat_color("parpado", (1, 1, 1), .55, True),
                   oreja=mat_color("oreja", (1, 1, 1), .6, True), pelo=mat_color("pelo", (1, 1, 1), .5, True, True),
                   bigote=mat_color("bigote", (.95, .95, .93), .3), boca=mat_color("boca", (.16, .06, .06), .6),
                   nariz=mat_color("nariz", (.74, .33, .32), .35), lengua=mat_color("lengua", (.75, .22, .25), .35))
        if CARICATURA:
            MAT.update(contorno=mat_contorno(), bigote=mat_color("bigote", (.10, .08, .09)),
                       boca=mat_color("boca", (.022, .012, .012)), nariz=mat_color("nariz", (.90, .22, .25)))
        else:
            o = MAT["oreja"].node_tree.nodes["Principled BSDF"]
            o.inputs["Subsurface Weight"].default_value = .35
            o.inputs["Subsurface Scale"].default_value = .03
            MAT["ojo"].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 1
        self.o = cuerpo()
        self.o.data.calc_loop_triangles()
        col, _ = pelaje(Pelo.vert(self.o.data))
        poner_color(self.o.data, col)
        if CARICATURA:
            contornear(self.o, CONTORNO)
        self.pelo = None if CARICATURA else Pelo(self.o, densidad, lambda p, f: pelaje(p), peinado)
        self.oreja = {}
        for s in (-1, 1):
            e = oreja(s)
            M = e.matrix_world.copy()
            me = e.data
            me.transform(M)
            e.matrix_world = Matrix()
            dentro = len(me.vertices) // 2
            if CARICATURA:
                contornear(e, CONTORNO / CABEZA)
                self.oreja[s] = (e, None)
                continue

            def cl(p, f, s=s, me=me):
                tri = np.empty(len(me.loop_triangles) * 3, int)
                me.loop_triangles.foreach_get("vertices", tri)
                es = tri.reshape(-1, 3)[f].max(1) < dentro
                borde = rng.random(len(p)) < .10
                return (np.tile(BLANCO, (len(p), 1)),
                        np.where(es, np.where(borde, .026, 0), .010))
            arriba = np.array((-.2, s * .35, 1.0))
            self.oreja[s] = (e, Pelo(e, 9000, cl, lambda p: np.tile(arriba, (len(p), 1)), grosor=.0012))
        self.esqueleto()
        self.temp = []
        # la cola puede ir en una capa aparte: las dos mitades se solapan en la raíz
        for nombre, dentro in (("cola", self.de_cola(self.v0, 0)), ("sin_cola", ~self.de_cola(self.v0, .07))):
            self.o.vertex_groups.new(name=nombre).add(np.flatnonzero(dentro).tolist(), 1, "REPLACE")
        self.corte = self.o.modifiers.new("corte", "MASK")
        self.corte.show_viewport = self.corte.show_render = False

    @staticmethod
    def de_cola(p, desde):
        t, d = en_cola(p)
        return (d < .062 * COLA + .03) & (p[:, 0] < -.575) & (t >= desde)

    def esqueleto(self):
        a = bpy.data.armatures.new("esq")
        self.a = bpy.data.objects.new("esq", a)
        bpy.context.scene.collection.objects.link(self.a)
        bpy.context.view_layer.objects.active = self.a
        bpy.ops.object.mode_set(mode="EDIT")
        for n, (p, i, f) in H.items():
            b = a.edit_bones.new(n)
            b.head, b.tail, b.roll = i, f, 0
            if p:
                b.parent = a.edit_bones[p]
        bpy.ops.object.mode_set(mode="OBJECT")
        # pesos por distancia al hueso, suavizados
        v = Pelo.vert(self.o.data)
        nombres = list(H)
        radio = {"cadera": .19, "lomo": .20, "pecho": .18, "cuello": .12, "cabeza": .13}
        D = []
        for n in nombres:
            i, f = (np.array(H[n][k]) for k in (1, 2))
            u = np.clip((v - i) @ (f - i) / ((f - i) @ (f - i)), 0, 1)
            d = np.linalg.norm(v - i - u[:, None] * (f - i), axis=1)
            d = d / radio.get(n, .055 if n[:4] != "musl" else .10)
            if n[-1] in "ID" and n[:4] != "cola":           # cada pata, solo su lado
                d += np.where(v[:, 1] * (1 if n[-1] == "I" else -1) < -.005, 5, 0)
            D.append(d)
        D = np.array(D).T
        W = 1 / (D + .05) ** 6
        W /= W.sum(1)[:, None]
        e = np.empty(len(self.o.data.edges) * 2, int)
        self.o.data.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        gr = np.bincount(e.ravel(), minlength=len(v))[:, None]
        for _ in range(14):
            S = np.zeros_like(W)
            np.add.at(S, e[:, 0], W[e[:, 1]])
            np.add.at(S, e[:, 1], W[e[:, 0]])
            W = .5 * W + .5 * S / gr
        rig = np.clip((v[:, 0] - .50) / .07, 0, 1) * (v[:, 2] > .86)   # la cabeza no se deforma
        W *= (1 - rig)[:, None]
        W[:, nombres.index("cabeza")] += rig
        self.W, self.v0, self.nombres = W, v, nombres

    def posar(self, pose, ojos=1.0, mirada=(0, 0), lengua=False, parte=None, orejas=0):
        """pose: hueso -> ángulo en el plano XZ (0 delante, 90 arriba) o (ángulo, lateral).

        "origen" mueve la cadera; "cabeza" es (guiñada, cabeceo, ladeo) absolutos.
        """
        for o in self.temp:
            d = o.data
            bpy.data.objects.remove(o)
            if d.users == 0:
                getattr(bpy.data, {"Mesh": "meshes", "Curve": "curves", "Curves": "hair_curves"}[type(d).__name__]).remove(d)
        self.temp = []
        G = {}
        pose = dict(pose)
        for n, (padre, i, f) in H.items():
            i, f = Vector(i), Vector(f)
            base = G[padre] if padre else Matrix.Translation(Vector(pose.get("origen", (0, 0, 0))))
            cab = base @ i
            if n == "cabeza":
                cab.z += pose.get("sube_cabeza", 0)
            for a0_, b0_, c0_, polo in (("brazo", "ante", "mano", (-1, 0, -.15)), ("muslo", "pierna", "tarso", (1, 0, .3))):
                q = pose.get("ik_" + c0_ + n[-1]) if n[:-1] == a0_ else None
                if q:                                     # q = (punta, ángulo del último tramo[, polo])
                    L = [(Vector(H[h + n[-1]][2]) - Vector(H[h + n[-1]][1])).length for h in (a0_, b0_, c0_)]
                    ang = math.radians(q[1])
                    u = Vector((math.cos(ang), 0, math.sin(ang)))
                    B = Vector(q[0]) - u * L[2]
                    D = B - cab
                    d = min(max(D.length, abs(L[0] - L[1]) + .01), L[0] + L[1] - .004)
                    e = D.normalized()
                    w = Vector(q[2] if len(q) > 2 else polo)
                    w = (w - e * w.dot(e)).normalized()
                    k = (L[0] ** 2 + d * d - L[1] ** 2) / (2 * d)
                    m = cab + e * k + w * math.sqrt(max(0, L[0] ** 2 - k * k))
                    pose[n] = tuple((m - cab).normalized())
                    pose[b0_ + n[-1]] = tuple((cab + e * d - m).normalized())
                    pose[c0_ + n[-1]] = tuple(u)
            if n == "cabeza" and n in pose:
                y, p, r = pose[n]
                R = (Matrix.Rotation(math.radians(y), 4, "Z") @ Matrix.Rotation(math.radians(-p), 4, "Y")
                     @ Matrix.Rotation(math.radians(r), 4, "X"))
            elif n in pose:
                a = pose[n]
                d0 = (f - i).normalized()
                if isinstance(a, tuple) and len(a) == 3:
                    v_ = Vector(a).normalized()
                    a = (math.degrees(math.atan2(v_.z, v_.x)), math.degrees(math.asin(max(-1, min(1, v_.y)))))
                a, lat = a if isinstance(a, tuple) else (a, None)
                if lat is None:
                    lat = math.degrees(math.asin(max(-1, min(1, d0.y))))
                a, lat = math.radians(a), math.radians(lat)
                d1 = Vector((math.cos(a) * math.cos(lat), math.sin(lat), math.sin(a) * math.cos(lat)))
                # giro mínimo desde el hueso padre: la cola y las patas no se retuercen
                Rp = base.to_3x3()
                R = ((Rp @ d0).rotation_difference(d1).to_matrix() @ Rp).to_4x4()
            else:
                R = base.to_3x3().to_4x4()
            G[n] = Matrix.Translation(cab) @ R @ Matrix.Scale(CABEZA if n == "cabeza" else 1, 4) @ Matrix.Translation(-i)
        M = np.array([np.array(G[n]) for n in self.nombres])
        T = np.einsum("vb,bij->vij", self.W, M)
        v = np.einsum("vij,vj->vi", T[:, :3, :3], self.v0) + T[:, :3, 3]
        self.o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
        self.o.data.update()
        self.G = G
        C = G["cabeza"]
        self.corte.show_viewport = self.corte.show_render = parte is not None
        solo = None
        if parte:                                     # "cola" o "sin_cola"
            self.corte.vertex_group = parte
            if self.pelo:
                solo = self.de_cola(self.pelo.raiz, 0) if parte == "cola" else ~self.de_cola(self.pelo.raiz, .07)
        for e, _ in self.oreja.values():
            e.hide_render = parte == "cola"
        if parte == "cola":
            self.temp = [self.pelo.crear(self.o.data, MAT["pelo"], solo=solo)] if self.pelo else []
            return v
        piezas = ojo(1, ojos, mirada) + ojo(-1, ojos, mirada) + detalles(lengua)
        for o in piezas:
            o.matrix_world = C @ o.matrix_world
        self.temp += piezas + ([self.pelo.crear(self.o.data, MAT["pelo"], solo=solo)] if self.pelo else [])
        for s, (e, pe) in self.oreja.items():
            b = Matrix.Translation(Vector(CAB + K * np.array((-.012, s * .078, .062))))
            C_ = C @ b @ Matrix.Rotation(-s * orejas * .6, 4, "X") @ Matrix.Rotation(-orejas, 4, "Y") @ b.inverted()
            e.matrix_world = C_                       # orejas: radianes hacia atrás
            if pe:
                self.temp.append(pe.crear(e.data, MAT["pelo"], C_))
        return v


def escena(ancho, alto, muestras):
    sc = bpy.context.scene
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = muestras, True
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = sc.cycles.transmission_bounces = sc.cycles.glossy_bounces = 24
    sc.cycles.transparent_max_bounces, sc.cycles.sample_clamp_indirect = 8, 6
    if CARICATURA:                                  # colores planos: ni rebotes ni ruido que limpiar
        sc.cycles.use_denoising, sc.cycles.max_bounces = False, 0
        sc.cycles.transparent_max_bounces = 32
    r.threads_mode, r.threads = "FIXED", 4          # no forzar el portátil
    r.use_persistent_data = False
    r.film_transparent = True
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    r.resolution_x, r.resolution_y, r.resolution_percentage = ancho, alto, 100
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.80, .88, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .36
    luces = bpy.data.objects.new("luces", None)
    sc.collection.objects.link(luces)
    for pos, e, tam, c in (((1.9, -2.3, 4.4), 150, 1.1, (1, .95, .88)), ((-2.8, -2.4, 1.3), 14, 2.5, (.85, .92, 1)),
                           ((-1.5, 3.0, 3.0), 60, 1.5, (1, .97, .92))):
        d = bpy.data.lights.new("l", "AREA")
        d.energy, d.size, d.color = e, tam, c
        o = bpy.data.objects.new("l", d)
        o.location = pos
        o.rotation_euler = (Vector((0, 0, .6)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        o.parent = luces
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam, luces


def apuntar(cam, luces, azimut, centro, escala, altura=8):
    """azimut 0: se ve su lado derecho (mira a la derecha); 180: el izquierdo; 90: de frente."""
    a, e = math.radians(azimut - 90), math.radians(altura)
    d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    c = Vector(centro)
    cam.location = c + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = escala
    luces.rotation_euler = (0, 0, math.radians(azimut))
    L = cam.rotation_euler.to_matrix() @ Vector((-.35, .80, .50))
    for m in bpy.data.materials:                    # la sombra sigue a la cámara
        if CARICATURA and m.node_tree and "luz" in m.node_tree.nodes:
            m.node_tree.nodes["luz"].inputs[1].default_value = L


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--") + 1:]
    salida, ancho, muestras, vistas = arg[0], int(arg[1]), int(arg[2]), arg[3:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    t = time.time()
    g = Morgana()
    cam, luces = escena(ancho, ancho, muestras)
    g.posar({})
    print("MODELO", len(g.o.data.vertices), "vertices", round(time.time() - t, 1), "s", flush=True)
    V = {"derecha": (0, (-.12, 0, .62), 2.1), "izquierda": (180, (-.12, 0, .62), 2.1), "frente": (90, (0, 0, .68), 1.6),
         "cara": (90, (.6, 0, 1.06), .62), "tres": (40, (0, 0, .65), 1.9)}
    for q in vistas:
        t = time.time()
        apuntar(cam, luces, *V[q])
        bpy.context.scene.render.filepath = f"{salida}/{q}.png"
        bpy.ops.render.render(write_still=True)
        print("VISTA", q, round(time.time() - t, 1), "s", flush=True)
