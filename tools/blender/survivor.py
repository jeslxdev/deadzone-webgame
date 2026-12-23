# Sobrevivente (jogador): corpo masculino/feminino, cabeças, cabelos, barbas e acessórios.
#   blender -b -P tools/blender/survivor.py -- body_m|body_f|heads|hair|gear [pasta de prévias]
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from human import *

from assets import *
what, prev = ARGS[0], PREV
def body(sex):
    f = sex == 'f'
    B = Body(sh=.168, hipx=.092, arm=.82, leg=.93, hand=1.0, female=True, hips=1.03) if f else Body()
    S = Set()
    J = .011  # espessura da jaqueta
    def jacket(p):
        q = B.armspace(p); m = mir(p)
        t = smin(B.torso(p, J), B.shoulders(p, J), .04)
        t = np.maximum(t, .9 - p[1] + .012 * np.sin(p[0] * 26))
        t = np.maximum(t, p[1] - 1.505)
        a = np.maximum(B.upperarm(p, J + .001), -.33 - q[1])
        cuff = np.maximum(np.abs(np.sqrt((q[0] / (B.arm)) ** 2 + (q[2] / (B.arm)) ** 2) - .0525) - .009, np.abs(q[1] + .345) - .024)
        a = smin(a, cuff * F(.95), .008)
        d = smin(t, a, .035) + B.folds(p, .0075, 3)
        # abertura frontal em V e gola
        w = .012 + .075 * ss(1.18, 1.5, p[1])
        front = np.maximum(np.abs(p[0] + .004) - w, .02 - p[2])
        inner = B.torso(p, J - .02)
        d = np.maximum(d, -np.maximum(front, -inner - .02))
        nk = np.sqrt((p[0] / 1.08) ** 2 + (p[2] + .012) ** 2)
        r = .066 * (.88 if f else 1) + .32 * np.maximum(0, p[1] - 1.5) + .012
        col = np.maximum(np.abs(nk - r) - .0075, np.abs(p[1] - 1.523 + .22 * np.maximum(0, p[2])) - .034)
        col = np.maximum(col, -np.maximum(np.abs(p[0]) - .03, -p[2]))
        d = smin(d, col, .012)
        # costura dos ombros, bolso do peito e barra
        d = d + .003 * np.exp(-((q[1] + .035) / .004) ** 2) * (np.sqrt(q[0] ** 2 + q[2] ** 2) < .1)
        pk = rbox(m, (-.088 * (.86 if f else 1), 1.335, .118 + (.03 if f else 0)), (.035, .036, .016), .006)
        fl = rbox(m, (-.088 * (.86 if f else 1), 1.366, .121 + (.03 if f else 0)), (.038, .013, .017), .004)
        d = np.where(p[2] > .05, np.minimum(d, np.maximum(np.minimum(pk, fl), B.torso(p, J + .011))), d)
        hem = np.maximum(np.abs(B.torso(p, J + .001)) - .006, np.abs(p[1] - .922) - .016)
        return smin(d, hem, .006)
    S.add('jacket', 'top', 'cloth', jacket, (-.56, .86, -.17), (.56, 1.6, .2), .0052, 3000 if not f else 2800, lambda p: cloth(p, 2, .8, .32, .9))
    S.add('shirt', 'under', 'cloth', lambda p: np.maximum(np.maximum(B.torso(p, .004), p[1] - 1.5), np.maximum(-p[2] + .03, np.abs(p[0]) - .1)) + fbm(p, 16, 2, 4) * .004,
          (-.12, .9, 0), (.12, 1.53, .2), .005, 260, lambda p: hexc(0x5b5850, p, 5, .14))
    def forearms(p):
        q = B.armspace(p)
        d = np.maximum(B.forearm(p), q[1] + .315)
        pa, fi, th = B.fist(p)
        return smin(smin(np.maximum(d, -.66 - q[1]), fi, .004), th, .004)
    S.add('arms', 'skin', 'skin', forearms, (-.72, .68, -.09), (.72, 1.28, .12), .0036, 1500, lambda p: paint_skin(p, SKIN, 4), res=1.15)
    def gloves(p):
        q = B.armspace(p); pa, fi, th = B.fist(p)
        h = B.handspace(p)
        d = pa - .0035
        k = np.maximum(np.minimum(fi, th) - .003, -.082 - h[1])
        d = smin(d, np.where(h[0] < .004, k, 1), .006)
        w = np.maximum(np.abs(np.sqrt((q[0] / .95) ** 2 + (q[2] / 1.08) ** 2) - .0325 * B.arm) - .0055, np.abs(q[1] + .6) - .02)
        for i in range(4): d = np.minimum(d, ell(h, (-.0415, -.078, .0335 - i * .0222), (.006, .009, .0085)) * B.hand)
        return np.minimum(d, w)
    S.add('gloves', 'gear', 'leather', gloves, (-.72, .7, -.09), (.72, 1.03, .12), .0036, 1000, lambda p: hexc(0x3a332c, p, 6, .2), res=1.1)
    def pants(p):
        m = mir(p)
        d = smin(B.pelvis(p, .008), B.legs(p, .009, .12), .03)
        d = smin(d, loft(m, [(.15, -B.hipx - .009, -.004, .055 * B.leg, .06 * B.leg), (.2, -B.hipx - .008, -.006, .064 * B.leg, .069 * B.leg), (.26, -B.hipx - .008, -.008, .055 * B.leg, .06 * B.leg)]), .02)
        pk = np.maximum(rbox(m, (-B.hipx - .08 * B.leg, .665, 0), (.03, .07, .056), .012), B.legs(p, .028, .12))
        fl = np.maximum(rbox(m, (-B.hipx - .08 * B.leg, .725, 0), (.032, .018, .06), .006), B.legs(p, .033, .12))
        d = np.minimum(smin(d, pk, .006), fl) + B.folds(p, .0085, 9)
        s = np.exp(-((np.abs(p[0]) - (B.hipx + .072 - .02 * (.9 - p[1]))) / .003) ** 2) * (p[1] > .8)
        return np.maximum(d + .002 * s, p[1] - .965)
    S.add('pants', 'pants', 'cloth', pants, (-.25, .1, -.16), (.25, 1.0, .17), .0052, 2300, lambda p: cloth(p, 12, .8, .5, .62))
    L = B.leg
    def boots(p):
        m = mir(p); x = -B.hipx - .008
        sh = loft(m, [(.03, x, -.012, .043, .055), (.09, x, -.012, .043, .052), (.16, x, -.008, .051 * L, .057 * L), (.225, x, -.008, .054 * L, .06 * L)])
        ft = path(m, [(x, .05, -.03), (x - .003, .052, .06), (x - .008, .042, .125)], [.046, .045, .043], .02, (1, .92, 1))
        d = smin(sh, ft, .035)
        d = smin(d, np.maximum(np.abs(sh) - .006, np.abs(p[1] - .222) - .012), .004)
        d = smin(d, np.maximum(ft - .0035, .118 - p[2] + .4 * (p[1] - .04)), .003)   # biqueira
        for i in range(6):                                                      # cadarço
            y = .085 + i * .023; z = .052 if i > 1 else .083 - i * .02
            d = np.minimum(d, path(m, [(x - .02, y, z - .006), (x, y + .008, z + .004), (x + .02, y, z - .006)], .0035))
        return np.maximum(d, .018 - p[1])
    S.add('boots', 'shoes', 'leather', boots, (-.2, .0, -.09), (.2, .25, .19), .0045, 1000, lambda p: cloth(p, 21, .82, .55, .16))
    def soles(p):
        m = mir(p); x = -B.hipx - .011
        z = p[2] - .044
        w = .042 + .007 * ss(-.03, .06, z) - .012 * np.exp(-((z + .03) / .03) ** 2)
        d = np.maximum(np.maximum(np.sqrt(((m[0] - x + .06 * z * .4) / w) ** 2 + np.maximum(0, np.abs(z) - .085) ** 2 / .0022) - 1, 0) * .04 + (np.abs(m[0] - x) < 0) * 0, 0)
        d = (np.sqrt(((m[0] - x + .024 * z) / w) ** 2 + (np.maximum(0, np.abs(z) - .075) / .058) ** 2) - 1) * .042
        d = np.maximum(d, np.abs(p[1] - .017) - .016)
        return np.maximum(d, -np.maximum(np.maximum(np.abs(np.mod(p[2], .026) - .013) - .004, .034 - np.abs(m[0] - x)), p[1] - .02))
    S.add('soles', 'gear', 'leather', soles, (-.2, -.01, -.11), (.2, .045, .2), .004, 420, lambda p: hexc(0x2b2623, p, 3, .25))
    # ---------- equipamento ----------
    def straps(p):
        m = mir(p); t = np.minimum(B.torso(p, J), B.shoulders(p, J)) + B.folds(p, .003, 3)
        sx = .088 if not f else .078
        sh = np.maximum(np.abs(t - .006) - .0055, np.abs(m[0] + sx + .12 * np.maximum(0, 1.3 - p[1]) * (p[2] > 0)) - .021)
        sh = np.maximum(sh, 1.02 - p[1])
        ch = np.maximum(np.maximum(np.abs(t - .006) - .0055, np.abs(p[1] - 1.205) - .016), -p[2])
        b = np.maximum(np.abs(np.minimum(B.pelvis(p, .012), B.torso(p, J + .002)) - .003) - .0075, np.abs(p[1] - .952) - .021)
        return np.minimum(np.minimum(sh, ch), b)
    S.add('straps', 'gear', 'leather', straps, (-.27, .9, -.17), (.27, 1.58, .2), .0045, 1500, lambda p: mixc(hexc(0x4b4231, p, 7, .16), hexc(0x33291f, p, 8, .2), ss(1.0, .98, p[1])), rigid='torso')
    def pouches(p):
        m = mir(p); d = None
        fr = .125 + (.022 if f else 0)
        for x, y, w, h, z in ((-.052, 1.1, .034, .05, fr), (-.13, 1.095, .03, .044, fr - .032)):
            r = rot(0, -26 if x < -.1 else 0, 0)
            a = np.minimum(rbox(m, (x * (.86 if f else 1), y, z), (w, h, .021), .009, r), rbox(m, (x * (.86 if f else 1), y + h * .62, z + .004), (w + .003, h * .42, .022), .007, r))
            a = np.minimum(a, rbox(m, (x * (.86 if f else 1), y + h * .2, z + .025), (.007, .014, .004), .002, r))
            d = a if d is None else np.minimum(d, a)
        # bolsas do cinto e estojo de primeiros socorros
        for c, h in (((.17 * B.hips, .935, .03), (.024, .046, .042)), ((-.1, .93, -.125), (.05, .04, .026)), ((.08, .93, -.125), (.04, .035, .026))):
            d = np.minimum(d, np.minimum(rbox(p, c, h, .011), rbox(p, (c[0], c[1] + h[1] * .6, c[2]), (h[0] + .003, h[1] * .42, h[2] + .003), .008)))
        return d + fbm(p, 24, 2, 5) * .0025
    S.add('pouches', 'pouch', 'cloth', pouches, (-.24, .85, -.18), (.24, 1.18, .2), .0042, 1100, lambda p: hexc(0x5d5a3e, p, 9, .16) * mixc(np.ones(3, F), V(.6, .5, .4), ss(.2, .7, fbm(p, 9, 3, 2))), rigid='torso')
    def buckle(p):
        d = np.maximum(rbox(p, (0, .952, .128 * B.depth + .0), (.03, .021, .011), .005), -rbox(p, (0, .952, .14), (.02, .012, .012), .003))
        d = np.minimum(d, rbox(p, (0, .952, .13), (.004, .02, .008), .002))
        d = np.minimum(d, rbox(p, (0, 1.205, .14 + (.012 if f else 0)), (.021, .02, .009), .004))
        # rádio no ombro esquerdo com antena
        R = rot(8, 0, 6)
        d = np.minimum(d, rbox(p, (.112 * (.88 if f else 1), 1.36, .15 + (.012 if f else 0)), (.021, .037, .014), .006, R))
        return np.minimum(d, cap(p, (.122, 1.39, .15), (.13, 1.5, .14), .0042, .003))
    S.add('metal', 'gear', 'metal', buckle, (-.05, .91, .08), (.16, 1.53, .19), .0034, 420, lambda p: mixc(hexc(0x8d8672, p, 1, .2), hexc(0x24262a, p, 2, .2), ss(.06, .08, p[0])), rigid='torso')
    def pads(p):
        m = mir(p); x = -B.hipx - .006
        d = np.maximum(np.maximum(np.abs(B.legs(p, .019)) - .008, ell(m, (x, .468, .075), (.05, .072, .06))), 0 - p[2])
        d = smin(d, np.maximum(ell(m, (x, .47, .062), (.036, .048, .034)), -B.legs(p, .01)), .01)
        for y in (.43, .515): d = np.minimum(d, np.maximum(np.abs(B.legs(p, .013)) - .0045, np.abs(p[1] - y) - .011))
        return d
    S.add('kneepads', 'gear', 'leather', pads, (-.21, .38, -.1), (.21, .56, .14), .0042, 700, lambda p: hexc(0x34332f, p, 11, .2))
    def pack(p):
        m = mir(p); z0 = -.205 if not f else -.19
        b = rbox(p, (0, 1.265, z0), (.132, .185, .075), .05)
        b = smin(b, rbox(p, (0, 1.17, z0 - .072), (.1, .085, .042), .03), .012)
        b = smin(b, np.maximum(rbox(p, (0, 1.425, z0 - .008), (.139, .042, .088), .034), 0 * p[0] - 1), .006)
        b = np.minimum(b, rbox(m, (-.148, 1.2, z0 + .004), (.03, .088, .05), .02))
        b = b + .0035 * np.exp(-((p[1] - 1.235) / .0035) ** 2) * (p[2] < z0 - .06)
        return b + fbm(p, 15, 3, 6) * .009 + np.sin(p[1] * 90 + 5 * noise(p, 9, 2)) * .0016
    S.add('pack', 'pack', 'cloth', pack, (-.2, 1.04, -.36), (.2, 1.5, -.08), .005, 1100, lambda p: cloth(p, 31, .8, .4, 1.1), rigid='torso')
    def roll(p):
        z0 = -.2
        r = np.sqrt((p[1] - 1.505) ** 2 + (p[2] - z0) ** 2); an = np.arctan2(p[1] - 1.505, p[2] - z0)
        d = np.maximum(r - .053 - .002 * np.sin(p[0] * 70 + 3 * noise(p, 12, 3)), np.abs(p[0]) - .175)
        sp = np.mod(r - an * .0026, .0165) - .008
        d = np.maximum(d, -np.maximum(np.abs(sp) - .0028, .166 - np.abs(p[0])))
        for x in (-.09, .09): d = np.minimum(d, np.maximum(np.maximum(np.abs(r - .057) - .005, np.abs(p[0] - x) - .012), -1))
        return d
    S.add('roll', 'gear', 'cloth', roll, (-.19, 1.43, -.27), (.19, 1.575, -.13), .0042, 560,
          lambda p: mixc(hexc(0x6a6146, p, 14, .16), hexc(0x2c251d, p, 2), (np.abs(np.abs(p[0]) - .09) < .0135) & (np.sqrt((p[1] - 1.505) ** 2 + (p[2] + .2) ** 2) > .0545)), rigid='torso')
    views = [('front', ((.35, .18, 1), (0, .92, 0), 2.0)), ('back', ((-.6, .25, -1), (0, .92, 0), 2.0))]
    c, n = finish(S, B, 'survivor_' + sex, 1024 if not os.environ.get('QUICK') else 512, prev=prev, views=views)
    save(S, B, 'survivor_' + sex, c, n, dict(sh=B.sh, shy=B.shy, hipx=B.hipx, armA=ARM_A, bodyW=.36 if not f else .32, bodyD=.24, backZ=-.33))


# ============================================================
#  Cabeças, cabelos e acessórios (origem na base do pescoço)
# ============================================================
BOX = ((-.1, -.03, -.125), (.1, .345, .135))


def eyes(S, H, pre, res=1.6):
    """Globo e íris em calotas explícitas: pupila limpa e íris com cor própria."""
    ex, ey, ez = H.EY
    ir = lambda p: np.sqrt((np.abs(p[0]) - ex + .0012) ** 2 + (p[1] - ey - .0004) ** 2)
    def pair(nm, r, ang, off, lo, hi):
        o = []
        for rg, sg in (hi, lo):
            v = [dome(nm + str(x), (x * (ex - off), ey + off * .3, ez), r, ang, rg, sg) for x in (-1, 1)]; o.append(join(v, nm + ('_hi' if (rg, sg) == hi else '_lo')))
        return o
    def white(p):
        c = np.broadcast_to(V(.74, .7, .66), p[0].shape + (3,)).copy()
        return mixc(c, V(.62, .32, .27), ss(.009, .016, ir(p)) * .55)
    def iris(p):
        k = 1.05 * ss(.0078, .0055, ir(p)) * (1 + .35 * noise(p, 900, 2)) + .14
        return (k * ss(.0031, .0036, ir(p)) + .006)[..., None] * np.ones(3, F)
    S.add(pre + '.eye', 'eye', 'flat', None, 0, 0, 0, 0, white, res=res, extr=.002, hi_lo=pair(pre + '.eye', .0156, 1.5, 0, (4, 12), (24, 48)))
    S.add(pre + '.iris', 'iris', 'flat', None, 0, 0, 0, 0, iris, res=res, extr=.002, hi_lo=pair(pre + '.iris', .01605, .5, .0012, (2, 14), (24, 48)))


def heads():
    S = Set()
    for sex in 'mf':
        H = Head(female=sex == 'f'); n = 'head_' + sex
        ex, ey, ez = H.EY
        def col(p, H=H):
            m = mir(p)
            c = paint_skin(m, SKIN, 3, [((-.042, .178, .066), .03, (1.03, .84, .8), .7), ((0, .176, .11), .018, (1.05, .84, .8), .6), ((-.083, .2, -.004), .03, (1.05, .84, .8), .6),
                                        ((-.032, .205, .085), (.022, .017, .02), (.86, .74, .74), .6)])
            z = m[0] * 0; m2 = [m[0], m[1], z]
            lip = np.minimum(path(m2, [(-.0255, .1384, 0), (-.0095, .1432, 0), (0, .1415, 0)], [.0014, .0044, .0044]), path(m2, [(-.0245, .1372, 0), (-.01, .1325, 0), (0, .132, 0)], [.0014, .0052, .0056] if H.female else [.0014, .0044, .0048])) + .1 * (p[2] < .06)
            c = mixc(c, c * (V(.94, .5, .48) if H.female else V(.9, .66, .63)), ss(.0016, -.001, lip))
            if not H.female: # sombra da barba feita
                b = ss(.17, .14, p[1]) * ss(.03, .055, p[2] + .3 * (.1 - p[1]).clip(-.05, .05)) * ss(.075, .1, p[1]); c = mixc(c, c * V(.8, .8, .84), b * .55)
            r = np.sqrt((m[0] + ex) ** 2 + (p[1] - ey) ** 2 + (p[2] - ez) ** 2)
            up = (p[1] > ey + .002)
            c = mixc(c, c * V(.16, .12, .11), ss(.0177, .0162, r) * np.where(up, 1, .45) * (1 if H.female else .75))
            return c
        S.add(n + '.skin', 'skin', 'skin', lambda p, H=H: H.field(p), *BOX, .0021, 2300, col, res=1.25, extr=.006)
        eyes(S, H, n)
        def brow(p, H=H):
            m = mir(p); w = 1 if not H.female else .62
            z = m[0] * 0
            b = path([m[0], m[1], z], [(-.0125, .229, 0), (-.03, .2352, 0), (-.046, .234, 0), (-.057, .2275, 0)], [.0044 * w, .0052 * w, .0042 * w, .0018 * w])
            f = H.field(p)
            return np.maximum(np.maximum(b, np.abs(f) - .0024 + .16 * np.maximum(0, b + .003)), .05 - p[2]) + .0003 * np.sin(m[0] * 1500 + p[1] * 900)
        S.add(n + '.brow', 'hair', 'hair', brow, (-.065, .215, .05), (.065, .245, .105), .0011, 220, lambda p: np.ones(3, F) * (.75 + .25 * noise(p, 500, 1))[..., None], res=1.2, extr=.004)
    # afasta as cabeças durante o bake para uma não sombrear a outra
    shift(S)
    c, n = finish(S, None, 'heads', 1024, prev=prev, off=.003)
    save(S, None, 'heads', c, n, {}, .8)


# ---------- cabelo ----------
SK = Head()
def hairline(h, front=.288, temple=.262, burn=.196, ear=.238, back=.112):
    t = np.arctan2(np.abs(h[0]), h[2] + .004)
    return np.interp(t, [0, .5, .85, 1.1, 1.3, 1.45, 1.62, 1.95, 2.3, 3.2], [front, front - .003, temple, .232, burn, burn, ear, .2, .135, back]).astype(F)


def strands(h, amp=.0016, k=46, seed=0):
    """Mechas: sulcos ao longo do fio (do topo para as pontas)."""
    t = np.arctan2(h[0], h[2] + .01)
    w = noise(h, 26, seed) * 1.5 + noise(h, 60, seed + 1) * .5
    side = np.sin(t * k + w * 2.2 + h[1] * 16) + .5 * np.sin(t * k * 2.3 + w * 3)
    top = np.sin(h[0] * 620 + w * 2.4 + h[2] * 26) + .5 * np.sin(h[0] * 1300 + w * 3)
    return (side * (1 - ss(.27, .315, h[1])) + top * ss(.27, .315, h[1])) * F(amp * .7)


def cap_hair(h, t, line=None, k=1.0):
    y = hairline(h) if line is None else line
    return smax(SK.skull(h) - t, (y - h[1]) * F(.75) + noise(h, 90, 5) * F(.0025), .007)


def hair_curto(h):
    top = ss(.262, .325, h[1])
    q = noise(h, (38, 20, 26), 3) * .009 * top + noise(h, 75, 7) * .004
    d = cap_hair(h, .006 + .017 * top + .011 * ss(.03, .085, h[2]) * top + q)
    for x, a in ((-.032, .2), (-.01, .05), (.014, -.1), (.036, -.25)): d = smin(d, path(h, [(x, .322, .03), (x + .006, .334, .068), (x + .012 + a * .02, .316, .1)], [.013, .0125, .0045], .008), .01)
    return d + strands(h, .0021, 40)


def hair_moicano(h):
    d = cap_hair(h, .0022)
    a = np.arctan2(h[2] + .006, h[1] - .24); r = np.sqrt((h[2] + .006) ** 2 + (h[1] - .24) ** 2)
    hh = .137 + .012 * np.sin(a * 13 + .5 * noise(h, 20, 2)) - .02 * ss(-.8, -2.1, a) - .012 * ss(.5, 1, a)
    w = .017 * (1 - ss(.08, .15, r) * .72)
    c = np.maximum(np.maximum(r - hh, np.abs(h[0]) - w), np.maximum(a - 1.02, -2.2 - a) * .09)
    return smin(d, c * F(.8), .012) + np.sin(a * 62 + noise(h, 40, 1) * 2) * F(.0017) * (r > .098)


def hair_longo(h):
    d = cap_hair(h, .0135 + noise(h, 40, 2) * .003, hairline(h, .287, .258, .19, .19, .1))
    t = np.arctan2(np.abs(h[0]), h[2] + .004)
    y = np.clip(h[1], -.06, .26)
    rx = .088 + .01 * ss(.2, 0, y); rz = .1 + .004 * ss(.2, 0, y)
    r = (np.sqrt((h[0] / rx) ** 2 + ((h[2] + .012) / rz) ** 2) - 1) * .09
    c = np.maximum(np.abs(r + .003) - .0125 - .004 * noise(h, 32, 6), np.maximum(-.055 - .012 * np.sin(t * 9) - h[1], h[1] - .25))
    c = np.maximum(c, (1.28 - .12 * ss(.2, .0, h[1]) - t) * .07)
    d = smin(d, c, .014)
    m = mir(h); d = smin(d, path(m, [(-.012, .324, .05), (-.05, .296, .078), (-.074, .235, .06), (-.082, .15, .044), (-.078, .06, .042)], [.012, .0125, .0125, .011, .005], .012), .012)
    return d + strands(h, .0024, 42)


def hair_coque(h):
    d = cap_hair(h, .0068)
    c = V(0, .352, -.042); r = np.sqrt(sum((h[i] - c[i]) ** 2 for i in range(3)))
    a = np.arctan2(h[1] - c[1], h[0])
    b = ell(h, c, (.034, .03, .032)) + .0028 * np.sin(a * 5 + (h[2] - c[2]) * 160)
    d = smin(d, b, .006)
    d = np.minimum(d, np.maximum(np.abs(np.sqrt(h[0] ** 2 + (h[2] + .042) ** 2) - .0205) - .0045, np.abs(h[1] - .331) - .006))
    for x in (-.075, .075): d = smin(d, path(h, [(x * .9, .262, .055), (x * 1.02, .22, .052), (x, .17, .05)], [.0045, .0036, .0012]), .004)
    return d + strands(h, .0016, 52)


def hair_afro(h):
    d = ell(h, (0, .275, -.02), (.135, .122, .132))
    d = d + noise(h, 48, 1) * .0065 + noise(h, 105, 2) * .0045 + fbm(h, 22, 2, 5) * .005
    f = ell(h, (0, .175, .125), (.074, .108, .1))
    return cut(cut(d, f, .014), rbox(h, (0, .08, 0), (.2, .07, .2), .02), .02)


def hair_rabo(h):
    d = cap_hair(h, .0072)
    p = path(h, [(0, .29, -.098), (0, .296, -.13), (0, .25, -.162), (.004, .16, -.166), (.012, .06, -.142)], [.0155, .02, .0245, .022, .006], .016)
    p = p + np.sin(h[0] * 520 + noise(h, 26, 3) * 2.5) * .0016
    d = smin(d, p, .008)
    d = np.minimum(d, np.maximum(np.abs(np.sqrt(h[0] ** 2 + (h[1] - .292) ** 2) - .0175) - .0048, np.abs(h[2] + .113) - .0065))
    m = mir(h); d = smin(d, path(m, [(-.03, .305, .078), (-.066, .26, .072), (-.079, .2, .052), (-.074, .15, .054)], [.007, .0072, .0055, .0014], .006), .008)
    return d + strands(h, .0016, 50)


def hair_chanel(h):
    d = cap_hair(h, .015, hairline(h, .25, .245, .19, .19, .1))
    t = np.arctan2(np.abs(h[0]), h[2] + .004)
    r = (np.sqrt((h[0] / .094) ** 2 + ((h[2] + .004) / .1) ** 2) - 1) * .094
    c = np.maximum(np.abs(r - .002 - .006 * ss(.2, .1, h[1])) - .0125, np.maximum(.092 + .004 * np.sin(t * 14) - h[1], h[1] - .26))
    c = np.maximum(c, (.98 - t) * .08)
    return smin(d, c, .014) + strands(h, .0022, 44)


def hair_ralo(h):
    """Infectados: falhas no couro cabeludo e fios soltos."""
    d = cap_hair(h, .0045 + noise(h, 55, 3) * .004) + np.maximum(0, fbm(h, 20, 3, 11) + .1) * .02
    rng = np.random.default_rng(4)
    for i in range(16):
        a = rng.uniform(-2.9, 2.9); s = .84
        x, z = math.sin(a), math.cos(a)
        d = np.minimum(d, path(h, [(x * .05, .318, z * .06 - .01), (x * .079, .262, z * .098 - .008), (x * .087, .2 - rng.uniform(0, .05), z * .101 - .01), (x * .086, .13 - rng.uniform(0, .06), z * .098)][:4 if abs(a) > 1.1 else 2], [.0065, .0055, .004, .0012][:4 if abs(a) > 1.1 else 2]))
    return d + strands(h, .0016, 46)


def beard(kind):
    H = Head()
    def fn(h):
        m = mir(h); f = H.field(h)
        if kind == 'bigode':
            b = path(m, [(0, .1525, .102), (-.013, .1505, .099), (-.026, .1425, .087), (-.032, .134, .078)], [.0055, .0066, .0052, .0018], .005)
            return smin(np.maximum(b, f - .009), 1 + 0 * f, .001) + np.sin(m[0] * 900 + h[1] * 500) * .0008
        th = .0075 + .006 * ss(.14, .09, h[1]) + noise(h, 70, 3) * .0024
        d = f - (th if kind == 'barba' else th * .85)
        lip = path(m, [(-.0265, .1385, .08), (-.009, .1385, .098), (0, .138, .1)], .0088)
        if kind == 'barba':
            line = np.interp(h[2], [-.02, .015, .03, .06, .09], [.21, .21, .165, .152, .1585]).astype(F)
            d = np.maximum(d, np.maximum(h[1] - line + noise(h, 80, 2) * .003, np.maximum(-.004 - h[2], .058 - h[1])))
        else:
            c = np.sqrt((h[0] / .034) ** 2 + ((h[1] - .124) / .0385) ** 2) - 1
            d = np.maximum(d, np.maximum(c * .03 + noise(h, 80, 2) * .002, .05 - h[2]))
        return cut(d, lip, .003) + (np.sin(h[0] * 950 + noise(h, 40, 1) * 3) + np.sin(h[1] * 500 + h[2] * 700)) * .0007
    return fn


def hairs():
    S = Set(); g = lambda p: np.ones(3, F) * (.8 + .16 * fbm(p, 40, 2, 3) + .12 * noise(p, (420, 60, 420), 5))[..., None] * (.62 + .38 * ss(.05, .3, p[1]))[..., None]
    for n, fn, lo, hi, tr in (('curto', hair_curto, (-.1, .1, -.13), (.1, .36, .125), 1100), ('moicano', hair_moicano, (-.1, .1, -.17), (.1, .4, .14), 900),
                              ('longo', hair_longo, (-.125, -.085, -.14), (.125, .36, .125), 1500), ('coque', hair_coque, (-.1, .1, -.13), (.1, .4, .12), 1100),
                              ('afro', hair_afro, (-.16, .1, -.18), (.16, .42, .14), 1300), ('rabo', hair_rabo, (-.1, .03, -.205), (.1, .36, .12), 1200),
                              ('chanel', hair_chanel, (-.13, .07, -.14), (.13, .36, .13), 1300), ('ralo', hair_ralo, (-.11, .05, -.13), (.11, .35, .125), 1100)):
        S.add(n + '.hair', 'hair', 'hair', fn, lo, hi, .0026, tr, g, extr=.008, keep=.004)
    for k in ('barba', 'cavanhaque', 'bigode'):
        S.add(k + '.hair', 'hair', 'hair', beard(k), (-.08, .03, -.02), (.08, .22, .13), .0018, {'barba': 700, 'cavanhaque': 380, 'bigode': 240}[k], g, extr=.006)
    shift(S, 1, .6)
    c, n = finish(S, None, 'hair', 1024, prev=prev)
    save(S, None, 'hair', c, n, {}, .6)


# ---------- acessórios ----------
def accessories():
    S = Set(); H = Head()
    sk = lambda h: H.skull(h)
    def bandana(h):
        s = sk(h) - .0085 + np.sin(h[1] * 330 + h[0] * 30 + noise(h, 20, 2) * 2) * .0013
        d = np.maximum(np.maximum(s, -(s + .009)), np.abs(h[1] - .272 - .12 * h[2]) - .0215)
        k = ell(h, (.012, .254, -.119), (.016, .013, .012))
        t = np.minimum(cap(h, (.014, .25, -.12), (.034, .168, -.135), .009, .015, (1, 1, .34)), cap(h, (.008, .25, -.12), (-.014, .182, -.142), .008, .014, (1, 1, .34)))
        return smin(d, smin(k, t, .006), .006)
    S.add('bandana.cloth', 'gear', 'cloth', bandana, (-.11, .14, -.16), (.11, .33, .13), .0024, 900, lambda p: hexc(0x9c2622, p, 3, .16) * (1 + .9 * (noise(p, 105, 5) > .62))[..., None], extr=.006)
    def goggles(h):
        m = mir(h)
        r = rbox(m, (-.034, .213, .098), (.031, .0225, .018), .014, rot(0, -17, 0))
        d = smin(np.maximum(r, -rbox(m, (-.034, .213, .113), (.0265, .0175, .014), .011, rot(0, -17, 0))), rbox(h, (0, .215, .105), (.011, .007, .009), .005), .006)
        s = sk(h) - .0065
        st = np.maximum(np.maximum(s, -(s + .007)), np.maximum(np.abs(h[1] - .222) - .0135, h[2] - .075))
        return np.minimum(d, st)
    S.add('oculos.frame', 'gear', 'leather', goggles, (-.1, .18, -.12), (.1, .25, .13), .0022, 1000, lambda p: mixc(hexc(0x26272a, p, 2, .2), hexc(0x4b4a37, p, 3, .15), ss(.06, .05, p[2])), extr=.005)
    S.add('oculos.lens', 'glass', 'flat', lambda h: rbox(mir(h), (-.034, .213, .1035), (.028, .019, .0095), .009, rot(0, -17, 0)), (-.075, .185, .07), (.075, .24, .125), .002, 160,
          lambda p: mixc(V(.02, .035, .045), V(.35, .24, .09), ss(.2, .24, p[1] + .25 * p[0])), extr=.004)
    def mask(h):
        m = mir(h); f = H.field(h)
        d = smax(np.maximum(f - .0115, -(f - .003)), np.maximum(.03 - h[2] - .25 * (h[1] - .15), np.maximum(h[1] - .243, .083 - h[1])), .006)
        d = smin(d, ell(h, (0, .15, .095), (.034, .042, .032)), .02)
        d = smin(d, np.maximum(np.abs(np.sqrt((m[0] + .034) ** 2 + (h[1] - .21) ** 2) - .0245) - .0055, np.abs(h[2] - .1 - .35 * (m[0] + .034)) - .011), .006)
        s = sk(h) - .006
        for y in (.225, .27): d = np.minimum(d, np.maximum(np.maximum(s, -(s + .006)), np.maximum(np.abs(h[1] - y - .15 * h[2]) - .0085, h[2] - .06)))
        return d
    S.add('mascara.rubber', 'gear', 'leather', mask, (-.1, .07, -.12), (.1, .3, .15), .0023, 1500, lambda p: hexc(0x32362f, p, 2, .16), extr=.006)
    def filt(h):
        d = None
        for x in (-1, 1):
            R = rot(0, 0, 0); q = local(h, (x * .037, .128, .108), rot(18, x * 38, 0))
            r = np.sqrt(q[0] ** 2 + q[1] ** 2)
            c = np.maximum(r - .0225 - .0012 * np.sin(np.arctan2(q[1], q[0]) * 16) * (q[2] < .014), np.abs(q[2] - .012) - .0155)
            c = np.maximum(c, -np.maximum(np.maximum(np.abs(np.mod(q[0], .008) - .004) - .0014, r - .0165), .024 - q[2]))
            d = c if d is None else np.minimum(d, c)
        return np.minimum(d, np.maximum(np.sqrt(h[0] ** 2 + (h[1] - .15) ** 2) - .0135, np.abs(h[2] - .128) - .0055))
    S.add('mascara.filter', 'gear', 'metal', filt, (-.09, .09, .08), (.09, .175, .165), .0019, 560, lambda p: hexc(0x6f7257, p, 5, .2), extr=.005)
    S.add('mascara.lens', 'glass', 'flat', lambda h: np.maximum(np.sqrt((mir(h)[0] + .034) ** 2 + (h[1] - .21) ** 2) - .021, np.abs(h[2] - .099 - .35 * (mir(h)[0] + .034)) - .0055), (-.065, .18, .07), (.065, .24, .13), .002, 140,
          lambda p: mixc(V(.02, .04, .045), V(.3, .42, .4), ss(.2, .235, p[1] + .3 * p[0])), extr=.004)
    def helmet(h):
        s = sk(h) - .0205
        y = np.interp(np.arctan2(np.abs(h[0]), h[2]), [0, .7, 1.1, 1.5, 1.95, 2.3, 3.2], [.262, .258, .232, .2, .2, .178, .17]).astype(F)
        d = smax(np.maximum(s, -(s + .011)), y - h[1], .005)
        d = np.minimum(d, np.maximum(np.maximum(np.abs(s) - .0032, np.abs(y + .004 - h[1]) - .0055), -1))
        d = np.minimum(d, np.minimum(rbox(h, (0, .288, .117), (.019, .017, .011), .004, rot(-16, 0, 0)), np.minimum(rbox(mir(h), (-.1, .252, -.004), (.007, .012, .048), .004), rbox(h, (0, .3, -.122), (.03, .017, .008), .004, rot(18, 0, 0)))))
        return d + noise(h, 26, 4) * .0008
    S.add('capacete.shell', 'gear', 'cloth', helmet, (-.12, .15, -.15), (.12, .38, .145), .0025, 1300,
          lambda p: mixc(mixc(hexc(0x565a3a, p, 2, .12), srgb(0x3a3d28), ss(.02, .1, fbm(p, 20, 2, 5))), srgb(0x77704f), ss(.12, .2, fbm(p, 24, 2, 9))) * (.75 + .25 * noise(p, 260, 1))[..., None], extr=.006)
    def chin(h):
        m = mir(h); f = np.minimum(H.field(h), sk(h)) - .0035
        a = path(m, [(-.079, .245, .036), (-.066, .15, .046), (-.03, .09, .066), (0, .084, .074)], .0135); b = path(m, [(-.079, .235, -.045), (-.068, .15, .036)], .01)
        return np.maximum(np.maximum(f, -(f + .006)), np.minimum(a, b))
    S.add('capacete.strap', 'gear', 'leather', chin, (-.1, .05, -.08), (.1, .26, .12), .0022, 460, lambda p: hexc(0x2e2b22, p, 2, .16), extr=.005)
    def hat(h):
        r = np.sqrt((h[0] / 1.0) ** 2 + ((h[2] + .004) / 1.14) ** 2); a = np.arctan2(h[0], h[2])
        cr = loft(h, [(.255, 0, -.004, .091, .108), (.3, 0, -.005, .088, .104), (.355, 0, -.006, .078, .094), (.385, 0, -.004, .066, .084)], 2.2)
        cr = smax(cr, -(ell(h, (0, .418, .0), (.03, .042, .085))), .02)
        cr = smin(cr, 1 + 0 * cr, .001); cr = cut(cr, ell(mir(h), (-.07, .372, .062), (.026, .045, .035)), .016)
        by = .262 + .85 * np.maximum(0, np.abs(h[0]) - .075) ** 1.25 - .10 * np.maximum(0, np.abs(h[2]) - .1) + .003 * np.sin(a * 5)
        br = np.maximum(np.abs(h[1] - by) - .0042, r - .165 - .003 * np.sin(a * 7 + 1))
        return cut(smin(cr, br, .012), np.maximum(sk(h) - .0105, h[1] - .33), .002)
    S.add('chapeu.felt', 'gear', 'leather', hat, (-.18, .22, -.21), (.18, .4, .21), .003, 1500, lambda p: mixc(hexc(0x5f412a, p, 2, .16), srgb(0x8a6c4a), ss(.15, .6, fbm(p, 12, 3, 6)) * .5), extr=.008)
    S.add('chapeu.band', 'gear', 'leather', lambda h: np.maximum(np.abs(loft(h, [(.255, 0, -.004, .0925, .1095), (.32, 0, -.005, .0885, .105)], 2.2)) - .003, np.abs(h[1] - .281) - .0125), (-.11, .26, -.13), (.11, .3, .13), .0025, 260, lambda p: hexc(0x271a12, p, 2, .16), extr=.005)
    def kasa(h):
        r = np.sqrt(h[0] ** 2 + (h[2] + .006) ** 2); a = np.arctan2(h[0], h[2] + .006)
        y = .408 - .46 * r - .012 * (1 - np.exp(-r * 30)) + np.sin(a * 90) * .0009 * ss(.02, .08, r) + np.sin(r * 640) * .0011
        d = np.maximum(np.abs(h[1] - y) * .9 - .0052, r - .262)
        d = np.minimum(d, np.maximum(np.abs(np.sqrt((r - .26) ** 2 + (h[1] - .278) ** 2)) - .0062, -1))
        ring = np.maximum(np.abs(np.sqrt((h[0] / .9) ** 2 + (h[2] + .006) ** 2) - .092) - .005, np.abs(h[1] - .322) - .016)
        return np.minimum(d, ring)
    S.add('kasa.straw', 'gear', 'cloth', kasa, (-.275, .26, -.285), (.275, .425, .275), .0036, 1500,
          lambda p: hexc(0xb59658, p, 2, .16) * (.8 + .2 * np.sin(np.arctan2(p[0], p[2]) * 90))[..., None] * mixc(np.ones(3, F), V(.55, .45, .36), ss(.1, .7, fbm(p, 9, 3, 4))), extr=.008)
    shift(S); c, n = finish(S, None, 'accessories', 1024, prev=prev)
    save(S, None, 'accessories', c, n, {}, .8)


if __name__ == '__main__' and what != 'lib':
  reset()
  {'body_m': lambda: body('m'), 'body_f': lambda: body('f'), 'heads': heads, 'hair': hairs, 'gear': accessories}[what]()
