# Conjunto de peças → malha leve → atlas → GLB. Usado por survivor.py e zombies.py.
from human import *

ARGS = sys.argv[sys.argv.index('--') + 1:]
PREV = prev = ARGS[1] if len(ARGS) > 1 else None
SKIN = (.86, .82, .8)      # neutro: o jogo multiplica pela cor escolhida
C = lambda h: srgb(h)


def cloth(p, seed, v=.82, dirt=.35, floor=.55):
    """Tecido neutro com sujeira subindo da barra e desbotado irregular."""
    c = np.full(p[0].shape, v, F) * (1 + .1 * fbm(p, 15, 3, seed) + .06 * noise(p, 90, seed + 1))
    d = ss(floor, .1, p[1] + .12 * fbm(p, 9, 2, seed + 4)) * dirt + ss(.35, .75, fbm(p, 6, 3, seed + 8)) * dirt * .7
    return c[..., None] * mixc(np.ones(3, F), V(.52, .43, .33), d)


def hexc(h, p, seed=0, a=.1):
    return srgb(h) * (1 + a * fbm(p, 20, 3, seed) + a * .6 * noise(p, 120, seed + 1))[..., None]


def pts(ob):
    v = verts(ob); return [v[:, 0], v[:, 1], v[:, 2]]


class Set:
    """Peças: (nome, camada, malha alta, triângulos, osso rígido)."""
    def __init__(s): s.items = []

    def add(s, name, slot, kind, fn, lo, hi, vox, tris, color, rigid=None, keep=.01, extr=.012, res=1, hi_lo=None):
        h = hi_lo[0] if hi_lo else sculpt(name, fn, lo, hi, vox, keep)
        paint(h, color(pts(h)) if callable(color) else color)
        h.data.materials.append(high_mat(kind))
        l = hi_lo[1] if hi_lo else decimate(h, tris); l['extr'] = extr
        s.items.append(dict(name=name, slot=slot, hi=h, lo=l, rigid=rigid, res=res))
        log(name, len(h.data.vertices), '->', len(l.data.polygons))
        return h


def finish(S, B, name, size, prev=None, views=(), off=.009, deep=()):
    lows = [i['lo'] for i in S.items]
    cull_hidden(lows, [i['hi'] for i in S.items], off=off, deep=deep, skip=[i['lo'] for i in S.items if i['name'].startswith('head') and i['slot'] in ('skin', 'eye', 'iris', 'hair')])
    log('faces', sum(len(l.data.polygons) for l in lows))
    unwrap(lows, {i['lo'].name: i['res'] for i in S.items}, margin=.0035)
    log('uv')
    if prev and os.environ.get('HI'):
        for k, v in views: preview([i['hi'] for i in S.items], f'{prev}/{name}_hi_{k}.jpg', *v)
    c, n = bake([(i['hi'], i['lo']) for i in S.items], size)
    return c, n


def save(S, B, name, c, n, meta, sh=0):
    ci = save_img(name + '_c', c, OUT + f'/{name}_c.webp'); ni = save_img(name + '_n', n, OUT + f'/{name}_n.webp', 84, True)
    mats = {}
    for i in S.items:
        l = i['lo']; l.data.materials.clear()
        s = i['slot']
        if s not in mats: mats[s] = low_mat(s, ci, ni)
        l.data.materials.append(mats[s])
    if prev and B: preview([i['lo'] for i in S.items], f'{prev}/{name}_lo.jpg', (.5, .3, 1), (0, .92, 0), 2.0)
    elif prev:
        k = len({i['name'].split('.')[0] for i in S.items})
        shift(S, -1, sh); shift(S, 1, .34)
        preview([i['lo'] for i in S.items], f'{prev}/{name}_lo.jpg', (.3, .12, 1), (.17 * (k - 1), .17, 0), .36 * k, (1800, int(2000 / k)))
        shift(S, -1, .34)
    else: shift(S, -1, sh)
    if B:
        arm = armature(B)
        for i in S.items: skin_to(i['lo'], arm, B.weights(verts(i['lo']), i['rigid']))
        o = join([i['lo'] for i in S.items], 'body'); arm.name = name
        for k, v in meta.items(): arm[k] = v
        export([arm, o], OUT + f'/{name}.glb')
    else:
        g = {}
        for i in S.items: g.setdefault(i['name'].split('.')[0], []).append(i['lo'])
        export([join(v, k) for k, v in g.items()], OUT + f'/{name}.glb')
    os.remove(OUT + f'/{name}_c.webp'); os.remove(OUT + f'/{name}_n.webp')


def shift(S, sgn=1, d=.8):
    ks = []
    for i in S.items:
        k = i['name'].split('.')[0]
        if k not in ks: ks.append(k)
        for o in (i['hi'], i['lo']):
            v = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get('co', v); v[0::3] += sgn * d * ks.index(k); o.data.vertices.foreach_set('co', v); o.data.update()


