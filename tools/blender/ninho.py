# Ninho dos infectados e pilar da colmeia mãe → models/ninho.glb
#   blender -b -P tools/blender/ninho.py -- all [pasta de prévias]     (HI=1: só a prévia da malha detalhada)
# Camadas: base (raízes e carne no chão), bone (costelas), egg, core (coração, pulsa no jogo), vein e eye (brilham).
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assets import *

PI = math.pi
FLESH, DEEP, PALE, BONE = V(.22, .05, .07), V(.06, .014, .03), V(.44, .22, .2), V(.62, .54, .40)
rnd = np.random.default_rng(5)
P3 = lambda a, r, y: (math.cos(a) * r, y, math.sin(a) * r)


def flesh_col(p, seed=0, h=1.6):
    n = fbm(p, 3.2, 4, seed); c = mixc(np.broadcast_to(FLESH, p[0].shape + (3,)).copy(), DEEP, ss(.0, .5, n))
    c = mixc(c, PALE, ss(.12, .5, fbm(p, 6, 3, seed + 3)) * .55)
    v = np.abs(fbm(p, 4.5, 2, seed + 9)); c = mixc(c, V(.22, .03, .2), ss(.07, .02, v) * .8)       # vasos arroxeados
    return mixc(c, V(.05, .03, .035), ss(.35, .0, p[1] + .1 * n) * .6)


# ---------- raízes de carne no chão ----------
ROOTS = []
for i in range(9):
    a = i / 9 * 2 * PI + rnd.uniform(-.16, .16); L = rnd.uniform(2.7, 3.5); tw = rnd.uniform(-.5, .5); up = i % 3 == 0
    q = [P3(a + tw * t * t + .16 * math.sin(t * 7 + i), .7 + (L - .7) * t, .32 * (1 - t) ** 1.5 + .05 + .22 * math.sin(t * PI) + (.55 * max(0, t - .72) / .28 if up else 0)) for t in np.linspace(0, 1, 8)]
    ROOTS.append((q, list(np.linspace(.27, .045, 8))))


def base(p):
    r = np.sqrt(p[0] ** 2 + p[2] ** 2); ang = np.arctan2(p[2], p[0])
    d = ell(p, (0, .02, 0), (1.75, .5, 1.75)) + .07 * np.sin(ang * 7 + r * 3) * ss(.3, 1.4, r)
    for q, rr in ROOTS: d = smin(d, path(p, q, rr, .05), .16)
    d = smin(d, p[1] - .035 + .12 * ss(1.8, 3.9, r + .5 * fbm(p, 1.4, 3, 2)), .12)                 # película no chão
    d = smax(d, -ell(p, (0, .62, 0), (.8, .34, .8)), .12)                                          # leito do coração
    d = d - .035 * fbm(p, 3.5, 3, 4) - .014 * (1 - np.abs(noise(p, 9, 7))) ** 3
    return np.maximum(d, -p[1] - .02)


# ---------- costelas ----------
RIBS = []
for i in range(7):
    a = i / 7 * 2 * PI + .2 + rnd.uniform(-.1, .1); H = rnd.uniform(2.3, 3.0); lean = rnd.uniform(-.25, .25)
    RIBS.append(([P3(a + lean * t, 1.22 + .42 * math.sin(t * PI * .9) - .95 * t ** 2.2, .1 + H * t) for t in np.linspace(0, 1, 9)], [.13, .125, .115, .105, .095, .08, .062, .04, .012]))
for i in range(8):
    a = i / 8 * 2 * PI + .55; k = rnd.uniform(.5, .95); RIBS.append(([P3(a, 1.5, .1), P3(a, 1.72, .1 + k * .6), P3(a + .06, 1.78, .1 + k)], [.075, .05, .01]))


def ribs(p):
    d = None
    for q, r in RIBS: c = path(p, q, r, .03); d = c if d is None else np.minimum(d, c)
    return d - .012 * noise(p, 7, 3) - .008 * np.abs(noise(p, (30, 5, 30), 5))


def bone_col(p):
    c = np.broadcast_to(BONE, p[0].shape + (3,)) * (1 + .22 * fbm(p, 7, 3, 2))[..., None]
    return mixc(mixc(c, V(.26, .1, .08), ss(.9, .25, p[1] + .3 * noise(p, 5, 6)) * .85), V(.2, .12, .07), ss(.2, .6, fbm(p, 12, 2, 8)) * .5)


# ---------- coração (origem na base; o jogo pulsa a escala) ----------
LUMPS = [((math.cos(a) * r, y, math.sin(a) * r), s) for a, r, y, s in [(.3, .5, .45, .34), (1.6, .52, .8, .3), (2.7, .5, .38, .36), (3.8, .5, .85, .3), (4.9, .52, .42, .36), (5.7, .46, .95, .27)]]
EYES = [(.05, .66, .62, .17), (1.35, .7, .5, .13), (2.35, .68, .8, .15), (3.35, .7, .55, .16), (4.3, .66, .78, .13), (5.3, .72, .7, .15), (.75, .52, 1.08, .11)]


def core(p):
    d = ell(p, (0, .66, 0), (.68, .7, .68)); d = smin(d, cap(p, (0, 1.1, 0), (.1, 1.5, .05), .28, .15), .2)
    for c, s in LUMPS: d = smin(d, ell(p, c, (s, s, s)), .1)
    for a, r, y, s in EYES: d = smin(d, ell(p, P3(a, r - .03, y), (s * 1.28,) * 3), .06); d = smax(d, -ell(p, P3(a, r + .08, y), (s * 1.02,) * 3), .03)
    return np.maximum(d - .02 * fbm(p, 5, 3, 6), -p[1])


def veins(p):
    n = np.minimum(np.abs(fbm(p, 2.6, 2, 21)), np.abs(fbm(p, 2.3, 2, 44)))
    return np.maximum(smax(np.abs(core(p)) - .02, (n - .035) * .32, .01), .06 - p[1])


def eye_parts(lst, T=lambda q: q):
    for i, (a, r, y, s) in enumerate(lst):
        c = np.array(P3(a, r + .015, y), F); ax = (math.cos(a), .12, math.sin(a))
        yield i, c, s, ax


def eye_col(c, ax):
    n = np.array(ax, F) / np.linalg.norm(ax)
    def f(p):
        v = np.stack([p[i] - c[i] for i in range(3)], -1); v /= np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9; t = v @ n
        up = np.abs(v[..., 1]) ; side = np.sqrt(np.maximum(0, 1 - t * t - v[..., 1] ** 2))
        o = mixc(np.broadcast_to(V(.72, .62, .3), t.shape + (3,)).copy(), V(.5, .08, .06), ss(.1, .5, fbm(p, 30, 2, 3)) * ss(.9, .5, t))
        o = mixc(o, V(.95, .5, .03), ss(.8, .84, t)); return mixc(o, V(.01, .005, .01), ss(.085, .06, side) * ss(.8, .86, t))
    return f


# ---------- ovos ----------
EGGS = []
for i in range(11):
    a = i / 11 * 2 * PI + rnd.uniform(-.2, .2); EGGS.append((P3(a, rnd.uniform(1.85, 2.75), 0), rnd.uniform(.2, .34), i % 4 == 2))


def eggs(p):
    d = None
    for (x, _, z), s, op in EGGS:
        c = ell(p, (x, s * 1.05, z), (s, s * 1.4, s))
        if op: c = np.maximum(np.maximum(c, -(c + .045)), p[1] - s * 1.35 - .35 * s * np.sin(np.arctan2(p[2] - z, p[0] - x) * 5))
        d = c if d is None else smin(d, c, .05)
    return np.maximum(d - .012 * fbm(p, 8, 2, 3), -p[1])


def egg_col(p):
    v = np.abs(fbm(p, 6, 2, 31)); c = np.broadcast_to(V(.42, .34, .2), p[0].shape + (3,)) * (1 + .2 * fbm(p, 5, 3, 1))[..., None]
    return mixc(mixc(c, V(.42, .1, .42), ss(.09, .02, v)), V(.1, .04, .05), ss(.16, .0, p[1]) * .8)


# ---------- pilar da colmeia (altura 3,5; o jogo estica até a altura sorteada) ----------
def strand(k, n=12):
    return [P3(k * PI / 2 + t * 3.4, .46 * (1 - t) ** .8 + .05 + .06 * math.sin(t * 9 + k), 3.4 * t) for t in np.linspace(0, 1, n)], list(.3 * (1 - np.linspace(0, 1, n)) ** .7 + .06)


SEYE = [(1.2, .42, 2.0, .15), (3.9, .5, 1.35, .13), (5.6, .36, 2.55, .11)]
def pillar(p):
    d = ell(p, (0, 0, 0), (.95, .38, .95))
    for k in range(4): d = smin(d, path(p, *strand(k), .06), .09)
    for a, r, y, s in SEYE: d = smin(d, ell(p, P3(a, r - .06, y), (s * 1.35,) * 3), .08); d = smax(d, -ell(p, P3(a, r + .08, y), (s * 1.0,) * 3), .03)
    return np.maximum(d - .03 * fbm(p, 4, 3, 13), -p[1] - .01)


THORN = [([P3(a, .2, y), P3(a, .2 + L * .6, y + L * .25), P3(a, .2 + L, y + L * .8)], [.085, .055, .008]) for a, y, L in [(.4, .8, .75), (2.5, 1.1, .7), (4.6, .9, .8), (1.7, 2.7, .55), (3.6, 2.4, .6), (5.4, 1.9, .65)]] + [([(0, 3.2, 0), (.06, 3.7, .03), (.2, 4.15, .0)], [.11, .07, .008])]
def thorns(p):
    d = None
    for q, r in THORN: c = path(p, q, r, .03); d = c if d is None else np.minimum(d, c)
    return d - .008 * np.abs(noise(p, 14, 5))


reset(); S = Set()
S.add('ninho.a', 'base', 'skin', base, (-3.9, -.05, -3.9), (3.9, 1.3, 3.9), .032, 2600, lambda p: flesh_col(p, 1), extr=.06, res=.42)
S.add('ninho.b', 'bone', 'leather', ribs, (-2.1, 0, -2.1), (2.1, 3.3, 2.1), .02, 1000, bone_col, extr=.03, res=.6, keep=0)
S.add('ninho.c', 'egg', 'skin', eggs, (-3.3, -.02, -3.3), (3.3, 1.0, 3.3), .022, 1000, egg_col, extr=.03, res=.55, keep=0)
S.add('coracao.a', 'core', 'skin', core, (-1.1, 0, -1.1), (1.1, 1.85, 1.1), .015, 1300, lambda p: flesh_col(p, 5), extr=.03, res=.9)
S.add('veias.a', 'vein', 'flat', veins, (-1.1, .02, -1.1), (1.1, 1.85, 1.1), .013, 1500, V(.8, .25, .75), extr=.02, res=.35, keep=.003)
for nm, lst in (('veias', EYES), ('pilar_olhos', SEYE)):
    for i, c, s, ax in eye_parts(lst):
        S.add(f'{nm}.e{i}', 'eye', 'flat', None, None, None, 0, 0, eye_col(c, ax), res=1, extr=.02, hi_lo=(dome('eh', tuple(c), s, 1.9, 40, 64, ax), dome('el', tuple(c), s, 1.9, 5, 12, ax)))
S.add('pilar.a', 'base', 'skin', pillar, (-1.3, -.03, -1.3), (1.3, 3.8, 1.3), .022, 1300, lambda p: flesh_col(p, 8), extr=.04, res=.6)
S.add('pilar.b', 'bone', 'leather', thorns, (-1.3, .5, -1.3), (1.3, 4.3, 1.3), .018, 420, bone_col, extr=.025, res=.6, keep=0)

if prev and os.environ.get('HI'):
    A = lambda *k: [i['hi'] for i in S.items if i['name'].split('.')[0] in k]
    for i in S.items:
        if i['name'].split('.')[0] in ('coracao', 'veias'):
            v = verts(i['hi']); b = to_bl(np.stack([v[:, 0], v[:, 1] * 1.25 + .5, v[:, 2]], -1)); i['hi'].data.vertices.foreach_set('co', b.astype(np.float32).ravel()); i['hi'].data.update()
    preview(A('ninho', 'coracao', 'veias'), f'{prev}/ninho_hi.jpg', (.4, .55, 1), (0, 1.1, 0), 7.2, (1000, 800)); preview(A('pilar', 'pilar_olhos'), f'{prev}/pilar_hi.jpg', (.4, .3, 1), (0, 2, 0), 4.8, (700, 800))
else:
    shift(S, 1, 9.0)
    c, n = finish(S, None, 'ninho', 1024, deep=(.04, .08))
    save(S, None, 'ninho', c, n, {}, 9.0)
