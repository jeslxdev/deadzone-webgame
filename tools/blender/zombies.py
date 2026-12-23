# Infectados: um GLB por tipo, com corpo articulado, cabeça separada e peças que animam.
#   blender -b -P tools/blender/zombies.py -- andarilho_m|andarilho_f|corredor|brutamontes|cuspidor|explosivo|blindado [prévias]
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assets import *
import importlib
ZSKIN = (.84, .84, .8)
FLESH, DEEP, BONE = srgb(0x8c2b22), srgb(0x4a0f0d), srgb(0xcabf9b)


def blob(p, c, r, seed=1, a=.35):
    """Mancha irregular: >0 dentro."""
    r = (r, r, r) if np.isscalar(r) else r
    return 1 - np.sqrt(sum(((p[i] - F(c[i])) / F(r[i])) ** 2 for i in range(3))) + a * fbm(p, 32, 3, seed)


def gorecol(p, seed=1):
    n = fbm(p, 60, 3, seed)
    return mixc(mixc(FLESH, DEEP, ss(-.2, .35, n)), srgb(0xb0564a), ss(.3, .7, noise(p, 130, seed + 3)) * .6)


def rotten(p, seed, blood=(), base=ZSKIN):
    """Pele necrosada: manchas roxas, veias, sujeira e sangue seco (multiplicados pela cor do infectado)."""
    c = paint_skin(p, base, seed)
    c = mixc(c, c * V(.66, .5, .62), ss(.05, .55, fbm(p, 9, 3, seed + 1)) * .75)
    c = mixc(c, c * V(.72, .8, .55), ss(.1, .6, fbm(p, 13, 3, seed + 2)) * .7)
    ve = np.abs(noise([p[0] + .02 * noise(p, 30, 5), p[1], p[2]], 24, seed + 6)); c = mixc(c, c * V(.5, .42, .56), ss(.07, .0, ve) * ss(-.1, .4, fbm(p, 7, 2, seed + 7)) * .7)
    for o, r in blood: c = mixc(c, c * V(.5, .07, .05), ss(-.15, .35, blob(p, o, r, seed + 11, .8)) * .92)
    return c


def rags(p, seed, v=.7, blood=(), floor=.7):
    c = cloth(p, seed, v, .62, floor)
    c = mixc(c, c * V(.6, .52, .42), ss(.0, .5, fbm(p, 10, 3, seed + 21)) * .6)
    for o, r in blood: c = mixc(c, c * V(.42, .06, .05), ss(-.2, .3, blob(p, o, r, seed + 13, .85)) * .95)
    return c


class Z:
    """Definição de um tipo: medidas, cabeça, rasgos e feridas."""
    def __init__(s, B, H, **k):
        s.B = B; s.H = H
        s.tears = []; s.wounds = []; s.blood = []; s.bare = 'L'; s.sleeve = (.36, .2); s.pant = (.1, .3)
        s.top_v = .72; s.pant_v = .7; s.shoes = True; s.g = .009; s.tris = (1500, 1500, 1200); s.seed = 1; s.hair = None; s.boils = 0
        s.__dict__.update(k)

    # ---------- anatomia ----------
    def foot(s, p):
        m = mir(p); x = -s.B.hipx - .008; L = s.B.leg
        d = path(m, [(x, .042, -.03), (x - .002, .052, .03), (x - .008, .026, .1)], [.034 * L, .034 * L, .026 * L], .02)
        d = smin(d, cap(m, (x, .13, -.006), (x, .05, -.012), .032 * L, .032 * L), .03)
        for i in range(5): d = smin(d, cap(m, (x + .026 - i * .0145, .02, .095 - .006 * i), (x + .029 - i * .0165, .015, .135 - .009 * i), .0105 if i else .013, .009 if i else .012), .006)
        return np.maximum(d, .004 - p[1])

    def nude(s, p):
        B = s.B; q = mir(p)
        t = smin(B.torso(p), B.shoulders(p), .045)
        if not B.female: t = smin(t, ell(q, (-.072 * B.chest, 1.345, .082 * B.depth), (.07 * B.chest, .046, .034)), .03)
        lean = 1.25 - B.waist
        rib = np.sin((p[1] - .35 * np.abs(p[0]) + .25 * np.abs(p[2])) * 205) * ss(1.1, 1.16, p[1]) * ss(1.36, 1.28, p[1]) * ss(.02, .07, np.abs(p[0]))
        t = t - F(.0042 * max(0, lean + .25)) * rib
        t = t + F(.006) * np.exp(-(p[0] / .012) ** 2) * (np.abs(p[2]) > .03)
        a = smin(B.upperarm(p), B.forearm(p), .03)
        c, nails = B.claw(p, seed=s.seed)
        l = smin(B.pelvis(p), B.legs(p, 0, .08), .03)
        d = smin(smin(t, a, .035), l, .03)
        d = smin(smin(d, s.foot(p), .02), np.minimum(c, nails), .008)
        d = d + fbm(p, 38, 3, s.seed) * .0028
        if s.boils:
            n = noise(p, 26, s.seed + 31); d = d - np.maximum(0, n - .52) * .035 * s.boils
        return d

    def wound(s, p):
        w = np.full(p[0].shape, -9, F)
        for i, (c, r) in enumerate(s.wounds): w = np.maximum(w, blob(p, c, r, s.seed + 50 + i, .3))
        return w

    def tear(s, p):
        w = np.full(p[0].shape, -9, F)
        for i, (c, r) in enumerate(s.tears): w = np.maximum(w, blob(p, c, r, s.seed + 70 + i, .75))
        return w

    def skin(s, p):
        return s.nude(p) + .022 * ss(-.05, .1, s.wound(p)) - .003 * np.exp(-((s.wound(p) + .1) / .07) ** 2)

    def inner(s, p):
        """Músculo e costelas à vista dentro das feridas."""
        d = s.nude(p) + .0105 + fbm(p, 70, 2, 3) * .004
        r = np.sin((p[1] - .4 * np.abs(p[0]) + .3 * p[2]) * 215)
        rb = s.nude(p) + .004 + .012 * (r < .1) - .004 * ss(.1, 1, r)
        d = np.where((p[1] > 1.1) & (p[1] < 1.4) & (np.abs(p[0]) > .035) & (np.abs(p[0]) < .26 * s.B.chest), np.minimum(d, rb), d)
        return np.maximum(d, -.25 - s.wound(p))

    def innercol(s, p):
        r = np.sin((p[1] - .4 * np.abs(p[0]) + .3 * p[2]) * 215)
        b = (p[1] > 1.1) & (p[1] < 1.4) & (r > .12) & (np.abs(p[0]) > .035)
        c = gorecol(p, s.seed)
        return np.where(b[..., None], mixc(BONE, FLESH, ss(-.1, .5, fbm(p, 40, 2, 5)) * .7), c)

    # ---------- roupa ----------
    def hang(s, p, seed, amp=.05):
        return amp * noise(p, (34, 5, 34), seed) + amp * .4 * noise(p, (90, 9, 90), seed + 1)

    def fold(s, p, a, seed):
        """Dobras irregulares: o padrão do corpo quebrado por ruído alongado."""
        return s.B.folds(p, a, seed) * ss(-.25, .5, noise(p, 8, seed + 60)) * .75 + F(a * .55) * noise([p[0] + .4 * p[1], p[1], p[2]], (22, 17, 22), seed + 61)

    def shirt(s, p, hem=.86, open_=0.0):
        B = s.B; q = B.armspace(p); g = s.g
        t = smin(B.torso(p, g + .004), B.shoulders(p, g), .045)
        t = smin(t, smax(B.pelvis(p, g + .012), (p[1] - .985) * F(.6), .06), .07)
        t = np.maximum(t, hem + s.hang(p, 3, .035) - p[1]); t = np.maximum(t, p[1] - 1.515 - .02 * noise(p, 30, 4))
        a = B.upperarm(p, g + .003)
        fo = B.forearm(p, g + .003)
        a = smin(a, np.maximum(fo, -.64 - q[1]), .03)
        ln = np.where(p[0] > 0, s.sleeve[1], s.sleeve[0])
        a = np.maximum(a, -ln - s.hang([q[1] * 0 + q[0], q[1] * 0, q[2]], 7, .045) - q[1])
        d = smin(t, a, .035) + s.fold(p, .0095, s.seed)
        nk = np.sqrt((p[0] / .078) ** 2 + ((p[2] - .02) / .085) ** 2) - 1
        d = d + .03 * ss(.12, -.1, nk + (1.5 - p[1]) * 7 * (p[2] > 0))
        if open_: d = d + .03 * ss(.01, -.01, np.abs(p[0] + .012 * np.sin(p[1] * 14)) - open_ * (.4 + 2.2 * np.abs(p[1] - 1.2))) * (p[2] > 0)
        return d + .024 * ss(-.05, .08, s.tear(p))

    def pants(s, p):
        B = s.B
        d = smin(B.pelvis(p, .009), B.legs(p, .011, .05), .03) + s.fold(p, .01, s.seed + 4)
        ln = np.where(p[0] > 0, s.pant[1], s.pant[0])
        d = np.maximum(d, ln + s.hang(p, 9, .05) - p[1])
        w = np.maximum(np.abs(B.pelvis(p, .012)) - .006, np.abs(p[1] - .955) - .018)
        d = np.minimum(np.maximum(d, p[1] - .965), w)
        return d + .024 * ss(-.05, .08, s.tear(p))

    def shoe(s, p):
        m = mir(p); x = -s.B.hipx - .008; L = s.B.leg
        ft = path(m, [(x, .048, -.032), (x - .003, .05, .055), (x - .008, .038, .118)], [.043 * L, .043 * L, .039 * L], .02)
        sh = loft(m, [(.04, x, -.012, .042 * L, .05 * L), (.115, x, -.012, .041 * L, .048 * L)])
        d = smin(ft, sh, .03)
        so = np.maximum((np.sqrt(((m[0] - x + .024 * (p[2] - .042)) / (.047 * L)) ** 2 + (np.maximum(0, np.abs(p[2] - .042) - .075) / (.056 * L)) ** 2) - 1) * .044, np.abs(p[1] - .015) - .014)
        d = np.minimum(np.maximum(d, .016 - p[1]), so)
        return np.where(p[0] > 0, 1, d) if s.bare == 'L' else d

    # ---------- montagem ----------
    def build(s, name, extra=None, shirt=None, size=1024):
        S = Set(); B = s.B; q = 'QUICK' in os.environ
        X = B.sh + .72 * B.arm ** .3; Zm = .17 * B.depth + .06
        vox = .0052 if B.arm < 1.3 else .0066
        lo, hi = (-X, -.005, -Zm - .04), (X, 1.6, Zm + .06)
        S.add('body.skin', 'skin', 'skin', s.skin, lo, hi, vox * .92, 5200, lambda p: rotten(p, s.seed, [(c, tuple(np.array(r) * 1.7)) for c, r in s.wounds] + s.blood), extr=.01)
        if s.wounds: S.add('body.gore', 'gore', 'flat', s.inner, (-X * .6, .05, -Zm), (X * .6, 1.56, Zm + .06), .005, 1500, s.innercol, extr=.01)
        S.add('body.top', 'top', 'cloth', shirt or s.shirt, (-X, .7, -Zm - .05), (X, 1.58, Zm + .09), vox, s.tris[0] * 2, lambda p: rags(p, s.seed + 1, s.top_v, [(c, tuple(np.array(r) * 1.5)) for c, r in s.wounds] + s.blood, .95), extr=.012)
        S.add('body.pants', 'pants', 'cloth', s.pants, (-.32, .02, -.24), (.32, .99, .24), vox, s.tris[1], lambda p: rags(p, s.seed + 2, s.pant_v, s.blood), extr=.012)
        if s.shoes: S.add('body.shoes', 'shoes', 'leather', s.shoe, (-.27, -.004, -.12), (.27, .16, .22), .0045, 520, lambda p: cloth(p, 21, .8, .6, .2) * mixc(np.ones(3, F), V(.42, .4, .4), p[1] < .03))
        S.add('body.stump', 'gore', 'flat', lambda p: loft(p, [(1.44, 0, -.008, .05, .05), (1.518, 0, -.01, .042, .042)]) + noise(p, 60, 2) * .006, (-.07, 1.42, -.07), (.07, 1.55, .06), .005, 120, lambda p: gorecol(p, 9))
        if extra: extra(S)
        s.head(S)
        # a cabeça é esculpida na origem dela: sobe para o lugar só para o bake
        ny, nz = getattr(B, 'neckY', NECK), getattr(B, 'neckZ', 0)
        for i in S.items:
            if i['name'].split('.')[0] == 'head': move(i, (0, ny, nz))
        if prev and 'HI' in os.environ: preview([i['hi'] for i in S.items], f'{prev}/z_{name}_hi.jpg', (.45, .15, 1), (0, .93, 0), 2.1)
        c, n = finish(S, B, name, 512 if q else size, prev=None, off=.006)
        for i in S.items:
            if i['name'].split('.')[0] == 'head': move(i, (0, -ny, -nz))
        zsave(S, B, 'zombie_' + name, c, n, s, (ny, nz))

    def head(s, S):
        H = s.H
        lo, hi = (-.115, -.04, -.13), (.115, .35, .15)
        gore = H.wound > 0
        sk = (lambda p: H.field(p) + .016 * ss(.004, -.004, H.gore(p))) if gore else H.field
        def col(p):
            c = rotten(p, s.seed + 3, [((0, .115, .09), (.034, .05, .04)), ((.02, .04, .05), (.03, .06, .03))])
            m = mir(p); r = np.sqrt((m[0] + H.EY[0]) ** 2 + (p[1] - H.EY[1]) ** 2 + (p[2] - H.EY[2] - .012) ** 2)
            c = mixc(c, c * V(.26, .17, .2), ss(.034, .017, r) * .92)
            if gore: c = mixc(c, c * V(.5, .06, .05), ss(.016, .001, H.gore(p)))
            return mixc(c, c * V(.3, .05, .05), ss(.04, .02, np.sqrt((p[0] / 1.1) ** 2 + (p[1] - .122) ** 2 + (p[2] - .068) ** 2)) * (p[2] < .088))
        S.add('head.skin', 'skin', 'skin', sk, lo, hi, .0025, 1250, col, res=1.55, extr=.007)
        t = lambda p: np.minimum(*teeth(p, H))
        S.add('head.teeth', 'gore', 'flat', t, (-.035, .03, .045), (.035, .165, .105), .0015, 260, lambda p: np.where((teeth(p, H)[0] < teeth(p, H)[1])[..., None], mixc(srgb(0xb7a878), srgb(0x5c3b22), ss(-.2, .5, noise(p, 160, 4))), DEEP), res=1.5, extr=.005)
        if gore:
            def bone(p): return np.maximum(H.field(p) + .0062 + noise(p, 90, 2) * .0012, H.gore(p) - .006)
            S.add('head.bone', 'gore', 'flat', bone, lo, hi, .0026, 300, lambda p: mixc(BONE, gorecol(p, 4), ss(-.004, .002, H.gore(p)) * .8 + ss(.1, .5, noise(p, 70, 7)) * .5), res=1.5, extr=.006)
        if s.hair:
            sv = importlib.import_module('survivor')
            fn = getattr(sv, 'hair_' + s.hair)
            S.add('head.hair', 'hair', 'hair', lambda p: fn(p) + np.maximum(0, fbm(p, 18, 3, s.seed + 4) + (.0 if s.hair == 'ralo' else .02)) * .016, (-.125, -.08, -.14), (.125, .36, .125), .0028, 900, lambda p: np.ones(3, F) * (.75 + .3 * fbm(p, 40, 2, 3))[..., None], res=1.1, extr=.008, keep=.01)


def move(i, d):
    for o in (i['hi'], i['lo']):
        v = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3); v += to_bl(np.array([d], F)); o.data.vertices.foreach_set('co', v.ravel()); o.data.update()


def zsave(S, B, name, c, n, s, neck):
    ci = save_img(name + '_c', c, OUT + f'/{name}_c.webp'); ni = save_img(name + '_n', n, OUT + f'/{name}_n.webp', 84, True)
    mats = {}; g = {}
    for i in S.items:
        l = i['lo']; l.data.materials.clear(); sl = i['slot']
        if sl not in mats: mats[sl] = low_mat(sl, ci, ni)
        l.data.materials.append(mats[sl]); g.setdefault(i['name'].split('.')[0], []).append(i)
    if prev:
        # tinge como o jogo para conferir o resultado
        tint = {'skin': (.3, .33, .22), 'top': (.12, .1, .1), 'pants': (.06, .075, .11), 'shoes': (.03, .025, .02), 'hair': (.03, .02, .015)}
        for k, m in mats.items():
            if k in tint:
                nt = m.node_tree; bs = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'); a = bs.inputs['Base Color'].links[0].from_node
                mu = nt.nodes.new('ShaderNodeVectorMath'); mu.operation = 'MULTIPLY'; mu.name = 'TINT'; mu.inputs[1].default_value = tint[k]
                nt.links.new(a.outputs[0], mu.inputs[0]); nt.links.new(mu.outputs[0], bs.inputs['Base Color'])
        for i in g['head']: i['lo'].location = (0, -neck[1], neck[0])
        for k in g:
            if k not in ('body', 'head'):
                for i in g[k]: i['lo'].location = to_bl(np.array([i['at']], F))[0]
        preview([i['lo'] for i in S.items], f'{prev}/{name}.jpg', (.45, .15, 1), (0, .93, 0), 2.1, (620, 800), 16)
        for i in S.items: i['lo'].location = (0, 0, 0)
        for m in mats.values():
            nt = m.node_tree; bs = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
            if 'TINT' in nt.nodes: a = nt.nodes['TINT'].inputs[0].links[0].from_node; nt.links.new(a.outputs[0], bs.inputs['Base Color']); nt.nodes.remove(nt.nodes['TINT'])
    arm = armature(B); arm.name = name
    for i in g['body']: skin_to(i['lo'], arm, B.weights(verts(i['lo']), i['rigid']))
    out = [arm]
    for k, v in g.items(): out.append(join([i['lo'] for i in v], k))
    for k, v in dict(sh=B.sh, shy=B.shy, hipx=B.hipx, armA=ARM_A, bodyW=.36 * B.chest, bodyD=.22 * B.depth, neckY=neck[0], neckZ=neck[1], eyes=list(s.H.EY)).items(): arm[k] = v
    for k, v in g.items():
        if k not in ('body', 'head'): bpy.data.objects[k]['at'] = list(v[0]['at'])
    log('tris', {k: len(bpy.data.objects[k].data.polygons) for k in g})
    export(out, OUT + f'/{name}.glb')
    os.remove(OUT + f'/{name}_c.webp'); os.remove(OUT + f'/{name}_n.webp')


# ============================================================
#  Tipos
# ============================================================
def andarilho_m():
    Z(Body(chest=.96, waist=.86, arm=.86, leg=.9, hand=1.08), Head(zombie=True, jaw=15, gaunt=.8, wound=1, seed=3), seed=3, hair='ralo',
      sleeve=(.6, .17), pant=(.09, .34), bare='L', tears=[((-.1, 1.2, .1), (.075, .09, .08)), ((.13, 1.05, .06), (.05, .05, .07)), ((-.1, .62, .08), (.05, .07, .05)), ((-.08, 1.3, -.1), (.08, .05, .06))],
      wounds=[((-.095, 1.21, .1), (.055, .07, .07)), ((.27, 1.2, .02), (.05, .05, .05))], blood=[((0, 1.4, .1), (.1, .13, .1)), ((.1, .75, .1), (.06, .1, .06))]).build('andarilho_m')


def andarilho_f():
    B = Body(sh=.165, hipx=.09, arm=.76, leg=.86, hand=1.0, female=True, waist=.92)
    Z(B, Head(zombie=True, female=True, jaw=17, gaunt=.7, wound=3, seed=8), seed=8, hair='longo', sleeve=(.08, .12), pant=(.4, .16), bare='L',
      tears=[((.09, 1.12, .09), (.06, .06, .07)), ((-.09, .7, .08), (.05, .06, .05)), ((.09, .55, .08), (.04, .05, .05)), ((.02, 1.2, -.1), (.07, .08, .06))],
      wounds=[((.085, 1.13, .09), (.045, .045, .06)), ((-.2, 1.29, .02), (.04, .06, .05))], blood=[((0, 1.36, .12), (.09, .14, .1)), ((-.1, .4, .05), (.05, .1, .06))]).build('andarilho_f')


def corredor():
    B = Body(sh=.186, chest=.9, waist=.78, depth=.9, arm=.78, leg=.84, hand=1.16)
    z = Z(B, Head(zombie=True, jaw=24, gaunt=1, wound=2, seed=13), seed=13, sleeve=(.42, .5), pant=(.13, .24), bare='', g=.013, top_v=.74,
          tears=[((.1, 1.18, .09), (.06, .08, .06)), ((-.09, .56, .07), (.05, .08, .05)), ((-.12, 1.3, -.08), (.06, .07, .05))],
          wounds=[((.095, 1.19, .09), (.04, .06, .06)), ((-.1, .57, .07), (.035, .055, .04))], blood=[((0, 1.38, .1), (.08, .16, .1)), ((-.4, 1.0, 0), (.1, .1, .08))])
    def hoodie(p):
        d = Z.shirt(z, p, .87)
        # capuz caído, cordões e bolso canguru
        a = np.arctan2(p[0], p[2] + .02); r = np.sqrt((p[0] / .1) ** 2 + ((p[2] + .025) / .1) ** 2)
        h = np.sqrt(((r - 1) * .1) ** 2 + ((p[1] - 1.498 + .045 * (p[2] + .02) * 4 * (p[2] > 0)) / 1.15) ** 2) - (.017 + .024 * ss(.6, 2.6, np.abs(a)))
        d = smin(d, h + noise(p, 28, 3) * .005, .014)
        m = mir(p); d = np.minimum(d, path(m, [(-.026, 1.475, .098), (-.03, 1.4, .125), (-.027, 1.33, .13)], .0042))
        pk = np.maximum(np.maximum(B.torso(p, .024), np.abs(p[1] - 1.03) - .062), np.maximum(np.abs(p[0]) - .1 + .5 * np.maximum(0, p[1] - 1.03), -p[2]))
        return smin(d, pk + .024 * ss(-.05, .08, z.tear(p)), .006)
    op = z.pants
    base = rags
    def build():
        g = globals(); old = g['rags']
        def striped(p, seed, v=.7, blood=(), floor=.7):
            c = old(p, seed, v, blood, floor)
            if seed == z.seed + 2:  # duas listras laterais claras no agasalho
                s = np.abs(p[2] + .006); k = ((s < .008) | (np.abs(s - .02) < .005)) & (np.abs(p[0]) > B.hipx + .01) & (p[1] < .93)
                c = np.where(k[..., None], c * 2.6 + .1, c * .8)
            return c
        g['rags'] = striped; z.build('corredor', shirt=hoodie); g['rags'] = old
    build()


def brutamontes():
    B = Body(sh=.292, shy=1.44, hipx=.128, chest=1.62, waist=1.62, hips=1.38, depth=1.62, arm=1.72, leg=1.42, hand=1.55)
    B.neckY = 1.5; B.neckZ = .075
    z = Z(B, Head(zombie=True, jaw=9, gaunt=.1, fat=.75, wound=2, seed=21), seed=21, sleeve=(.03, .06), pant=(.1, .13), bare='', tris=(1300, 1700, 1200), boils=.35, pant_v=.8,
          tears=[((.12, 1.1, .2), (.07, .09, .12)), ((-.16, .6, .1), (.06, .08, .08))], wounds=[((.13, 1.11, .19), (.05, .07, .1)), ((-.42, 1.2, .03), (.07, .07, .09))],
          blood=[((0, 1.3, .22), (.16, .16, .14)), ((.4, 1.05, 0), (.12, .12, .12)), ((-.5, .95, 0), (.12, .14, .12))])
    n0 = z.nude
    def nude(p):  # corcova, trapézio e braço direito deformado
        d = n0(p); q = mir(p)
        d = smin(d, ell(p, (0, 1.44, -.085), (.225, .125, .135)), .07)
        d = smin(d, ell(q, (-.13, 1.5, -.02), (.12, .06, .08)), .06)
        a = B.armspace(p)
        g = ell(a, (-.01, -.42, .0), (.098, .15, .098)); d = np.where(p[0] < 0, smin(d, g, .05), d)
        return d
    z.nude = nude
    def shirt(p):
        t = Z.shirt(z, p, .9)
        t = smin(t, ell(p, (0, 1.43, -.085), (.236, .125, .145)), .07)
        t = np.maximum(t, p[1] - 1.5 - .02 * noise(p, 22, 3))
        return t + .05 * ss(.03, -.02, np.sqrt(p[0] ** 2 + (p[1] - 1.52) ** 2) - .15) * (p[2] > -.02)
    p0 = z.pants
    def overalls(p):
        d = p0(p); t = np.minimum(B.torso(p, .021), B.shoulders(p, .017)); m = mir(p)
        t = np.minimum(t, ell(p, (0, 1.43, -.085), (.247, .136, .156)))
        bib = np.maximum(np.maximum(np.abs(t) - .008, np.maximum(.93 - p[1], p[1] - 1.3)), np.maximum(np.abs(p[0]) - .165 - .45 * np.maximum(0, 1.08 - p[1]), -p[2]))
        back = np.maximum(np.maximum(np.abs(t) - .008, np.maximum(.93 - p[1], p[1] - 1.14)), p[2])
        st = np.maximum(np.maximum(np.abs(t) - .009, np.abs(m[0] + .13) - .03), 1.1 - p[1])
        pk = np.maximum(np.maximum(np.abs(t - .008) - .008, np.abs(p[1] - 1.19) - .06), np.maximum(np.abs(p[0]) - .085, -p[2]))
        return np.minimum(np.minimum(d, st), np.minimum(smin(bib, pk, .005), back)) + .03 * ss(-.05, .08, z.tear(p)) + fbm(p, 16, 2, 4) * .004
    z.pants = overalls
    def extra(S):
        def spikes(p):
            d = None
            for x, y, zz, l in ((0, 1.55, -.14, .15), (-.1, 1.5, -.17, .12), (.105, 1.5, -.17, .13), (.02, 1.43, -.21, .12), (-.17, 1.5, -.1, .085), (.18, 1.49, -.1, .09)):
                c = path(p, [(x, y - .05, zz + .04), (x * 1.15, y + l * .45, zz - l * .42), (x * 1.3, y + l * .7, zz - l)], [.031, .02, .003], .01)
                d = c if d is None else np.minimum(d, c)
            return d + noise(p, 50, 2) * .003
        S.add('body.spikes', 'gore', 'flat', spikes, (-.29, 1.36, -.42), (.3, 1.74, -.02), .0052, 420, lambda p: mixc(BONE, gorecol(p, 2), ss(1.56, 1.47, p[1] + .1 * noise(p, 30, 1)) * .85), rigid='torso')
        def btn(p):
            m = mir(p); t = B.torso(p, .021)
            return np.maximum(np.abs(t - .009) - .006, np.sqrt((m[0] + .13) ** 2 + (p[1] - 1.275) ** 2) - .017)
        S.add('body.buttons', 'gear', 'metal', btn, (-.17, 1.24, .05), (.17, 1.31, .34), .0045, 120, lambda p: hexc(0xa08a4c, p), rigid='torso')
    # o macacão chega ao peito: amplia a caixa das calças
    a0 = Set.add
    def add(self, name, slot, kind, fn, lo, hi, *k, **kw):
        if name == 'body.pants': lo, hi = (-.42, .02, -.36), (.42, 1.66, .4)
        if name in ('body.skin', 'body.top'): lo = (lo[0], lo[1], -.36); hi = (hi[0], 1.68, .4)
        if name == 'body.gore': hi = (hi[0], hi[1], .4)
        if name == 'body.shoes': lo, hi = (-.36, -.004, -.14), (.36, .2, .26)
        return a0(self, name, slot, kind, fn, lo, hi, *k, **kw)
    Set.add = add
    z.build('brutamontes', extra, shirt); Set.add = a0


def cuspidor():
    B = Body(sh=.182, chest=.92, waist=.8, depth=.95, arm=.78, leg=.82, hand=1.14)
    z = Z(B, Head(zombie=True, jaw=33, gaunt=.9, seed=33), seed=33, hair='ralo', sleeve=(.54, .3), pant=(.12, .2), bare='', boils=.55, g=.013,
          tears=[((.11, 1.0, .08), (.06, .08, .07)), ((-.1, 1.25, -.09), (.07, .09, .05)), ((-.1, .5, .07), (.05, .08, .05))], wounds=[((.1, 1.02, .08), (.04, .06, .06))], blood=[((.3, 1.1, 0), (.08, .1, .08))])
    H = z.H; f0 = H.field
    def field(h):  # glândulas de ácido no pescoço
        d = f0(h); q = mir(h)
        for c, r in (((-.05, .07, .03), .027), ((-.062, .035, -.005), .023), ((-.036, .035, .046), .021)): d = smin(d, np.sqrt(sum((q[i] - F(c[i])) ** 2 for i in range(3))) - F(r), .012)
        return d
    H.field = field
    def coat(p):  # capa de chuva rasgada até as coxas
        d = Z.shirt(z, p, .9)
        w = np.abs(np.sqrt((p[0] / (.165 + .1 * (.95 - p[1]))) ** 2 + (p[2] / (.128 + .09 * (.95 - p[1]))) ** 2) - 1) * .13 - .006
        sk = np.maximum(np.maximum(w, p[1] - 1.0), .62 + z.hang(p, 5, .12) - p[1]); sk = np.maximum(sk, .035 + .12 * (1 - p[1]) - np.abs(p[0]) - (p[2] < 0))
        d = smin(d, sk + B.folds(p, .008, 5), .015)
        nk = np.sqrt(p[0] ** 2 + (p[2] + .012) ** 2)
        col = np.maximum(np.maximum(np.abs(nk - .076 - .4 * np.maximum(0, p[1] - 1.49)) - .007, np.abs(p[1] - 1.505) - .036), -np.maximum(np.abs(p[0]) - .035, -p[2]))
        return smin(d, col, .012) + .024 * ss(-.05, .08, z.tear(p)) * (p[1] < 1)
    def extra(S):
        at = (0, .03, .055)
        def sac(p):
            d = ell(p, (0, 0, 0), (.062, .058, .05)); q = mir(p)
            for c, r in (((-.036, -.022, .02), .03), ((-.02, .024, .026), .026), ((0, -.036, .022), .03)): d = smin(d, np.sqrt(sum((q[i] - F(c[i])) ** 2 for i in range(3))) - F(r), .012)
            v = np.abs(noise(p, 34, 5)); return d - .003 * ss(.1, 0, v)
        S.add('sac.sac', 'gore', 'skin', sac, (-.09, -.09, -.06), (.09, .09, .08), .0032, 420,
              lambda p: mixc(mixc(srgb(0xb7c65a), srgb(0x7f9a2a), ss(-.3, .5, fbm(p, 30, 3, 2))), srgb(0x4a5a22), ss(.09, 0, np.abs(noise(p, 34, 5)))), res=1.3)
        S.items[-1]['at'] = at; move(S.items[-1], (0, 3, 0))
        def drool(p):
            d = None
            for x, a, b in ((-.012, .1, .015), (.004, .095, -.03), (.017, .1, .03)):
                c = path(p, [(x, a, .092), (x, (a + b) / 2, .098), (x, b, .096)], [.0048, .003, .0052]); d = c if d is None else np.minimum(d, c)
            return d
        S.add('head.drool', 'gore', 'flat', drool, (-.03, -.05, .075), (.035, .12, .12), .0016, 140, lambda p: np.broadcast_to(srgb(0xa9d63a), p[0].shape + (3,)))
    fin = globals()['zsave']
    def zs(S, *a):
        for i in S.items:
            if i['name'].startswith('sac'): move(i, (0, -3, 0))
        return fin(S, *a)
    globals()['zsave'] = zs
    z.build('cuspidor', extra, coat)


def explosivo():
    B = Body(sh=.236, shy=1.45, hipx=.116, chest=1.3, waist=1.42, hips=1.3, depth=1.4, arm=1.24, leg=1.24, hand=1.16)
    B.neckZ = .03
    z = Z(B, Head(zombie=True, jaw=12, gaunt=0, fat=.95, wound=0, seed=41), seed=41, hair='ralo', sleeve=(.17, .13), pant=(.3, .13), bare='L', boils=.9, tris=(1500, 1500, 1200),
          tears=[((0, 1.1, .2), (.17, .19, .14)), ((-.1, 1.33, -.14), (.09, .08, .07)), ((.12, .6, .1), (.05, .08, .06))], wounds=[((0, 1.1, .17), (.12, .12, .1))], blood=[((.05, 1.35, .15), (.1, .08, .1)), ((0, .86, .16), (.12, .08, .1))])
    def extra(S):
        at = (0, .235, .145)  # relativo ao quadril
        ves = lambda p: np.abs(noise([p[0] + .03 * noise(p, 9, 3), p[1], p[2]], 13, 8))
        def belly(p):
            d = ell(p, (0, 0, -.02), (.212, .212, .17))
            d = smin(d, ell(p, (.07, -.075, .06), (.1, .085, .08)), .06); d = smin(d, ell(p, (-.075, .05, .07), (.09, .08, .07)), .06)
            b = noise(p, 17, 6)
            d = d - np.maximum(0, b - .42) * .05 - .005 * ss(.09, 0, ves(p)) + .007 * np.exp(-((p[0] - .01) ** 2 + (p[1] + .02) ** 2) / .0002) * (p[2] > 0)
            return d + fbm(p, 40, 2, 3) * .0025
        def col(p):
            b = noise(p, 17, 6)
            c = mixc(srgb(0xb7906c), srgb(0x9a5a4c), ss(-.3, .5, fbm(p, 8, 3, 2))); c = mixc(c, srgb(0x5b2b45), ss(.1, .0, ves(p)) * .8)
            c = mixc(c, srgb(0xd8b64a), ss(.45, .62, b)); c = mixc(c, srgb(0xf2e6a0), ss(.7, .85, b))
            return mixc(c, srgb(0x5a1410), ss(.05, .16, np.sqrt(p[0] ** 2 + p[1] ** 2) + .05 * noise(p, 20, 3) - .09) * .55)
        S.add('belly.belly', 'gore', 'skin', belly, (-.26, -.26, -.22), (.26, .26, .22), .0062, 1000, col)
        S.items[-1]['at'] = at; move(S.items[-1], (0, 3, 0))
    fin = globals()['zsave']
    def zs(S, *a):
        for i in S.items:
            if i['name'].startswith('belly'): move(i, (0, -3, 0))
        return fin(S, *a)
    globals()['zsave'] = zs
    a0 = Set.add
    def add(self, name, slot, kind, fn, lo, hi, *k, **kw):
        if name == 'body.shoes': lo, hi = (-.34, -.004, -.14), (.34, .2, .24)
        if name == 'body.pants': lo, hi = (-.34, .02, -.28), (.34, .99, .28)
        return a0(self, name, slot, kind, fn, lo, hi, *k, **kw)
    Set.add = add; z.build('explosivo', extra); Set.add = a0


def blindado():
    B = Body(sh=.216, chest=1.12, waist=1.05, hips=1.05, depth=1.12, arm=1.08, leg=1.06, hand=1.12)
    z = Z(B, Head(zombie=True, jaw=17, gaunt=.6, wound=1, seed=55), seed=55, sleeve=(.6, .44), pant=(.14, .14), bare='', top_v=.95, pant_v=.95, g=.012,
          tears=[((-.12, .62, .08), (.05, .07, .06)), ((.36, 1.12, .02), (.05, .06, .06))], wounds=[((.37, 1.12, .03), (.04, .05, .05))], blood=[((.05, 1.3, .16), (.12, .14, .1)), ((-.45, .95, 0), (.09, .1, .08))])
    old = globals()['rags']
    def camo(p, *a):
        c = old(p, *a); n = fbm(p, 11, 3, 4); m = fbm(p, 14, 3, 14)
        c = mixc(c, c * V(.5, .52, .5), ss(.05, .12, n)); c = mixc(c, c * V(1.45, 1.35, 1.2), ss(.2, .27, m)); return mixc(c, c * V(.3, .3, .3), ss(.33, .4, fbm(p, 17, 2, 24)))
    globals()['rags'] = camo
    K = 0x3c4030
    def extra(S):
        def vest(p):
            m = mir(p); t = B.torso(p, .012); th = .024
            sh = np.maximum(np.maximum(np.abs(t - th * .5) - th * .5, np.maximum(1.0 - p[1], p[1] - 1.43 - .05 * (np.abs(p[0]) > .06))), np.maximum(np.abs(p[0]) - .205, -1))
            sh = np.maximum(sh, -(np.sqrt((p[0] / .085) ** 2 + ((p[1] - 1.5) / .1) ** 2) - 1) * .08 * (p[2] > 0) - (p[2] <= 0))
            pl = np.maximum(np.maximum(np.abs(t - th - .008) - .012, np.maximum(1.08 - p[1], p[1] - 1.375)), np.maximum(np.abs(p[0]) - .125 + .6 * np.maximum(0, p[1] - 1.33), .03 - np.abs(p[2])))
            d = smin(sh, pl, .008)
            for y in (1.12, 1.16, 1.2, 1.24): d = d - .0028 * (np.abs(p[1] - y) < .009) * (np.abs(p[0]) < .12) * (np.abs(p[2]) > .03)
            st = np.maximum(np.maximum(np.abs(np.minimum(B.torso(p, .03), B.shoulders(p, .02))) - .009, np.abs(m[0] + .098) - .032), 1.38 - p[1])
            for x in (-.09, 0, .09): d = np.minimum(d, np.minimum(rbox(p, (x, 1.075, .205 + .002), (.037, .058, .02), .008), rbox(p, (x, 1.122, .21), (.039, .018, .021), .006)))
            return np.minimum(d, st) + fbm(p, 24, 2, 5) * .0022
        S.add('body.vest', 'gear', 'cloth', vest, (-.26, .97, -.22), (.26, 1.56, .27), .0055, 1500, lambda p: mixc(hexc(K, p, 3, .16), srgb(0x6b6950), ss(.35, .7, fbm(p, 9, 3, 6)) * .5) * mixc(np.ones(3, F), V(.6, .1, .08), ss(.0, .5, blob(p, (.06, 1.28, .2), (.1, .14, .1), 5, .9)))[..., :], rigid='torso')
        def pads(p):
            m = mir(p); q = B.armspace(p); x = -B.hipx - .006
            a = np.maximum(np.abs(ell(q, (-.012, -.055, 0), (.083, .1, .082))) - .007, np.maximum(q[0] - .012, -.125 - q[1]))
            k = np.maximum(np.maximum(np.abs(B.legs(p, .021)) - .009, ell(m, (x, .468, .08), (.056, .078, .07))), -p[2])
            for y in (.43, .515): k = np.minimum(k, np.maximum(np.abs(B.legs(p, .014)) - .005, np.abs(p[1] - y) - .012))
            e = np.maximum(np.abs(B.forearm(p, .019)) - .007, np.maximum(np.abs(q[1] + .45) - .07, q[0] + .004)); e = np.where(p[0] < 0, e, 1)
            return np.minimum(np.minimum(a, k), e)
        S.add('body.pads', 'gear', 'leather', pads, (-.66, .37, -.13), (.66, 1.56, .19), .0056, 1300, lambda p: hexc(0x33362c, p, 8, .2))
        def belt(p):
            d = np.maximum(np.abs(B.pelvis(p, .018)) - .009, np.abs(p[1] - .945) - .026)
            for c, h in (((-.185, .92, .02), (.026, .05, .045)), ((.185, .915, .0), (.026, .06, .04)), ((.1, .93, -.14), (.045, .04, .026)), ((-.08, .93, -.14), (.045, .04, .026))): d = np.minimum(d, rbox(p, c, h, .01))
            return np.minimum(d, rbox(p, (0, .945, .142), (.03, .022, .009), .004))
        S.add('body.belt', 'gear', 'leather', belt, (-.24, .84, -.2), (.24, .99, .2), .005, 560, lambda p: hexc(0x2f2d24, p, 9, .2))
        sv = importlib.import_module('survivor'); sk = lambda h: z.H.skull(h)
        def helm(h):
            s_ = sk(h) - .0215
            y = np.interp(np.arctan2(np.abs(h[0]), h[2]), [0, .7, 1.1, 1.5, 1.95, 2.3, 3.2], [.262, .256, .226, .175, .172, .168, .165]).astype(F)
            d = smax(np.maximum(s_, -(s_ + .012)), y - h[1], .005)
            d = np.minimum(d, np.maximum(np.abs(s_) - .0035, np.abs(y + .004 - h[1]) - .006))
            d = np.minimum(d, np.minimum(rbox(h, (0, .29, .118), (.02, .018, .012), .004, rot(-16, 0, 0)), rbox(mir(h), (-.102, .252, -.004), (.008, .013, .05), .004)))
            # viseira partida
            v = np.maximum(np.maximum(np.abs(np.sqrt((h[0] / .098) ** 2 + ((h[2] - .012) / .125) ** 2) - 1) * .1 - .0032, np.maximum(.2 + .5 * np.maximum(0, h[0]) + .02 * noise(h, 40, 6) - h[1], h[1] - .262)), .02 - h[2])
            return np.minimum(d, v) + .004 * ss(.0, .5, blob(h, (.05, .32, .05), (.03, .03, .03), 3, .5))
        S.add('head.helmet', 'gear', 'cloth', helm, (-.125, .14, -.15), (.125, .385, .16), .003, 1100, lambda p: mixc(hexc(0x4c5136, p, 2, .14), srgb(0x2e3122), ss(.02, .1, fbm(p, 20, 2, 5))) * mixc(np.ones(3, F), V(.45, .42, .4), (p[2] > .06) & (p[1] < .262)), res=1.1)
    z.build('blindado', extra)


if __name__ == '__main__':
    reset()
    globals()[ARGS[0]]()
