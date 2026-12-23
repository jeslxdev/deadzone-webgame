// ============================================================
//  PERSONAGENS E INFECTADOS MODELADOS NO BLENDER (.glb)
//  Fontes em tools/blender (survivor.py, zombies.py). Cada corpo é uma
//  única malha com pele, presa aos mesmos grupos que a animação procedural
//  já move (torso, braços, joelhos…): anim.js e player.js não mudam.
//  As cores escolhidas entram num atributo por vértice, uma por camada
//  (pele, blusa, calça…), multiplicando a textura assada.
//  Sem os arquivos, o jogo volta para os modelos de blocos.
// ============================================================
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const FILES = ['survivor_m', 'survivor_f', 'heads', 'hair', 'accessories', 'zombie_andarilho_m', 'zombie_andarilho_f',
  'zombie_corredor', 'zombie_brutamontes', 'zombie_cuspidor', 'zombie_explosivo', 'zombie_blindado'];
const JOINTS = ['hips', 'torso', 'legL', 'kneeL', 'legR', 'kneeR', 'armL', 'elbowL', 'handL', 'armR', 'elbowR', 'handR', 'head'];
const HIP = 0.88, KNEE = -0.42, ELBOW = -0.3, WRIST = -0.33;
// brilho de cada camada (guardado no alfa da cor do vértice)
const ROUGH = { skin: 0.62, eye: 0.16, iris: 0.12, glass: 0.1, hair: 0.72, top: 0.93, under: 0.95, pants: 0.95, shoes: 0.68, gear: 0.78, pouch: 0.88, pack: 0.9, gore: 0.36 };
const kits = new Map();

export async function loadHumans() {
  const loader = new GLTFLoader();
  await Promise.all(FILES.map(async (name) => {
    try { kits.set(name, readKit(await loader.loadAsync('models/' + name + '.glb'))); }
    catch (e) { console.warn('[models] ' + name + '.glb indisponível, usando o modelo de blocos', e?.message || e); }
  }));
  return kits.size;
}

// Junta as camadas de cada nó numa geometria só, lembrando qual vértice é de qual camada.
function readKit(gltf) {
  const kit = { parts: {}, meta: {}, map: null, normalMap: null, normalScale: null };
  const groups = new Map();
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse((o) => {
    if (o.userData?.sh) kit.meta = o.userData;
    if (!o.isMesh) return;
    const top = o.parent && o.parent.isGroup && o.parent.type === 'Group' && o.parent.children.every((c) => c.isMesh) && o.parent !== gltf.scene ? o.parent : o;
    if (!groups.has(top)) groups.set(top, []);
    groups.get(top).push(o);
    if (!kit.map) { kit.map = o.material.map; kit.normalMap = o.material.normalMap; kit.normalScale = o.material.normalScale.clone(); }
  });
  for (const t of [kit.map, kit.normalMap]) if (t) t.anisotropy = 4;
  for (const [node, meshes] of groups) {
    let nv = 0, ni = 0;
    for (const m of meshes) { nv += m.geometry.attributes.position.count; ni += m.geometry.index.count; }
    const skinned = !!meshes[0].isSkinnedMesh;
    const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), uv = new Float32Array(nv * 2), idx = new Uint16Array(ni);
    const si = skinned && new Uint8Array(nv * 4), sw = skinned && new Float32Array(nv * 4);
    const slots = []; let v = 0, i = 0;
    for (const m of meshes) {
      const g = m.geometry, a = g.attributes, n = a.position.count;
      pos.set(a.position.array, v * 3); nor.set(a.normal.array, v * 3); uv.set(a.uv.array, v * 2);
      if (skinned) {
        const remap = m.skeleton.bones.map((b) => Math.max(0, JOINTS.indexOf(b.name)));
        for (let k = 0; k < n * 4; k++) { si[v * 4 + k] = remap[a.skinIndex.array[k]]; sw[v * 4 + k] = a.skinWeight.getComponent(k >> 2, k & 3); }
      }
      for (let k = 0; k < g.index.count; k++) idx[i + k] = g.index.array[k] + v;
      slots.push({ slot: m.material.name.replace(/[._]\d+$/, ''), v0: v, v1: v + n, i0: i, i1: i + g.index.count });
      v += n; i += g.index.count; g.dispose();
    }
    const attrs = { position: new THREE.BufferAttribute(pos, 3), normal: new THREE.BufferAttribute(nor, 3), uv: new THREE.BufferAttribute(uv, 2) };
    if (skinned) { attrs.skinIndex = new THREE.BufferAttribute(si, 4); attrs.skinWeight = new THREE.BufferAttribute(sw, 4); }
    kit.parts[node.name] = { attrs, index: new THREE.BufferAttribute(idx, 1), slots, at: node.userData.at || meshes[0].userData.at || null };
  }
  return kit;
}

export function hasHuman(ap, zombie) {
  if (zombie) return kits.has(zombieKit(ap));
  return !ap.skinPng && kits.has('survivor_' + (ap.body === 'f' ? 'f' : 'm')) && kits.has('heads') && kits.has('hair') && kits.has('accessories');
}
const zombieKit = (ap) => 'zombie_' + (ap._type === 'andarilho' || !ap._type ? 'andarilho_' + (ap.body === 'f' ? 'f' : 'm') : ap._type);

// ---------- material: textura assada × cor da camada, brilho no alfa ----------
function kitMaterial(kit) {
  const m = new THREE.MeshStandardMaterial({ map: kit.map, normalMap: kit.normalMap, vertexColors: true, roughness: 1, metalness: 0 });
  if (kit.normalScale) m.normalScale.copy(kit.normalScale);
  m.onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vColor.a;'); };
  m.customProgramCacheKey = () => 'human';
  return m;
}

// Geometria com os atributos compartilhados e uma cor própria por camada.
const _c = new THREE.Color();
function tinted(part, tint, { hide = null, shape = null } = {}) {
  const g = new THREE.BufferGeometry();
  for (const [k, a] of Object.entries(part.attrs)) g.setAttribute(k, a);
  if (shape) g.setAttribute('position', shape);
  const n = part.attrs.position.count, col = new Uint16Array(n * 4);
  for (const s of part.slots) {
    const t = tint[s.slot]; _c.set(t ?? 0xffffff);
    const r = Math.min(1, _c.r) * 65535, gg = Math.min(1, _c.g) * 65535, b = Math.min(1, _c.b) * 65535, a = (ROUGH[s.slot] ?? 0.85) * 65535;
    for (let i = s.v0; i < s.v1; i++) { col[i * 4] = r; col[i * 4 + 1] = gg; col[i * 4 + 2] = b; col[i * 4 + 3] = a; }
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 4, true));
  const drop = hide && part.slots.some((s) => hide.includes(s.slot));
  if (!drop) g.setIndex(part.index);
  else {
    const keep = [];
    for (const s of part.slots) if (!hide.includes(s.slot)) for (let i = s.i0; i < s.i1; i++) keep.push(part.index.array[i]);
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(keep), 1));
  }
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.95, 0), 1.7);
  g.userData.own = { color: true, index: drop, position: !!shape };
  return g;
}
// Libera só o que é exclusivo desta geometria: os demais atributos servem a todos os personagens.
function freeGeometry(g) {
  const own = g.userData.own || {};
  for (const k of Object.keys(g.attributes)) if (!own[k]) g.deleteAttribute(k);
  if (!own.index) g.setIndex(null);
  g.dispose();
}

// ---------- porte físico: engrossa cada segmento em torno do próprio eixo ----------
const BUILDS = { magro: { t: 0.92, d: 0.92, l: 0.88 }, normal: null, forte: { t: 1.1, d: 1.1, l: 1.17 }, gordo: { t: 1.24, d: 1.34, l: 1.22 } };
const shapeCache = new Map();
function shaped(name, kit, build) {
  const B = BUILDS[build]; if (!B) return null;
  const key = name + ':' + build;
  if (shapeCache.has(key)) return shapeCache.get(key);
  const { attrs } = kit.parts.body, M = kit.meta, src = attrs.position.array, out = new Float32Array(src.length);
  const an = (M.armA || 36) * Math.PI / 180, dSh = M.sh * (B.t - 1), dHip = M.hipx * (B.t - 1);
  const seg = JOINTS.map((j) => {
    const side = j.endsWith('L') ? 1 : -1, r = j.startsWith('hand') ? 1 + (B.l - 1) * 0.35 : B.l;
    if (/^(arm|elbow|hand)/.test(j)) return { o: [side * M.sh, M.shy, 0], u: [side * Math.sin(an), -Math.cos(an), 0], r, dx: side * dSh };
    if (/^(leg|knee)/.test(j)) return { o: [side * M.hipx, 0, 0], u: [0, 1, 0], r, dx: side * dHip };
    return null;
  });
  const si = attrs.skinIndex.array, sw = attrs.skinWeight.array;
  for (let i = 0; i < src.length / 3; i++) {
    const x = src[i * 3], y = src[i * 3 + 1], z = src[i * 3 + 2]; let X = 0, Y = 0, Z = 0;
    for (let k = 0; k < 4; k++) {
      const w = sw[i * 4 + k]; if (!w) continue;
      const s = seg[si[i * 4 + k]];
      if (!s) { X += w * x * B.t; Y += w * y; Z += w * z * (z < -0.13 ? 1 + (B.d - 1) * 0.6 : B.d); continue; }
      const px = x - s.o[0], py = y - s.o[1], pz = z - s.o[2], a = px * s.u[0] + py * s.u[1] + pz * s.u[2];
      X += w * (s.o[0] + s.dx + s.u[0] * a + (px - s.u[0] * a) * s.r);
      Y += w * (s.o[1] + s.u[1] * a + (py - s.u[1] * a) * s.r);
      Z += w * (s.o[2] + s.u[2] * a + (pz - s.u[2] * a) * s.r);
    }
    out[i * 3] = X; out[i * 3 + 1] = Y; out[i * 3 + 2] = Z;
  }
  const res = { position: new THREE.BufferAttribute(out, 3), sh: M.sh + dSh, hipx: M.hipx + dHip, w: B.t, d: B.d };
  shapeCache.set(key, res);
  return res;
}

// ---------- cabelo sob chapéus ----------
const COVERS = { capacete: 0.93, chapeu: 0.95, kasa: 0.95, bandana: 0.965 };
const TALL = { afro: 'curto', moicano: 'curto', coque: 'curto' };

const lighter = (hex, k, to = 0xffffff) => new THREE.Color(hex).lerp(new THREE.Color(to), k);
const zombieGeo = new Map(), inverseCache = new Map();
const eyeGeo = new THREE.SphereGeometry(0.0149, 10, 8);

/** Mesmo contrato do personagem de blocos (character.js); api traz setWeapon/setHolster e glowMat. */
export function buildModeledHuman(ap, { zombie = false, shadows = true } = {}, api) {
  const name = zombie ? zombieKit(ap) : 'survivor_' + (ap.body === 'f' ? 'f' : 'm');
  const kit = kits.get(name), M = kit.meta;
  const shape = zombie ? null : shaped(name, kit, ap.build || 'normal');
  const sh = shape?.sh ?? M.sh, hipx = shape?.hipx ?? M.hipx;
  const neckY = (M.neckY ?? 1.5) - HIP, neckZ = M.neckZ ?? 0;
  const group = (parent, x, y, z) => { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  const root = new THREE.Group(), body = group(root, 0, 0, 0);
  const legR = group(body, -hipx, HIP, 0), kneeR = group(legR, 0, KNEE, 0), legL = group(body, hipx, HIP, 0), kneeL = group(legL, 0, KNEE, 0);
  const torso = group(body, 0, HIP, 0), head = group(torso, 0, neckY, neckZ);
  const arm = (side) => {
    const g = group(torso, side * sh, M.shy - HIP, 0); g.rotation.order = 'YXZ';
    const elbow = group(g, 0, ELBOW, 0), hand = group(elbow, 0, WRIST, 0);
    return { g, elbow, hand };
  };
  const R = arm(-1), L = arm(1);
  const rigid = { hips: body, torso, legL, kneeL, legR, kneeR, armL: L.g, elbowL: L.elbow, handL: L.hand, armR: R.g, elbowR: R.elbow, handR: R.hand, head };
  const bones = JOINTS.map((j) => rigid[j]);

  // pose de descanso do modelo: braços abertos em A
  const ik = name + ':' + (shape ? ap.build : 'normal');
  let inverses = inverseCache.get(ik);
  if (!inverses) {
    const a = (M.armA || 36) * Math.PI / 180;
    R.g.rotation.z = -a; L.g.rotation.z = a;
    root.updateMatrixWorld(true);
    inverses = bones.map((b) => b.matrixWorld.clone().invert());
    R.g.rotation.z = L.g.rotation.z = 0;
    inverseCache.set(ik, inverses);
  }
  const skeleton = new THREE.Skeleton(bones, inverses);

  const mats = [], owned = [];
  const material = (k) => { const m = kitMaterial(k); mats.push(m); return m; };
  const mesh = (parent, geo, m) => { const o = new THREE.Mesh(geo, m); o.castShadow = shadows; o.receiveShadow = !zombie; parent.add(o); return o; };
  const bodyMat = material(kit), extras = {};

  let geos;
  if (zombie) {
    geos = zombieGeo.get(ap._key || name);
    if (!geos) {
      const tint = { skin: ap.skin, top: ap.top, pants: ap.pants, shoes: ap.shoes, hair: ap.hair };
      geos = { hide: ap.hairStyle === 'careca' ? ['hair'] : null };
      for (const [k, part] of Object.entries(kit.parts)) geos[k] = tinted(part, tint, k === 'head' ? { hide: geos.hide } : {});
      zombieGeo.set(ap._key || name, geos);
    }
  } else {
    const tint = { skin: ap.skin, top: ap.top, under: lighter(ap.top, 0.35, 0xb8b2a4), pants: ap.pants, shoes: ap.shoes, pack: ap.pack, pouch: ap.pack, hair: ap.hair, iris: lighter(ap.eyes, 0.12) };
    geos = { body: tinted(kit.parts.body, tint, { shape: shape?.position }), head: tinted(kits.get('heads').parts[ap.body === 'f' ? 'head_f' : 'head_m'], tint) };
    if (shape) geos.body.userData.own.position = false; // a forma fica em cache
    owned.push(geos.body, geos.head);
    head.scale.set(1.06, 0.95, 1.05);
    mesh(head, geos.head, material(kits.get('heads')));
    const hairKit = kits.get('hair'), cover = COVERS[ap.accessory];
    const style = cover ? TALL[ap.hairStyle] || ap.hairStyle : ap.hairStyle;
    const hairMat = (hairKit.parts[style] || hairKit.parts[ap.beard]) && material(hairKit);
    if (hairKit.parts[style]) {
      const g = tinted(hairKit.parts[style], tint); owned.push(g);
      const o = mesh(head, g, hairMat);
      if (cover) { o.scale.setScalar(cover); o.position.set(0, 0.235 * (1 - cover), -0.006 * (1 - cover)); }
    }
    if (ap.body !== 'f' && hairKit.parts[ap.beard]) { const g = tinted(hairKit.parts[ap.beard], tint); owned.push(g); mesh(head, g, hairMat); }
    const accKit = kits.get('accessories');
    if (accKit.parts[ap.accessory]) { const g = tinted(accKit.parts[ap.accessory], {}); owned.push(g); mesh(head, g, material(accKit)); }
  }

  const skin = new THREE.SkinnedMesh(geos.body, bodyMat);
  skin.castShadow = shadows; skin.receiveShadow = !zombie;
  skin.boundingSphere = geos.body.boundingSphere;
  skin.bind(skeleton, new THREE.Matrix4());
  body.add(skin);

  let eyeMat = null;
  if (zombie) {
    mesh(head, geos.head, bodyMat);
    eyeMat = api.glowMat(ap.eyes);
    const [ex, ey, ez] = M.eyes || [0.0318, 0.2125, 0.074];
    for (const s of [-1, 1]) { const e = new THREE.Mesh(eyeGeo, eyeMat); e.position.set(s * ex, ey, ez); head.add(e); }
    // partes que pulsam ficam num pivô de escala 1 (zombies.js anima a escala)
    for (const [k, parent] of [['sac', head], ['belly', torso]]) {
      if (!geos[k]) continue;
      const p = kit.parts[k].at || [0, 0, 0];
      extras[k] = group(parent, p[0], p[1], p[2]);
      mesh(extras[k], geos[k], bodyMat).receiveShadow = false;
    }
  }

  const s = ap.height || 1;
  body.scale.setScalar(s);
  const bodyW = (M.bodyW || 0.36) * (shape?.w || 1), bodyD = (M.bodyD || 0.24) * (shape?.d || 1);
  return {
    root, body, torso, head, legL, legR, kneeL, kneeR, armR: R.g, armL: L.g, elbowR: R.elbow, elbowL: L.elbow, handR: R.hand, handL: L.hand,
    mats, eyeMat, bw: shape?.w || 1, height: 1.9 * s, modeled: true, extras, skeleton,
    dims: { bodyW, bodyD, bodyH: neckY, armW: 0.11, legW: hipx * 2, head: 0.24 },
    backZ: (M.backZ || -bodyD / 2 - 0.04) - 0.02,
    weapon: null, weaponL: null, muzzle: null, holster: null,
    setFlash(v) { for (const m of mats) m.emissive.setRGB(v, v * 0.15, v * 0.1); },
    setEyeColor(color) {
      if (!zombie) return;
      const m = api.glowMat(color);
      head.children.forEach((c) => { if (c.material === this.eyeMat) c.material = m; });
      this.eyeMat = m;
    },
    setWeapon: api.setWeapon, setHolster: api.setHolster,
    dispose() { mats.forEach((m) => m.dispose()); skeleton.dispose(); owned.forEach(freeGeometry); },
  };
}
