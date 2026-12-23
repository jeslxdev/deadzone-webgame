# Superfícies que se repetem: fachadas modeladas (16 × 14 m) e tramas de asfalto, concreto e telha.
#   blender -b -P tools/blender/surfaces.py -- tijolo|concreto|galpao|tramas
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv += ['--'] if '--' not in sys.argv else []
WHICH = sys.argv[sys.argv.index('--') + 1]
sys.argv = sys.argv[:sys.argv.index('--')] + ['--', 'lib']
import props as K
from props import *
TEX = os.path.join(ROOT, 'textures'); os.makedirs(TEX, exist_ok=True)
W, H = 16.0, 14.0
CEL = lambda i, j: (i * 4 + 2, j * 3.5)


def pattern(m, kind):
    """Acrescenta tijolo ou chapa ondulada à tinta padrão das peças."""
    m = m.copy(); m.name = 'H_' + kind; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new
    tc = N('ShaderNodeTexCoord'); em = nt.nodes['EMIT']; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); bump = next(n for n in nt.nodes if n.type == 'BUMP')
    src = em.inputs[0].links[0].from_socket
    mp = N('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (math.radians(90), 0, 0); L(tc.outputs['Object'], mp.inputs[0])
    b = N('ShaderNodeTexBrick'); L(mp.outputs[0], b.inputs['Vector'])
    if kind == 'tijolo': vals = dict(Scale=1, **{'Mortar Size': .011, 'Mortar Smooth': .25, 'Bias': -.1, 'Brick Width': .25, 'Row Height': .0875}); b.inputs['Color1'].default_value = (1.12, 1.0, .93, 1); b.inputs['Color2'].default_value = (.62, .5, .46, 1); b.inputs['Mortar'].default_value = (.72, .7, .66, 1)
    else: vals = dict(Scale=1, **{'Mortar Size': .012, 'Mortar Smooth': .1, 'Bias': 0, 'Brick Width': 2.0, 'Row Height': 1.75}); b.inputs['Color1'].default_value = (1.05, 1.04, 1, 1); b.inputs['Color2'].default_value = (.9, .89, .87, 1); b.inputs['Mortar'].default_value = (.35, .34, .33, 1); b.offset = 0
    for k, v in vals.items(): b.inputs[k].default_value = v
    mu = N('ShaderNodeVectorMath'); mu.operation = 'MULTIPLY'; L(src, mu.inputs[0]); L(b.outputs['Color'], mu.inputs[1]); L(mu.outputs[0], em.inputs[0]); L(mu.outputs[0], bs.inputs['Base Color'])
    b2 = N('ShaderNodeBump'); b2.inputs['Distance'].default_value = .012; b2.inputs['Strength'].default_value = .8; b2.invert = True
    L(b.outputs['Fac'], b2.inputs['Height']); L(bump.outputs[0], b2.inputs['Normal']); L(b2.outputs[0], bs.inputs['Normal'])
    return m


def facade(kind):
    reset(); p = Prop(kind); base = prop_mat(); rnd = np.random.default_rng({'tijolo': 5, 'concreto': 8, 'galpao': 13}[kind]); lit = []
    kinds = ['vidro', 'quebrado', 'tabuas', 'cortina', 'aceso', 'aberta', 'vidro', 'quebrado'] * 2; rnd.shuffle(kinds)
    WALL = {'tijolo': 0xd9d2c8, 'concreto': 0xd6d2c9, 'galpao': 0xcfd2cf}[kind]; FR = 0x55534e; mats = {}
    if kind != 'galpao': mats['wall'] = pattern(base, kind)
    def wall(size, pos, col=WALL, wear=(0, .2, .85)):
        p.box(size, pos, col, wear=wear, low=False)
        if 'wall' in mats: p.hi[-1].data.materials.clear(); p.hi[-1].data.materials.append(mats['wall'])
    ww, wh, wy = {'tijolo': (1.75, 1.95, .95), 'concreto': (3.1, 1.7, 1.05), 'galpao': (2.2, .95, 2.0)}[kind]
    for i in range(4):
        for j in range(4):
            cx, y0 = CEL(i, j); sw = (4 - ww) / 2; cy = y0 + wy + wh / 2
            for s in (-1, 1): wall((sw, 3.5, .3), (cx + s * (ww / 2 + sw / 2), y0 + 1.75, -.15))
            if kind == 'galpao' and (j % 2 == 0 or rnd.random() < .3): wall((ww, 3.5, .3), (cx, y0 + 1.75, -.15)); continue
            wall((ww, wy, .3), (cx, y0 + wy / 2, -.15)); top = 3.5 - wy - wh; wall((ww, top, .3), (cx, y0 + 3.5 - top / 2, -.15))
            st = kinds.pop()
            p.box((ww, wh, .03), (cx, cy, -.27), 0x0a0b0d, wear=(0, 0, .2), low=False)
            n = {'tijolo': 2, 'concreto': 4, 'galpao': 4}[kind]; pw = ww / n
            for k in range(n):
                x = cx - ww / 2 + (k + .5) * pw; bro = st == 'quebrado' and rnd.random() < .7
                if st == 'aberta' and k == 0: p.box((pw * .9, wh * .94, .03), (x - pw * .3, cy, -.02), 0x2b353b, (0, 60, 0), wear=(0, .3, .8), low=False); continue
                g = 0x2d3a42 if st != 'aceso' else 0x8a6a3a
                if bro:
                    for q in range(3): a = rnd.uniform(-40, 40); p.box((pw * .5, wh * .3, .01), (x + rnd.uniform(-.2, .2) * pw, cy + (q - 1) * wh * .36, -.215), g, (0, 0, a), wear=(0, .4, .7), low=False)
                else: p.box((pw * .96, wh * .98, .012), (x, cy, -.215), g, wear=(0, .3, .75), low=False)
                if st in ('cortina', 'aceso'):
                    c = [0x9a8f78, 0x7a4a44, 0x6d7a6a][rnd.integers(3)]
                    for q in range(5): p.box((pw * .13, wh * (.94 if st == 'cortina' else .4), .02), (x - pw * .36 + q * pw * .16, cy + (0 if st == 'cortina' else wh * .28), -.205 + .012 * (q % 2)), tone(c, .8 + .2 * (q % 2)), low=False)
            for k in range(n + 1): p.box((.065, wh, .07), (cx - ww / 2 + k * pw, cy, -.19), FR if kind != 'tijolo' else 0xb9b2a2, wear=(.35, .8, .7), low=False)
            for y in (-wh / 2, wh * .12 if kind != 'concreto' else wh * .3, wh / 2): p.box((ww, .065, .07), (cx, cy + y, -.19), FR if kind != 'tijolo' else 0xb9b2a2, wear=(.35, .8, .7), low=False)
            p.box((ww + .3, .1, .26), (cx, cy - wh / 2 - .05, .03), 0xbdb6a8, wear=(0, .8, 1), low=False)
            if kind == 'tijolo':
                p.box((ww + .36, .2, .08), (cx, cy + wh / 2 + .1, .03), 0xc4bcad, wear=(0, .8, 1), low=False); p.box((.26, .3, .12), (cx, cy + wh / 2 + .12, .05), 0xc9c2b4, wear=(0, .8, .9), low=False)
            if st == 'tabuas':
                for q in range(4): p.box((ww + .25, .24, .035), (cx + rnd.uniform(-.08, .08), cy - wh * .36 + q * wh * .25, .02 + .02 * (q % 2)), tone(WOOD, rnd.uniform(.75, 1.15)), (0, 0, rnd.uniform(-9, 9)), wear=(0, .4, .9), low=False)
            if st == 'aceso': lit.append((cx, cy, ww, wh, rnd.random() < .5))
            if st == 'vidro' and rnd.random() < .5 and kind != 'galpao': p.box((.72, .42, .3), (cx + ww * .22, cy - wh / 2 + .26, .06), 0xa9a498, wear=(.5, .8, .9), low=False); p.box((.4, .3, .02), (cx + ww * .22 - .08, cy - wh / 2 + .26, .215), 0x22252a, low=False)
            if kind == 'concreto' and rnd.random() < .4: p.box((ww, .5, .05), (cx, cy + wh * .24, .0), 0x8a857a, wear=(.3, .5, 1), low=False)
    for j in range(5):
        y = j * 3.5
        if kind == 'tijolo': p.box((W + .4, .2, .16), (W / 2, y, .03), 0xc4bcad, wear=(0, .7, 1), low=False); p.box((W + .4, .08, .24), (W / 2, y + .1, .04), 0xcfc7b8, wear=(0, .8, 1), low=False)
        elif kind == 'concreto': p.box((W + .4, .34, .14), (W / 2, y, .02), 0xc9c4b8, wear=(.1, .7, 1), low=False)
        elif j % 2 == 0: p.box((W + .4, .16, .12), (W / 2, y, .03), 0x9a9c98, wear=(.6, .7, .9), low=False)
    for i in range(5):
        x = i * 4
        if kind == 'tijolo' and i % 2 == 0: p.box((.42, H + .4, .16), (x, H / 2, .03), WALL, wear=(0, .3, 1), low=False); p.hi[-1].data.materials.clear(); p.hi[-1].data.materials.append(mats['wall'])
        if kind == 'concreto': p.box((.3, H + .4, .22), (x, H / 2, .04), 0xcac5ba, wear=(.05, .6, 1), low=False)
        if kind == 'galpao': p.box((.2, H + .4, .14), (x, H / 2, .04), 0x8f938f, wear=(.6, .7, .9), low=False)
    if kind == 'galpao':
        for k in range(100): p.cyl(.045, H + .3, (.08 + k * .16, H / 2, -.0), WALL, low=False, hseg=8, wear=(.5, .5, .9))
        # as janelas continuam à frente da chapa
        for o in p.hi:
            pass
    for x in (4.4, 12.4) if kind != 'galpao' else (8.25,):
        p.cyl(.065, H + .4, (x, H / 2, .12), 0x6a6862, hseg=12, wear=(.7, .7, .8), low=False)
        for j in range(5): p.box((.2, .06, .1), (x, .8 + j * 3.1, .1), IRON, low=False)
    hi = join(p.hi, kind)
    me = bpy.data.meshes.new('alvo'); me.from_pydata([tuple(v) for v in to_bl(np.array([(0, 0, .3), (W, 0, .3), (W, H, .3), (0, H, .3)], F))], [], [(0, 1, 2, 3)]); me.uv_layers.new(name='UVMap'); me.update()
    for l, uv in zip(me.uv_layers[0].data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = uv
    lo = bpy.data.objects.new('alvo', me); bpy.context.scene.collection.objects.link(lo); lo['extr'] = .4; log('fachada', len(hi.data.vertices))
    S = int(os.environ.get('SIZE', 2048)); c, n = bake([(hi, lo)], S, ao=.5, samples=20, ao_mix=.8)
    e = np.zeros((S, S, 3), F)
    for cx, cy, w, h, warm in lit:
        x0, x1, y0, y1 = [int(v) for v in ((cx - w / 2) / W * S, (cx + w / 2) / W * S, (cy - h / 2) / H * S, (cy + h / 2) / H * S)]
        e[y0:y1, x0:x1] = c[y0:y1, x0:x1] ** 1.1 * V(1.5, .95, .5) * (1.5 if warm else 1.05)
    save_img('c', c, f'{TEX}/fachada_{kind}.webp', 84); save_img('n', n, f'{TEX}/fachada_{kind}_n.webp', 82, True); save_img('e', e[::4, ::4], f'{TEX}/fachada_{kind}_e.webp', 80); log('fachada pronta', kind)


# ---------- tramas sem emenda (ruído espectral) ----------
def spec(n, lo, hi, seed, st=(1, 1), power=1.0):
    """Ruído periódico com energia entre lo e hi ciclos por ladrilho."""
    r = np.random.default_rng(seed).normal(size=(n, n)); f = np.fft.fft2(r); k = np.fft.fftfreq(n) * n
    q = np.sqrt((k[:, None] * st[0]) ** 2 + (k[None, :] * st[1]) ** 2); g = np.where((q >= lo) & (q <= hi), 1 / np.maximum(q, 1) ** power, 0)
    v = np.fft.ifft2(f * g).real; return (v / v.std()).astype(F)


def cells(n, k, seed):
    """Distância às bordas de células (trincas), periódica."""
    from mathutils.kdtree import KDTree
    P = np.random.default_rng(seed).random((k, 2)); t = KDTree(k * 9); i = 0
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for q in P: t.insert((q[0] + a, q[1] + b, 0), i); i += 1
    t.balance(); m = 256; o = np.empty((m, m), F); wx, wy = spec(m, 2, 14, seed + 1) * .012, spec(m, 2, 14, seed + 2) * .012
    for y in range(m):
        for x in range(m): r = t.find_n((x / m + wx[y, x], y / m + wy[y, x], 0), 2); o[y, x] = r[1][2] - r[0][2]
    f = np.fft.fftshift(np.fft.fft2(o)); z = np.zeros((n, n), complex); s = (n - m) // 2; z[s:s + m, s:s + m] = f
    return (np.fft.ifft2(np.fft.ifftshift(z)).real * (n / m) ** 2).astype(F)


def nrm(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx / l, -dy / l, 1 / l], -1) * .5 + .5


def tramas():
    n = 1024; g = lambda a: np.repeat(a[..., None], 3, -1)
    # asfalto: 4 m por ladrilho. Cor neutra em torno de 0,5 (o jogo multiplica por 2)
    st = spec(n, 90, 260, 1, power=.3); cr = ss(.022, .004, cells(n, 7, 4)) * ss(-.3, .8, spec(n, 1, 4, 5)); bl = spec(n, 1, 9, 6)
    h = st * .5 + spec(n, 30, 90, 2) * .25 - cr * 3.2
    save_img('a', g(np.clip(.5 + st * .045 + (st > 1.9) * .16 + bl * .035 - cr * .3, 0, 1)), TEX + '/asfalto.webp', 80); save_img('an', nrm(h, .42), TEX + '/asfalto_n.webp', 80, True)
    # concreto/reboco: manchas, poros, trincas finas e escorridos verticais
    bl = spec(n, 1, 10, 11, power=1.1); po = ss(1.7, 2.6, spec(n, 40, 120, 12, power=.2)); cr = ss(.013, .002, cells(n, 5, 14)) * ss(.2, 1.0, spec(n, 1, 4, 15)); dr = spec(n, 3, 60, 16, st=(6, 1), power=.7)
    h = bl * .35 + spec(n, 60, 200, 17, power=.4) * .22 - po * 1.2 - cr * 2.6
    save_img('b', g(np.clip(.5 + bl * .06 + dr * .035 + spec(n, 50, 200, 18, power=.3) * .02 - po * .12 - cr * .26, 0, 1)), TEX + '/concreto.webp', 80); save_img('bn', nrm(h, .4), TEX + '/concreto_n.webp', 80, True)
    # telhas de barro/asfálticas: 8 fileiras × 8 colunas por ladrilho de 2 m
    y, x = np.mgrid[0:n, 0:n].astype(F) / n; ry = y * 8; row = np.floor(ry); fx = np.mod(x * 8 + (row % 2) * .5, 1); fy = ry - row; idt = (np.floor(x * 8 + (row % 2) * .5) % 8 + row * 8).astype(int)
    rv = np.random.default_rng(3).random(64)[idt]; gap = np.maximum(ss(.05, .0, np.minimum(fx, 1 - fx)), ss(.07, 0, fy)); prof = np.sin(fx * PI) ** .6
    h = prof * 5 - fy * 9 * .7 + rv * 1.6 - gap * 5 + spec(n, 40, 160, 21, power=.4) * .4
    save_img('t', g(np.clip(.3 + rv * .22 + (1 - fy) * .1 + prof * .06 - gap * .24 + spec(n, 2, 30, 22, power=.8) * .06, 0, 1)), TEX + '/telha.webp', 80); save_img('tn', nrm(h, .34), TEX + '/telha_n.webp', 80, True)
    log('tramas prontas')


tramas() if WHICH == 'tramas' else facade(WHICH)
