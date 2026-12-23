# Anatomia, roupa e cabeça compartilhadas por sobreviventes e infectados.
from lib import *

HIP, KNEE, NECK = 0.88, 0.46, 1.50
ARM_A = 36.0  # pose A: graus de abertura do braço na pose de repouso
UPPER, FORE = 0.30, 0.33


class Body:
    """Medidas. Todos os valores em metros, na pose do rig do jogo."""
    def __init__(s, **k):
        s.sh = 0.197; s.shy = 1.452; s.hipx = 0.098
        s.chest = 1.0; s.waist = 1.0; s.hips = 1.0; s.depth = 1.0
        s.arm = 1.0; s.leg = 1.0; s.hand = 1.12; s.female = False; s.belly = 0.0
        s.lean = 0.0
        s.__dict__.update(k)

    def torso_rows(s, g=0.0):
        """Silhueta do tronco com folga g."""
        c, w, h, d = s.chest, s.waist, s.hips, s.depth
        f = s.female
        r = [(0.84, 0, -.004, .158 * h, .112 * d), (0.93, 0, -.004, .155 * h, .112 * d),
             (1.04, 0, 0, (.128 if f else .143) * w, (.094 if f else .102) * d),
             (1.14, 0, .002, (.128 if f else .149) * w, (.096 if f else .105) * d),
             (1.27, 0, .006, (.148 if f else .171) * c, (.112 if f else .118) * d),
             (1.37, 0, .004, (.153 if f else .178) * c, (.108 if f else .116) * d),
             (1.445, 0, -.002, (.132 if f else .155) * c, .094 * d),
             (1.495, 0, -.006, .092 * (.9 if f else 1) * c ** .5, .078 * d ** .5),
             (1.525, 0, -.006, .06, .062)]
        return [(a, b, e, rx + g, rz + g) for a, b, e, rx, rz in r]

    def armspace(s, p):
        """Espaço local do braço direito: ombro na origem, mão em -Y, lateral em -X."""
        return local(mir(p), (-s.sh, s.shy, 0), rot(0, 0, -ARM_A))

    def torso(s, p, g=0.0):
        d = loft(p, s.torso_rows(g), 2.35)
        if s.female:
            q = mir(p)
            d = smin(d, ell(q, (-.066, 1.292, .078), (.062 + g, .06 + g, .056 + g)), .045)
        if s.belly:
            b = s.belly
            d = smin(d, ell(p, (0, 1.06, .055 + .05 * b), (.15 + .06 * b + g, .15 + .05 * b + g, .1 + .09 * b + g)), .07)
        return d

    def shoulders(s, p, g=0.0):
        q = mir(p)
        a = s.arm
        d = ell(q, (-s.sh + .004, s.shy - .004, -.002), (.063 * a + g, .068 * a + g, .064 * a + g))
        return smin(d, cap(q, (-.05, 1.492, -.012), (-s.sh + .03, s.shy + .022, -.006), .046 * a + g, .04 * a + g), .04)

    def upperarm(s, p, g=0.0):
        q = s.armspace(p); a = s.arm
        d = loft(q, [(-.33, 0, .0, .04 * a + g, .042 * a + g), (-.27, 0, 0, .042 * a + g, .044 * a + g), (-.16, 0, .004, .05 * a + g, .053 * a + g),
                     (-.06, 0, 0, .054 * a + g, .057 * a + g), (.0, 0, 0, .048 * a + g, .052 * a + g)])
        return d

    def forearm(s, p, g=0.0):
        q = s.armspace(p); a = s.arm
        return loft(q, [(-.655, 0, 0, .027 * a + g, .03 * a + g), (-.6, 0, 0, .0265 * a + g, .031 * a + g), (-.5, 0, .002, .035 * a + g, .037 * a + g),
                        (-.4, 0, .004, .044 * a + g, .044 * a + g), (-.32, 0, 0, .042 * a + g, .043 * a + g), (-.26, 0, 0, .04 * a + g, .042 * a + g)])

    def handspace(s, p):
        q = s.armspace(p)
        return [q[0] / F(s.hand), (q[1] + F(UPPER + FORE)) / F(s.hand), q[2] / F(s.hand)]

    def fist(s, p):
        """Mão fechada em torno do eixo Z (cabo da arma). Devolve (palma, dedos)."""
        h = s.handspace(p); k = F(s.hand)
        palm = smin(rbox(h, (-.024, -.042, 0), (.0155, .046, .043), .014), cap(h, (0, .02, 0), (-.014, -.02, 0), .027, .026, (1, 1, 1.15)), .025)
        palm = smin(palm, ell(h, (-.008, -.03, .03), (.018, .03, .018)), .015)
        fing = None
        for i in range(4):
            z = .0335 - i * .0222; e = (0, .003, .001, -.005)[i]
            f = path(h, [(-.026, -.078, z), (-.008, -.099 - e, z), (.022, -.09 - e, z), (.032, -.062, z), (.024, -.045, z)], [.0125, .0122, .0115, .0108, .0098], .004)
            fing = f if fing is None else np.minimum(fing, f)
        th = path(h, [(-.012, -.012, .036), (.006, -.028, .053), (.027, -.05, .05)], [.0145, .0128, .0108], .006)
        return palm * k, fing * k, th * k

    def claw(s, p, curl=1.0, seed=0):
        """Mão aberta de infectado: dedos longos, juntas salientes e unhas."""
        h = s.handspace(p); k = F(s.hand)
        d = smin(rbox(h, (-.004, -.045, 0), (.0135, .042, .04), .012), cap(h, (0, .02, 0), (-.004, -.012, 0), .026, .024, (1, 1, 1.15)), .025)
        nails = None
        for i in range(4):
            z = .033 - i * .022; sp = (.5, .16, -.2, -.56)[i]; ln = (.94, 1.05, 1, .82)[i]; c = curl * (.8 + .16 * ((i * 7 + seed) % 4))
            pts = [(-.004, -.078, z)]; a = .12 * c
            for L in (.04 * ln, .03 * ln, .024 * ln):
                q = pts[-1]; pts.append((q[0] + math.sin(a) * L, q[1] - math.cos(a) * L, q[2] + sp * L * .55)); a += .42 * c
            f = path(h, pts, [.0118, .0098, .0088, .0066], .003)
            for q in pts[1:3]: f = smin(f, np.sqrt(sum((h[j] - F(q[j])) ** 2 for j in range(3))) - F(.0108), .004)
            d = smin(d, f, .006)
            q = pts[-1]; n = cap(h, q, (q[0] + math.sin(a) * .017, q[1] - math.cos(a) * .017, q[2] + sp * .008), .0052, .0018)
            nails = n if nails is None else np.minimum(nails, n)
        th = path(h, [(-.004, -.018, .034), (.008, -.045, .062), (.018, -.07, .07), (.028, -.088, .068)], [.014, .0115, .0098, .006], .004)
        return smin(d, th, .01) * k, nails * k

    def legs(s, p, g=0.0, bottom=.1):
        q = mir(p); l = s.leg; x = -s.hipx; f = 1.04 if s.female else 1
        rows = [(.96, x + .012, -.008, .078 * l * f, .098 * l), (.86, x, -.006, .087 * l * f, .1 * l), (.76, x - .003, 0, .083 * l * f, .092 * l),
                (.62, x - .005, .002, .069 * l, .077 * l), (.5, x - .006, .004, .057 * l, .061 * l), (.45, x - .006, .004, .054 * l, .057 * l),
                (.36, x - .007, -.01, .055 * l, .061 * l), (.24, x - .008, -.008, .045 * l, .049 * l), (bottom, x - .008, -.006, .038 * l, .042 * l)]
        return loft(q, [(a, b, c, rx + g, rz + g) for a, b, c, rx, rz in rows], 2.15)

    def pelvis(s, p, g=0.0):
        h = s.hips
        return loft(p, [(.79, 0, -.006, .06 * h + g, .075 + g), (.86, 0, -.006, .142 * h + g, .106 * s.depth + g), (.93, 0, -.005, .153 * h + g, .11 * s.depth + g), (.985, 0, -.003, .145 * h + g, .105 * s.depth + g)], 2.3)

    # ---------- vincos do tecido ----------
    def folds(s, p, amp=0.006, seed=0):
        q = s.armspace(p); m = mir(p)
        w = noise(p, 9, seed) * 1.6 + noise(p, 21, seed + 3) * .5
        an = np.arctan2(q[2], q[0])
        inarm = ss(.02, -.05, q[1]) * ss(.13, .08, np.sqrt(q[0] ** 2 + q[2] ** 2))
        elbow = np.exp(-((q[1] + .3) / .085) ** 2)
        d = np.sin(q[1] * 175 + an * 1.2 + w * 1.7) * inarm * (.25 + elbow)
        waist = np.exp(-((p[1] - 1.0) / .075) ** 2) * (1 - inarm)
        d = d + np.sin(p[1] * 105 + w * 2.6 + np.abs(p[0]) * 14) * waist * .8
        arm = np.exp(-(((m[0] + s.sh - .03) / .06) ** 2 + ((p[1] - 1.36) / .07) ** 2)) * (1 - inarm)
        d = d + np.sin((m[0] * .7 + p[1]) * 120 + w * 2) * arm * .8
        low = ss(.98, .86, p[1])
        la = m[0] + s.hipx
        knee = np.exp(-((p[1] - .455) / .075) ** 2)
        crotch = np.exp(-((p[1] - .82) / .06) ** 2)
        shin = np.exp(-((p[1] - .22) / .09) ** 2)
        d = d + low * (np.sin(p[1] * 135 + w * 2.2 + la * 18) * (knee * .9 + shin * 1.1) + np.sin((p[1] + m[0] * .9) * 95 + w * 2) * crotch * .8)
        return (d * .5 + fbm(p, 13, 2, seed + 5) * .55) * F(amp)

    # ---------- pesos da pele ----------
    def weights(s, v, rigid=None):
        """Pesos por osso para vértices (n,3) na pose A."""
        p = [v[:, 0], v[:, 1], v[:, 2]]
        n = len(v)
        W = {}
        q = s.armspace(p)
        r = np.sqrt((q[0]) ** 2 + q[2] ** 2)
        A = max(1, s.arm)
        arm = ss(.055, -.075, q[1] + .25 * np.minimum(0, .06 * A - r)) * ss(.2 * A, .125 * A, r)
        arm = np.where((q[1] < -.16) & (r < .2 * A), 1, arm) * ss(.9, 1.0, p[1] + ss(-.1, -.2, q[1]))
        el = ss(-UPPER + .055, -UPPER - .055, q[1]); ha = ss(-UPPER - FORE + .03, -UPPER - FORE - .025, q[1])
        side = p[0] > 0
        for sd, m in (('R', ~side), ('L', side)):
            W['arm' + sd] = arm * (1 - el) * m; W['elbow' + sd] = arm * el * (1 - ha) * m; W['hand' + sd] = arm * el * ha * m
        rest = 1 - arm
        tor = ss(.86, .985, p[1]) * rest
        low = rest - tor
        leg = ss(.93, .8, p[1]) * low
        kn = ss(KNEE + .055, KNEE - .055, p[1])
        l = ss(-.022, .022, p[0])
        for sd, m in (('R', 1 - l), ('L', l)):
            W['leg' + sd] = leg * (1 - kn) * m; W['knee' + sd] = leg * kn * m
        W['torso'] = tor; W['hips'] = low - leg
        if rigid:
            W = {k: np.zeros(n) for k in W}; W[rigid] = np.ones(n)
        return W


BONES = ['hips', 'torso', 'legL', 'kneeL', 'legR', 'kneeR', 'armL', 'elbowL', 'handL', 'armR', 'elbowR', 'handR', 'head']


def armature(s, name='rig'):
    """Esqueleto com as mesmas juntas do rig do jogo, na pose A."""
    ad = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, ad)
    bpy.context.scene.collection.objects.link(ob)
    select([ob]); bpy.ops.object.mode_set(mode='EDIT')
    J = {'hips': ((0, HIP, 0), None), 'torso': ((0, HIP, 0), 'hips'), 'head': ((0, getattr(s, 'neckY', NECK), getattr(s, 'neckZ', 0)), 'torso')}
    a = math.radians(ARM_A)
    for sd, k in (('R', -1), ('L', 1)):
        J['leg' + sd] = ((k * s.hipx, HIP, 0), 'hips'); J['knee' + sd] = ((k * s.hipx, KNEE, 0), 'leg' + sd)
        o = np.array([k * s.sh, s.shy, 0]); d = np.array([k * math.sin(a), -math.cos(a), 0])
        J['arm' + sd] = (o, 'torso'); J['elbow' + sd] = (o + d * UPPER, 'arm' + sd); J['hand' + sd] = (o + d * (UPPER + FORE), 'elbow' + sd)
    for n in BONES:
        c, par = J[n]; b = ad.edit_bones.new(n)
        h = to_bl(np.array([c], F))[0]
        b.head = h; b.tail = (h[0], h[1], h[2] + .08)
        if par: b.parent = ad.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def skin_to(ob, arm, W):
    W = {k: v for k, v in W.items()}
    tot = sum(W.values()); tot = np.where(tot < 1e-5, 1, tot)
    for b in BONES:
        g = ob.vertex_groups.new(name=b)
        if b not in W: continue
        w = np.asarray(W[b]) / tot
        for lv in np.unique(np.round(w[w > .004] * 50)):
            if lv: g.add(np.nonzero((np.round(w * 50) == lv) & (w > .004))[0].tolist(), float(lv / 50), 'REPLACE')
    m = ob.modifiers.new('rig', 'ARMATURE'); m.object = arm
    ob.parent = arm


# ============================================================
#  CABEÇA — espaço local: origem na base do pescoço (y = NECK)
# ============================================================
class Head:
    def __init__(s, **k):
        s.female = False; s.gaunt = 0.0; s.jaw = 0.0; s.fat = 0.0; s.seed = 1; s.zombie = False
        s.wound = 0; s.lipless = False
        s.__dict__.update(k)

    EY = (.0318, .2125, .074)  # centro do olho

    def jawspace(s, h):
        """A mandíbula gira em torno da articulação (boca aberta)."""
        return local(h, (0, .182, .0), rot(s.jaw)) if s.jaw else [h[0], h[1] - F(.182), h[2]]

    def skull(s, h):
        q = mir(h)
        d = ell(h, (0, .246, -.006), (.0775, .09, .098))
        d = smin(d, ell(h, (0, .262, .024), (.066, .064, .068)), .03)  # testa
        return smin(d, ell(q, (-.05, .235, .018), (.026, .05, .055)), .02)

    def field(s, h):
        q = mir(h); f = s.female; g = s.gaunt
        d = s.skull(h)
        d = smin(d, ell(h, (0, .185, .036), (.0585 - .003 * g, .058, .06)), .03)                 # face média
        if g < .4: d = smin(d, ell(h, (0, .152, .04), (.0515, .046, .05)), .03)
        d = smin(d, ell(q, (-.046, .187, .06), (.0215, .0155, .022), rot(0, 28, 10)), .024)      # maçãs
        j = s.jawspace(h); jq = mir(j)
        w = .8 if f else .97
        jaw = path(jq, [(-.054 * w, -.022, .002), (-.0455 * w, -.061, .024), (-.017 * w, -.088, .066), (0, -.09, .071)], [.0165, .0165, .0155, .0165], .012)
        jaw = smin(jaw, ell(j, (0, -.052, .048), (.043 * w, .038, .04)), .024)
        jaw = smin(jaw, ell(j, (0, -.086, .0745), ((.0135 if f else .019), .0145, .0135)), .014)      # queixo
        if s.fat:
            jaw = smin(jaw, ell(j, (0, -.075, .02), (.062 * s.fat, .036, .055)), .03)
            d = smin(d, ell(q, (-.045, .15, .035), (.03 * s.fat, .038, .036)), .03)
        d = smin(d, jaw, .02 if s.jaw else .026)
        # arco superciliar, nariz
        d = smin(d, path(q, [(-.006, .229, .0905), (-.03, .2335, .084), (-.055, .225, .062)], [.0085, .0095, .008] if not f else [.005, .0055, .006], .008), .014)
        nose = path(h, [(0, .227, .089), (0, .2, .1005), (0, .1755, .1125)], [.0075, .0082, .0102 if not f else .0088], .008)
        nose = smin(nose, ell(q, (-.0118, .172, .0985), (.0082, .0075, .0115)), .009)
        if s.zombie: nose = nose + np.maximum(0, noise(h, 60, s.seed)) * F(.003)
        d = smin(d, nose, .013)
        d = cut(d, ell(q, (-.0062, .1655, .1035), (.0033, .0028, .0055)), .004)
        # órbitas
        ey = s.EY
        d = cut(d, ell(q, (-ey[0], ey[1] + .001, ey[2] + .024), (.0215, .0145 + .003 * g, .016 + .003 * g)), .016)
        d = cut(d, ell(q, (-.012, .2115, .094), (.007, .01, .008)), .012)
        # pálpebras: casca sobre o globo com a fenda aberta
        r = np.sqrt((q[0] + ey[0]) ** 2 + (h[1] - ey[1]) ** 2 + (h[2] - ey[2]) ** 2)
        op = .0082 if s.zombie else .0062 if f else .005
        c = h[1] - ey[1] - F(.0006 if s.zombie else -.0011) - (q[0] + ey[0]) * F(-.12)
        slit = np.sqrt(((q[0] + ey[0]) / F(.0135)) ** 2 + (c / F(op)) ** 2) - 1
        lid = np.maximum(r - F(.0172), -slit * F(.006))
        d = smin(d, lid, .004)
        d = np.maximum(d, -(np.maximum(r - F(.0152), slit * F(.006))))
        # boca
        if s.jaw > 6:
            m = ell(h, (0, .1335 - .0009 * s.jaw, .083), (.0255, .011 + .00085 * s.jaw, .034))
            d = cut(d, m, .008)
            d = smin(d, path(q, [(-.025, .1385 - .0007 * s.jaw, .083), (-.012, .1505, .0935), (0, .151, .0965)], .0046, .003), .006)
            lo = [jq[0], jq[1], jq[2]]
            d = smin(d, path(lo, [(-.0245, -.0465, .08), (-.012, -.0565, .0905), (0, -.0575, .093)], .005, .003), .006)
        else:
            up = path(q, [(-.0265, .1385, .0785), (-.0095, .1435, .0945), (0, .1418, .0975)], [.0035, .0056 if f else .0047, .0052], .004)
            lw = path(q, [(-.024, .1365, .0795), (-.01, .1325, .0935), (0, .132, .0965)], [.0035, .0064 if f else .0054, .0066], .004)
            d = smin(d, smin(up, lw, .003), .007)
            d = cut(d, path(q, [(-.028, .1388, .085), (-.013, .1376, .0985), (0, .1372, .104)], .0014), .003)
            d = cut(d, ell(q, (-.0285, .1385, .083), (.0022, .002, .004)), .003)
            d = cut(d, cap(h, (0, .1475, .104), (0, .158, .1055), .0022), .004)
        if g:
            d = cut(d, ell(q, (-.058, .148, .058), (.016, .03, .026)), .024) if g > .4 else d
            d = cut(d, ell(q, (-.077, .232, .036), (.012, .026, .026)), .02)
        # orelhas
        R = rot(8, -22, -7)
        e = ell(q, (-.0815, .2, -.008), (.0085, .0315, .0195), R)
        e = cut(e, ell(q, (-.0905, .203, -.003), (.007, .021, .0115), R), .004)
        e = smin(e, ell(q, (-.0845, .197, .006), (.0045, .008, .0045)), .004)
        if s.zombie and s.wound != 2: e = np.where(h[0] > 0, cut(e, ell(h, (.092, .222, -.02), (.02, .016, .02)), .003), e)
        d = smin(d, e, .008)
        # pescoço (entra na gola)
        nr = (.041 if f else .0505) * (1 - .1 * g + .25 * s.fat)
        n = loft(h, [(-.035, 0, -.012, nr * 1.22, nr * 1.12), (.02, 0, -.012, nr * 1.04, nr), (.09, 0, -.006, nr, nr), (.15, 0, -.004, nr, nr * 1.05)])
        n = smin(n, cap(q, (-.05, .165, -.018), (-.012, -.005, .034), .0135, .01), .016)
        if not f: n = smin(n, ell(h, (0, .062, .045), (.008, .012, .009)), .012)
        d = smin(d, n, .022)
        if s.zombie: d = d + fbm(h, 45, 3, s.seed) * F(.0022) + np.maximum(0, noise(h, 95, s.seed + 9) - .45) * F(.004)
        return d

    def gore(s, h):
        """Ferida profunda: usada para abrir a pele e revelar o osso."""
        w = noise(h, 42, s.seed + 40) * F(.009)
        c, r = {1: ((.052, .152, .062), (.03, .03, .036)), 2: ((-.045, .29, .045), (.034, .03, .044)), 3: ((.058, .245, .035), (.03, .036, .04))}.get(s.wound, ((9, 9, 9), (.01, .01, .01)))
        return ell(h, c, r) + w


def teeth(h, s):
    """Duas fileiras de dentes."""
    d = None
    j = s.jawspace(h)
    for up in (True, False):
        for i in range(-4, 5):
            a = i * .29 if up else i * .27
            x, z = math.sin(a) * .0235, .064 + math.cos(a) * .0275
            if (i * 5 + (3 if up else 1) + s.seed) % 7 == 0: continue
            ln = .0062 if abs(i) != 2 else .0082
            t = rbox(h if up else j, (x, (.1455 if up else -.0505), z), (.0031, ln, .0028), .0018, rot(0, math.degrees(a), 0))
            d = t if d is None else np.minimum(d, t)
        g = path(h if up else j, [(math.sin(k * .3) * .0225, .1515 if up else -.0565, .063 + math.cos(k * .3) * .0265) for k in range(-4, 5)], .0052)
        d2 = g if up else np.minimum(d2, g)
    return d, d2


# ---------- pintura da pele ----------
def paint_skin(p, base, seed=0, hot=()):
    """Variação de tom; hot: [(centro, raio, cor, força)]."""
    c = np.broadcast_to(np.array(base, F), p[0].shape + (3,)).copy()
    c *= (1 + .07 * fbm(p, 24, 3, seed) + .05 * noise(p, 110, seed + 2))[..., None]
    for o, r, k, a in hot:
        d = np.sqrt(sum(((p[i] - F(o[i])) / F(r if np.isscalar(r) else r[i])) ** 2 for i in range(3)))
        c = mixc(c, c * np.array(k, F), a * ss(1, .2, d))
    return c
