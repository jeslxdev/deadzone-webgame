# ============================================================
#  Ferramentas comuns dos modelos do Deadzone (Blender 5.x)
#  Fluxo: escultura por campos de distância (numpy) → malha densa
#  (OpenVDB) → malha leve (Decimate) → UV → bake no Cycles
#  (normal, oclusão e cor) → GLB.
#  Tudo é escrito nas coordenadas do JOGO: +Y cima, +Z frente do
#  personagem, lado direito dele em -X. to_bl() converte para o Blender.
# ============================================================
import bpy, bmesh, math, os, sys, time
import numpy as np
import openvdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, 'models')
F = np.float32
T0 = time.time()


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w')
    sc.world = w
    return sc


# ---------- vetores ----------
def V(*a):
    return np.array(a, F)


def rot(rx=0, ry=0, rz=0):
    """Matriz Rz·Ry·Rx (graus)."""
    a, b, c = np.radians([rx, ry, rz])
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return (Z @ Y @ X).astype(F)


def local(p, origin, R=None):
    """Pontos do mundo → espaço local (origem + rotação R)."""
    q = [p[i] - F(origin[i]) for i in range(3)]
    if R is None:
        return q
    return [R[0, i] * q[0] + R[1, i] * q[1] + R[2, i] * q[2] for i in range(3)]


def mir(p):
    """Espelha para o lado direito (x negativo): modela um lado, saem dois."""
    return [-np.abs(p[0]), p[1], p[2]]


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------- formas ----------
def ell(p, c, r, R=None):
    q = local(p, c, R)
    a = [q[i] / F(r[i]) for i in range(3)]
    k0 = np.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) + 1e-9
    k1 = np.sqrt((a[0] / r[0]) ** 2 + (a[1] / r[1]) ** 2 + (a[2] / r[2]) ** 2) + 1e-9
    return k0 * (k0 - 1) / k1


def cap(p, a, b, ra, rb=None, sq=(1, 1, 1)):
    """Cápsula cônica; sq achata a secção por eixo."""
    rb = ra if rb is None else rb
    a = np.array(a, F); b = np.array(b, F)
    q = [(p[i] - a[i]) / F(sq[i]) for i in range(3)]
    d = (b - a) / np.array(sq, F)
    t = np.clip((q[0] * d[0] + q[1] * d[1] + q[2] * d[2]) / max(1e-9, float(d @ d)), 0, 1)
    return (np.sqrt((q[0] - d[0] * t) ** 2 + (q[1] - d[1] * t) ** 2 + (q[2] - d[2] * t) ** 2) - (ra + (rb - ra) * t)) * min(sq)


def path(p, pts, r, k=0.0, sq=(1, 1, 1)):
    """Tubo por uma lista de pontos; r pode ser lista."""
    rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    d = None
    for i in range(len(pts) - 1):
        c = cap(p, pts[i], pts[i + 1], rs[i], rs[i + 1], sq)
        d = c if d is None else (np.minimum(d, c) if not k else smin(d, c, k))
    return d


def rbox(p, c, h, r=0.01, R=None):
    """Caixa arredondada (h = meias medidas)."""
    q = local(p, c, R)
    a = [np.abs(q[i]) - F(h[i] - r) for i in range(3)]
    out = np.sqrt(sum(np.maximum(v, 0) ** 2 for v in a))
    return out + np.minimum(np.maximum(a[0], np.maximum(a[1], a[2])), 0) - r


def loft(p, rows, n=2.0, axis=1):
    """Corpo por secções elípticas. rows: (y, cx, cz, rx, rz) em ordem crescente de y."""
    rows = sorted(rows)
    ys = np.array([w[0] for w in rows], F)
    y = np.clip(p[1], ys[0], ys[-1])
    # interpolação suave (Catmull-Rom monotónica simples) pré-amostrada
    t = np.linspace(ys[0], ys[-1], 400)
    cols = []
    for k in range(1, 5):
        v = np.array([w[k] for w in rows], float)
        m = np.gradient(v, ys) if len(ys) > 2 else np.full(len(ys), (v[-1] - v[0]) / (ys[-1] - ys[0]))
        i = np.clip(np.searchsorted(ys, t) - 1, 0, len(ys) - 2)
        h = ys[i + 1] - ys[i]
        u = (t - ys[i]) / h
        cols.append((2 * u ** 3 - 3 * u ** 2 + 1) * v[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (-2 * u ** 3 + 3 * u ** 2) * v[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1])
    cx, cz, rx, rz = [np.interp(y, t, c).astype(F) for c in cols]
    a = np.abs((p[0] - cx) / rx) ** n + np.abs((p[2] - cz) / rz) ** n
    d = (a ** F(1 / n) - 1) * np.minimum(rx, rz)
    e = np.maximum(ys[0] - p[1], p[1] - ys[-1])
    return np.where(e > 0, np.sqrt(np.maximum(d, 0) ** 2 + e ** 2), np.maximum(d, e))


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * F(0.25)


def smax(a, b, k):
    return -smin(-a, -b, k)


def cut(a, b, k=0.0):
    """a menos b."""
    return smax(a, -b, k) if k else np.maximum(a, -b)


def uni(*ds, k=0.0):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k) if k else np.minimum(d, e)
    return d


# ---------- ruído ----------
def _hash(i, j, k, s):
    h = (i.astype(np.uint32) * np.uint32(374761393) + j.astype(np.uint32) * np.uint32(668265263) + k.astype(np.uint32) * np.uint32(2147483647 // 3) + np.uint32(s * 974711 % 4294967295))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    return ((h ^ (h >> np.uint32(16))) & np.uint32(65535)).astype(F) / F(65535)


def noise(p, f, seed=0):
    """Ruído de valor -1..1. f = frequência (número ou por eixo)."""
    f = (f, f, f) if np.isscalar(f) else f
    q = [p[i] * F(f[i]) + F(1000.5) for i in range(3)]
    c = [np.floor(v).astype(np.int64) for v in q]
    t = [(q[i] - c[i]).astype(F) for i in range(3)]
    t = [v * v * (3 - 2 * v) for v in t]
    r = 0
    for a in (0, 1):
        for b in (0, 1):
            for d in (0, 1):
                w = (t[0] if a else 1 - t[0]) * (t[1] if b else 1 - t[1]) * (t[2] if d else 1 - t[2])
                r = r + w * _hash(c[0] + a, c[1] + b, c[2] + d, seed)
    return r * 2 - 1


def fbm(p, f, n=3, seed=0):
    f = np.array((f, f, f) if np.isscalar(f) else f, float)
    r, a = 0, 1.0
    for i in range(n):
        r = r + noise(p, f * 2 ** i, seed + i * 17) * a
        a *= 0.5
    return r / 1.6


# ---------- malhas ----------
def grid(lo, hi, vox):
    lo = np.array(lo, float); hi = np.array(hi, float)
    n = np.ceil((hi - lo) / vox).astype(int) + 1
    ax = [(lo[i] + np.arange(n[i]) * vox).astype(F) for i in range(3)]
    return list(np.meshgrid(*ax, indexing='ij')), lo


def to_bl(v):
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)


def from_bl(v):
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


def mesh_from(name, verts, faces):
    me = bpy.data.meshes.new(name)
    v = to_bl(verts).astype(F)
    f = np.asarray(faces, np.int32)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set('loop_start', np.arange(len(f), dtype=np.int32) * f.shape[1])
    me.update(calc_edges=True); me.validate()
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def field(fn, lo, hi, vox, b=6):
    """Campo denso avaliado só nos blocos perto da superfície (amostra grossa a cada b/2 voxels)."""
    lo = np.array(lo, float); n = np.ceil((np.array(hi, float) - lo) / vox).astype(int) + 1
    nb = -(-n // b); lim = vox * 4
    if np.prod(n) < 2e5:
        p, o = grid(lo, hi, vox); return np.clip(np.broadcast_to(fn(p), p[0].shape), -lim, lim).astype(F).copy(), o
    h = b // 2
    ax = [(lo[i] + np.arange(nb[i] * 2 + 1) * h * vox).astype(F) for i in range(3)]
    c = np.broadcast_to(fn(list(np.meshgrid(*ax, indexing='ij'))), [len(a) for a in ax]).astype(F)
    act = np.zeros(nb, bool); mn = np.full(nb, 1e9, F); mx = -mn
    for i in range(3):
        for j in range(3):
            for k in range(3):
                q = c[i:i + 2 * nb[0]:2, j:j + 2 * nb[1]:2, k:k + 2 * nb[2]:2]; mn = np.minimum(mn, q); mx = np.maximum(mx, q)
    act = (mn < vox * h * 1.8) & (mx > -vox * h * 1.8)
    d = np.where(mn + mx > 0, lim, -lim).astype(F).repeat(b, 0).repeat(b, 1).repeat(b, 2)
    I = np.argwhere(act); r = np.arange(b)
    for s0 in range(0, len(I), 6000):
        J = I[s0:s0 + 6000] * b
        g = [(J[:, a].reshape(-1, 1, 1, 1) + r.reshape([-1 if t == a else 1 for t in range(3)])[None]) for a in range(3)]
        g = [np.broadcast_to(x, (len(J), b, b, b)) for x in g]
        v = fn([(lo[a] + g[a].reshape(len(J) * b, b, b) * vox).astype(F) for a in range(3)])
        d[g[0].reshape(-1), g[1].reshape(-1), g[2].reshape(-1)] = np.clip(np.broadcast_to(v, (len(J) * b, b, b)).reshape(-1), -lim, lim)
    return d[:n[0], :n[1], :n[2]].copy(), lo


def dome(name, c, r, ang, rings, segs, axis=(0, 0, 1)):
    """Calota esférica explícita (íris): malha limpa, sem passar pela escultura."""
    v = [(0, 0, r)]; f = []
    for i in range(1, rings + 1):
        a = ang * i / rings
        for j in range(segs):
            t = 2 * math.pi * j / segs; v.append((math.sin(a) * math.cos(t) * r, math.sin(a) * math.sin(t) * r, math.cos(a) * r))
    for j in range(segs):
        k = (j + 1) % segs; f.append((0, 1 + j, 1 + k))
        for i in range(rings - 1):
            a, b = 1 + i * segs + j, 1 + i * segs + k; f += [(a, a + segs, b + segs), (a, b + segs, b)]
    return mesh_from(name, np.array(v, F) + np.array(c, F), np.array(f, np.int32))


def sculpt(name, fn, lo, hi, vox, keep=0.0):
    """Avalia o campo fn(p) e devolve a malha densa. keep remove ilhas menores que keep·total."""
    d, o = field(fn, lo, hi, vox)
    for ax in range(3):  # fecha a malha nos limites da caixa
        s = [slice(None)] * 3
        for e in (0, -1):
            s[ax] = e
            d[tuple(s)] = np.maximum(d[tuple(s)], vox * 0.5)
    g = openvdb.FloatGrid(vox * 4)
    g.copyFromArray(d)
    v, q = g.convertToQuads(0.0)
    if not len(v):
        raise RuntimeError('campo vazio: ' + name)
    v = v * vox + o
    ob = mesh_from(name, v, q[:, ::-1])
    bm = bmesh.new(); bm.from_mesh(ob.data)
    if keep:
        bm.verts.ensure_lookup_table()
        seen = np.zeros(len(bm.verts), bool); drop = []
        for s in bm.verts:
            if seen[s.index]: continue
            st = [s]; seen[s.index] = True; comp = []
            while st:
                a = st.pop(); comp.append(a)
                for e in a.link_edges:
                    b = e.other_vert(a)
                    if not seen[b.index]: seen[b.index] = True; st.append(b)
            if len(comp) < keep * len(bm.verts): drop += comp
        bmesh.ops.delete(bm, geom=drop, context='VERTS')
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    ob.data.shade_smooth()
    return ob


def verts(ob):
    v = np.empty(len(ob.data.vertices) * 3, F)
    ob.data.vertices.foreach_get('co', v)
    return from_bl(v.reshape(-1, 3))


def normals(ob):
    v = np.empty(len(ob.data.vertices) * 3, F)
    ob.data.vertex_normals.foreach_get('vector', v)
    return from_bl(v.reshape(-1, 3))


def paint(ob, rgb):
    """Cor linear por vértice (n,3) na malha densa."""
    n = len(ob.data.vertices)
    c = np.ones((n, 4), F)
    c[:, :3] = np.clip(np.broadcast_to(rgb, (n, 3)), 0, 1)
    a = ob.data.color_attributes.get('Col') or ob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', c.ravel())


def srgb(h):
    c = np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def mixc(a, b, t):
    t = np.asarray(t, F)[..., None]
    return a * (1 - t) + b * t


def decimate(ob, tris, name=None):
    lo = ob.copy(); lo.data = ob.data.copy()
    lo.name = name or ob.name + '_lo'
    bpy.context.scene.collection.objects.link(lo)
    n = sum(len(p.vertices) - 2 for p in lo.data.polygons)
    m = lo.modifiers.new('t', 'TRIANGULATE')
    m = lo.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, tris / n); m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(lo.evaluated_get(dg))
    lo.modifiers.clear(); lo.data = me
    me.shade_smooth()
    for a in list(me.color_attributes): me.color_attributes.remove(a)
    return lo


def select(obs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]


# ---------- material da malha densa (cor + microrrelevo) ----------
def high_mat(kind):
    """kind: skin, cloth, leather, metal, hair, flat."""
    name = 'H_' + kind
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree if m.node_tree else (setattr(m, 'use_nodes', True) or m.node_tree)
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N('ShaderNodeOutputMaterial'); bs = N('ShaderNodeBsdfPrincipled'); L(bs.outputs[0], out.inputs[0])
    col = N('ShaderNodeVertexColor'); col.layer_name = 'Col'
    geo = N('ShaderNodeNewGeometry')
    # arestas gastas e cavidades escurecidas a partir da curvatura
    ramp = N('ShaderNodeMapRange')
    lo, hi, a, b = {'skin': (.44, .56, .8, 1.12), 'cloth': (.44, .57, .7, 1.25), 'leather': (.44, .57, .6, 1.45), 'metal': (.45, .56, .55, 1.7), 'hair': (.42, .58, .5, 1.45)}.get(kind, (.4, .6, 1, 1))
    for i, v in zip((1, 2, 3, 4), (lo, hi, a, b)): ramp.inputs[i].default_value = v
    L(geo.outputs['Pointiness'], ramp.inputs[0])
    mul = N('ShaderNodeVectorMath'); mul.operation = 'SCALE'
    L(col.outputs[0], mul.inputs[0]); L(ramp.outputs[0], mul.inputs['Scale'])
    em = N('ShaderNodeEmission'); em.name = 'EMIT'; L(mul.outputs[0], em.inputs[0])
    L(mul.outputs[0], bs.inputs['Base Color'])
    tc = N('ShaderNodeTexCoord')
    bump = N('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.002
    if kind in ('cloth', 'skin', 'leather', 'metal'):
        n1 = N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = {'cloth': 260, 'skin': 170, 'leather': 90, 'metal': 60}[kind]
        n1.inputs['Detail'].default_value = 3
        L(tc.outputs['Object'], n1.inputs['Vector'])
        bump.inputs['Strength'].default_value = {'cloth': .5, 'skin': .28, 'leather': .4, 'metal': .22}[kind]
        L(n1.outputs[0], bump.inputs['Height']); L(bump.outputs[0], bs.inputs['Normal'])
    m['emit'] = True
    return m


def use_emit(on):
    for m in bpy.data.materials:
        if not m.name.startswith('H_'): continue
        nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        src = nt.nodes['EMIT'] if on else next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        nt.links.new(src.outputs[0], out.inputs[0])


# ---------- UV + bake ----------
def charts(me, smooth=14, small=26):
    """Costuras entre regiões de mesma orientação (normais suavizadas): poucas ilhas, grandes e limpas."""
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    n = len(bm.faces)
    N = np.array([f.normal[:] for f in bm.faces]); A = np.array([f.calc_area() for f in bm.faces])[:, None]
    pr = np.array([(e.link_faces[0].index, e.link_faces[1].index) for e in bm.edges if len(e.link_faces) == 2])
    M = N * A
    for _ in range(smooth):
        t = M.copy()
        np.add.at(t, pr[:, 0], M[pr[:, 1]]); np.add.at(t, pr[:, 1], M[pr[:, 0]])
        M = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9) * (A * .5 + A.mean() * .5)
    U = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    D = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
    lab = np.argmax(U @ D.T * np.array([1, 1, 1.12, 1.12, .92, .92]), 1)
    adj = [[] for _ in range(n)]
    for a, b in pr: adj[a].append(b); adj[b].append(a)
    # limite de ilha pequena proporcional ao tamanho de cada peça solta
    size = np.zeros(n, int); seen = np.zeros(n, bool)
    for a0 in range(n):
        if seen[a0]: continue
        st = [a0]; seen[a0] = True; g = []
        while st:
            a = st.pop(); g.append(a)
            for b in adj[a]:
                if not seen[b]: seen[b] = True; st.append(b)
        size[g] = len(g)
        if len(g) < 90:  # peça miúda: só duas metades
            m = U[g].mean(0); ax = np.argmax(np.abs(U[g]).sum(0)); lab[g] = np.where(U[g][:, ax] > 0, ax * 2, ax * 2 + 1)
    lim = np.minimum(small, np.maximum(2, size * .07))
    for rnd in range(6):  # absorve ilhas pequenas na vizinha com maior fronteira
        comp = np.full(n, -1); k = 0; groups = []
        for s in range(n):
            if comp[s] >= 0: continue
            st = [s]; comp[s] = k; g = []
            while st:
                a = st.pop(); g.append(a)
                for b in adj[a]:
                    if comp[b] < 0 and lab[b] == lab[a]: comp[b] = k; st.append(b)
            groups.append(g); k += 1
        ch = 0
        for g in sorted(groups, key=len):
            if len(g) >= small: break
            if len(g) >= lim[g[0]]: continue
            c = {}
            for a in g:
                for b in adj[a]:
                    if comp[b] != comp[g[0]]: c[lab[b]] = c.get(lab[b], 0) + 1
            if c: lab[g] = max(c, key=c.get); ch += 1
        if not ch: break
    for e in bm.edges:
        e.seam = bool(len(e.link_faces) != 2 or lab[e.link_faces[0].index] != lab[e.link_faces[1].index])
    bm.to_mesh(me); bm.free()


def unwrap(lows, scale=None, margin=0.004, hard=False, angle=62):
    """Um único atlas para todas as peças. scale: fator de resolução por objeto. hard: peças retas (props)."""
    scale = scale or {}
    def mul(o, s):
        v = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get('co', v); o.data.vertices.foreach_set('co', v * s); o.data.update()
    for o in lows:
        if not o.data.uv_layers: o.data.uv_layers.new(name='UVMap')
        if scale.get(o.name, 1) != 1: mul(o, scale[o.name])
        if not hard: charts(o.data)
    select(lows)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    if hard: bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.2, correct_aspect=True, scale_to_bounds=False)
    else: bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, margin=margin)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=margin, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in lows:
        if scale.get(o.name, 1) != 1: mul(o, 1 / scale[o.name])


def fill_missing(a, ok, it=48):
    a = np.where(ok[..., None], a, 0).astype(F); w = ok.astype(F)
    for _ in range(it):
        s, n = np.zeros_like(a), np.zeros_like(w)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)): s += np.roll(a, (dy, dx), (0, 1)); n += np.roll(w, (dy, dx), (0, 1))
        new = (w == 0) & (n > 0)
        a[new] = s[new] / n[new][:, None]; w[new] = 1
    return a


def bake(pairs, size, extr=0.02, ao=0.12, samples=24, ao_mix=0.85, solo=False):
    """pairs: [(alta, leve)]. Devolve (cor×oclusão, normal) como imagens."""
    sc = bpy.context.scene
    imgs = {}
    for k in ('col', 'ao', 'nor'):
        im = bpy.data.images.new(k, size, size, alpha=False, float_buffer=(k == 'col'))
        im.colorspace_settings.name = 'Non-Color'
        imgs[k] = im
    sc.world.light_settings.distance = ao
    tmp = bpy.data.materials.new('BAKE'); tmp.use_nodes = True
    node = tmp.node_tree.nodes.new('ShaderNodeTexImage'); tmp.node_tree.nodes.active = node
    imgs['nor'].generated_color = (.5, .5, 1, 1)
    keep = {}
    for h, l in pairs:
        keep[l.name] = list(l.data.materials)
        l.data.materials.clear(); l.data.materials.append(tmp)
        l.hide_render = True
    b = sc.render.bake
    if solo:  # um objeto por vez na cena: muito mais rápido com dezenas de peças
        for h, l in pairs: h.hide_render = True
    b.use_selected_to_active = True; b.margin = max(4, size // 128); b.use_clear = False
    # peças esculpidas ('multi') ganham passadas com outros recuos: um raio que nasce dentro da malha detalhada se perde
    passes = [(k, typ, n, i) for k, typ, n in (('col', 'EMIT', 4), ('ao', 'AO', samples), ('nor', 'NORMAL', 4)) for i in range(3 if solo else 1)]
    for k, typ, n, i in passes:
        if i:
            im = imgs[k + str(i)] = bpy.data.images.new(k + str(i), size, size, alpha=False, float_buffer=(k == 'col')); im.colorspace_settings.name = 'Non-Color'
        node.image = imgs[k + str(i)] if i else imgs[k]; sc.cycles.samples = n
        use_emit(k == 'col')
        for h, l in pairs:
            if i and not l.get('multi'): continue
            l.hide_render = False; h.hide_render = False
            select([h, l], l)
            e = (l.get('extr', extr), .014, .11)[i]
            bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=e, max_ray_distance=e * 2.5, margin=b.margin, use_clear=False)
            l.hide_render = True; h.hide_render = solo
        log('bake', k, i)
    for h, l in pairs:
        l.hide_render = h.hide_render = False
        l.data.materials.clear()
        for m in keep[l.name]: l.data.materials.append(m)
    px = {}
    for k, im in imgs.items():
        a = np.empty(size * size * 4, F); im.pixels.foreach_get(a); px[k] = a.reshape(size, size, 4)
    o = px['ao'][..., :1]; c = px['col'][..., :3]
    if solo:
        ok = c.sum(-1) > 6e-4; c, o, nr = c.copy(), o.copy(), px['nor'][..., :3].copy()
        for i in '12':
            t = ~ok & (px['col' + i][..., :3].sum(-1) > 6e-4); ok |= t
            c[t] = px['col' + i][t][:, :3]; o[t] = px['ao' + i][t][:, :1]; nr[t] = px['nor' + i][t][:, :3]
        px['nor'] = nr
    if solo:  # pontos em que o raio não achou a malha detalhada: completa com a vizinhança
        c = fill_missing(c, c.sum(-1) > 6e-4); o = np.maximum(fill_missing(o, o[..., 0] > .06), .22)
    c = c * (1 - ao_mix + ao_mix * o)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)
    return c, px['nor'][..., :3]


def cull_hidden(lows, highs, far=0.7, rays=44, seed=3, off=.009, skip=(), deep=()):
    """Remove da malha leve as faces que nunca aparecem (forro, costas da mochila, interior).
    deep: recuos extras, para painéis cobertos por tábuas/nervuras que só existem na malha detalhada."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    V_, P_ = [], []; o = 0
    for h in highs:
        v = np.empty(len(h.data.vertices) * 3, F); h.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
        q = np.empty(len(h.data.loops), np.int32); h.data.loops.foreach_get('vertex_index', q)
        st = np.empty(len(h.data.polygons), np.int32); h.data.polygons.foreach_get('loop_start', st)
        V_.append(v); P_ += [x.tolist() for x in np.split(q + o, st[1:])]; o += len(v)
    bvh = BVHTree.FromPolygons(np.concatenate(V_).tolist(), P_)
    rng = np.random.default_rng(seed); R = rng.normal(size=(rays, 3)); R /= np.linalg.norm(R, axis=1, keepdims=True)
    for l in lows:
        if l in skip: continue
        bm = bmesh.new(); bm.from_mesh(l.data); drop = []
        for f in bm.faces:
            n = np.array(f.normal); c0 = f.calc_center_median(); D = []
            for d in R:
                if d @ n < .12: d = d - 2 * (d @ n) * n
                if d @ n >= .12: D.append(Vector(d))
            pts_ = [c0] + ([c0.lerp(v.co, .75) for v in f.verts] if deep else [])
            if not any(bvh.ray_cast(c + f.normal * k, d, far)[0] is None for k in (off, *deep) for c in pts_ for d in D): drop.append(f)
        if drop and len(drop) < len(bm.faces) * .8:
            bmesh.ops.delete(bm, geom=drop, context='FACES'); bm.to_mesh(l.data)
        bm.free()
        l.data.shade_smooth()


def save_img(name, rgb, path, q=88, data=False):
    s = rgb.shape
    im = bpy.data.images.new(name, s[1], s[0], alpha=False)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    a = np.ones((s[0], s[1], 4), F); a[..., :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(a.ravel())
    sc = bpy.context.scene
    im.filepath_raw = path
    im.file_format = 'JPEG' if path.endswith('.jpg') else 'WEBP' if path.endswith('.webp') else 'PNG'
    im.save(filepath=path, quality=q)
    return im


def low_mat(slot, col, nor, rough=0.85, metal=0.0, prefix=''):
    """Material exportado: o NOME é a camada que o jogo tinge."""
    m = bpy.data.materials.new(prefix + slot); m.use_nodes = True
    nt = m.node_tree; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    a = nt.nodes.new('ShaderNodeTexImage'); a.image = col; nt.links.new(a.outputs[0], bs.inputs['Base Color'])
    b = nt.nodes.new('ShaderNodeTexImage'); b.image = nor
    n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(b.outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    return m


def join(obs, name):
    select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name; o.data.name = name
    return o


def export(obs, path):
    select(obs)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_image_format='WEBP', export_image_quality=86,
                              export_yup=True, export_animations=False, export_materials='EXPORT', export_attributes=False,
                              export_vertex_color='NONE', export_apply=False, export_extras=True)
    log('exportado', os.path.basename(path), os.path.getsize(path) // 1024, 'KB')


# ---------- pré-visualização ----------
def preview(obs, path, view=(0.5, 0.25, 1), target=(0, 0.95, 0), size=2.1, res=(700, 900), samples=24, emit=False):
    """Render rápido para conferência. view em coordenadas do jogo."""
    sc = bpy.context.scene
    hid = {}
    for o in bpy.data.objects:
        hid[o.name] = o.hide_render
        o.hide_render = o not in obs
    from mathutils import Vector
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = size
    d = Vector((view[0], -view[2], view[1])).normalized(); t = Vector((target[0], -target[2], target[1]))
    cam.location = t + d * 12; cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    sc.camera = cam
    ls = []
    for v, e, c in (((-3, 5, 4), 4.0, (1, .93, .84)), ((4, 2, 2), 1.4, (.75, .85, 1)), ((1, 4, -5), 3.0, (1, .85, .7))):
        l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = e * .8; l.data.color = c; l.data.angle = .2
        l.rotation_euler = Vector((v[0], -v[2], v[1])).to_track_quat('Z', 'Y').to_euler(); sc.collection.objects.link(l); ls.append(l)
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.23, .25, .29, 1)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    use_emit(False)
    sc.render.image_settings.file_format = 'JPEG'; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    sc.cycles.use_denoising = False
    for o in ls + [cam]: bpy.data.objects.remove(o)
    for o in bpy.data.objects: o.hide_render = hid.get(o.name, False)
