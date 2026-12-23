# Objetos do cenário: todos num atlas só → models/props.glb
#   blender -b -P tools/blender/props.py -- all|nome,nome [pasta de prévias]     (só um subconjunto = prévia, não exporta)
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
from mathutils import Vector, Matrix, Euler

ARGS = sys.argv[sys.argv.index('--') + 1:]
WANT = ARGS[0]; PREV = ARGS[1] if len(ARGS) > 1 else None
PI = math.pi
WOOD, WOOD2, IRON, STEEL, RUST = 0x7d5a38, 0x5f4329, 0x34373a, 0x8b8f90, 0x6e3a1d
CONC, BLACK, WHITE = 0x9a968c, 0x141516, 0xd8d4c8


def prop_mat():
    """Tinta da peça + ferrugem, aresta gasta, sujeira e cantos arredondados no bake (nó Bevel)."""
    m = bpy.data.materials.get('H_prop')
    if m: return m
    m = bpy.data.materials.new('H_prop'); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    out = N('ShaderNodeOutputMaterial'); bs = N('ShaderNodeBsdfPrincipled'); L(bs.outputs[0], out.inputs[0])
    col = N('ShaderNodeVertexColor'); col.layer_name = 'Col'; mk = N('ShaderNodeVertexColor'); mk.layer_name = 'Msk'
    sep = N('ShaderNodeSeparateColor'); L(mk.outputs[0], sep.inputs[0])
    tc = N('ShaderNodeTexCoord')
    def tex(sc, det=4, st=(1, 1, 1)):
        mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = st; L(tc.outputs['Object'], mp.inputs[0])
        n = N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = sc; n.inputs['Detail'].default_value = det; L(mp.outputs[0], n.inputs['Vector']); return n.outputs[0]
    def rng(v, a, b, c=0, d=1):
        r = N('ShaderNodeMapRange'); L(v, r.inputs[0])
        for i, x in zip((1, 2, 3, 4), (a, b, c, d)): r.inputs[i].default_value = x
        return r.outputs[0]
    def mul(a, b):
        x = N('ShaderNodeMath'); x.operation = 'MULTIPLY'; L(a, x.inputs[0])
        if isinstance(b, (int, float)): x.inputs[1].default_value = b
        else: L(b, x.inputs[1])
        return x.outputs[0]
    def mix(f, a, b):
        x = N('ShaderNodeMix'); x.data_type = 'RGBA'; L(f, x.inputs[0]); L(a, x.inputs[6])
        if isinstance(b, tuple): x.inputs[7].default_value = (*b, 1)
        else: L(b, x.inputs[7])
        return x.outputs[2]
    bev = N('ShaderNodeBevel'); bev.samples = 6; bev.inputs[0].default_value = .012
    geo = N('ShaderNodeNewGeometry')
    dot = N('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; L(bev.outputs[0], dot.inputs[0]); L(geo.outputs['Normal'], dot.inputs[1])
    edge = mul(rng(dot.outputs['Value'], .985, .86), rng(tex(9), .35, .62))
    sc = N('ShaderNodeVectorMath'); sc.operation = 'SCALE'; L(col.outputs[0], sc.inputs[0]); L(rng(tex(5, 6), .3, .7, .8, 1.16), sc.inputs['Scale'])
    c = sc.outputs[0]
    dk = N('ShaderNodeVectorMath'); dk.operation = 'MULTIPLY'; L(c, dk.inputs[0]); dk.inputs[1].default_value = (.4, .34, .27)
    c = mix(mul(rng(tex(2.6, 7, (1, 1, .45)), .46, .68), sep.outputs[2]), c, dk.outputs[0])         # sujeira escorrida
    lt = N('ShaderNodeVectorMath'); lt.operation = 'MULTIPLY_ADD'; L(c, lt.inputs[0]); lt.inputs[1].default_value = (1.5, 1.5, 1.5); lt.inputs[2].default_value = (.05, .05, .05)
    c = mix(mul(edge, sep.outputs[1]), c, lt.outputs[0])                                             # aresta gasta
    rn = tex(3.4, 9)
    ad = N('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; L(sep.outputs[0], ad.inputs[0]); ad.inputs[1].default_value = .5; L(rn, ad.inputs[2])
    rcol = mix(rng(tex(40, 3), .35, .65), sc.outputs[0], (.11, .035, .012)); rcol2 = mix(rng(tex(18, 4), .4, .6), rcol, (.27, .1, .03))
    c = mix(mul(rng(ad.outputs[0], .72, .8), rng(sep.outputs[0], 0, .05)), c, rcol2)                 # ferrugem
    em = N('ShaderNodeEmission'); em.name = 'EMIT'; L(c, em.inputs[0]); L(c, bs.inputs['Base Color'])
    bump = N('ShaderNodeBump'); bump.inputs['Distance'].default_value = .006; bump.inputs['Strength'].default_value = .35
    L(tex(55, 4), bump.inputs['Height']); L(bev.outputs[0], bump.inputs['Normal']); L(bump.outputs[0], bs.inputs['Normal'])
    return m


class Prop:
    def __init__(s, name): s.name = name; s.hi = []; s.lo = []; s.res = 1; s.extr = .05; s.ao = .35; s.multi = False

    def _mesh(s, v, f, col, wear, slot, low, hi=True, smooth=40, col2=None):
        out = []
        for is_lo in (False, True):
            if (is_lo and not low) or (not is_lo and not hi): continue
            me = bpy.data.meshes.new(s.name); me.from_pydata([tuple(x) for x in to_bl(np.array(v, F))], [], f); me.update()
            me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(smooth))
            o = bpy.data.objects.new(s.name, me); bpy.context.scene.collection.objects.link(o)
            if is_lo: s.lo.append((o, slot))
            else:
                c = np.array(srgb(col), F) if isinstance(col, int) else np.array(col, F)
                paint(o, c); mk(o, wear); o.data.materials.append(prop_mat()); s.hi.append(o)
            out.append(o)
        return out

    def box(s, size, pos, col=WOOD, rot=(0, 0, 0), wear=(0, .6, .6), slot='base', low=True, taper=(1, 1), shift=(0, 0), hi=True):
        w, h, d = np.array(size) / 2; R = Euler([math.radians(a) for a in rot], 'YXZ').to_matrix()
        v = []
        for y in (-h, h):
            k = taper if y > 0 else (1, 1); o = shift if y > 0 else (0, 0)
            for x, z in ((-w, -d), (w, -d), (w, d), (-w, d)): v.append(tuple(R @ Vector((x * k[0] + o[0], y, z * k[1] + o[1])) + Vector(pos)))
        f = [(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)]
        s._mesh(v, f, col, wear, slot, low, hi); return s

    def lathe(s, prof, pos, col=STEEL, axis='y', seg=12, hseg=36, wear=(0, .6, .5), slot='base', low=True, rot=(0, 0, 0), hi=True, smooth=35, lowprof=None, arc=2 * PI, start=0):
        """Perfil [(raio, altura)] girado em torno do eixo."""
        R = Euler([math.radians(a) for a in rot], 'YXZ').to_matrix()
        if axis == 'x': R = R @ Matrix(((0, 1, 0), (-1, 0, 0), (0, 0, 1)))
        if axis == 'z': R = R @ Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
        for sg, l, h, pr in ((hseg, False, hi, prof), (seg, low, False, lowprof or prof)):
            if not (l or h): continue
            full = arc > 2 * PI - .01; n = sg if full else sg + 1; v = []; f = []
            for r, y in pr:
                for j in range(n): a = start + arc * j / sg; v.append(tuple(R @ Vector((math.sin(a) * r, y, math.cos(a) * r)) + Vector(pos)))
            for i in range(len(pr) - 1):
                for j in range(sg):
                    k = (j + 1) % n; a, b, c, d = i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j
                    if pr[i][0] < 1e-5: f.append((a, c, d))
                    elif pr[i + 1][0] < 1e-5: f.append((a, b, d))
                    else: f.append((a, b, c, d))
            s._mesh(v, f, col, wear, slot, l, h, smooth)
        return s

    def cyl(s, r, h, pos, col=STEEL, r2=None, **k):
        r2 = r if r2 is None else r2; return s.lathe([(0, -h / 2), (r, -h / 2), (r2, h / 2), (0, h / 2)], pos, col, **k)

    def tube(s, pts, r, col=IRON, seg=6, low=True, **k):
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = Vector(a), Vector(b); d = b - a; q = Vector((0, 1, 0)).rotation_difference(d.normalized()).to_euler('YXZ')
            s.lathe([(0, -d.length / 2 - r * .3), (r, -d.length / 2 - r * .3), (r, d.length / 2 + r * .3), (0, d.length / 2 + r * .3)], (a + b) / 2, col, seg=seg, hseg=14, low=low, rot=[math.degrees(x) for x in (q.x, q.y, q.z)], **k)
        return s

    def sdf(s, fn, lo, hi, vox, tris, col, wear=(0, .3, .4), slot='base', low=True, keep=.01):
        h = sculpt(s.name, fn, lo, hi, vox, keep); v = verts(h); p = [v[:, 0], v[:, 1], v[:, 2]]
        paint(h, col(p) if callable(col) else np.array(srgb(col), F)); mk(h, wear(p) if callable(wear) else wear)
        h.data.materials.append(prop_mat()); s.hi.append(h)
        if low:
            s.multi = True; l = decimate(h, tris)
            for _ in range(4):  # tecido e folhas finos param cedo: repete até chegar perto da meta
                if len(l.data.polygons) < tris * 1.25: break
                l = decimate(l, tris)
            s.lo.append((l, slot))
        return s


def mk(o, w):
    n = len(o.data.vertices); a = np.ones((n, 4), F); a[:, :3] = w
    at = o.data.color_attributes.new('Msk', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', a.ravel())


REG = {}
def prop(f): REG[f.__name__] = f; return f
def tone(h, k): return np.array(srgb(h), F) * k


# ============================================================  saqueáveis
@prop
def caixa(p):
    p.res = 1.3; rnd = np.random.default_rng(1)
    p.box((.92, .92, .92), (0, .5, 0), 0x4a3420, wear=(0, .2, .9))
    for i in range(5):
        y = .12 + i * .19
        for s in (-1, 1):
            k = rnd.uniform(.8, 1.15); p.box((.88, .175, .02), (0, y, s * .468), tone(WOOD, k), low=False); p.box((.02, .175, .88), (s * .468, y, 0), tone(WOOD, k * rnd.uniform(.85, 1.1)), low=False)
        p.box((.175, .02, .92), ((i - 2) * .19, .968, 0), tone(WOOD, rnd.uniform(.85, 1.15)), low=False)
    for s in (-1, 1):
        for t in (-1, 1):
            p.box((.12, 1.0, .12), (s * .44, .5, t * .44), tone(WOOD, 1.12)); p.box((.77, .11, .06), (0, .5 + s * .445, t * .47), tone(WOOD, 1.05)); p.box((.06, .11, .77), (t * .47, .5 + s * .445, 0), tone(WOOD, 1.0))
            for y in (.07, .93): p.box((.13, .07, .13), (s * .442, y, t * .442), IRON, wear=(.5, 1, .3), low=False)
        p.box((1.04, .1, .035), (0, .5, s * .478), tone(WOOD, .95), (0, 0, s * 44)); p.box((.035, .1, 1.04), (s * .478, .5, 0), tone(WOOD, .95), (s * 44, 0, 0))
    p.box((.96, .035, .1), (0, .992, .3), tone(WOOD, 1.1)); p.box((.96, .035, .1), (0, .992, -.3), tone(WOOD, 1.1))


@prop
def armario(p):
    C = 0x5f7472
    p.box((.98, 1.92, .54), (0, 1.0, -.02), C, wear=(.42, .8, .7)); p.box((1.0, .06, .6), (0, .05, 0), IRON, wear=(.6, .5, .8)); p.box((1.02, .05, .6), (0, 1.975, 0), tone(C, .85), wear=(.5, .9, .6))
    p.box((.94, 1.84, .03), (0, 1.0, .25), BLACK, low=False)
    p.box((.465, 1.84, .045), (-.238, 1.0, .272), C, wear=(.42, .9, .7)); p.box((.465, 1.84, .045), (.262, 1.0, .305), tone(C, 1.04), (0, -9, 0), wear=(.5, .9, .7))
    for s, z, r in ((-1, .298, 0), (1, .333, -9)):
        for i in range(5): p.box((.27, .016, .012), (s * .238, 1.79 - i * .045, z), BLACK, (18, r, 0), low=False); p.box((.27, .016, .012), (s * .238, .32 - i * .045, z), BLACK, (18, r, 0), low=False)
        p.box((.36, 1.0, .008), (s * .238, 1.02, z - .004), tone(C, .92), (0, r, 0), wear=(.5, .8, .6), low=False)
        p.box((.03, .19, .05), (s * .07, 1.05, z + .01), STEEL, (0, r, 0), wear=(.2, 1, .2))
    p.box((.12, .05, .006), (-.238, 1.52, .298), WHITE, low=False)


@prop
def lixeira(p):
    C = 0x2f5a3c; W = (.5, .8, .95)
    p.box((1.78, .92, .86), (0, .62, 0), C, wear=W, taper=(1.08, 1.2))
    for x in (-.72, -.36, 0, .36, .72): p.box((.075, .86, .07), (x, .62, .475), tone(C, .92), (9.5, 0, 0), wear=W); p.box((.075, .86, .07), (x, .62, -.475), tone(C, .92), (-9.5, 0, 0), wear=W)
    for s in (-1, 1):
        p.box((.12, .2, .9), (s * .97, .8, 0), tone(C, .85), wear=(.7, .9, .8)); p.box((1.98, .07, .07), (0, 1.06, s * .53), tone(C, .8), wear=(.6, 1, .6))
        p.box((.96, .035, 1.12), (s * .492, 1.135 + (s > 0) * .0, .0), 0x1f2624, (6 if s < 0 else -3, 0, 0), wear=(0, .9, .6))
        for i in range(3): p.box((.05, .03, 1.02), (s * .492 + (i - 1) * .3, 1.158, 0), 0x262e2b, (6 if s < 0 else -3, 0, 0), wear=(0, .9, .4), low=False)
        for t in (-1, 1): p.cyl(.085, .06, (s * .74, .085, t * .3), BLACK, axis='x', seg=8); p.box((.09, .1, .12), (s * .74, .15, t * .3), IRON)
    p.cyl(.025, 1.98, (0, 1.12, -.56), STEEL, axis='x', seg=6, wear=(.5, .8, .4))
    p.box((.4, .26, .004), (-.45, .72, .5), WHITE, (9.5, 0, 0), wear=(.3, .4, 1), low=False)
    p.sdf(lambda q: ell(q, (.35, 1.13, .1), (.3, .12, .28)) + fbm(q, 14, 3, 2) * .05, (.0, .98, -.25), (.75, 1.35, .45), .014, 110, lambda q: mixc(srgb(0x2a2d2b), srgb(0x8a8066), ss(.1, .3, noise(q, 9, 4))), low=True)


def car_body(q, burnt=False):
    x = np.abs(q[0]); y, z = q[1], q[2]
    # carroceria: caixa arredondada com capô e porta-malas em cunha
    top = np.interp(z, [-2.12, -2.0, -1.25, -1.0, 1.0, 1.95, 2.12], [.8, .9, .93, .94, .93, .83, .7]).astype(F)
    side = .93 - .05 * np.maximum(0, np.abs(z) - 1.5) ** 2 * 1.6 - .06 * np.maximum(0, .62 - y) - .1 * np.maximum(0, y - .68)
    d = smax(smax(x - side, np.abs(z) - 2.08 + .1 * x * x, .1), smax(y - top + .03 * x * x, .24 - y, .06), .09)
    # cabine
    zc = .55 * np.maximum(0, y - .9)
    cab = smax(smax(x - (.84 - .3 * (y - .9)), y - 1.5 + .04 * x * x + .05 * (z + .3) ** 2, .1), smax(z - (.82 - zc * 1.75), -1.42 + zc * .95 - z, .1), .08)
    d = smin(d, cab, .035)
    for wz in (1.3, -1.3):
        r = np.sqrt((y - .34) ** 2 + (z - wz) ** 2)
        d = np.maximum(d, -np.maximum(r - .41, .55 - x)); d = smin(d, np.maximum(np.abs(r - .425) - .018, np.maximum(np.abs(x - .9) - .035, .3 - y)), .025)
    return d


def car_glass(q):
    """>0 dentro das janelas (recortes na cabine)."""
    x = np.abs(q[0]); y, z = q[1], q[2]
    zf, zb = .82 - .9625 * (y - .9), -1.42 + .5225 * (y - .9)
    side = np.minimum(np.minimum(y - .97, 1.42 - y), np.minimum(np.minimum(zf - .13 - z, z - zb - .13), np.abs(z + .28) - .035))
    fr = np.minimum(np.minimum(y - .95, 1.42 - y), .7 - .3 * (y - .9) - x)
    return np.where(x > .66 - .28 * (y - .9), side, np.where((z > zf - .3) | (z < zb + .3), fr, -1))


def make_car(p, burnt):
    p.ao = .4; paintc = 0xe8e4de if not burnt else 0x39312c; slot = 'paint' if not burnt else 'base'
    def lines(q):  # vãos de portas, capô e porta-malas
        x = np.abs(q[0]); y, z = q[1], q[2]; g = np.full(x.shape, 1, F)
        for zz in (.78, -.28, -1.2): g = np.where((x > .6) & (y < .99) & (y > .34), np.minimum(g, np.abs(z - zz)), g)
        g = np.where((x > .6) & (z < .78) & (z > -1.2), np.minimum(g, np.abs(y - .36)), g)
        g = np.where((y > .75) & (z > .95), np.minimum(g, np.minimum(np.abs(x - .72), np.abs(z - 1.02))), g)
        return np.where((y > .75) & (z < -1.5), np.minimum(g, np.minimum(np.abs(x - .7), np.abs(z + 1.55))), g)
    def body(q):
        d = car_body(q); d = d + .014 * ss(.012, .004, lines(q)) + .02 * ss(-.004, .006, car_glass(q))
        if burnt: d = d + fbm(q, 5, 3, 3) * .03 + np.maximum(0, noise(q, 7, 8) - .55) * .06; d = np.maximum(d, car_glass(q) * 2)
        return d
    def shell(q):
        d = body(q)
        return np.maximum(d, -(d + .035)) if burnt else d
    def col(q):
        g = car_glass(q); c = np.broadcast_to(np.array(srgb(paintc), F), q[0].shape + (3,)).copy()
        c = mixc(c, srgb(0x15181b), ss(-.012, -.002, g) * (0 if burnt else 1)); c = mixc(c, srgb(0x0c0c0c), ss(.012, .004, lines(q)) * .9)
        c = mixc(c, srgb(0x17181a), (q[1] < .36).astype(F)); 
        if burnt: c = mixc(c, srgb(0x7a4526), ss(.0, .4, fbm(q, 4, 4, 5))); c = mixc(c, srgb(0xa29a90), ss(.3, .6, fbm(q, 6, 3, 9)) * .6)
        return c
    p.sdf(shell, (-1.03, .2, -2.2), (1.03, 1.6, 2.2), .017, 1500 if not burnt else 1700, col, lambda q: np.stack([(.3 if not burnt else .95) * np.ones_like(q[0]), .5 * np.ones_like(q[0]), np.where(car_glass(q) > 0, .2, .75)], -1), slot)
    if not burnt:  # vidros
        p.sdf(lambda q: np.maximum(np.abs(car_body(q) + .012) - .007, -car_glass(q) + .004), (-.95, .93, -1.5), (.95, 1.46, .85), .014, 300, 0x2a363c, (0, .2, .75), 'glass')
    else: p.box((1.3, .5, 2.0), (0, .55, -.3), 0x0d0c0b, wear=(.3, .2, .9)); p.box((.5, .5, .12), (-.4, .95, -.35), 0x241d19, (-14, 0, 0), wear=(.6, .3, .6)); p.box((.5, .5, .12), (.4, .95, -.35), 0x241d19, (-10, 0, 0), wear=(.6, .3, .6))
    dk = 0x232527 if not burnt else 0x241c17
    for z in (2.1, -2.1): p.box((1.84, .2, .14), (0, .45, z), dk, wear=(.3 + burnt * .6, .8, .8)); p.box((.36, .13, .02), (0, .47, z + .08 * np.sign(z)), WHITE if not burnt else dk, low=False)
    if not burnt:
        p.box((.86, .16, .03), (0, .64, 2.075), 0x0e0f10)
        for i in range(4): p.box((.84, .014, .02), (0, .585 + i * .036, 2.095), STEEL, low=False)
    for s in (-1, 1):
        if not burnt:
            p.box((.36, .17, .05), (s * .66, .655, 2.02), 0xd9d6c4, (0, s * 14, 0), wear=(0, .3, .5), slot='glass'); p.box((.34, .16, .05), (s * .68, .72, -2.055), 0x9c2018, (0, -s * 10, 0), wear=(0, .3, .5), slot='glass')
            p.box((.17, .12, .1), (s * 1.0, 1.0, .64), dk)
            for z in (.18, -.72): p.box((.02, .03, .16), (s * .925, .84, z), STEEL, low=False)
        for z in (1.3, -1.3):
            r = .345 if not burnt else .25
            if not burnt: p.lathe([(.15, -.1), (.25, -.115), (r - .02, -.11), (r, -.07), (r, .07), (r - .02, .11), (.25, .115), (.15, .1)], (s * .84, r, z), 0x191919, axis='x', seg=14, lowprof=[(0, -.115), (r, -.1), (r, .1), (0, .115)], wear=(0, .4, .9))
            p.lathe([(0, .1), (.06, .115), (.1, .085), (.19, .085), (.23, .12), (.24, .1), (.24, -.1), (0, -.1)], (s * .845, r, z), 0x7f8385 if not burnt else 0x4d3525, axis='x', seg=12, rot=(0, 0 if s > 0 else 180, 0), low=burnt, wear=(.3 + burnt * .6, .8, .7))
            if not burnt:
                for k in range(5): a = k * 2 * PI / 5; p.cyl(.03, .02, (s * .95, r + math.sin(a) * .15, z + math.cos(a) * .15), 0x0c0c0c, axis='x', low=False)


@prop
def carro(p): p.res = .95; make_car(p, False)
@prop
def carro_queimado(p): p.res = .8; make_car(p, True)


@prop
def militar(p):
    C = 0x4d5434; W = (.3, .9, .7); p.res = 1.1
    p.box((1.54, .5, .94), (0, .29, 0), C, wear=W); p.box((1.58, .22, .98), (0, .66, 0), tone(C, 1.05), wear=W, taper=(.96, .93)); p.box((1.6, .035, 1.0), (0, .545, 0), tone(C, .7), wear=W)
    for x in (-.5, 0, .5): p.box((.09, .52, .97), (x, .29, 0), tone(C, .88), wear=W, low=False); p.box((.09, .03, .92), (x, .775, 0), tone(C, .9), wear=W)
    for s in (-1, 1):
        for x in (-.42, .42): p.box((.1, .16, .035), (x, .55, s * .5), STEEL, wear=(.4, 1, .3)); p.box((.06, .05, .05), (x, .52, s * .505), IRON, low=False)
        p.box((.05, .05, .34), (s * .815, .36, 0), IRON, wear=(.4, 1, .3)); p.box((.03, .14, .42), (s * .785, .38, 0), tone(C, .7)); p.box((.12, .06, .9), (s * .6, .03, 0), WOOD2)
        p.box((.44, .13, .004), (0, .33, s * .474), 0xc9b64a, wear=(.3, .3, 1), low=False)
        for i in range(5): p.box((.035, .09, .004), (-.14 + i * .07, .33, s * .477), 0x23240f, low=False)


@prop
def cofre(p):
    C = 0x4b5257; W = (.25, 1, .5); p.res = 1.1
    p.box((.96, 1.1, .9), (0, .61, -.04), C, wear=W); p.box((1.0, .06, .96), (0, 1.17, -.02), tone(C, .85), wear=W); p.box((1.0, .06, .96), (0, .06, -.02), tone(C, .7), wear=W)
    p.box((.86, 1.0, .02), (0, .61, .412), 0x101214, low=False); p.box((.8, .94, .09), (0, .61, .44), tone(C, 1.12), wear=W); p.box((.66, .8, .012), (0, .61, .49), tone(C, .95), wear=W, low=False)
    p.lathe([(.13, 0), (.13, .035), (.1, .05), (.045, .055), (.04, .09), (0, .09)], (-.12, .72, .485), 0xb9964a, axis='z', seg=12, wear=(0, 1, .3))
    for k in range(24): a = k * PI / 12; p.box((.004, .018, .004), (-.12 + math.sin(a) * .114, .72 + math.cos(a) * .114, .528), BLACK, (0, 0, -math.degrees(a)), low=False)
    p.cyl(.05, .1, (.18, .62, .52), STEEL, axis='z', seg=8, wear=(.1, 1, .3))
    for k in range(3): a = k * 2 * PI / 3 + .3; p.tube([(.18, .62, .565), (.18 + math.sin(a) * .17, .62 + math.cos(a) * .17, .565)], .016, STEEL, wear=(.1, 1, .3))
    for y in (.3, .92): p.cyl(.035, .18, (-.44, y, .46), IRON, seg=8, wear=(.3, 1, .3))
    for s in (-1, 1):
        for t in (-1, 1): p.cyl(.05, .05, (s * .4, .025, t * .36), IRON, seg=6)


@prop
def tesouro(p):
    C, B = 0x4a2a6b, 0xc49a3a; p.res = 1.2; W = (0, .8, .7)
    p.box((1.5, .58, 1.0), (0, .33, 0), C, wear=W, taper=(1.03, 1.05))
    for i in range(3):
        for s in (-1, 1): p.box((1.5, .01, .012), (0, .2 + i * .17, s * (.505 + i * .006)), 0x1d0f2b, low=False)
    p.lathe([(0, -.77), (.52, -.77), (.52, .77), (0, .77)], (0, .62, 0), tone(C, 1.15), axis='x', seg=16, arc=PI, start=PI, wear=W)
    p.box((1.56, .05, 1.08), (0, .615, 0), B, wear=(0, 1, .5))
    for x in (-.7, 0, .7):
        p.lathe([(0, -.055), (.545, -.055), (.545, .055), (0, .055)], (x, .62, 0), B, axis='x', seg=16, arc=PI, start=PI, wear=(0, 1, .5)); p.box((.11, .6, 1.08), (x, .32, 0), B, wear=(0, 1, .5), taper=(1, 1.03))
        for s in (-1, 1):
            for y in (.14, .33, .5): p.cyl(.02, .02, (x, y, s * .555), 0xe8c46a, axis='z', low=False)
    p.box((.26, .3, .09), (0, .6, .56), B, wear=(0, 1, .4)); p.box((.05, .11, .02), (0, .57, .61), BLACK, low=False); p.cyl(.035, .02, (0, .63, .605), BLACK, axis='z', low=False)
    for s in (-1, 1): p.tube([(s * .79, .42, -.16), (s * .87, .34, -.12), (s * .87, .34, .12), (s * .79, .42, .16)], .022, B)


# ============================================================  rua
@prop
def hidrante(p):
    p.res = 1.5; C = 0xe6ddd4; W = (.3, 1, .7)
    p.lathe([(0, 0), (.19, 0), (.19, .05), (.135, .06), (.13, .4), (.165, .42), (.165, .47), (.13, .49), (.12, .58), (.07, .67), (.045, .69), (.045, .74), (0, .74)], (0, 0, 0), C, seg=12, wear=W, slot='paint')
    for s in (-1, 1): p.lathe([(0, -.05), (.06, -.05), (.06, .06), (.08, .065), (.08, .1), (.03, .105), (.03, .13), (0, .13)], (s * .13, .36, 0), C, axis='x', rot=(0, 0 if s > 0 else 180, 0), seg=8, wear=W, slot='paint')
    p.lathe([(0, -.05), (.075, -.05), (.075, .06), (.1, .065), (.1, .1), (.035, .105), (.035, .14), (0, .14)], (0, .32, .12), C, axis='z', seg=10, wear=W, slot='paint')
    for k in range(8): a = k * PI / 4; p.cyl(.013, .02, (math.sin(a) * .165, .06, math.cos(a) * .165), IRON, low=False)


def bag(q, c, r, seed):
    m = [q[i] - F(c[i]) for i in range(3)]; a = np.arctan2(m[0], m[2]); y = m[1] / r
    rad = np.sqrt(m[0] ** 2 + m[2] ** 2)
    f = np.sin(a * 9 + noise(q, 7, seed) * 3) * .06 * ss(-.2, .8, y) + noise(q, 16, seed + 1) * .07
    d = (np.sqrt((rad / (r * (1 + f))) ** 2 + (y / .82) ** 2) - 1) * r * .8
    n = np.maximum(np.maximum(rad - r * (.12 + .28 * np.maximum(0, y - .85)) * (1 + f * 2), y * r - r * 1.08), r * .6 - m[1])
    return np.maximum(smin(d, n, r * .12), -q[1])


@prop
def lixo(p):
    B = [((-.28, .22, .05), .27, 1), ((.24, .24, -.06), .3, 2), ((.02, .2, .34), .24, 3), ((-.02, .52, .02), .23, 4)]
    p.sdf(lambda q: np.minimum(np.minimum(bag(q, *B[0]), bag(q, *B[1])), np.minimum(bag(q, *B[2]), bag(q, *B[3]))), (-.65, -.01, -.45), (.65, .85, .68), .009, 620,
          lambda q: np.where((bag(q, *B[1]) < .012)[..., None], srgb(0x26352a), np.where((bag(q, *B[2]) < .012)[..., None], srgb(0x35332f), srgb(0x17181a))), (0, .9, .5))
    p.box((.34, .26, .28), (.52, .13, .3), 0x9a7a50, (0, 24, 0), wear=(0, .5, .9)); p.box((.2, .012, .26), (.5, .29, .42), 0x9a7a50, (-30, 24, 0), wear=(0, .5, .9)); p.cyl(.045, .16, (-.5, .045, .4), 0x9b9b95, axis='x', seg=7, wear=(.4, .6, .5), rot=(0, 30, 0))


@prop
def banco(p):
    for i in range(4): p.box((1.62, .04, .095), (0, .47, -.14 + i * .115), tone(0x7a5534, 1 - .07 * i), (0, 0, (i == 2) * 1.2))
    for i in range(3): p.box((1.62, .095, .035), (0, .6 + i * .125, -.215 - i * .03), tone(0x7a5534, 1 - .08 * i), (-13, 0, 0))
    for x in (-.66, .66):
        p.box((.055, .46, .055), (x, .23, .2), IRON, wear=(.5, 1, .4)); p.box((.055, .9, .055), (x, .45, -.2), IRON, (-7, 0, 0), wear=(.5, 1, .4)); p.box((.05, .04, .46), (x, .43, 0), IRON); p.box((.05, .035, .42), (x, .66, .0), IRON); p.box((.05, .22, .035), (x, .56, .2), IRON); p.box((.13, .02, .14), (x, .01, .2), IRON); p.box((.13, .02, .14), (x, .01, -.25), IRON)


@prop
def correio(p):
    C = 0xe4e0da; W = (.3, .9, .8)
    p.box((.52, .66, .48), (0, .54, 0), C, wear=W, slot='paint'); p.lathe([(0, -.26), (.24, -.26), (.24, .26), (0, .26)], (0, .87, 0), C, axis='x', seg=14, arc=PI, start=PI, wear=W, slot='paint')
    for s in (-1, 1):
        for t in (-1, 1): p.box((.06, .22, .06), (s * .22, .11, t * .2), IRON, wear=(.6, .8, .6))
    p.box((.4, .15, .03), (0, .93, .215), C, (-28, 0, 0), wear=W, slot='paint'); p.box((.3, .02, .03), (0, .87, .255), STEEL); p.box((.42, .42, .012), (0, .5, .243), tone(C, .85), wear=W, low=False); p.box((.26, .16, .008), (0, .6, .252), WHITE, wear=(0, .3, 1), low=False); p.cyl(.02, .02, (.15, .42, .25), BLACK, axis='z', low=False)


@prop
def placa(p):
    p.cyl(.032, 2.75, (0, 1.375, 0), STEEL, seg=6, wear=(.5, .6, .6)); p.box((.95, .22, .025), (0, 2.6, .02), 0x1f5f3a, wear=(.25, .7, .7)); p.box((.9, .17, .006), (0, 2.6, .034), WHITE, low=False); p.box((.88, .15, .008), (0, 2.6, .034), 0x1f5f3a, wear=(.25, .7, .7), low=False)
    for i, w in enumerate((.1, .07, .12, .09, .06, .11)): p.box((w * .8, .06, .004), (-.32 + i * .125, 2.6, .04), WHITE, low=False)
    p.lathe([(0, -.012), (.3, -.012), (.3, .012), (0, .012)], (0, 2.1, .045), 0x9c1f1a, axis='z', seg=8, hseg=8, wear=(.4, .7, .8), rot=(0, 0, 0)); p.lathe([(.27, .012), (.285, .016), (.255, .016)], (0, 2.1, .045), WHITE, axis='z', hseg=8, low=False)
    for i in range(4): p.box((.075, .13, .004), (-.15 + i * .1, 2.1, .059), WHITE, wear=(0, .2, 1), low=False)


@prop
def poste(p):
    p.lathe([(0, 0), (.17, 0), (.17, .06), (.12, .1), (.1, .55), (.075, .6), (.062, 4.7), (0, 4.7)], (0, 0, 0), 0x3d4346, seg=8, wear=(.35, .6, .6)); p.box((.09, .22, .02), (0, .33, .1), 0x2c3032, low=False)
    p.tube([(0, 4.65, 0), (.14, 4.86, 0), (.45, 4.98, 0), (.8, 5.0, 0)], .04, 0x3d4346, wear=(.35, .6, .5)); p.box((.62, .1, .26), (1.0, 4.98, 0), 0x3d4346, wear=(.3, .7, .5), taper=(.85, .7)); p.box((.52, .03, .22), (1.0, 4.92, 0), 0xb8b49a, low=False)
    p.box((.3, .42, .012), (0, 1.75, .075), WHITE, wear=(0, .3, 1)); p.box((.22, .14, .004), (0, 1.8, .083), 0x5a5a58, low=False)


@prop
def semaforo(p):
    C = 0x2d3133; W = (.3, .7, .6)
    p.lathe([(0, 0), (.18, 0), (.18, .07), (.11, .12), (.085, 4.45), (0, 4.45)], (0, 0, 0), C, seg=8, wear=W); p.tube([(0, 4.3, 0), (3.2, 4.38, 0)], .05, C, wear=W); p.tube([(0, 3.85, 0), (.7, 4.3, 0)], .025, C, wear=W)
    p.box((.3, .95, .24), (2.9, 3.86, 0), 0x1b1d1e, wear=(.1, .9, .5)); p.box((.44, 1.1, .02), (2.9, 3.86, 0), 0x141516, wear=(.1, .9, .5)); p.box((.05, .12, .05), (2.9, 4.37, 0), IRON)
    for q in range(3):
        for s in (-1, 1): p.lathe([(.1, 0), (.105, .02), (.105, .1), (.092, .1), (.092, .02), (0, .02)], (2.9, 4.15 - q * .29, s * .115), 0x101112, axis='z', seg=8, rot=(0, 0 if s > 0 else 180, 0), lowprof=[(.105, 0), (.105, .1), (.09, .1), (.09, .02), (0, .02)])
    p.box((.2, .32, .16), (0, 1.2, .12), 0x3a4043, wear=(.4, .8, .6)); p.box((.12, .16, .1), (.0, 2.6, .12), 0x1b1d1e)


@prop
def poste_luz(p):
    p.res = .8
    p.sdf(lambda q: np.sqrt(q[0] ** 2 + q[2] ** 2) - (.155 - .008 * q[1]) + np.abs(noise(q, (26, 1.6, 26), 3)) * .012 + np.maximum(0, np.abs(q[1] - 3.3) - 3.3), (-.2, -.01, -.2), (.2, 6.65, .2), .02, 150, lambda q: mixc(srgb(0x5b4632), srgb(0x32261b), ss(.0, .5, noise(q, (30, 2, 30), 6)) + ss(1.2, 0, q[1]) * .5), (0, .3, .8))
    p.box((1.7, .11, .1), (0, 6.1, .1), WOOD2); p.box((1.2, .1, .09), (0, 5.55, .1), WOOD2); p.tube([(-.55, 6.05, .14), (0, 5.6, .14)], .014, STEEL); p.tube([(.55, 6.05, .14), (0, 5.6, .14)], .014, STEEL)
    for x in (-.7, -.35, .35, .7): p.lathe([(.02, 0), (.02, .05), (.05, .06), (.035, .09), (.05, .1), (.03, .15), (0, .16)], (x, 6.15, .1), 0x6e4a33, seg=6, wear=(0, .4, .5))
    p.lathe([(0, 0), (.19, 0), (.2, .04), (.2, .58), (.17, .64), (0, .67)], (.38, 4.75, .06), 0x7d8280, seg=10, wear=(.45, .7, .7)); p.box((.24, .06, .08), (.18, 5.2, .06), IRON); p.box((.24, .06, .08), (.18, 4.9, .06), IRON)
    for s in (-1, 1): p.lathe([(.03, 0), (.045, .04), (.03, .08), (.045, .12), (0, .16)], (.38 + s * .09, 5.4, .06), 0x6e4a33, seg=6)
    p.box((.16, .24, .012), (0, 1.7, .155), WHITE, wear=(0, .3, 1))


@prop
def cone(p):
    p.res = 1.4; p.box((.46, .045, .46), (0, .023, 0), 0x1c1c1c, wear=(0, .7, .9))
    p.lathe([(.17, .045), (.045, .68), (.03, .69), (0, .69)], (0, 0, 0), 0xd9571a, seg=10, wear=(0, .5, 1)); p.lathe([(.126, .27), (.13, .27), (.092, .46), (.088, .46)], (0, 0, 0), 0xe4e0d4, low=False, wear=(0, .3, 1)); p.lathe([(.076, .52), (.08, .52), (.067, .585), (.063, .585)], (0, 0, 0), 0xe4e0d4, low=False, wear=(0, .3, 1))


@prop
def pneu(p):
    p.res = 1.2; prof = [(.2, -.07), (.24, -.1), (.36, -.105), (.415, -.075), (.42, 0), (.415, .075), (.36, .105), (.24, .1), (.2, .07), (.2, -.07)]
    p.lathe(prof, (0, .105, 0), 0x1d1d1e, seg=14, hseg=40, wear=(0, .5, .9), lowprof=[(.2, -.09), (.38, -.105), (.42, 0), (.38, .105), (.2, .09), (.2, -.09)])
    for k in range(30): a = k * PI / 15; p.box((.018, .17, .03), (math.sin(a) * .415, .105, math.cos(a) * .415), 0x0b0b0b, (0, math.degrees(a) + 25, 0), low=False)


@prop
def bomba(p):
    C = 0x8f2620; W = (.35, .9, .8); p.res = 1.1
    p.box((1.0, .12, .68), (0, .06, 0), CONC, wear=(0, .7, .9)); p.box((.72, 1.12, .4), (0, .68, 0), 0xc9c5b8, wear=W); p.box((.76, .34, .44), (0, 1.38, 0), C, wear=W); p.box((.8, .05, .48), (0, 1.57, 0), 0xc9c5b8, wear=W)
    for s in (-1, 1):
        p.box((.5, .3, .012), (0, 1.02, s * .203), 0x14181a, low=False); p.box((.42, .09, .008), (0, 1.09, s * .212), 0x8c9a86, low=False); p.box((.42, .09, .008), (0, .95, s * .212), 0x8c9a86, low=False); p.box((.6, .36, .012), (0, .5, s * .203), tone(0xc9c5b8, .8), wear=W, low=False)
        p.box((.09, .24, .13), (s * .4, 1.0, .02), IRON); p.box((.05, .2, .06), (s * .45, .98, .03), 0x26282a, (18, 0, 0)); p.tube([(s * .44, .9, .05), (s * .52, .5, .08), (s * .48, .3, .06), (s * .42, .45, .02), (s * .38, 1.2, 0)], .019, 0x151515, seg=5)
    p.box((.4, .14, .01), (0, 1.38, .225), WHITE, wear=(.2, .3, 1), low=False)


@prop
def jersey(p):
    def d(q):
        hw = np.interp(q[1], [0, .08, .3, 1.0], [.3, .3, .165, .095]).astype(F)
        k = np.maximum(np.maximum((np.abs(q[2]) - hw) * .85, np.abs(q[0]) - 1.73), np.maximum(q[1] - .98, -q[1])); k = smax(k, np.abs(q[0]) - 1.72, .03)
        for x in (-.95, .95): k = np.maximum(k, -np.maximum(np.abs(q[0] - x) - .22, q[1] - .1))
        return k + np.maximum(0, fbm(q, 7, 4, 3) - .3) * .1 * ss(.05, .0, np.minimum(np.abs(q[1] - .98), 1.73 - np.abs(q[0]))) + fbm(q, 24, 3, 5) * .004
    def c(q):
        st = (np.mod(q[0] + q[1], .5) < .25) & (q[1] > .62) & (q[1] < .86)
        k = mixc(srgb(0xa5a197), srgb(0x6f6a5f), ss(-.1, .5, fbm(q, 4, 4, 7))); k = np.where((st & (noise(q, 11, 3) < .3))[..., None], srgb(0xc7a03a), k); return np.where(((q[1] > .62) & (q[1] < .86) & ~st & (noise(q, 11, 3) < .3))[..., None], srgb(0x23221f), k)
    p.sdf(d, (-1.8, -.02, -.34), (1.8, 1.04, .34), .013, 260, c, (0, .4, .9))
    for s in (-1, 1): p.tube([(s * 1.7, .3, 0), (s * 1.79, .3, 0), (s * 1.79, .42, 0), (s * 1.7, .42, 0)], .014, RUST, seg=5)


@prop
def barril(p):
    W = (.85, .8, .8); C = 0x6b3a24
    p.lathe([(0, .02), (.33, .02), (.35, 0), (.355, .03), (.34, .05), (.34, .33), (.36, .35), (.34, .37), (.34, .66), (.36, .68), (.34, .7), (.34, .96), (.36, .99), (.345, 1.0), (.325, .98), (.32, .82), (0, .8)], (0, 0, 0), C, seg=14, wear=W, lowprof=[(.35, 0), (.35, 1.0), (.32, 1.0), (.32, .82), (0, .8)])
    p.sdf(lambda q: np.maximum(ell(q, (0, .84, 0), (.31, .1, .31)) + fbm(q, 12, 3, 2) * .06, np.sqrt(q[0] ** 2 + q[2] ** 2) - .315), (-.33, .72, -.33), (.33, 1.0, .33), .012, 120, lambda q: mixc(srgb(0x15110e), srgb(0xff6a14), ss(.1, .5, noise(q, 14, 5)) * .9), (0, 0, 0))
    for k, y in ((.3, .22), (1.5, .24), (2.8, .2), (4.0, .5), (5.2, .52)): p.cyl(.035, .02, (math.sin(k) * .335, y, math.cos(k) * .335), 0xc4541a, axis='z', rot=(0, math.degrees(k), 0), low=False)
    for x, a in ((-.1, 24), (.12, -18)): p.box((.07, .5, .06), (x, 1.02, x * .6), 0x2a1c12, (a * .4, 40, a), wear=(0, .2, .9))


def sandbag(q, c, r, yaw=0, seed=0):
    m = local(q, c, rot(0, yaw, 0)) if yaw else [q[i] - F(c[i]) for i in range(3)]
    d = (((np.abs(m[0]) / r[0]) ** 3 + (np.abs(m[1]) / r[1]) ** 2.6 + (np.abs(m[2]) / r[2]) ** 2.6) ** (1 / 2.7) - 1) * r[1]
    return d + .012 * noise(q, 13, seed) - .012 * np.exp(-((np.abs(m[0]) - r[0] * .86) / .02) ** 2)


@prop
def sacos(p):
    p.res = .9; bags = []
    for row in range(4):
        y = .125 + row * .235; n = 4 if row % 2 == 0 else 5
        for i in range(n):
            for z in ((-.2, .2) if row < 3 else (0,)):
                x = (i - (n - 1) / 2) * .5; L = .27 if 0 < i < n - 1 or n == 4 else .15; x = x if n == 4 else (x if L == .27 else np.sign(x) * .87)
                bags.append(((x, y, z * (1 - .12 * row)), (L, .135, .23), ((i * 7 + row * 5) % 5 - 2) * 2.5, row * 9 + i))
    def d(q):
        k = None
        for b in bags: v = sandbag(q, *b); k = v if k is None else np.minimum(k, v)
        return np.maximum(k, -q[1])
    def c(q):
        k = mixc(srgb(0x9a8660), srgb(0x6d5c40), ss(-.2, .5, fbm(q, 5, 4, 2))); w = np.sin(q[0] * 420) * np.sin(q[1] * 420)
        return k * (1 + .12 * w[..., None]) * mixc(np.ones(3, F), V(.6, .55, .45), ss(.35, 0, q[1]))
    p.sdf(d, (-1.06, -.01, -.5), (1.06, 1.03, .5), .013, 1300, c, (0, .3, .5))


@prop
def barraca(p):
    def base(q, t=0):
        x = np.abs(q[0]); sag = .1 * np.sin(np.clip(q[1] / 2.3, 0, 1) * PI) * (1 - .45 * np.abs(np.sin(q[2] * 1.8)))
        h = 2.32 - .07 * np.cos(q[2] * 1.8) * 1
        return ((x + sag) * 2.3 + (q[1] - h) * 2.05) / math.hypot(2.3, 2.05) - t
    def d(q):
        k = np.maximum(base(q, .03) + fbm(q, 3.5, 2, 2) * .02, np.maximum(np.abs(q[2]) - 1.7, -q[1])); inn = np.maximum(base(q, -.035), np.maximum(np.abs(q[2]) - 1.66, -q[1] - 1))
        k = np.maximum(k, -inn)
        door = np.maximum(np.maximum(np.abs(q[0]) - .62 * (1 - q[1] / 2.1), q[1] - 2.0), 1.2 - q[2]); k = np.maximum(k, -door)
        for s in (-1, 1): k = smin(k, path(q, [(s * .05, 2.0, 1.72), (s * .5, 1.1, 1.8), (s * .82, .1, 1.78)], [.02, .07, .05]), .03)
        fly = np.maximum(np.abs(base(q, .055)) - .05, np.maximum(np.abs(q[2]) - 1.95 - .05 * np.sin(q[0] * 9), 1.15 + .04 * np.sin(q[2] * 9) - q[1]))
        return np.minimum(k, fly)
    def c(q):
        k = mixc(srgb(0xd8d4c4), srgb(0x9a947c), ss(-.1, .5, fbm(q, 3, 4, 5))); s = np.minimum(np.abs(np.mod(q[2] + .6, 1.2) - .6), 1)
        k = mixc(k, k * .6, ss(.02, .008, s)); k = mixc(k, k * V(.45, .38, .3), ss(.5, .0, q[1] + .3 * fbm(q, 4, 3, 7)))
        return mixc(k, srgb(0x0e0d0b), ((base(q, -.02) < .004) & (np.abs(q[2]) < 1.68)).astype(F))
    p.sdf(d, (-2.2, -.01, -2.0), (2.2, 2.46, 2.0), .024, 1300, c, (0, .3, .6), 'paint')
    for s in (-1, 1):
        p.tube([(0, 0, s * 1.76), (0, 2.42, s * 1.76)], .03, WOOD)
        for z in (-1.9, 0, 1.9): p.tube([(s * 1.15, 1.15, z), (s * 2.2, .04, z * 1.04)], .008, 0xb8b09a, seg=4); p.tube([(s * 2.2, .1, z * 1.04), (s * 2.16, -.02, z * 1.04)], .016, STEEL, seg=5)
    p.box((1.5, .012, 1.1), (0, .008, 1.5), 0x5a5140, wear=(0, .2, 1))


# ============================================================  natureza e entulho
def tree(p, seed):
    rnd = np.random.default_rng(seed); br = []
    for i in range(7):
        a = i * 2.4 + rnd.uniform(-.3, .3); y = 1.5 + i * .3; L = rnd.uniform(.85, 1.35) * (1 - i * .06); dx, dz = math.sin(a), math.cos(a)
        br.append([(0.04, y - .1, 0), (dx * L * .5, y + .3, dz * L * .5), (dx * L, y + .75 + rnd.uniform(-.1, .2), dz * L)])
    def trunk(q):
        d = path(q, [(0, -.1, 0), (.03, 1.2, .02), (-.03, 2.2, -.03), (.05, 3.3, .02)], [.23, .165, .13, .05], .05)
        for k in range(5): a = k * 1.27; d = smin(d, path(q, [(0, .28, 0), (math.sin(a) * .25, .07, math.cos(a) * .25), (math.sin(a) * .5, -.04, math.cos(a) * .5)], [.12, .075, .03]), .09)
        for b in br: d = smin(d, path(q, b, [.075, .05, .018]), .05)
        an = np.arctan2(q[0], q[2]); return np.maximum(d + .012 * np.sin(an * 11 + noise(q, 4, 2) * 5 + q[1] * 3) + .01 * noise(q, (16, 5, 16), 3), -q[1])
    p.sdf(trunk, (-1.5, -.01, -1.5), (1.5, 4.0, 1.5), .021, 620, lambda q: mixc(srgb(0x54422f), srgb(0x2b2118), ss(-.2, .5, noise(q, (22, 5, 22), 7))) * mixc(np.ones(3, F), V(.75, .95, .6), ss(.1, .5, fbm(q, 3, 3, 9)) * ss(1.6, .2, q[1]))[..., :], (0, .5, .5), keep=.02)
    cl = [(b[2][0] * .95, b[2][1] + .12, b[2][2] * .95, rnd.uniform(.5, .72)) for b in br] + [(.05, 3.75, .02, .75)]
    def leaves(q):
        d = None
        for x, y, z, r in cl: v = ell(q, (x, y, z), (r, r * .62, r)); d = v if d is None else smin(d, v, .1)
        n = np.abs(noise(q, 7, 3)) * .3 + np.abs(noise(q, 17, 5)) * .17 + noise(q, 36, 7) * .05
        return (d + n - .1) * .8
    p.sdf(leaves, (-2.1, 1.3, -2.1), (2.1, 4.6, 2.1), .034, 1150, lambda q: mixc(mixc(srgb(0xdfe0c0), srgb(0x8f9a78), ss(-.3, .4, noise(q, 22, 4))), srgb(0x4a5040), ss(-.05, .25, leaves(q) * 0 + np.abs(noise(q, 7, 3)) * .8 - .1)), (0, .2, .3), 'leaf', keep=.004)


@prop
def arvore_a(p): p.res = .7; p.ao = .6; tree(p, 3)
@prop
def arvore_b(p): p.res = .7; p.ao = .6; tree(p, 11)


@prop
def tronco(p):
    def d(q):
        r = np.sqrt((q[1] - .25) ** 2 + (q[2]) ** 2); a = np.arctan2(q[1] - .25, q[2])
        k = np.maximum(r - .245 + .012 * np.sin(a * 13 + noise(q, 4, 1) * 4) + .02 * fbm(q, 6, 3, 2), np.abs(q[0]) - .98 + .03 * noise(q, 14, 3)); k = smin(k, path(q, [(.4, .4, .05), (.5, .56, .22)], [.07, .04]), .04); return np.maximum(k, -q[1])
    p.sdf(d, (-1.05, -.01, -.33), (1.05, .66, .36), .013, 260, lambda q: np.where((np.abs(q[0]) > .945)[..., None], mixc(srgb(0xa98a5e), srgb(0x6b4d2f), ss(-.2, .8, np.sin(np.sqrt((q[1] - .25) ** 2 + q[2] ** 2) * 160))), mixc(srgb(0x57452f), srgb(0x55642f), ss(.0, .5, fbm(q, 5, 3, 6)) * ss(.25, .45, q[1]))), (0, .4, .5))


def chunk(p, seed, brick=False):
    rnd = np.random.default_rng(seed); pl = [(rnd.normal(size=3), rnd.uniform(.3, .46)) for _ in range(9)]
    def d(q):
        k = rbox(q, (0, .1, 0), (.5, .36, .42), .02)
        for n, o in pl: n = n / np.linalg.norm(n); k = np.maximum(k, q[0] * F(n[0]) + (q[1] - .1) * F(n[1]) + q[2] * F(n[2]) - F(o))
        return k + fbm(q, 9, 4, seed) * .035
    p.sdf(d, (-.56, -.3, -.5), (.56, .5, .5), .013, 90, lambda q: mixc(srgb(0xd6d1c6), srgb(0x918a7d), ss(-.2, .5, fbm(q, 5, 4, seed + 2))), (0, .5, .7), 'paint')
    for i in range(3): a = rnd.uniform(0, 6.28); x, z = math.sin(a), math.cos(a); p.tube([(x * .25, .12 + i * .05, z * .25), (x * .52, .2 + i * .09, z * .52), (x * .66, .16 + i * .16, z * .62)], .014, RUST, seg=4, wear=(1, .3, .3))


@prop
def entulho_a(p): p.res = 1.1; chunk(p, 5)
@prop
def entulho_b(p): p.res = 1.1; chunk(p, 17)


@prop
def fonte(p):
    p.res = .8
    p.lathe([(2.35, 0), (2.38, .12), (2.25, .16), (2.2, .55), (2.4, .62), (2.4, .78), (2.0, .8), (1.95, .72), (1.93, .3), (0, .3)], (0, 0, 0), 0xa39e92, seg=20, hseg=60, wear=(0, .7, .95)); p.lathe([(1.94, .42), (0, .42)], (0, 0, 0), 0x2f3a24, seg=20, wear=(0, 0, 1), slot='glass')
    for k in range(20): a = k * PI / 10; p.box((.02, .5, .03), (math.sin(a) * 2.24, .36, math.cos(a) * 2.24), 0x4b473e, (0, math.degrees(a), 0), low=False)
    p.lathe([(.5, .3), (.5, .5), (.3, .56), (.22, .75), (.24, 1.15), (.4, 1.22), (.8, 1.42), (.82, 1.5), (.72, 1.5), (.3, 1.36), (0, 1.36)], (0, 0, 0), 0xa39e92, seg=12, wear=(0, .7, .95))
    p.sdf(lambda q: smin(smin(loft(q, [(1.3, 0, 0, .17, .14), (1.6, .01, 0, .12, .1), (1.95, .0, .0, .17, .12), (2.08, 0, 0, .1, .08)]), path(q, [(-.16, 1.98, 0), (-.34, 1.75, .1), (-.2, 1.6, .22)], [.06, .05, .04]), .04), path(q, [(.16, 1.98, 0), (.32, 1.9, .04)], [.06, .05]), .04) + fbm(q, 14, 3, 3) * .015, (-.5, 1.28, -.3), (.5, 2.2, .36), .013, 260, lambda q: mixc(srgb(0x9c988c), srgb(0x5c6248), ss(.0, .5, fbm(q, 6, 3, 2))), (0, .6, .9))
    for i in range(4): p.box((.24, .16, .2), (.9 + i * .22, .44, .5 - i * .34), 0x8f8a7e, (10 * i, 40 * i, 15), wear=(0, .7, .9))


# ============================================================  estruturas
@prop
def conteiner(p):
    p.res = .62; C = 0xe2ded6; W = (.45, .7, .8); p.ao = .4
    p.box((5.9, 2.36, 2.36), (0, 1.3, 0), C, wear=W, low=False); p.box((5.96, 2.42, 2.42), (0, 1.3, 0), C, slot='paint', hi=False)
    for i in range(29):
        x = -2.8 + i * .2
        for s in (-1, 1): p.box((.1, 2.3, .05), (x, 1.3, s * 1.195), tone(C, 1.02), wear=W, low=False)
        p.box((.1, .04, 2.3), (x, 2.49, 0), C, wear=W, low=False)
    for i in range(10): p.box((.05, 2.3, .12), (-2.96, 1.3, -1.05 + i * .233), C, wear=W, low=False)
    for s in (-1, 1):
        for t in (-1, 1): p.box((.17, 2.6, .17), (s * 2.915, 1.3, t * 1.165), tone(C, .85), wear=W, slot='paint'); p.box((.2, .14, .2), (s * 2.91, .07, t * 1.16), 0x55524c, wear=W, low=False); p.box((.2, .14, .2), (s * 2.91, 2.53, t * 1.16), 0x55524c, wear=W, low=False)
        p.box((6.0, .16, .12), (0, .08, s * 1.19), tone(C, .8), wear=W, slot='paint'); p.box((6.0, .12, .12), (0, 2.54, s * 1.19), tone(C, .85), wear=W, slot='paint'); p.box((.12, .16, 2.4), (s * 2.94, .08, 0), tone(C, .8), wear=W, slot='paint'); p.box((.12, .12, 2.4), (s * 2.94, 2.54, 0), tone(C, .85), wear=W, slot='paint')
        p.box((.05, 2.24, 1.06), (2.97, 1.3, s * .54), tone(C, .95), wear=W, low=False)
        for z in (.26, .8): p.tube([(3.03, .16, s * z), (3.03, 2.46, s * z)], .022, STEEL, seg=5, wear=(.5, .9, .5)); p.box((.05, .05, .3), (3.05, 1.0 + (z > .5) * .12, s * (z - .12)), STEEL, wear=(.5, .9, .5)); 
        for y in (.3, .95, 1.6, 2.25): p.box((.04, .11, .12), (3.0, y, s * 1.1), IRON, low=False)
    for i, w in enumerate((.2, .2, .2, .2)): p.box((w, .3, .006), (1.6 + i * .27, 2.05, 1.225), WHITE, wear=(0, .2, 1), low=False)
    p.box((1.7, .7, .005), (-1.5, 1.5, 1.224), tone(C, .72), wear=W, low=False); p.box((.34, .42, .006), (3.0, 1.75, .3), WHITE, low=False)


@prop
def torre(p):
    p.res = .7; W2 = 0x6a4f35
    for s in (-1, 1):
        for t in (-1, 1): p.box((.2, 7.0, .2), (s * 1.05, 3.5, t * 1.05), W2, (t * 1.2, 0, -s * 1.2))
        for y0, y1 in ((.3, 2.5), (2.5, 4.7)):
            p.tube([(s * 1.09, y0, -1), (s * 1.07, y1, 1)], .045, W2, seg=4); p.tube([(s * 1.09, y0, 1), (s * 1.07, y1, -1)], .045, W2, seg=4); p.tube([(-1, y0, s * 1.09), (1, y1, s * 1.07)], .045, W2, seg=4)
    for i in range(12): p.box((3.0, .07, .235), (0, 5.0, -1.375 + i * .25), tone(WOOD, .8 + .05 * (i * 7 % 5)), (0, (i % 3 - 1) * .8, 0), low=False)
    p.box((3.0, .09, 3.0), (0, 4.985, 0), tone(WOOD, .8), hi=False); p.box((3.0, .16, .1), (0, 4.88, 1.45), W2); p.box((3.0, .16, .1), (0, 4.88, -1.45), W2)
    for s in (-1, 1):
        for y in (5.45, 5.9): p.box((3.0, .1, .06), (0, y, s * 1.45), WOOD); p.box((.06, .1, 3.0), (s * 1.45, y, 0), WOOD)
        for t in (-1, 1): p.box((.1, 1.05, .1), (s * 1.44, 5.5, t * 1.44), W2)
        for i in range(8): p.box((.33, .85, .035), (-1.25 + i * .357, 5.45, s * 1.49), tone(WOOD, .75 + .06 * (i * 5 % 5)), (0, 0, (i % 3 - 1) * 2)); 
        p.box((3.4, .03, 1.86), (0, 6.98, s * .82), 0x59624a, (s * 20, 0, 0), wear=(.7, .8, .8))
        for i in range(17): p.box((.07, .045, 1.84), (-1.6 + i * .2, 7.0, s * .82), 0x59624a, (s * 20, 0, 0), wear=(.7, .8, .8), low=False)
    for s in (-.22, .22): p.box((.06, 5.4, .06), (s, 2.7, 1.62), W2, (3, 0, 0))
    for i in range(16): p.box((.46, .045, .045), (0, .3 + i * .33, 1.76 - i * .0175), WOOD)
    p.lathe([(0, -.13), (.1, -.13), (.17, .08), (.17, .12), (0, .1)], (.9, 6.15, 1.62), 0x3a3f42, axis='z', seg=10, rot=(18, 0, 0)); p.cyl(.15, .02, (.9, 6.12, 1.745), 0xe8dfb8, axis='z', rot=(18, 0, 0), low=False)


@prop
def ar_condicionado(p):
    p.res = 1.2; C = 0xb5b0a2; p.box((.82, .48, .3), (0, 0, .15), C, wear=(.45, .8, .9)); p.box((.5, .4, .01), (-.12, 0, .3), 0x1a1c1d, low=False)
    for i in range(6): p.lathe([(.03 + i * .034, 0), (.036 + i * .034, .008), (.042 + i * .034, 0)], (-.12, 0, .304), 0x8a867a, axis='z', low=False)
    for k in range(4): p.box((.42, .012, .012), (-.12, 0, .31), 0x8a867a, (0, 0, k * 45), low=False)
    for i in range(7): p.box((.16, .014, .012), (.26, -.15 + i * .05, .304), 0x55524a, low=False)
    for s in (-1, 1): p.box((.04, .04, .34), (s * .3, -.26, .17), IRON, wear=(.8, .5, .5))


@prop
def caixa_dagua(p):
    p.res = .8
    p.lathe([(0, .62), (.64, .62), (.66, .7), (.66, 1.72), (.6, 1.78), (.12, 1.98), (.12, 2.03), (0, 2.03)], (0, 0, 0), 0x7c8085, seg=14, wear=(.4, .7, .8))
    for y in (.8, 1.2, 1.6): p.lathe([(.655, -.02), (.675, 0), (.655, .02)], (0, y, 0), STEEL, low=False, wear=(.6, .8, .6))
    for s in (-1, 1):
        for t in (-1, 1): p.box((.08, .64, .08), (s * .42, .32, t * .42), IRON, wear=(.7, .7, .6))
        p.tube([(s * .42, .08, -.42), (s * .42, .56, .42)], .02, IRON, seg=4); p.tube([(-.42, .08, s * .42), (.42, .56, s * .42)], .02, IRON, seg=4)
    p.tube([(.62, .75, .1), (.82, .7, .1), (.82, 0, .1)], .035, 0x9a8a70, seg=6)
    for y in np.arange(.8, 1.75, .19): p.box((.03, .03, .24), (-.7, y, 0), STEEL, low=False)
    p.box((.03, 1.3, .03), (-.7, 1.2, .13), STEEL); p.box((.03, 1.3, .03), (-.7, 1.2, -.13), STEEL)


@prop
def exaustor(p):
    p.res = .75; C = 0x9a9c98; W = (.4, .7, .9)
    p.box((1.94, .9, 1.5), (0, .57, 0), C, wear=W); p.box((2.02, .07, 1.6), (0, 1.03, 0), tone(C, .9), wear=W); p.box((2.0, .12, 1.56), (0, .06, 0), IRON, wear=(.6, .5, .9))
    for x in (-.48, .48):
        p.lathe([(.4, 0), (.42, .16), (.38, .16), (.36, .03), (0, .03)], (x, 1.05, 0), 0x6d706e, seg=12, wear=W)
        for k in range(5): p.box((.3, .012, .1), (x + math.cos(k * 1.257) * .19, 1.12, -math.sin(k * 1.257) * .19), 0x3f4343, (0, k * 72, 14), low=False)
        for i in range(3): p.lathe([(.1 + i * .1, .155), (.108 + i * .1, .165), (.116 + i * .1, .155)], (x, 1.05, 0), 0x2c2f30, low=False)
    for s in (-1, 1):
        for i in range(10): p.box((1.5, .035, .02), (0, .22 + i * .075, s * .752), 0x55585a, (30 * s, 0, 0), wear=W, low=False)
    p.tube([(.97, .5, .3), (1.3, .5, .3), (1.3, 0, .3)], .06, 0x7d7f7b, seg=6)


@prop
def chamine(p):
    p.res = .8; p.box((1.0, .14, 1.0), (0, .07, 0), CONC, wear=(0, .6, .9)); p.lathe([(.4, .1), (.4, 1.25), (.43, 1.27), (.43, 1.31), (.37, 1.31), (.37, .9), (0, .9)], (0, 0, 0), 0x74787a, seg=12, wear=(.5, .7, .9), lowprof=[(.4, .1), (.4, 1.3), (.35, 1.3), (.35, .9), (0, .9)])
    p.lathe([(.56, 1.5), (.56, 1.53), (.1, 1.73), (0, 1.74)], (0, 0, 0), 0x5d6163, seg=12, wear=(.6, .8, .8)); p.lathe([(0, 1.5), (.56, 1.5)], (0, 0, 0), 0x33383a, seg=12)
    for k in range(4): a = k * PI / 2; p.box((.03, .3, .03), (math.sin(a) * .4, 1.4, math.cos(a) * .4), IRON)
    for y in (.45, .85): p.lathe([(.4, -.015), (.412, 0), (.4, .015)], (0, y, 0), STEEL, low=False)


@prop
def sacada(p):  # 3 m de largura, encostada na parede em z=0
    p.res = .8; p.box((3.0, .16, .85), (0, 0, .42), CONC, wear=(0, .7, 1)); p.box((3.06, .06, .9), (0, .1, .43), tone(CONC, .85), wear=(0, .8, 1))
    for x in (-1.2, 1.2): p.box((.14, .3, .6), (x, -.2, .3), CONC, taper=(1, 1.3), wear=(0, .6, 1))
    for x in np.linspace(-1.44, 1.44, 17): p.box((.024, .8, .024), (x, .52, .82), IRON, wear=(.7, .5, .4))
    for s in (-1, 1):
        for z in (.2, .4, .6): p.box((.024, .8, .024), (s * 1.44, .52, z), IRON, wear=(.7, .5, .4))
        p.box((.045, .045, .84), (s * 1.44, .93, .42), IRON, wear=(.7, .8, .4))
    p.box((2.94, .05, .05), (0, .93, .82), IRON, wear=(.7, .8, .4)); p.box((2.94, .03, .03), (0, .22, .82), IRON)
    p.box((.62, .18, .2), (-.8, .22, .64), 0x8a4b30, wear=(0, .7, .8)); p.sdf(lambda q: ell(q, (-.8, .36, .64), (.32, .14, .13)) + noise(q, 22, 3) * .06, (-1.2, .24, .44), (-.4, .6, .84), .013, 130, lambda q: mixc(srgb(0x5f6a32), srgb(0x8a7a44), ss(-.2, .4, noise(q, 13, 5))))
    p.box((.9, .5, .02), (.6, .62, .845), 0x7a6a5a, (0, 0, 3), wear=(0, .3, 1))


def frame(p, xs, w=3.0):
    p.box((w, .42, .16), (0, .21, .02), 0x57504a, wear=(0, .7, 1)); p.box((w, .2, .2), (0, 2.3, .04), 0x4a4d4e, wear=(.4, .7, .7))
    for x in xs: p.box((.08, 1.9, .14), (x, 1.3, .04), 0x55585a, wear=(.4, .9, .6))


@prop
def loja(p):  # módulo de vitrine de 3 m, encostado em z=0
    p.res = .8; frame(p, (-1.46, 0, 1.46)); p.box((2.9, 1.8, .03), (0, 1.3, .02), 0x0b0d0e, wear=(0, 0, .3))
    p.sdf(lambda q: np.maximum(np.abs(q[2] - .05) - .009, np.maximum(np.maximum(np.abs(q[0]) - 1.44, np.abs(q[1] - 1.3) - .9), .12 + .22 * np.sin(np.arctan2(q[1] - 1.35, q[0] - .7) * 5 + 1) + .3 - np.sqrt((q[0] - .7) ** 2 + (q[1] - 1.35) ** 2))), (-1.5, .36, .0), (1.5, 2.24, .1), .016, 160, 0x4c5a5e, (0, .2, .8), 'glass')
    for y, a in ((1.62, 5), (1.15, -8), (.75, 3)): p.box((1.5, .19, .035), (-.72, y, .13), tone(WOOD, .8 + y * .15), (0, 0, a))
    p.box((1.5, .19, .035), (.7, 1.0, .13), tone(WOOD, .85), (0, 0, 17))
    for i in range(3): p.box((.5, .36, .34), (-.9 + i * .75, .6, .0), (0x6b5138, 0x4a4f55, 0x7a7466)[i], (0, i * 13, 0), low=False)


@prop
def loja_porta(p):
    p.res = .8; frame(p, (-1.46, -.95, .95, 1.46)); p.box((2.9, 1.8, .03), (0, 1.3, .02), 0x0b0d0e); p.box((1.86, 2.1, .05), (0, 1.1, .05), 0x101213)
    for s in (-1, 1):
        a = 0 if s < 0 else -24; x = s * .47; z = .1 if s < 0 else .28
        p.box((.88, .34, .05), (x, .24, z), 0x5d3b2a, (0, a, 0), wear=(.2, .9, .8)); p.box((.88, .12, .05), (x, 2.08, z), 0x5d3b2a, (0, a, 0), wear=(.2, .9, .8))
        for t in (-1, 1): p.box((.1, 1.8, .05), (x + t * .39 * math.cos(math.radians(a)), 1.2, z - t * .39 * math.sin(math.radians(a))), 0x5d3b2a, (0, a, 0), wear=(.2, .9, .8))
        p.box((.03, .4, .06), (x - s * .3, 1.12, z + .06 + (s > 0) * -.1), STEEL)
    p.box((.68, 1.56, .012), (-.47, 1.22, .1), 0x3b474a, wear=(0, .2, .9), slot='glass'); p.box((1.3, .16, .04), (-.1, 1.5, .2), WOOD, (0, 0, -14)); p.box((.42, .26, .01), (-.47, 1.5, .11), 0xb7ae96, low=False); p.box((2.0, .05, .5), (0, .025, .3), CONC)


@prop
def portao(p):  # 6 × 4.7 m, encostado em z=0
    p.res = .55; p.box((6.0, 4.5, .08), (0, 2.25, .04), 0x5b6467, wear=(.5, .7, .9))
    for i in range(22): p.box((5.9, .12, .05), (0, .16 + i * .2, .085), 0x6a7376, wear=(.5, .8, .9), low=False)
    p.box((1.5, .9, .02), (1.2, .7, .11), 0x4a4f50, (0, 0, 4), wear=(.9, .6, .8), low=False)
    for s in (-1, 1):
        p.box((.32, 4.9, .3), (s * 3.14, 2.45, .1), 0xa79c80, wear=(.2, .8, .9))
        for i in range(8): p.box((.33, .15, .012), (s * 3.14, .3 + i * .3, .255), 0x1d1c18, (0, 0, s * 28), low=False)
        p.cyl(.09, .95, (s * 2.75, .475, .75), 0xc9a23c, seg=8, wear=(.5, .7, .8))
    p.box((6.6, .42, .5), (0, 4.75, .2), 0x4d5557, wear=(.5, .8, .9)); p.box((.3, .16, .3), (0, 4.45, .5), IRON); p.lathe([(0, -.05), (.1, -.05), (.2, .1), (0, .08)], (0, 4.42, .62), 0x3c4245, axis='z', rot=(50, 0, 0), seg=8)
    p.box((.9, .3, .01), (-1.9, 2.4, .115), 0xc9b64a, wear=(.4, .3, 1), low=False)


@prop
def toldo(p):  # 3 m; encosta em z=0, y=0 é a barra de cima
    p.res = .8
    for i in range(10):
        x0, x1 = -1.5 + i * .3, -1.2 + i * .3; v = []; f = []
        pt = lambda x, t: (x, -.62 * t - .06 * math.sin(t * PI) * (1 + .7 * math.sin(x * 2.1)), 1.15 * t)
        for k in range(4): v += [pt(x0, k / 3), pt(x1, k / 3)]
        for k in range(3): f.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2)[::-1])
        a, b = pt(x0, 1), pt(x1, 1); o = len(v); v += [(x0, a[1] - .2, a[2]), ((x0 + x1) / 2, a[1] - .27, a[2]), (x1, b[1] - .2, b[2])]; f.append((6, o, o + 1, o + 2, 7))
        m = len(v); g = f + [tuple(q + m for q in reversed(r)) for r in f]; v = v + [(x, y - .014, z - .01) for x, y, z in v]
        t = i % 2; p._mesh(v, g, 0xe6e2da if t else 0xcfc8b4, (0, .3, 1), 'paint' if t else 'base', True)
    for s in (-1, 1): p.tube([(s * 1.46, 0, 0), (s * 1.46, -.62, 1.13)], .018, IRON, seg=4); p.tube([(s * 1.46, -.75, 0), (s * 1.46, -.62, 1.13)], .014, IRON, seg=4)
    p.tube([(-1.5, -.02, .02), (1.5, -.02, .02)], .035, IRON, seg=5); p.tube([(-1.5, -.63, 1.14), (1.5, -.63, 1.14)], .018, IRON, seg=4)


# ============================================================  montagem
def drop_under(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -.9 and max(v.co.z for v in f.verts) < .012], context='FACES'); bm.to_mesh(o.data); bm.free()


def shiftx(o, d):
    v = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get('co', v); v[0::3] += d; o.data.vertices.foreach_set('co', v); o.data.update()


# ============================================================  base dos sobreviventes
@prop
def caminhao(p):  # caminhão de extração: frente em +z (5.4), traseira em z=-3.1; rodas no chão
    p.res = .72; p.ao = .45; C = 0x59633c; CV = 0x6d6f4c; W = (.3, .7, .9); dk = 0x25282a
    ZF = 5.2
    def win(q):
        x = np.abs(q[0]); y, z = q[1], q[2]
        fr = np.where(z > 4.95, np.minimum(np.minimum(y - 1.82, 2.4 - y), np.minimum(1.04 - x, x - .03)), -1)
        sd = np.where(x > 1.05, np.minimum(np.minimum(y - 1.8, 2.36 - y), np.minimum(z - 3.75, 4.92 - z)), -1)
        return np.maximum(fr, sd)
    def seams(q):
        x = np.abs(q[0]); y, z = q[1], q[2]
        g = np.where((x > 1.05) & (y > 1.12), np.minimum(np.abs(z - 3.62), np.abs(z - 5.02)), 1); g = np.where((x > 1.05) & (z > 3.62) & (z < 5.02), np.minimum(g, np.abs(y - 1.12)), g)
        return np.where((z > 5.0) & (y > 1.1) & (y < 1.74) & (x < .75), np.minimum(np.abs(y - 1.7), np.abs(x - .72)), g)
    def cab(q):
        x = np.abs(q[0]); y, z = q[1], q[2]
        slope = .16 * np.maximum(0, y - 1.75)
        d = smax(smax(x - 1.24 + .1 * np.maximum(0, y - 1.75), np.abs(y - 1.78) - .84 + .025 * x * x, .1), smax(z - ZF + slope, 3.2 - z, .06), .1)
        for wz in (3.95,): d = np.maximum(d, -np.maximum(np.sqrt((y - .5) ** 2 + (z - wz) ** 2) - .62, .7 - x))
        d = smin(d, np.maximum(np.abs(np.sqrt((y - .5) ** 2 + (z - 3.95) ** 2) - .65) - .035, np.maximum(np.abs(x - 1.2) - .1, .55 - y)), .03)
        return d + .02 * ss(.016, .005, seams(q)) + .03 * ss(-.006, .01, win(q))
    def star(u, v, r):
        a = np.arctan2(u, v); k = np.abs(((a / (2 * PI / 5)) + .5) % 1 - .5) * 2 * PI / 5
        return r * .5 / np.maximum(.2, np.cos(k) * .5 + np.sin(k) * 1.45 * .5 + .0) * .62 - np.sqrt(u * u + v * v)
    def ccab(q):
        c = np.broadcast_to(np.array(srgb(C), F), q[0].shape + (3,)).copy(); c = c * (.92 + .2 * noise(q, 3, 4))[..., None]
        c = mixc(c, srgb(0x3d472c), ss(.02, .1, fbm(q, 1.4, 3, 11)) * .55)
        c = mixc(c, srgb(0xcfc9b2), ss(-.005, .01, star(q[0], q[2] - 4.15, .42)) * (q[1] > 2.5) * .85)
        c = mixc(c, srgb(0xcfc9b2), ss(-.005, .01, star(q[2] - 4.3, q[1] - 1.44, .24)) * (np.abs(q[0]) > 1.1) * .85)
        c = mixc(c, srgb(0x141a1d), ss(-.012, -.002, win(q))); return mixc(c, srgb(0x11130f), ss(.012, .004, seams(q)) * .8)
    p.sdf(cab, (-1.4, .5, 3.1), (1.4, 2.75, 5.35), .021, 900, ccab, lambda q: np.stack([.35 * np.ones_like(q[0]), .6 * np.ones_like(q[0]), np.where(win(q) > 0, .15, .85)], -1))
    def cover(q):
        x = np.abs(q[0]); y, z = q[1], q[2]
        hoop = np.abs(((z + 2.85) / 1.12 + .5) % 1 - .5) * 1.12
        sag = .055 * np.minimum(1, hoop / .4) ** 1.3 + fbm(q, 2.2, 3, 5) * .025
        top = 2.74 - .5 * np.maximum(0, x - .35) ** 2.0
        d = smax(smax(x - 1.4 + .06 * np.maximum(0, y - 1.7), y - top, .22), np.maximum(1.18 - y, np.abs(z + .1) - 2.85), .05) + sag
        return np.maximum(d, -np.maximum(np.maximum(x - 1.02, 2.3 - .25 * x * x * 0 - y if False else y - 2.3 + .2 * x * x), z + 2.45))
    def ccov(q):
        c = np.broadcast_to(np.array(srgb(CV), F), q[0].shape + (3,)).copy() * (.86 + .3 * fbm(q, 2, 4, 3) + .08)[..., None]
        ins = (np.abs(q[0]) < 1.03) & (q[2] < -2.4) & (q[2] > -2.93) & (q[1] < 2.3)
        c = mixc(c, srgb(0x15150f), ins * .9); hoop = np.abs(((q[2] + 2.85) / 1.12 + .5) % 1 - .5) * 1.12
        return mixc(c, srgb(0x4a4c33), ss(.05, .03, hoop) * .5)
    p.sdf(cover, (-1.5, 1.1, -3.05), (1.5, 2.85, 2.85), .026, 800, ccov, (0, .15, .95))
    p.box((.95, .24, 8.1), (0, .82, 1.0), dk, wear=(.5, .4, 1)); p.box((2.84, .14, 5.75), (0, 1.02, -.1), IRON, wear=(.6, .6, .9))
    for s in (-1, 1):
        p.box((.06, .36, 5.75), (s * 1.42, 1.22, -.1), C, wear=W)
        for i in range(6): p.box((.05, .38, .07), (s * 1.465, 1.22, -2.7 + i * 1.04), tone(C, .85), wear=W, low=False)
        for z in (-2.4, -1.15, 3.95):
            p.lathe([(.22, -.17), (.36, -.19), (.47, -.17), (.5, -.12), (.5, .12), (.47, .17), (.36, .19), (.22, .17)], (s * 1.12, .5, z), 0x1b1b1b, axis='x', seg=16, lowprof=[(0, -.18), (.5, -.15), (.5, .15), (.36, .19), (.22, .1), (0, .1)] if s > 0 else [(0, -.1), (.22, -.1), (.36, -.19), (.5, -.15), (.5, .15), (0, .18)], wear=(0, .4, 1))
            for k in range(20): a = k * 2 * PI / 20; p.box((.3, .035, .06), (s * 1.12, .5 + math.sin(a) * .5, z + math.cos(a) * .5), 0x161616, (math.degrees(-a), 0, 0), low=False, wear=(0, .3, 1))
            p.lathe([(0, .13), (.07, .14), (.09, .09), (.2, .08), (.23, .13), (.24, .1), (.24, 0), (0, 0)], (s * 1.12, .5, z), C, axis='x', rot=(0, 0 if s > 0 else 180, 0), low=False, wear=(.5, .8, .9))
        for z in (-1.77,): p.box((.5, .05, 2.5), (s * 1.16, 1.0, z), dk, low=False)
        p.lathe([(0, 0), (.13, 0), (.15, .05), (.13, .09), (0, .1)], (s * .92, 1.3, 5.17), 0xe4e0cc, axis='z', seg=10, wear=(0, .3, .5)); p.box((.36, .05, .1), (s * .92, 1.48, 5.24), tone(C, .8), wear=W)
        p.box((.16, .3, .05), (s * 1.5, 2.1, 4.98), dk); p.tube([(s * 1.2, 2.25, 4.95), (s * 1.5, 2.25, 4.98)], .018, dk, seg=4)
        p.box((.34, .06, .3), (s * 1.12, .68, 4.75), dk, wear=(.6, .9, .8)); p.box((.24, .13, .06), (s * 1.18, .98, -2.99), 0xa02418, wear=(0, .4, .7)); p.box((.05, .5, .5), (s * 1.12, .55, -2.98), 0x151515, low=False)
    p.box((2.66, .26, .24), (0, .84, 5.36), dk, wear=(.5, .9, .8)); p.box((1.3, .5, .05), (0, 1.4, 5.21), 0x15181a, wear=(.2, .4, .8))
    for i in range(9): p.box((.035, .5, .05), (-.6 + i * .15, 1.4, 5.24), tone(C, .85), wear=W, low=False)
    for x in (-.55, .55): p.tube([(x, .84, 5.5), (x, 1.05, 5.5)], .035, 0x9a8a30, seg=5)
    p.lathe([(0, -.15), (.36, -.15), (.48, -.1), (.48, .1), (.36, .15), (0, .15)], (0, 1.62, 3.02), 0x1b1b1b, axis='z', seg=14, wear=(0, .4, .9))
    p.cyl(.27, 1.15, (1.2, .84, 1.35), tone(C, .8), axis='z', seg=10, wear=(.5, .8, .9)); p.box((.45, .5, 1.0), (-1.2, .82, 1.35), tone(C, .75), wear=W)
    p.tube([(-1.1, .7, 2.95), (-1.1, 2.75, 2.95)], .05, RUST, seg=6, wear=(.9, .5, .5)); p.box((2.7, .5, .05), (0, .86, -3.14), C, (28, 0, 0), wear=W)


@prop
def gerador(p):
    p.res = 1.0; Y = 0xb8892c
    for z in (-.33, .33):
        p.tube([(-.55, .06, z), (-.55, .78, z), (.55, .78, z), (.55, .06, z), (-.55, .06, z)], .028, IRON, seg=6, wear=(.5, .9, .5))
    for x in (-.55, .55):
        for y in (.06, .78): p.tube([(x, y, -.33), (x, y, .33)], .024, IRON, seg=5, wear=(.5, .9, .5))
    p.box((.96, .22, .52), (0, .66, 0), Y, wear=(.35, .9, .8), taper=(.94, .86)); p.cyl(.055, .05, (.1, .79, 0), BLACK, seg=8)
    p.box((.42, .4, .46), (-.22, .32, 0), 0x4c5052, wear=(.4, .7, 1)); p.cyl(.2, .46, (.26, .32, 0), 0x6d7173, axis='x', seg=10, wear=(.4, .7, .9))
    for i in range(6): p.box((.44, .012, .5), (-.22, .16 + i * .06, 0), 0x7c8082, low=False)
    p.box((.4, .3, .04), (.26, .38, .29), 0x222526, wear=(.2, .6, .7))
    for i, c in enumerate((0xc4c0b0, 0xc4c0b0, 0xa82a20)): p.cyl(.035, .03, (.14 + i * .12, .42, .32), c, axis='z', low=False)
    p.box((.3, .06, .01), (.26, .3, .315), 0xc9b64a, low=False); p.cyl(.07, .26, (-.42, .4, -.31), RUST, seg=7, wear=(.9, .5, .6)); p.tube([(-.45, .5, -.31), (-.45, .98, -.31)], .03, RUST, seg=6, wear=(.9, .5, .5))


@prop
def tote(p):  # reservatório de água em gaiola, sobre palete
    p.res = .85; T = 0xc4cac4
    p.sdf(lambda q: smax(smax(np.abs(q[0]) - .5, np.abs(q[2]) - .5, .12), np.abs(q[1] - .68) - .5, .1) + .012 * np.cos(q[1] * 26) * (np.abs(q[1] - .68) < .42), (-.56, .14, -.56), (.56, 1.22, .56), .016, 150,
          lambda q: mixc(np.broadcast_to(np.array(srgb(T), F), q[0].shape + (3,)).copy(), srgb(0x7f97a0), ss(.86, .8, q[1]) * .55), (0, .2, .8))
    p.cyl(.12, .07, (0, 1.2, 0), 0x2b2e30, seg=9)
    for y in (.3, .55, .8, 1.05):
        p.tube([(-.53, y, -.53), (.53, y, -.53), (.53, y, .53), (-.53, y, .53), (-.53, y, -.53)], .016, STEEL, seg=4, wear=(.5, .8, .4))
    for i in range(5):
        for s in (-1, 1): a = -.53 + i * .265; p.tube([(a, .16, s * .53), (a, 1.16, s * .53)], .016, STEEL, seg=4, wear=(.5, .8, .4)); p.tube([(s * .53, .16, a), (s * .53, 1.16, a)], .016, STEEL, seg=4, wear=(.5, .8, .4))
    p.box((1.14, .035, 1.14), (0, .145, 0), WOOD); 
    for x in (-.5, 0, .5): p.box((.12, .12, 1.12), (x, .06, 0), WOOD2)
    p.tube([(.5, .28, 0), (.66, .28, 0)], .045, 0x2b2e30, seg=6); p.box((.03, .03, .16), (.62, .35, 0), 0xa82a20)


@prop
def mesa_radio(p):
    p.res = 1.0; p.extr = .03; rnd = np.random.default_rng(8); G = 0x4d5638
    p.box((1.7, .055, .84), (0, .81, 0), WOOD, wear=(0, .8, .8))
    for i in range(5): p.box((1.72, .02, .16), (0, .835, -.336 + i * .168), tone(WOOD, rnd.uniform(.85, 1.15)), low=False)
    for x in (-.75, .75):
        for z in (-.34, .34): p.box((.08, .8, .08), (x, .4, z), WOOD2)
        p.box((.05, .08, .66), (x, .3, 0), WOOD2)
    p.box((1.5, .07, .04), (0, .68, .36), WOOD2)
    p.box((.62, .32, .34), (-.3, 1.005, -.1), G, wear=(.3, 1, .7)); p.box((.56, .26, .02), (-.3, 1.005, .075), 0x1d201c, wear=(0, .5, .5))
    p.cyl(.075, .02, (-.46, 1.04, .09), 0xd8cfa0, axis='z', low=False)
    for x, y in ((-.28, 1.06), (-.18, 1.06), (-.28, .95), (-.18, .95), (-.08, .95)): p.cyl(.026, .03, (x, y, .095), STEEL, axis='z', low=False)
    p.box((.12, .05, .015), (-.1, 1.07, .09), 0xc65a20, low=False)
    p.tube([(-.55, 1.1, -.2), (-.56, 2.5, -.22)], .012, STEEL, seg=4); p.box((.06, .19, .07), (.12, .94, .1), 0x1c1e1c, (0, 20, 12))
    p.box((.62, .006, .44), (.42, .85, .12), 0xcfc6a4, (0, 8, 0), wear=(0, .2, .9)); p.tube([(.2, .857, 0), (.5, .857, .2), (.62, .857, .05)], .006, 0xa02418, low=False)
    p.cyl(.045, .1, (.72, .9, -.2), 0x6f7a80, seg=8, wear=(.2, .9, .6)); p.box((.34, .16, .22), (.4, .92, -.26), 0x59603a, wear=(.3, .8, .7))


def run():
    reset(); names = list(REG) if WANT == 'all' else WANT.split(','); P = []
    for i, n in enumerate(names):
        p = Prop(n); REG[n](p); slots = {}
        for o, sl in p.lo: slots.setdefault(sl, []).append(o)
        p.low = {}
        for sl, os_ in slots.items():
            o = join(os_, f'{n}__{sl}'); o.data.materials.clear(); p.low[sl] = o; o['extr'] = p.extr; o['multi'] = p.multi; drop_under(o)
        p.high = join(p.hi, n + '_hi'); p.dx = i * 14.0
        for o in (p.high, *p.low.values()): shiftx(o, p.dx)
        P.append(p); log(n, len(p.high.data.vertices), '->', {k: len(o.data.polygons) for k, o in p.low.items()})
    if PREV and WANT != 'all' and 'BAKE' not in os.environ:
        for p in P: shiftx(p.high, -p.dx); b = to_bl(verts(p.high)); s = float(max(b.max(0) - b.min(0))) * 1.25; c = (b.max(0) + b.min(0)) / 2; preview([p.high], f'{PREV}/prop_{p.name}.jpg', (.7, .5, 1), (c[0], c[2], -c[1]), s, (420, 420), 12)
        return
    lows = [o for p in P for o in p.low.values()]
    # triangula antes do bake para o tangente do jogo ser o mesmo
    for o in lows:
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    for p in P: cull_hidden(list(p.low.values()), [p.high], far=1.2, rays=36, off=.012, deep=(.04, .07))
    for o in lows: o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=math.radians(66 if o['multi'] else 42))
    log('faces', sum(len(o.data.polygons) for o in lows))
    unwrap(lows, {o.name: p.res for p in P for o in p.low.values()}, margin=.0012, hard=True, angle=55); log('uv')
    size = int(os.environ.get('SIZE', 2048))
    c, n = bake([(p.high, o) for p in P for o in p.low.values()], size, ao=.35, samples=12, ao_mix=.8, solo=True)
    ci = save_img('props_c', c, OUT + '/props_c.webp'); ni = save_img('props_n', n, OUT + '/props_n.webp', 84, True)
    mats = {}; out = []
    for p in P:
        for sl, o in p.low.items():
            shiftx(o, -p.dx)
            if sl not in mats: mats[sl] = low_mat(sl, ci, ni)
            o.data.materials.clear(); o.data.materials.append(mats[sl])
        out.append(join(list(p.low.values()), p.name))
    if PREV:
        for i, o in enumerate(out): o.location = ((i % 9) * 4.2, (i // 9) * -5.5, 0)
        preview(out, PREV + '/props_lo.jpg', (.35, .55, 1), (16.5, 1.5, 11), 40, (2000, 1500), 16)
        for o in out: o.location = (0, 0, 0)
    export(out, OUT + '/props.glb'); os.remove(OUT + '/props_c.webp'); os.remove(OUT + '/props_n.webp')


if __name__ == '__main__': run()
