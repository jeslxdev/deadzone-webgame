import { streetKit } from './salvage.js';
// ============================================================
//  MUNDO — geração procedural de mapas apocalípticos
//  Quarteirões, ruas, ruínas saqueáveis, ninhos de zumbi,
//  zona segura, colisão e grade de navegação (flow field).
// ============================================================
import { cottage, streetWear, collisionIndex } from './district.js';
import * as THREE from 'three';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { CONTAINERS } from './data.js';
import { mulberry32, rand, randi, pick, weighted, clamp } from './util.js';
import { mat, box } from './character.js';
import { addOcclusion } from './occlusion.js';
import { lowPower } from './device.js';
import { cloudShade } from './sky.js';
import { makeFlames, makeFirePit, asphaltBump } from './camp.js';
import { PIX, facadePix } from './pixtex.js';
import { buildSafeBase } from './base.js';
import { nestMesh, motherSpire, shieldMesh } from './nest.js';
import { scenery, propGeometry, propMaterial, cloneSurface, withConcrete, withAsphalt, facadeMaterial, roofMaterial } from './scenery.js';

const P = 34, ROAD = 8, BLOCK = P - ROAD;
const CELL = 1;
const TILE_W = 16, TILE_H = 14;

// ---------- Texturas compartilhadas ----------
let facadeTex = null, facadeEmi = null;
function makeFacadeTextures() {
  if (facadeTex) return;
  const f = facadePix(); // pixel art (tijolos, janelas, peitoris) com brilho das janelas acesas
  facadeTex = f.map; facadeEmi = f.emi;
}

const _c = new THREE.Color();
const darkerHex = (h) => new THREE.Color(h).multiplyScalar(0.7).getHex();
function colorize(g, hex, jitter = 0, r = Math.random) {
  _c.set(hex);
  if (jitter) { const j = 1 + (r() - 0.5) * jitter; _c.r *= j; _c.g *= j; _c.b *= j; }
  const n = g.attributes.position.count, arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { arr[i * 3] = _c.r; arr[i * 3 + 1] = _c.g; arr[i * 3 + 2] = _c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  return g;
}
function facadeUV(g, w, h, d, off) {
  const uv = g.attributes.uv;
  for (let f = 0; f < 6; f++) {
    for (let k = 0; k < 4; k++) {
      const i = f * 4 + k;
      let u = uv.getX(i), v = uv.getY(i);
      if (f === 2 || f === 3) { u = 0.01; v = 0.01; }
      else { const fw = f < 2 ? d : w; u = (u * fw) / TILE_W + off; v = (v * h) / TILE_H; }
      uv.setXY(i, u, v);
    }
  }
}

// ---------- Contêineres saqueáveis (malhas) ----------
const darkCache = new Map();
function darkVersion(m) {
  if (Array.isArray(m)) return m.map(darkVersion); // caixas com material por face (carro)
  let d = darkCache.get(m);
  if (!d) { d = cloneSurface(m); d.color = m.color.clone().multiplyScalar(0.35); d.emissiveIntensity = 0; addOcclusion(d); darkCache.set(m, d); }
  return d;
}
const CM = {};
function cmats() {
  if (CM.wood) return CM;
  // pixel art em todas as faces (estilo blocos)
  const T = (map, opts = {}) => mat(0xffffff, { map, ...opts });
  CM.wood = T(PIX.crate()); CM.woodDark = T(PIX.crate(), { color: 0x9a8a78 });
  CM.green = T(PIX.dumpster()); CM.greenDark = T(PIX.dumpster(), { color: 0x8a9a8a });
  CM.metal = T(PIX.locker(), { metalness: 0.35, roughness: 0.6 });
  CM.steel = T(PIX.safe(), { metalness: 0.5, roughness: 0.5 });
  CM.gold = mat(0xc9a440, { metalness: 0.8, roughness: 0.3, emissive: 0x3a2a00 });
  CM.olive = T(PIX.military()); CM.white = mat(0xd8d8d0);
  CM.glass = T(PIX.glass(), { roughness: 0.2, metalness: 0.3 });
  CM.tire = T(PIX.tire());
  CM.light = mat(0xd8d0b0, { emissive: 0xfff0b0, emissiveIntensity: 0.35, roughness: 0.2 });
  CM.purple = T(PIX.treasure(), { emissive: 0x8a2aff, emissiveIntensity: 0.25 });
  CM.bumper = mat(0x2a2a2c, { roughness: 0.6 });
  return CM;
}
function m3(geo, material, x, y, z) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true;
  return m;
}
const CAR_COLORS = [0x7a2a22, 0x2a3a5a, 0x8a8a80, 0x3a4a3a, 0x6a5a3a, 0x9a7a2a, 0x4a2a3a, 0x2a2a2a];
// carro em blocos (carroceria, cabine de vidro, teto, rodas, faróis, para-choques)
const wheelGeo = new THREE.CylinderGeometry(.36,.36,.3,10).rotateZ(Math.PI/2);
const carBodyGeo = new THREE.BoxGeometry(2.0, 0.62, 4.2);
const carCabinGeo = new THREE.BoxGeometry(1.8, .52, 2.55);
const cabin = carCabinGeo.attributes.position;
for(let i=0;i<cabin.count;i++){
  if(cabin.getY(i)>0)cabin.setXYZ(i,cabin.getX(i)*.94,cabin.getY(i),cabin.getZ(i)*.76-.06);
}
carCabinGeo.computeVertexNormals();
const lightGeo = new THREE.BoxGeometry(0.34, 0.16, 0.06);
// Uma geometria compartilhada por tipo para todos os relevos do recipiente.
const fittings = new Map();
function containerTrim(type) {
  if (fittings.has(type)) return fittings.get(type);
  const parts = [];
  const iron = 0x383c3c, steel = 0xa2a59b, brass = 0xe7a944, timber = 0x89603a;
  function bar(x, y, z, w, h, d, color, tilt = 0) {
    const part = new THREE.BoxGeometry(w, h, d).rotateY(tilt).translate(x, y, z);
    const c = new THREE.Color(color);
    const rgb = new Float32Array(part.attributes.position.count * 3);
    for (let i = 0; i < rgb.length; i += 3) c.toArray(rgb, i);
    part.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
    parts.push(part);
  }
  for (const side of [-1, 1]) {
    if (type === 'caixa') {
      bar(side * 0.435, 0.51, 0, 0.11, 1.055, 1.055, timber);
      for (const end of [-1,1]) bar(side * 0.436, 1.045, end * 0.428, 0.052, 0.024, 0.056, iron);
    } else if (type === 'armario') {
      bar(side * 0.068, 1.06, 0.328, 0.044, 0.29, 0.067, steel);
      for (let i = 0; i < 4; i++) bar(side * 0.25, 1.79 - i * 0.062, 0.31, 0.31, 0.032, 0.035, iron);
    } else if (type === 'lixeira') {
      bar(side * 0.79, 0.99, 0, 0.096, 0.085, 1.24, iron);
      bar(side * 0.43, 1.234, 0.32, 0.35, 0.045, 0.07, steel);
      for (let i = 0; i < 3; i++) bar(side * (0.19 + i * 0.27), 1.223, -0.118, 0.07, 0.06, 0.68, 0x34483b);
    } else if (type === 'carro') {
      bar(side * 0.91, 1.26, -0.25, 0.067, 0.56, 0.135, iron);
      bar(side * 1.036, 1.12, 0.675, 0.247, 0.145, 0.135, iron);
      bar(side * 1.061, 1.12, 0.601, 0.165, 0.09, 0.02, steel);
      bar(side * 0.69, 0.78, -2.11, 0.44, 0.18, 0.06, 0xb32c20);
      for (const end of [-1,1]) bar(side * 1.073, 0.36, end * 1.3, 0.04, 0.35, 0.36, steel);
    } else if (type === 'cofre') {
      bar(-0.47, 0.6 + side * 0.34, 0.522, 0.1, 0.2, 0.105, iron);
      bar(0, 1.205, side * 0.43, 0.97, 0.055, 0.07, steel);
    } else {
      const treasure = type === 'tesouro', height = treasure ? 1 : 0.8;
      bar(side * 0.53, height / 2, 0, 0.096, height + 0.055, treasure ? 1.2 : 1.05, treasure ? brass : iron);
      bar(side * 0.53, height - 0.15, treasure ? 0.61 : 0.54, 0.134, 0.19, 0.055, steel);
    }
  }
  if (type === 'caixa') bar(0, 1.018, 0, 0.109, 0.044, 1.067, timber, Math.PI / 4);
  if (type === 'cofre') bar(0.32, 0.66, 0.565, 0.07, 0.33, 0.13, brass);
  const geometry = mergeGeometries(parts, false);
  parts.forEach(part => part.dispose());
  fittings.set(type, geometry);
  return geometry;
}

// Recipientes modelados: uma malha por recipiente, com a geometria compartilhada por tipo e cor.
const LOOT_SIZE = { lixeira: [2, 1.1, 1.2], caixa: [1, 1, 1], armario: [1, 0.6, 2], carro: [2, 4.2, 1.6], militar: [1.6, 1, 0.8], cofre: [1, 1, 1.2], tesouro: [1.6, 1.1, 1] };
const lootGeos = new Map();
let treasureMat = null;
function modeledContainer(type, r) {
  const tint = type === 'carro' ? pick(CAR_COLORS, r) : null, key = type + ':' + tint;
  if (!lootGeos.has(key)) lootGeos.set(key, propGeometry(type, { tint: tint && new THREE.Color(tint).multiplyScalar(1.5) }));
  if (type === 'tesouro' && !treasureMat) { treasureMat = cloneSurface(propMaterial()); treasureMat.emissive.set(0x7a3aff); treasureMat.emissiveMap = scenery.map; treasureMat.emissiveIntensity = 0.7; }
  const g = new THREE.Group(), m = m3(lootGeos.get(key), type === 'tesouro' ? treasureMat : propMaterial(), 0, 0, 0);
  m.userData.sharedTrim = true;
  g.add(m);
  const [w, d, h] = LOOT_SIZE[type];
  return { g, w, d, h };
}

function containerMesh(type, r) {
  if (scenery.ready) return modeledContainer(type, r);
  const M = cmats();
  const g = new THREE.Group();
  let w = 1, d = 1, h = 1;
  switch (type) {
    case 'lixeira':
      w = 2.0; d = 1.1; h = 1.2;
      g.add(m3(box(2, 1.1, 1.1), M.green, 0, 0.55, 0));
      g.add(m3(box(2.06, 0.12, 1.16), M.greenDark, 0, 1.16, 0)); // tampa
      break;
    case 'caixa':
      g.add(m3(box(1, 1, 1), M.wood, 0, 0.5, 0));
      break;
    case 'armario':
      w = 1; d = 0.6; h = 2;
      g.add(m3(box(1, 2, 0.6), M.metal, 0, 1, 0));
      break;
    case 'carro': {
      w = 2; d = 4.2; h = 1.6;
      const hex = pick(CAR_COLORS, r), pm = (map) => mat(0xffffff, { map, metalness: 0.3, roughness: 0.55 });
      const side = pm(PIX.carPaint(hex)), col = pm(PIX.carTop(hex));
      // faces da caixa: +x, -x (portas), +y (capô), -y, +z (frente com grade), -z (traseira com lanternas)
      g.add(m3(carBodyGeo, [side, side, col, M.bumper, pm(PIX.carFront(hex)), pm(PIX.carBack(hex))], 0, 0.7, 0));
      g.add(m3(carCabinGeo, M.glass, 0, 1.27, -0.25));
      g.add(m3(box(1.76, 0.08, 2.0), col, 0, 1.57, -0.31)); // teto
      for (const z of [2.12, -2.12]) g.add(m3(box(2.04, 0.22, 0.12), M.bumper, 0, 0.5, z)); // para-choques
      g.add(m3(lightGeo, M.light, -0.68, 0.82, 2.12));
      g.add(m3(lightGeo, M.light, 0.68, 0.82, 2.12));
      for (const [x, z] of [[-0.92, 1.3], [0.92, 1.3], [-0.92, -1.3], [0.92, -1.3]]) g.add(m3(wheelGeo, M.tire, x, 0.36, z));
      break;
    }
    case 'militar':
      w = 1.6; d = 1; h = 0.8;
      g.add(m3(box(1.6, 0.8, 1), M.olive, 0, 0.4, 0));
      break;
    case 'cofre':
      w = 1; d = 1; h = 1.2;
      g.add(m3(box(1, 1.2, 1), M.steel, 0, 0.6, 0));
      g.add(m3(box(0.26, 0.26, 0.06), M.gold, 0, 0.7, 0.52)); // segredo
      break;
    case 'tesouro':
      w = 1.6; d = 1.1; h = 1;
      g.add(m3(box(1.6, 0.8, 1.1), M.purple, 0, 0.4, 0));
      g.add(m3(box(1.66, 0.24, 1.16), M.purple, 0, 0.88, 0)); // tampa
      break;
  }
  M.trim ||= new THREE.MeshStandardMaterial({ vertexColors:true, roughness:0.77 });
  const trim = m3(containerTrim(type), M.trim, 0, 0, 0);
  trim.userData.sharedTrim = true;
  g.add(trim);
  return { g, w, d, h };
}

// ---------- Ninho de zumbis: ver nest.js (spawner em blocos com pixel art) ----------

// ============================================================
export function createWorld(scene, mapDef, seed = (Math.random() * 1e9) | 0) {
  makeFacadeTextures();
  const r = mulberry32(seed);
  const N = mapDef.blocks;
  const S = N * P + ROAD;
  const half = S / 2;
  const theme = mapDef.theme;
  const col = mapDef.colors;

  const facadeGeos = [], plainGeos = [], glowGeos = [], occluderGeos = [];
  const fadeBuildings = [], homes = [];
  const detail = mulberry32(seed ^ 0x6cec17);
  const detailBox = (w,h,d,x,y,z,color,opts={}) =>
    addPlain(w,h,d,x,y,z,color,{...opts,jitter:0});
  function roof(x,z,w,d,h,burnt,v) {
    const first=plainGeos.length;
    const tiles=burnt?0x403833:[0x784331,0x50574f,0x4d525b,0x695346][v%4];
    detailBox(w+.36,.15,d+.36,x,h,z,0x443e36);
    const a=.39, length=(d/2+.21)/Math.cos(a), rise=Math.tan(a)*(d/2+.21);
    const tileGeos=[];
    for(const s of [-1,1]){
      if(scenery.ready){
        const slope=new THREE.PlaneGeometry(w+.6,length+.12), uv=slope.attributes.uv;
        for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)*(w+.6)/2.4,uv.getY(i)*(length+.12)/2.4);
        colorize(slope,new THREE.Color(tiles).multiplyScalar(2.1));
        slope.rotateX(-Math.PI/2);if(s<0)slope.rotateY(Math.PI);
        slope.rotateX(s*a);slope.translate(x,h+.245+rise/2,z+s*(d/2+.21)/2);
        tileGeos.push(slope);
      }
      detailBox(w+.48,.16,length,x,h+.14+rise/2,z+s*(d/2+.21)/2,tiles,{rotX:s*a});
      for(let i=1;i<7&&!scenery.ready;i++)detailBox(w+.49,.055,.08,x,h+.226+rise*(1-i/7),
        z+s*(d/2+.21)*i/7,darkerHex(tiles),{rotX:s*a});
    }
    const gable=new THREE.CylinderGeometry(d/2,d/2,w,3,1,false,Math.PI/2);
    // Close both gables with a triangular prism.
    gable.rotateZ(Math.PI/2);
    const pos=gable.attributes.position;
    for(let i=0;i<pos.count;i++){
      const high=pos.getY(i)>d*.35;
      pos.setY(i,high?rise:0);
      pos.setZ(i,high ? 0 : Math.sign(pos.getZ(i))*d*.5);
    }
    gable.computeVertexNormals();
    detailBox(0,0,0,x,h+.07,z,0x645b50,{geo:gable});
    detailBox(w+.55,.16,.22,x,h+.2+rise,z,darkerHex(tiles));
    detailBox(.62,1.81,.55,x-w*.31,h+1.14,z+.65,0x774c3b);
    detailBox(.73,.12,.67,x-w*.31,h+2.05,z+.65,0x443c37);
    plainBuilding(first);
    const cover=fadeBuildings.at(-1);
    cover.home={x,z,w,d};
    cover.tiles=tileGeos;
    return cover;
  }
  const colliders = [];
  // ----- objetos modelados (scenery.js) -----
  // modeled() executa o desenho simples (que também cria colisores e consome a
  // sequência aleatória do mapa), descarta as formas e põe o modelo no lugar.
  const propGeos = [];
  const steelTint = (c) => new THREE.Color(c).lerp(new THREE.Color(0x9a9a94), 0.22).multiplyScalar(1.5); // tinta desbotada dos contêineres
  const look = mulberry32(seed ^ 0x51ab37); // variação só visual: não mexe no layout
  const prop = (name, x, y, z, opts = {}) => (opts.into || propGeos).push(propGeometry(name, { ...opts, x, y, z }));
  // peças de rua: versão texturizada quando carregada, senão a malha do kit; a fumaça vale para as duas
  function street(kitName, name, x, z, rotY = 0) {
    kit.place(kitName, x, z, rotY, !scenery.ready);
    if (scenery.ready) prop(name, x, 0, z, { rotY });
  }
  function modeled(simple, place) {
    if (!scenery.ready) return simple();
    const first = plainGeos.length;
    const out = simple();
    plainGeos.splice(first).forEach((g) => g.dispose());
    place(out);
    return out;
  }
  const containerSpecs = [];
  const fireSpots = [];
  const lampSpots = [], workingLamps=[];
  const group = new THREE.Group();
  scene.add(group);
  const kit = streetKit(group);

  // ----- helpers -----
  const addCollider = (minX, minZ, maxX, maxZ, h = 3) => colliders.push({ minX, minZ, maxX, maxZ, h });
  function addPlain(w, h, d, x, y, z, color, opts = {}) {
    const g = opts.geo || new THREE.BoxGeometry(w, h, d);
    colorize(g, color, opts.jitter ?? 0.15, r);
    if (opts.rotY) g.rotateY(opts.rotY);
    if (opts.rotX) g.rotateX(opts.rotX);
    if (opts.rotZ) g.rotateZ(opts.rotZ);
    g.translate(x, y, z);
    (opts.occluder ? occluderGeos : opts.glow ? glowGeos : plainGeos).push(g);
    if (opts.occluder) fadeBuildings.push({ geometry: g, x, z, w, d, h });
    if (opts.collide) addCollider(x - w / 2, z - d / 2, x + w / 2, z + d / 2, h);
  }
  // Cada conjunto pode desaparecer sem afetar o restante da quadra.
  function mergeParts(parts) {
    const merged = mergeGeometries(parts, false);
    parts.forEach(part => part.dispose());
    return merged;
  }
  function plainBuilding(start) {
    fadeBuildings.push({ geometry: mergeParts(plainGeos.splice(start)), plain: true });
  }
  function addBuilding(cx, cz, w, d, h, color, collide = true, opts = {}) {
    const g = new THREE.BoxGeometry(w, h, d);
    facadeUV(g, w, h, d, randi(0, 3, r) * 0.25);
    colorize(g, color, 0.2, r);
    g.translate(cx, h / 2, cz);
    occluderGeos.push(g);
    const building = { geometry: g, x: cx, z: cz, w, d, h, props: [], face: opts.face || (theme === 'port' || theme === 'military' ? 'galpao' : (Math.abs(Math.round(cx * 7 + cz * 13)) % 5 < 3 ? 'tijolo' : 'concreto')) };
    const wallZ = cz + d / 2, roofY = h + 0.08;
    fadeBuildings.push(building);
    const firstDetail = plainGeos.length;
    // parapeito e detalhes do telhado
    modeled(() => addPlain(w + 0.3, 0.5, d + 0.3, cx, h + 0.25, cz, 0x3a3836), () => {
      // laje de manta asfáltica rebaixada, com mureta em volta
      const rim = darkerHex(color);
      detailBox(w, 0.12, d, cx, h + 0.02, cz, 0x55524d);
      for (const s of [-1, 1]) {
        detailBox(w + 0.3, 0.66, 0.3, cx, h + 0.31, cz + s * d / 2, rim); detailBox(0.3, 0.66, d - 0.3, cx + s * w / 2, h + 0.31, cz, rim);
        detailBox(w + 0.44, 0.08, 0.44, cx, h + 0.68, cz + s * d / 2, 0x8a857b); detailBox(0.44, 0.08, d - 0.44, cx + s * w / 2, h + 0.68, cz, 0x8a857b);
      }
    });
    // Acabamentos de fachada e cobertura: marquises, sacadas e equipamentos
    // dão escala urbana sem alterar colisão, saque ou navegação.
    const concrete = darkerHex(color);
    if (w > 5 && h > 3) modeled(() => {
      addPlain(w * 0.36, 0.16, 0.72, cx, 2.55, cz + d / 2 + 0.28, pick([0x55453a, 0x414345, 0x69533a], r), { jitter: 0.08 });
      addPlain(w * 0.38, 0.08, 0.08, cx, 2.42, cz + d / 2 + 0.61, 0x353331, { jitter: 0.04 });
    }, () => {});
    if (w > 7 && h > 7 && r() < 0.58) modeled(() => {
      const floors = Math.max(1, Math.floor(h / 4.2));
      const floor = randi(1, floors, r);
      const bx = cx + rand(-w * 0.22, w * 0.22, r);
      const by = floor * 3.6;
      const bz = cz + d / 2 + 0.19;
      addPlain(w * 0.22, 0.12, 0.48, bx, by, bz, concrete, { jitter: 0.05 });
      addPlain(w * 0.22, 0.07, 0.08, bx, by + 0.48, bz + 0.23, 0x3a3936, { jitter: 0.04 });
      for (const dx of [-w * 0.105, w * 0.105]) addPlain(0.07, 0.48, 0.07, bx + dx, by + 0.24, bz + 0.23, 0x494743, { jitter: 0.05 });
      return { bx, by };
    }, ({ bx, by }) => prop('sacada', bx, by, wallZ, { scale: [w * 0.24 / 3, 1, 1], into: building.props }));
    if (w > 6 && h > 4) {
      const units = Math.min(3, Math.floor(w / 5));
      for (let i = 0; i < units; i++) {
        if (r() < 0.48) continue;
        const ux = cx + (i - (units - 1) / 2) * Math.min(2.8, w * 0.25);
        const uy = rand(2.2, Math.min(h - 1, 6.5), r);
        modeled(() => {
        const face = new THREE.BoxGeometry(0.82, 0.46, 0.28);
        addPlain(0, 0, 0, ux, uy, cz + d / 2 + 0.17, 0x77736a, { geo: face, jitter: 0.06 });
        addPlain(0.58, 0.05, 0.035, ux, uy - 0.13, cz + d / 2 + 0.325, 0x3c4142, { jitter: 0.03 });
        for (let fin = -2; fin <= 2; fin++) addPlain(0.025, 0.24, 0.025, ux + fin * 0.105, uy, cz + d / 2 + 0.325, 0x393b3a, { jitter: 0.03 });
        }, () => prop('ar_condicionado', ux, uy, wallZ, { into: building.props }));
      }
    }
    if (w > 7 && d > 6 && r() < 0.62) modeled(() => {
      const tx = cx + rand(-w * 0.3, w * 0.3, r), tz = cz + rand(-d * 0.28, d * 0.28, r);
      const tank = new THREE.CylinderGeometry(0.48, 0.52, 1.4, 12, 1);
      addPlain(0, 0, 0, tx, h + 1.0, tz, 0x565a58, { geo: tank, jitter: 0.08 });
      addPlain(1.08, 0.09, 1.08, tx, h + 1.72, tz, 0x353a39, { jitter: 0.04 });
      addPlain(0, 0, 0, tx + 0.64, h + 0.55, tz, 0x454745, { geo: new THREE.CylinderGeometry(0.045, 0.045, 0.9, 7), jitter: 0.04 });
      return { tx, tz };
    }, ({ tx, tz }) => prop('chamine', tx, roofY, tz, { into: building.props }));
    if (w > 6 && r() < 0.7) modeled(() => {
      const ex = cx + rand(-w / 4, w / 4, r), ez = cz + rand(-d / 4, d / 4, r);
      addPlain(2, 1.2, 1.6, ex, h + 0.6, ez, 0x707070);
      return { ex, ez };
    }, ({ ex, ez }) => prop('exaustor', ex, roofY, ez, { rotY: look() < 0.5 ? 0 : Math.PI, into: building.props }));
    if (h > 8 && r() < 0.48) modeled(() => {
      const tx = cx + rand(-w * 0.28, w * 0.28, r), tz = cz + rand(-d * 0.28, d * 0.28, r);
      addPlain(0, 0, 0, tx, h + 1.15, tz, 0x696a65, { geo: new THREE.CylinderGeometry(0.62, 0.68, 1.1, 14) });
      for (const [ox, oz] of [[-0.42, -0.42], [0.42, -0.42], [-0.42, 0.42], [0.42, 0.42]]) addPlain(0, 0, 0, tx + ox, h + 0.55, tz + oz, 0x4c4c48, { geo: new THREE.CylinderGeometry(0.035, 0.035, 0.65, 6) });
      addPlain(0, 0, 0, tx, h + 1.72, tz, 0x85847b, { geo: new THREE.CylinderGeometry(0.68, 0.68, 0.08, 14) });
      return { tx, tz };
    }, ({ tx, tz }) => prop('caixa_dagua', tx, roofY, tz, { rotY: look() * 6.3, into: building.props }));
    if (h > 10 && r() < 0.3) {
      const px = cx + w / 2 + 0.04, pz = cz + rand(-d * 0.3, d * 0.3, r);
      addPlain(0, 0, 0, px, h * 0.45, pz, 0x454641, { geo: new THREE.CylinderGeometry(0.045, 0.045, h * 0.82, 7) });
    }
    // Mantém a cobertura e todos os acessórios no mesmo grupo de oclusão.
    building.parts = plainGeos.splice(firstDetail);
    if (collide) addCollider(cx - w / 2, cz - d / 2, cx + w / 2, cz + d / 2, h);
    return building;
  }
  function addContainer(type, x, z, rot = 0) { containerSpecs.push({ type, x, z, rot }); }
  function wallRun(x1, z1, x2, z2, h, thick, color, gaps = [], jag = true) {
    // parede reta (horizontal ou vertical) com aberturas [t0,t1] ao longo do comprimento
    const horiz = Math.abs(z2 - z1) < 0.01;
    const len = horiz ? x2 - x1 : z2 - z1;
    const segs = [];
    let t = 0;
    const sorted = [...gaps].sort((a, b) => a[0] - b[0]);
    for (const [g0, g1] of sorted) { if (g0 > t) segs.push([t, g0]); t = Math.max(t, g1); }
    if (t < len) segs.push([t, len]);
    for (const [s0, s1] of segs) {
      const L = s1 - s0;
      if (L < 0.2) continue;
      // visual em pedaços com alturas irregulares
      const pieces = jag ? Math.max(1, Math.round(L / 2)) : 1;
      for (let i = 0; i < pieces; i++) {
        const a = s0 + (L * i) / pieces, b = s0 + (L * (i + 1)) / pieces;
        const ph = jag ? h * rand(0.55, 1, r) : h;
        const m = (a + b) / 2;
        if (horiz) addPlain(b - a, ph, thick, x1 + m, ph / 2, z1, color, { jitter: 0.1 });
        else addPlain(thick, ph, b - a, x1, ph / 2, z1 + m, color, { jitter: 0.1 });
        if (horiz) addCollider(x1+a,z1-thick/2,x1+b,z1+thick/2,ph);
        else addCollider(x1-thick/2,z1+a,x1+thick/2,z1+b,ph);
      }
    }
  }
  function rubble(cx, cz, n, spread, color = 0x5a5650) {
    for (let i = 0; i < n; i++) {
      modeled(() => {
      const s = rand(0.3, 1.1, r);
      // pedras irregulares (esfera de baixa resolução deformada) misturadas com blocos de concreto
      if (r() < 0.6) {
        const g = new THREE.SphereGeometry(0.5, 7, 5);
        const pa = g.attributes.position;
        for (let k = 0; k < pa.count; k++) { const f = 0.75 + r() * 0.5; pa.setXYZ(k, pa.getX(k) * f, pa.getY(k) * f, pa.getZ(k) * f); }
        g.computeVertexNormals();
        g.scale(s, s * rand(0.4, 0.8, r), s * rand(0.8, 1.3, r));
        const x = cx + rand(-spread, spread, r), z = cz + rand(-spread, spread, r);
        addPlain(0, 0, 0, x, s * 0.15, z, color, { geo: g, rotY: rand(0, 3, r), jitter: 0.3 });
        return { x, z, s };
      }
      const sh = s * rand(0.3, 0.6, r), x = cx + rand(-spread, spread, r), z = cz + rand(-spread, spread, r);
      addPlain(s, sh, s * 0.6, x, s * 0.15, z, color, { rotY: rand(0, 3, r), rotZ: rand(-0.3, 0.3, r), jitter: 0.3 });
      return { x, z, s };
      }, ({ x, z, s }) => prop(look() < 0.5 ? 'entulho_a' : 'entulho_b', x, s * 0.1, z, { rotY: look() * 6.3, rotX: (look() - 0.5) * 0.7, scale: [s * 1.05, s * 0.85, s], tint: new THREE.Color(color).multiplyScalar(1.7) }));
    }
  }
  function car(x, z, rotY, lootable) {
    if (lootable) { addContainer('carro', x, z, rotY); return; }
    // carcaça queimada (só cenário + colisão)
    // Seis sorteios de cor da carcaça antiga (carroceria, cabine e quatro rodas):
    // a mesma semente do co-op precisa gerar o mesmo saque e as mesmas ruas.
    for (let i=0;i<6;i++) r();
    street("sucata","carro_queimado",x,z,rotY + (scenery.ready && look() < 0.5 ? Math.PI : 0));
    const along = Math.abs(Math.sin(rotY)) > 0.7;
    const hw = along ? 2.1 : 1, hd = along ? 1 : 2.1;
    addCollider(x - hw, z - hd, x + hw, z + hd, 1.4);
  }
  function tree(x, z) {
    modeled(() => {
    const h = rand(2.5, 4.2, r);
    addPlain(0.42, h, 0.42, x, h / 2, z, 0x3a2e22);
    for (let i = 0; i < 3; i++) {
      const bl = rand(1, 1.8, r);
      addPlain(0.16, bl, 0.16, x, h * rand(0.6, 0.95, r), z, 0x3a2e22, { rotZ: rand(-1, 1, r), rotY: rand(0, 6, r) });
    }
    // Sparse, uneven crowns leave the ground visible under the branches.
    for (let i=0;i<5;i++) {
      const a=i*2.4, spread=i===4?0:1.04;
      const crown=new THREE.IcosahedronGeometry(1,0);
      const geo=mergeVertices(crown);
      crown.dispose();
      geo.scale(1.26,.78+detail()*.48,1.24);
      detailBox(0,0,0,x+spread*Math.cos(a),h+(i===4 ? .58:-.42)+detail()*.45,
        z+spread*Math.sin(a),[0x485433,0x626638,0x495730,0x394931,0x758046][i],{geo,rotY:a});
    }
    addCollider(x - 0.35, z - 0.35, x + 0.35, z + 0.35, h);
    return h;
    }, (h) => { const k = 0.85 + look() * 0.35; prop(look() < 0.5 ? 'arvore_a' : 'arvore_b', x, 0, z, { rotY: look() * 6.3, scale: [k, h / 3.5, k], tint: { leaf: [0x7d8a45, 0x8f8a48, 0x66793f, 0x9a7f42][(look() * 4) | 0] } }); });
  }
  function fireBarrel(x, z) {
    modeled(() => addPlain(0.74, 1, 0.74, x, 0.5, z, 0x5a3a22), () => prop('barril', x, 0, z, { rotY: look() * 6.3 }));
    addCollider(x - 0.45, z - 0.45, x + 0.45, z + 0.45, 1);
    fireSpots.push({ x, z, y: 1.1 });
  }
  function sandbags(x1, z1, x2, z2) {
    const horiz = Math.abs(z2 - z1) < 0.01;
    const len = horiz ? x2 - x1 : z2 - z1;
    modeled(() => {
      if (horiz) addPlain(len, 1, 0.8, x1 + len / 2, 0.5, z1, 0x8a7a5a, { collide: true, jitter: 0.1 });
      else addPlain(0.8, 1, len, x1, 0.5, z1 + len / 2, 0x8a7a5a, { collide: true, jitter: 0.1 });
    }, () => {
      const n = Math.max(1, Math.round(len / 2)), step = len / n;
      for (let i = 0; i < n; i++) prop('sacos', horiz ? x1 + (i + 0.5) * step : x1, 0, horiz ? z1 : z1 + (i + 0.5) * step, { rotY: (horiz ? 0 : Math.PI / 2) + (look() < 0.5 ? Math.PI : 0), scale: [step / 2, 1, 1] });
    });
  }
  function tent(x, z, w, d, color) {
    modeled(() => {
    const g = new THREE.ConeGeometry(0.7071, 1, 4);
    g.rotateY(Math.PI / 4);
    g.scale(w, 2.4, d);
    colorize(g, color, 0.1, r);
    g.translate(x, 1.2, z);
    plainGeos.push(g);
    }, () => prop('barraca', x, 0, z, { rotY: look() < 0.6 ? 0 : Math.PI, scale: [w / 4.4, 1, d / 3.6], tint: new THREE.Color(color).multiplyScalar(1.5) }));
    addCollider(x - w / 2, z - d / 2, x + w / 2, z + d / 2, 2.4);
  }

  // ----- tipos de quarteirão -----
  const B = BLOCK;
  const builders = {
    buildings(x0, z0) {
      const split = r() < 0.5 ? [2, 2] : r() < 0.5 ? [1, 2] : [2, 1];
      const lw = B / split[0], ld = B / split[1];
      for (let i = 0; i < split[0]; i++) for (let j = 0; j < split[1]; j++) {
        const cx = x0 + lw * (i + 0.5), cz = z0 + ld * (j + 0.5);
        const m = 1.6, w = lw - m * 2, d = ld - m * 2;
        if (r() < 0.14) {
          // prédio desabado — escombros e saque
          addPlain(w * 0.9, rand(1.5, 3, r), d * 0.9, cx, 0.8, cz, pick(col.building, r), { collide: true });
          rubble(cx, cz, 10, Math.min(w, d) / 2 + 1);
          addContainer(pick(['caixa', 'armario', 'caixa'], r), cx + w / 2 + 0.2, cz - d / 2 + 1);
          continue;
        }
        const h = theme === 'city' ? rand(7, 24, r) : rand(5, 10, r);
        const building = addBuilding(cx, cz, w, d, h, pick(col.building, r));
        const shop = plainGeos.length, signs = glowGeos.length;
        // fachada de loja no térreo voltada para a rua
        if (r() < 0.75) {
          const sgn = cz < z0 + B / 2 ? -1 : 1, fz = cz + sgn * (d / 2 + 0.04);
          const sw = w * 0.82, awc = pick([0x8a1e1e, 0x1e4a8a, 0x2a6a3a, 0xa86a1a, 0x5a2a6a], r);
          modeled(() => {
          addPlain(sw, 2.3, 0.08, cx, 1.15, fz, 0x0e1216, { jitter: 0 }); // vitrine escura
          for (let q = -2; q <= 2; q++) addPlain(0.1, 2.3, 0.12, cx + (q * sw) / 4.6, 1.15, fz + sgn * 0.02, 0x3a3a3a, { jitter: 0 }); // caixilhos
          for(const s of [-1,1]) {
            detailBox(sw*.32,.19,.085,cx+s*sw*.275,1.38,fz+sgn*.117,0x846349,{rotZ:s*.2});
            detailBox(sw*.3,.16,.09,cx+s*sw*.27,1.05,fz+sgn*.12,0x59463a,{rotZ:-s*.2});
            detailBox(.07,2.32,.1,cx+s*.7,1.16,fz+sgn*.11,0x878173);
          }
          detailBox(.06,.44,.13,cx+.53,1.12,fz+sgn*.14,0xbeb8a7);
          for(let k=0;k<12;k++)detailBox(sw/12,.16,.1,cx-sw/2+(k+.5)*sw/12,2.53,fz+sgn*1.01,k%2?awc:0xbfb194);
          addPlain(sw, 0.08, 1.1, cx, 2.75, fz + sgn * 0.5, awc, { rotX: sgn * 0.28, jitter: 0.1 }); // toldo
          }, () => {
            const n = Math.max(1, Math.round(sw / 3)), step = sw / n, rotY = sgn > 0 ? 0 : Math.PI;
            for (let k = 0; k < n; k++) {
              const x = cx - sw / 2 + (k + 0.5) * step, o = { rotY, scale: [step / 3, 1, 1], into: building.props };
              prop(k === n >> 1 ? 'loja_porta' : 'loja', x, 0, cz + sgn * d / 2, o);
              prop('toldo', x, 3.02, cz + sgn * (d / 2 + 0.03), { ...o, tint: new THREE.Color(awc).multiplyScalar(1.6) });
            }
          });
          addPlain(sw * 0.6, 0.55, 0.06, cx, 3.35, fz + sgn * 0.03, pick([0xd8c8a0, 0x2a2a2a, 0xa82a2a], r), { glow: r() < 0.15, jitter: 0.05 }); // letreiro
        }
        building.parts.push(...plainGeos.splice(shop), ...glowGeos.splice(signs));
        if (r() < 0.55) addContainer('lixeira', cx + rand(-w / 3, w / 3, r), cz + d / 2 + 0.75);
        if (r() < 0.35) addContainer('caixa', cx - w / 2 - 0.65, cz + rand(-d / 3, d / 3, r));
      }
    },
    ruin(x0, z0) {
      const cx = x0 + B / 2, cz = z0 + B / 2, s = 19, hs = s / 2;
      const h = rand(2.2, 3.1, r), t = 0.5;
      const wallCol = pick(col.building, r);
      addPlain(s, 0.06, s, cx, 0.03, cz, 0x4a4640, { jitter: 0.1 });
      const gp = () => { const a = rand(2, s - 6, r); return [a, a + 3.6]; };
      const doors = [r() < 0.8 ? [gp()] : [], r() < 0.8 ? [gp()] : [], [gp()], [gp()]];
      wallRun(cx - hs, cz - hs, cx + hs, cz - hs, h, t, wallCol, doors[0]);
      wallRun(cx - hs, cz + hs, cx + hs, cz + hs, h, t, wallCol, doors[1]);
      wallRun(cx - hs, cz - hs, cx - hs, cz + hs, h, t, wallCol, doors[2]);
      wallRun(cx + hs, cz - hs, cx + hs, cz + hs, h, t, wallCol, doors[3]);
      // parede interna
      if (r() < 0.8) {
        const L = rand(6, 10, r);
        if (r() < 0.5) { const iz = cz + rand(-3, 3, r); wallRun(cx - hs + 0.25, iz, cx - hs + 0.25 + L, iz, h * 0.9, t, wallCol, [], true); }
        else { const ix = cx + rand(-3, 3, r); wallRun(ix, cz - hs + 0.25, ix, cz - hs + 0.25 + L, h * 0.9, t, wallCol, [], true); }
      }
      rubble(cx, cz, 8, hs - 2);
      const n = randi(3, 5, r);
      const types = theme === 'military' ? { caixa: 2, armario: 2, militar: 2, cofre: 0.6 } : { caixa: 3, armario: 2, cofre: 0.7, militar: 0.4 };
      for (let i = 0; i < n; i++) {
        const ang = (i / n) * Math.PI * 2 + rand(0, 0.5, r);
        addContainer(weighted(types, r), cx + Math.cos(ang) * (hs - 1.6), cz + Math.sin(ang) * (hs - 1.6));
      }
      if (r() < 0.5) fireBarrel(cx + rand(-3, 3, r), cz + rand(-3, 3, r));
    },
    lot(x0, z0) {
      for (let row = 0; row < 2; row++) {
        const z = z0 + 6 + row * 13;
        for (let k = 0; k < 6; k++) {
          if (r() < 0.35) continue;
          const x = x0 + 2.5 + k * 3.6;
          car(x, z, rand(-0.12, 0.12, r), r() < 0.6);
        }
      }
      for (let k = 0; k < 2; k++) lampSpots.push({ x: x0 + 4 + k * 18, z: z0 + B / 2 });
      if (r() < 0.6) addContainer('lixeira', x0 + B - 2, z0 + B / 2);
    },
    park(x0, z0) {
      const cx = x0 + B / 2, cz = z0 + B / 2;
      modeled(() => addPlain(0, 0, 0, cx, 0.4, cz, 0x7a7670, { geo: new THREE.CylinderGeometry(2.2, 2.4, 0.8, 16) }), () => prop('fonte', cx, 0, cz));
      addCollider(cx - 2.2, cz - 2.2, cx + 2.2, cz + 2.2, 0.8);
      const n = randi(5, 9, r);
      for (let i = 0; i < n; i++) {
        const x = x0 + rand(2, B - 2, r), z = z0 + rand(2, B - 2, r);
        if (Math.hypot(x - cx, z - cz) < 4.5) continue;
        tree(x, z);
      }
      for (let i = 0; i < 3; i++) modeled(() => {
        const x = x0 + rand(3, B - 3, r), z = z0 + rand(3, B - 3, r);
        addPlain(2, 0.5, 0.6, x, 0.25, z, 0x5a4030, { collide: true });
        return { x, z };
      }, ({ x, z }) => prop('tronco', x, 0, z, { rotY: look() < 0.5 ? 0 : Math.PI }));
      addContainer('caixa', x0 + rand(3, B - 3, r), z0 + rand(3, B - 3, r));
    },
    gas(x0, z0) {
      const cx = x0 + B / 2, cz = z0 + B / 2 - 3;
      const canopy = plainGeos.length;
      addPlain(13, 0.4, 8, cx, 4.6, cz, 0xb8b0a0);
      addPlain(13.2, 0.5, 8.2, cx, 4.2, cz, 0xa02020, { jitter: 0.05 });
      for (const [dx, dz] of [[-5.5, -3], [5.5, -3], [-5.5, 3], [5.5, 3]]) addPlain(0.5, 4.2, 0.5, cx + dx, 2.1, cz + dz, 0xaaaaaa, { collide: true });
      plainBuilding(canopy);
      for (let i=-1;i<=1;i++) {
        const px=cx+i*3.5;
        r(); // existing colour variation
        street("bomba","bomba",px,cz);
        addCollider(px-.4,cz-.25,px+.4,cz+.25,1.5);
      }
      addBuilding(cx, z0 + B - 4, 10, 5, 3.6, pick(col.building, r));
      addContainer('armario', cx - 3, z0 + B - 7.2);
      addContainer('caixa', cx + 3.5, z0 + B - 7.2);
      if (r() < 0.5) car(cx + 4, cz + 0.5, Math.PI / 2, true);
    },
    houses(x0, z0) {
      for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
        const lx = x0 + i * 13, lz = z0 + j * 13;
        const cx = lx + 6.5, cz = lz + 5.8;
        const w = rand(6.2, 7.1, r), d = rand(5.5, 6.5, r);
        const burnt = r() < 0.3;
        const wall = burnt ? 0x52453e : pick(col.building,r), front = j === 0 ? -1 : 1;
        const home={x:cx,z:cz,w,d,front,burnt,color:wall,variant:homes.length};
        homes.push(home);
        const panels=[];
        const cutaway=draw=>{
          const first=plainGeos.length;
          draw();
          panels.push(...plainGeos.splice(first));
        };
        const cover=cottage({...home,box:detailBox,collider:addCollider,roof,cutaway});
        fadeBuildings.push({plain:true,geometry:mergeParts(panels),facade:home});
        addContainer(burnt?'caixa':'armario',cx-w/2+1,cz+front*(d/2-.91),front>0?Math.PI:0);
        // cerca baixa
        const fz = front < 0 ? lz + 0.4 : lz + 12.6;
        const auto=r()<.5, left=r()<.5;
        const parking=cx+(left?-4.7:4.7);
        const ends=auto?(left?[[3.72,5],[8,12.6]]:[[.4,5],[8,9.28]]):[[.4,5],[8,12.6]];
        for(const [a,b] of ends) {
          const wood=burnt?0x4e4740:0x91866b;
          addCollider(lx+a,fz-.065,lx+b,fz+.065,.9);
          for(const y of [.28,.68])detailBox(b-a,.09,.09,lx+(a+b)/2,y,fz,0x554934);
          const n=Math.ceil((b-a)/.29);
          for(let k=0;k<n;k++) {
            const h=.8+detail()*.2;
            detailBox(.206,h,.055,lx+a+(k+.5)*(b-a)/n,h/2,fz+front*.065,k%4?wood:darkerHex(wood));
          }
        }
        if(auto){
          home.drive=parking;
          addContainer('carro',parking,cz+front*3.17,front>0?0:Math.PI);
        } else addContainer('lixeira',parking,cz+front*3.64,0);
        if (r() < 0.6) addContainer(burnt ? 'cofre' : 'caixa', cx + rand(-w / 2, w / 2, r), cz - front * (d / 2 + 1.2));
        if (burnt && r() < 0.5) fireSpots.push({ x: cx, z: cz, y: 3.19+Math.tan(.39)*(d/2+.21),cover });
      }
    },
    containers(x0, z0) {
      const colors = [0xa83222, 0x2a5aa8, 0xd8822a, 0x3a7a3a, 0xc8c8c0, 0x6a2a6a];
      for (let row = 0; row < 2; row++) for (let k = 0; k < 3; k++) {
        if (r() < 0.15) continue;
        const cx = x0 + 4.5 + k * 8.5, cz = z0 + 5.5 + row * 14;
        const stack = randi(1, 3, r);
        for (let s = 0; s < stack; s++) {
          const color = pick(colors, r), y = 1.3 + s * 2.6, z = cz + (s % 2) * 0.1;
          modeled(() => {
          addPlain(6, 2.6, 2.5, cx, y, z, color, { jitter: 0.08 });
          const steel = darkerHex(color);
          for (const side of [-1,1]) {
            addPlain(6.05,0.12,0.08,cx,y-1.2,z+side*1.28,steel);
            addPlain(6.05,0.12,0.08,cx,y+1.2,z+side*1.28,steel);
            const ribs = lowPower ? 5 : 9;
            for(let rib=0;rib<ribs;rib++) addPlain(0.07,2.22,0.08,cx-2.6+rib*5.2/(ribs-1),y,z+side*1.28,steel,{jitter:0.03});
          }
          // Portas duplas, dobradiças e travas no extremo do contêiner.
          for(const door of [-1,1]) {
            addPlain(0.07,2.22,1.08,cx+3.045,y,z+door*0.59,steel,{jitter:0});
            addPlain(0.09,2.1,0.045,cx+3.09,y,z+door*0.72,0xa6a293,{jitter:0});
            addPlain(0.12,0.09,0.28,cx+3.14,y-0.25,z+door*0.72,0x777567,{jitter:0});
          }
          }, () => prop('conteiner', cx, y - 1.3, z, { rotY: look() < 0.7 ? 0 : Math.PI, tint: steelTint(color) }));
        }
        addCollider(cx - 3, cz - 1.3, cx + 3, cz + 1.3, stack * 2.6);
        if (r() < 0.4) modeled(() => {
          const c = pick(colors, r);
          addPlain(6, 2.6, 2.5, cx, 1.3, cz + 3.2, c, { collide: true });
          return c;
        }, (c) => prop('conteiner', cx, 0, cz + 3.2, { rotY: Math.PI, tint: steelTint(c) }));
      }
      const n = randi(2, 4, r);
      for (let i = 0; i < n; i++) addContainer(weighted({ caixa: 3, militar: 1.2, armario: 1 }, r), x0 + rand(2, B - 2, r), z0 + B / 2 + rand(-1.5, 1.5, r));
    },
    warehouse(x0, z0) {
      const cx = x0 + B / 2, cz = z0 + B / 2 - 2;
      const warehouse = addBuilding(cx, cz, 22, 13, rand(6, 9, r), pick(col.building, r), true, { face: 'galpao' });
      const doors = plainGeos.length;
      modeled(() => {
      addPlain(6, 4.5, 0.1, cx, 2.25, cz + 6.56, 0x1a1a1a, { jitter: 0 });
      for(let slat=0;slat<10;slat++) addPlain(5.7,0.035,0.045,cx,0.25+slat*0.42,cz+6.64,0x555e60,{jitter:0});
      }, () => prop('portao', cx, 0, cz + 6.5, { into: warehouse.props }));
      for(const side of [-1,1]) {
        modeled(() => addPlain(0.28,4.9,0.3,cx+side*3.16,2.45,cz+6.65,0xb3a88c), () => {});
        addPlain(4.2,0.35,0.8,cx+side*7.6,0.175,cz+6.7,0x777269,{collide:true});
        for(let post=0;post<2;post++)addPlain(0.16,0.95,0.16,cx+side*(6.4+post*2.2),0.65,cz+7.03,0xd1ac47,{collide:true});
      }
      // Wheel chocks and warning stripes at the loading door.
      for(const side of scenery.ready ? [] : [-1,1]){
        for(let j=0;j<5;j++)detailBox(.3,.22,.05,cx+side*3.16,.47+j*.51,cz+6.83,0xd8ac46,{rotZ:side*.25});
        detailBox(1.66,.15,.88,cx+side*2.55,4.79,cz+6.92,0x46504d);
        detailBox(1.29,.08,.2,cx+side*2.55,4.67,cz+7.16,0xcfc298);
      }
      warehouse.parts.push(...plainGeos.splice(doors));
      for (let i = 0; i < 4; i++) addContainer(r() < 0.7 ? 'caixa' : 'militar', x0 + 3 + i * 6.5, z0 + B - 2.2);
    },
    bunker(x0, z0) {
      const cx = x0 + B / 2, cz = z0 + B / 2;
      const bunker = plainGeos.length;
      addPlain(10, 3, 8, cx, 1.5, cz, 0x7a7a70, { collide: true });
      addPlain(8, 0.3, 0.1, cx, 2.2, cz + 4.02, 0x101010, { jitter: 0 });
      addPlain(10.6,0.4,8.6,cx,3.1,cz,0x5b6258);
      for(const side of [-1,1]) {
        addPlain(0.5,2.8,8.3,cx+side*4.8,1.4,cz,0x656f60);
        for(let vent=0;vent<4;vent++)addPlain(0.06,0.12,0.7,cx+side*5.07,1.2+vent*0.22,cz-1.6,0x252c28,{jitter:0});
      }
      addPlain(0.1,4.6,0.1,cx+2.8,5.6,cz-2.5,0x505956);
      addPlain(2.2,0.08,0.08,cx+2.8,7.3,cz-2.5,0x858a7f);
      // Hinged steel hatch and blast shutters, distinct from a walkable opening.
      detailBox(1.5,2.08,.12,cx,1.04,cz+4.06,0x383f3d);
      for(const s of [-1,1]) {
        detailBox(.06,1.98,.11,cx+s*.65,1.02,cz+4.14,0x77796d);
        for(let j=0;j<5;j++)detailBox(.07,.33,.1,cx+s*(1.1+j*.64),2.2,cz+4.1,0x5d6556);
      }
      for(let j=0;j<4;j++)detailBox(.77,.055,.11,cx,1.69-j*.11,cz+4.15,0x171b19);
      detailBox(.3,.06,.13,cx+.34,.96,cz+4.18,0xbc9d4f);
      plainBuilding(bunker);
      sandbags(x0 + 2, z0 + 3, x0 + 10, z0 + 3);
      sandbags(x0 + B - 2, z0 + 14, x0 + B - 2, z0 + B - 2);
      sandbags(x0 + 3, z0 + B - 3, x0 + 11, z0 + B - 3);
      for (let i = 0; i < 3; i++) addContainer(r() < 0.75 ? 'militar' : 'armario', cx - 4 + i * 4, cz + 5.6);
      // torre de vigia
      const tx = x0 + 3.5, tz = z0 + B - 6;
      modeled(() => {
      for (const [dx, dz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) addPlain(0.25, 5, 0.25, tx + dx, 2.5, tz + dz, 0x4a3a2a, { collide: true });
      addPlain(3, 0.25, 3, tx, 5, tz, 0x5a4a3a);
      addPlain(3.2, 0.2, 3.2, tx, 6.8, tz, 0x3a4a2a);
      }, () => prop('torre', tx, 0, tz, { rotY: Math.PI / 2 }));
    },
    tents(x0, z0) {
      const n = randi(3, 4, r);
      for (let i = 0; i < n; i++) {
        const x = x0 + 5 + (i % 2) * 14 + rand(-1, 1, r), z = z0 + 6 + Math.floor(i / 2) * 13 + rand(-1, 1, r);
        tent(x, z, 4.5, 3.5, pick([0x4b5a2a, 0x5a5a3a, 0x3a4a2a], r));
        addContainer(r() < 0.6 ? 'militar' : 'caixa', x + 3, z);
      }
      if (r() < 0.6) car(x0 + B / 2, z0 + B / 2, Math.PI / 2, true);
      fireBarrel(x0 + B / 2 + 3, z0 + B / 2 - 3);
    },
  };

  const weightsByTheme = {
    city: { buildings: 5, ruin: 3, lot: 1.4, park: 1, gas: 0.6 },
    suburb: { houses: 6, ruin: 1.6, park: 2, lot: 0.8, gas: 0.8 },
    port: { containers: 5, warehouse: 3, ruin: 1.5, lot: 1.2 },
    military: { bunker: 3, tents: 3, containers: 2, ruin: 1.6, lot: 0.8 },
  };
  const openTypes = { city: ['ruin', 'lot', 'park'], suburb: ['park', 'ruin', 'lot'], port: ['lot', 'ruin'], military: ['tents', 'ruin', 'lot'] }[theme];

  // ----- distribuição dos quarteirões -----
  const blockOrigin = (i, j) => ({ x0: -half + ROAD + i * P, z0: -half + ROAD + j * P });
  const types = [];
  for (let i = 0; i < N; i++) { types[i] = []; for (let j = 0; j < N; j++) types[i][j] = null; }
  types[0][0] = 'safehouse';
  types[N - 1][N - 1] = 'mother';
  // ninhos espalhados (farthest point sampling)
  const nestBlocks = [];
  const taken = [[0, 0], [N - 1, N - 1]];
  for (let k = 0; k < mapDef.nests; k++) {
    let best = null, bestD = -1;
    for (let tries = 0; tries < 60; tries++) {
      const i = randi(0, N - 1, r), j = randi(0, N - 1, r);
      if (types[i][j] || (i <= 1 && j <= 1)) continue;
      let dmin = Infinity;
      for (const [a, b] of taken) dmin = Math.min(dmin, Math.hypot(a - i, b - j));
      dmin += r() * 0.5;
      if (dmin > bestD) { bestD = dmin; best = [i, j]; }
    }
    if (!best) continue;
    types[best[0]][best[1]] = 'nest';
    taken.push(best);
    nestBlocks.push(best);
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) if (!types[i][j]) types[i][j] = weighted(weightsByTheme[theme], r);

  // A residential street within walking distance of the exit.
  if (theme==='suburb' || (theme==='city' && mapDef.survival)) types[1][0]='houses';

  // ----- zona segura (acampamento) -----
  const sb = blockOrigin(0, 0);
  const safe = { x: sb.x0 + B / 2, z: sb.z0 + B / 2, r: 11 };
  {
    // base em blocos com pixel art (muro, torres, portões, barracas, caminhão, suprimentos) — ver base.js
    // a fogueira é montada junto com as chamas (sem colisão — o jogador nasce aqui)
    buildSafeBase({ group, addCollider, cx: safe.x, cz: safe.z, hs: 10.5, rand: r });
  }
  const extraction = { x: safe.x - 4.3, z: safe.z + 3, label: 'Extrair (voltar ao acampamento)', time: 2 };
  fireSpots.push({ x: safe.x, z: safe.z, y: 0.6, camp: true });

  // ----- colmeia mãe -----
  const mb = blockOrigin(N - 1, N - 1);
  const motherPos = { x: mb.x0 + B / 2, z: mb.z0 + B / 2 };
  for (let k = 0; k < 8; k++) {
    const a = (k / 8) * Math.PI * 2 + 0.3, rr = 10.5;
    const x = motherPos.x + Math.cos(a) * rr, z = motherPos.z + Math.sin(a) * rr;
    const h = rand(2.5, 4.5, r);
    const spire = motherSpire(h, r); // pilar de carne/pedra em blocos (nest.js)
    spire.position.set(x, 0, z); spire.rotation.y = -a + Math.PI / 2;
    group.add(spire);
    addCollider(x - 0.6, z - 0.6, x + 0.6, z + 0.6, h);
  }

  // ----- constrói quarteirões -----
  const nests = [];
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    const t = types[i][j];
    const { x0, z0 } = blockOrigin(i, j);
    if (t === 'safehouse' || t === 'mother') continue;
    if (t === 'nest') {
      const ot = pick(openTypes, r);
      // constrói variação aberta mas deixa o centro livre
      if (ot === 'park') builders.park(x0, z0);
      else if (ot === 'lot') builders.lot(x0, z0);
      else if (ot === 'tents') builders.tents(x0, z0);
      else rubble(x0 + B / 2, z0 + B / 2, 14, 10);
      nests.push({ x: x0 + B / 2, z: z0 + B / 2 });
      continue;
    }
    builders[t](x0, z0);
  }

  function barricade(x,z,across){
    r(); // same random consumption as addPlain
    street("bloqueio","jersey",x,z,across?Math.PI/2:0);
    const w=across?.3:1.75,d=across?1.75:.3;
    addCollider(x-w,z-d,x+w,z+d,1);
  }
  // ----- ruas: carros, barricadas, postes -----
  for (let k = 0; k <= N; k++) {
    const rx = -half + k * P;
    for (let j = 0; j < N; j++) {
      const z0 = -half + ROAD + j * P;
      // rua vertical (ao longo de z)
      if (r() < 0.55) car(rx + (r() < 0.5 ? 2 : 6), z0 + rand(4, B - 4, r), rand(-0.25, 0.25, r), r() < 0.45);
      if (r() < 0.18) { const z = z0 + rand(6, B - 6, r); barricade(rx+2.5,z,false); }
      lampSpots.push({ x: rx + 0.6, z: z0 + B / 2 });
      // rua horizontal (ao longo de x)
      const x0 = -half + ROAD + j * P;
      if (r() < 0.55) car(x0 + rand(4, B - 4, r), rx + (r() < 0.5 ? 2 : 6), Math.PI / 2 + rand(-0.25, 0.25, r), r() < 0.45);
      if (r() < 0.18) { const x = x0 + rand(6, B - 6, r); barricade(x,rx+5.5,true); }
      if (r() < 0.3) rubble(x0 + rand(3, B - 3, r), rx + rand(1, 7, r), 4, 1.2);
    }
  }
  for (const l of lampSpots) {
    if (Math.hypot(l.x - safe.x, l.z - safe.z) < 12) continue;
    modeled(() => {
    addPlain(0, 0, 0, l.x, 2.5, l.z, 0x3a3a3a, { geo: new THREE.CylinderGeometry(0.08, 0.12, 5, 6) });
    addPlain(1.2, 0.12, 0.2, l.x + 0.5, 4.95, l.z, 0x3a3a3a);
    const lit = r() < 0.35;
    if (lit) workingLamps.push(l);
    addPlain(0.5, 0.12, 0.3, l.x + 1.0, 4.85, l.z, lit ? 0xffd890 : 0x2a2a2a, { glow: lit });
    }, () => prop('poste', l.x, 0, l.z));
  }

  // ----- detalhes de rua: meio-fio, hidrantes, semáforos, postes de luz, fios, lixo, poças -----
  const free = (x, z, rr) => {
    if (Math.hypot(x - safe.x, z - safe.z) < safe.r + 2) return false;
    for (const c of colliders) if (x + rr > c.minX && x - rr < c.maxX && z + rr > c.minZ && z - rr < c.maxZ) return false;
    return true;
  };
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    const { x0, z0 } = blockOrigin(i, j);
    // meio-fio elevado
    const cc = 0x8e8a82, ch = 0.14, ct = 0.22;
    addPlain(B, ch, ct, x0 + B / 2, ch / 2, z0 + ct / 2, cc, { jitter: 0.05 });
    addPlain(B, ch, ct, x0 + B / 2, ch / 2, z0 + B - ct / 2, cc, { jitter: 0.05 });
    addPlain(ct, ch, B, x0 + ct / 2, ch / 2, z0 + B / 2, cc, { jitter: 0.05 });
    addPlain(ct, ch, B, x0 + B - ct / 2, ch / 2, z0 + B / 2, cc, { jitter: 0.05 });
    const t = types[i][j];
    if (t === 'safehouse' || t === 'mother') continue;
    // pontos ao longo da calçada (0.8 do meio-fio)
    const spots = [];
    for (let u = 3; u < B - 3; u += rand(3.5, 6, r)) {
      spots.push({ x: x0 + u, z: z0 + 0.8, ry: 0 }, { x: x0 + u, z: z0 + B - 0.8, ry: Math.PI });
      spots.push({ x: x0 + 0.8, z: z0 + u, ry: Math.PI / 2 }, { x: x0 + B - 0.8, z: z0 + u, ry: -Math.PI / 2 });
    }
    for (const sp of spots) {
      const roll = r();
      if (!free(sp.x, sp.z, 0.5)) continue;
      if (roll < 0.06) { // hidrante
        modeled(() => {
        const hc = r() < 0.7 ? 0xa82020 : 0xc8a020;
        addPlain(0, 0, 0, sp.x, 0.3, sp.z, hc, { geo: new THREE.CylinderGeometry(0.13, 0.16, 0.6, 10) });
        addPlain(0, 0, 0, sp.x, 0.62, sp.z, hc, { geo: new THREE.SphereGeometry(0.14, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2) });
        addPlain(0, 0, 0, sp.x, 0.38, sp.z, darkerHex(hc), { geo: new THREE.CylinderGeometry(0.05, 0.05, 0.42, 8), rotZ: Math.PI / 2 });
        return hc;
        }, (hc) => prop('hidrante', sp.x, 0, sp.z, { rotY: sp.ry, tint: new THREE.Color(hc).multiplyScalar(1.3) }));
        addCollider(sp.x - 0.2, sp.z - 0.2, sp.x + 0.2, sp.z + 0.2, 0.7);
      } else if (roll < 0.14) { // sacos de lixo
        modeled(() => {
        for (let k = 0; k < randi(2, 4, r); k++) {
          const bg = new THREE.SphereGeometry(0.3, 9, 7), pa = bg.attributes.position;
          for (let q = 0; q < pa.count; q++) { const f = 0.85 + r() * 0.3; pa.setXYZ(q, pa.getX(q) * f, pa.getY(q) * f * 0.8, pa.getZ(q) * f); }
          bg.computeVertexNormals();
          addPlain(0, 0, 0, sp.x + rand(-0.5, 0.5, r), 0.22, sp.z + rand(-0.3, 0.3, r), r() < 0.6 ? 0x161616 : 0x1e2a1a, { geo: bg, jitter: 0.2 });
        }
        }, () => prop('lixo', sp.x, 0, sp.z, { rotY: look() * 6.3, scale: 0.85 + look() * 0.25 }));
      } else if (roll < 0.19 && theme !== 'military') { // banco
        modeled(() => {
        const g1 = new THREE.BoxGeometry(1.6, 0.08, 0.45);
        addPlain(0, 0, 0, sp.x, 0.45, sp.z, 0x5a4030, { geo: g1, rotY: sp.ry });
        addPlain(0, 0, 0, sp.x - Math.sin(sp.ry) * 0.2, 0.75, sp.z - Math.cos(sp.ry) * 0.2, 0x5a4030, { geo: new THREE.BoxGeometry(1.6, 0.4, 0.06), rotY: sp.ry });
        addPlain(0, 0, 0, sp.x, 0.22, sp.z, 0x2a2a2a, { geo: new THREE.BoxGeometry(1.4, 0.44, 0.35), rotY: sp.ry });
        }, () => prop('banco', sp.x, 0, sp.z, { rotY: sp.ry }));
        addCollider(sp.x - 0.8, sp.z - 0.8, sp.x + 0.8, sp.z + 0.8, 0.9);
      } else if (roll < 0.23) { // caixa de jornal / correio
        modeled(() => {
          const c = pick([0x2a4a8a, 0x8a2a2a, 0x3a6a3a], r);
          addPlain(0, 0, 0, sp.x, 0.55, sp.z, c, { geo: new THREE.BoxGeometry(0.5, 1.1, 0.45), rotY: sp.ry });
          return c;
        }, (c) => prop('correio', sp.x, 0, sp.z, { rotY: sp.ry, tint: new THREE.Color(c).multiplyScalar(1.3) }));
        addCollider(sp.x - 0.3, sp.z - 0.3, sp.x + 0.3, sp.z + 0.3, 1.1);
      } else if (roll < 0.27) { // placa de rua
        modeled(() => {
        addPlain(0, 0, 0, sp.x, 1.3, sp.z, 0x6a6a6a, { geo: new THREE.CylinderGeometry(0.04, 0.04, 2.6, 6) });
        addPlain(0, 0, 0, sp.x, 2.45, sp.z, 0x1f5f3a, { geo: new THREE.BoxGeometry(0.9, 0.25, 0.03), rotY: sp.ry + Math.PI / 2 });
        }, () => prop('placa', sp.x, 0, sp.z, { rotY: sp.ry + Math.PI / 2 }));
      }
    }
    // semáforo na esquina (às vezes) com braço sobre a rua
    for (const [cx, cz, ax, az] of [[x0 + 0.6, z0 + 0.6, -1, 0], [x0 + B - 0.6, z0 + B - 0.6, 1, 0]]) {
      if (r() > 0.35 || !free(cx, cz, 0.4)) continue;
      modeled(() => {
      addPlain(0, 0, 0, cx, 2.2, cz, 0x2a2c2e, { geo: new THREE.CylinderGeometry(0.08, 0.1, 4.4, 8) });
      addPlain(0, 0, 0, cx + ax * 1.6, 4.3, cz, 0x2a2c2e, { geo: new THREE.CylinderGeometry(0.05, 0.05, 3.2, 6), rotZ: Math.PI / 2 });
      const hx = cx + ax * 2.9;
      addPlain(0.32, 0.95, 0.3, hx, 3.85, cz, 0x1a1a1a);
      const lit = (r() * 3) | 0;
      [0xff2a1a, 0xffb020, 0x30e060].forEach((lc, q) => addPlain(0.16, 0.16, 0.06, hx, 4.15 - q * 0.29, cz + 0.17, q === lit ? lc : 0x202020, { glow: q === lit, jitter: 0 }));
      }, () => prop('semaforo', cx, 0, cz, { rotY: ax < 0 ? Math.PI : 0 }));
      addCollider(cx - 0.15, cz - 0.15, cx + 0.15, cz + 0.15, 4.4);
    }
  }
  // postes de energia com fios (subúrbio, cidade e porto)
  if (theme !== 'military') {
    for (let k = 1; k < N; k++) {
      const rz = -half + k * P - 0.5; // lado norte da rua horizontal
      let prev = null;
      for (let x = -half + 6; x < half - 4; x += 17) {
        if (!free(x, rz, 0.3) || (k === 1 && x < -half + P)) { prev = null; continue; }
        const h = 6.5;
        modeled(() => {
        addPlain(0, 0, 0, x, h / 2, rz, 0x4a3828, { geo: new THREE.CylinderGeometry(0.11, 0.15, h, 7) });
        addPlain(1.6, 0.1, 0.1, x, h - 0.4, rz, 0x4a3828);
        addPlain(0, 0, 0, x + 0.4, h - 0.9, rz, 0x6a6a5a, { geo: new THREE.CylinderGeometry(0.14, 0.14, 0.5, 8) }); // transformador
        }, () => prop('poste_luz', x, 0, rz, { rotY: Math.PI / 2 }));
        addCollider(x - 0.18, rz - 0.18, x + 0.18, rz + 0.18, h);
        if (prev) {
          for (const off of [-0.7, 0.7]) {
            const pts = [];
            for (let q = 0; q <= 8; q++) { const t2 = q / 8; pts.push(scenery.ready ? new THREE.Vector3(prev + (x - prev) * t2, h - 0.2 - Math.sin(t2 * Math.PI) * 0.9, rz + off) : new THREE.Vector3(prev + (x - prev) * t2 + off, h - 0.35 - Math.sin(t2 * Math.PI) * 0.9, rz)); }
            const wg = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 10, 0.02, 4);
            addPlain(0, 0, 0, 0, 0, 0, 0x111111, { geo: wg, jitter: 0 });
          }
        }
        prev = x;
      }
    }
  }
  // cones de trânsito e pneus velhos nas ruas
  for (let i = 0; i < N * 6; i++) {
    const k = randi(0, N, r), vert = r() < 0.5;
    const a = -half + k * P + rand(1, ROAD - 1, r), t2 = rand(-half + 4, half - 4, r);
    const x = vert ? a : t2, z = vert ? t2 : a;
    if (!free(x, z, 0.4)) continue;
    if (r() < 0.6) {
      modeled(() => {
        const down = r() < 0.25;
        addPlain(0, 0, 0, x, 0.32, z, 0xe8601a, { geo: new THREE.ConeGeometry(0.2, 0.64, 10), rotZ: down ? Math.PI / 2 : 0 });
        addPlain(0.5, 0.05, 0.5, x, 0.025, z, 0x1a1a1a);
        return down;
      }, (down) => prop('cone', x, down ? 0.2 : 0, z, { rotY: look() * 6.3, rotZ: down ? 1.36 : 0 }));
    } else {
      for (let q = 0; q < randi(1, 3, r); q++) modeled(() => addPlain(0, 0, 0, x, 0.12 + q * 0.2, z, 0x151515, { geo: new THREE.TorusGeometry(0.33, 0.12, 8, 14), rotX: Math.PI / 2 }), () => prop('pneu', x + (look() - 0.5) * 0.12, q * 0.21, z + (look() - 0.5) * 0.12, { rotY: look() * 6.3 }));
    }
  }

  // Marcos na periferia dão identidade a cada zona e mantêm as rotas livres.
  const landmarkX = half + 9, landmarkZ = -half * 0.25;
  if (theme === 'port') {
    for (const z of [landmarkZ,landmarkZ+25]) {
      for(const x of [landmarkX,landmarkX+12]) addPlain(0.8,23,0.8,x,11.5,z,0xa78044);
      addPlain(24,0.7,0.8,landmarkX+6,23,z,0xc09b52);
      addPlain(0.08,15,0.08,landmarkX-4,15,z,0x353b3b);
      addPlain(3.8,0.35,0.45,landmarkX-4,7.6,z,0x353b3b);
    }
  } else if(theme === 'military') {
    for(const z of [landmarkZ,landmarkZ+26]) {
      for(const dx of [-2.2,2.2])for(const dz of [-2.2,2.2])addPlain(0.35,11,0.35,landmarkX+dx,5.5,z+dz,0x4d594d);
      addPlain(5.8,2.5,5.8,landmarkX,11.8,z,0x5e6854);
      addPlain(6.4,0.25,6.4,landmarkX,13.2,z,0x343d35);
      addPlain(0.15,7,0.15,landmarkX,17,z,0x515e5e);
    }
  } else if(theme === 'suburb') {
    for(let i=0;i<8;i++){
      const z=-half+12+i*21;
      addPlain(8,4.6,9,landmarkX,2.3,z,0x9b8b73);
      addPlain(0,0,0,landmarkX,5.2,z,0x55413b,{geo:new THREE.ConeGeometry(7.3,2.6,4),rotY:Math.PI/4});
      addPlain(0.8,2.8,0.8,landmarkX+2,6.4,z+1,0x6d5345);
    }
  } else {
    for(let i=0;i<5;i++){
      const z=-half+15+i*30;
      addPlain(12,18+i*3,12,landmarkX+8,(18+i*3)/2,z,0x6e7778);
      addPlain(0.25,6,0.25,landmarkX+8,21+i*3,z,0x474b49);
    }
  }
  // Faixas de travessia e balizadores nos acessos da rua.
  for(let k=1;k<N;k++){
    const a=-half+k*P;
    for(let line=0;line<5;line++){
      addPlain(0.7,0.015,2.8,a+1+line*1.25,0.026,-half+ROAD+2,theme==='military'?0xc6b36c:0xb6b6a7,{jitter:0.03});
    }
  }

  // ----- borda do mapa e skyline externa -----
  const wallH = 3.2;
  addPlain(S + 2, wallH, 1, 0, wallH / 2, -half - 0.5, 0x6a6660, { collide: true });
  addPlain(S + 2, wallH, 1, 0, wallH / 2, half + 0.5, 0x6a6660, { collide: true });
  addPlain(1, wallH, S + 2, -half - 0.5, wallH / 2, 0, 0x6a6660, { collide: true });
  addPlain(1, wallH, S + 2, half + 0.5, wallH / 2, 0, 0x6a6660, { collide: true });
  for (let side = 0; side < 4; side++) {
    for (let t = -half - 20; t < half + 20; t += rand(10, 16, r)) {
      const off = half + rand(6, 14, r);
      const w = rand(8, 14, r), d = rand(8, 14, r);
      const h = theme === 'city' ? rand(10,34,r) : theme === 'suburb' ? rand(4,7,r) : theme === 'port' ? rand(4,9,r) : rand(3,6,r);
      const x = side < 2 ? t : (side === 2 ? -off : off);
      const z = side < 2 ? (side === 0 ? -off : off) : t;
      if (theme === 'city' || theme === 'suburb') addBuilding(x, z, w, d, h, pick(col.building, r), false);
      else {
        addPlain(w,h,d,x,h/2,z,theme==='port'?0x6f7c7d:0x576251);
        addPlain(w+0.5,0.25,d+0.5,x,h+0.13,z,0x373f3c);
        for(let bay=0;bay<3;bay++)addPlain(0.04,h*0.6,d*0.17,x-w/2-0.03,h*0.34,z+(bay-1)*d*0.25,0x343b3b);
      }
    }
  }

  // ----- textura do chão -----
  const potholes = [];
  for (let i = 0; i < N * 7; i++) {
    const k = randi(0, N, r), vert = r() < 0.5;
    const a = -half + k * P + rand(1.2, ROAD - 1.2, r), t2 = rand(-half + 3, half - 3, r);
    potholes.push({ x: vert ? a : t2, z: vert ? t2 : a, r: rand(0.35, 0.9, r), a: rand(0, 3, r), water: r() < 0.6 });
  }
  const groundTex = drawGround();
  function drawGround() {
    const SZ = lowPower ? 2048 : 4096, ppu = SZ / S;
    const c = document.createElement('canvas'); c.width = c.height = SZ;
    const g = c.getContext('2d');
    const X = (x) => (x + half) * ppu;
    g.fillStyle = col.ground; g.fillRect(0, 0, SZ, SZ);
    // ruído do chão
    for (let i = 0; i < 70000; i++) {
      const v = Math.random() < 0.5 ? 0 : 255;
      g.fillStyle = `rgba(${v},${v},${v},${Math.random() * 0.06})`;
      g.fillRect(Math.random() * SZ, Math.random() * SZ, 4, 4);
    }
    // quarteirões especiais
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      const t = types[i][j], { x0, z0 } = blockOrigin(i, j);
      if (t === 'park' || t === 'houses') {
        g.fillStyle = theme === 'suburb' ? '#3e4a2a' : '#3a3f2a';
        g.fillRect(X(x0) + 4, X(z0) + 4, B * ppu - 8, B * ppu - 8);
      } else if (t === 'lot' || t === 'gas') {
        g.fillStyle = col.road; g.fillRect(X(x0), X(z0), B * ppu, B * ppu);
        g.strokeStyle = 'rgba(220,220,200,0.35)'; g.lineWidth = 2;
        for (let k = 0; k < 8; k++) { g.beginPath(); g.moveTo(X(x0 + 0.7 + k * 3.6), X(z0 + 3)); g.lineTo(X(x0 + 0.7 + k * 3.6), X(z0 + 9)); g.stroke(); }
      } else if (t === 'safehouse') {
        g.fillStyle = '#5a4a38'; g.fillRect(X(x0) + 6, X(z0) + 6, B * ppu - 12, B * ppu - 12);
      } else if (t === 'mother' || t === 'nest') {
        // creep em blocos de 0,5 m (pixel), borda irregular em degraus e veias roxas
        const cxu = x0 + B / 2, czu = z0 + B / 2, R = t === 'mother' ? 14 : 8, st = 0.5, px = Math.ceil(st * ppu);
        for (let u = -R; u < R; u += st) for (let v = -R; v < R; v += st) {
          const d = Math.hypot(u + st / 2, v + st / 2) / R + (Math.random() - 0.5) * 0.2;
          if (d >= 1) continue;
          const a = d < 0.55 ? 0.92 : 0.92 * (1 - (d - 0.55) / 0.45), k = Math.random();
          g.fillStyle = k < 0.05 ? `rgba(150,60,200,${a.toFixed(2)})` : `rgba(${52 + ((k * 24) | 0)},${10 + ((k * 8) | 0)},${52 + ((k * 22) | 0)},${a.toFixed(2)})`;
          g.fillRect(X(cxu + u), X(czu + v), px, px);
        }
      }
    }
    const rnd = (a, b) => a + Math.random() * (b - a);
    const L = (u) => u * ppu; // unidades -> pixels
    // ----- calçadas: faixa de concreto com placas, meio-fio e sarjeta -----
    const SW = 1.8;
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      const { x0, z0 } = blockOrigin(i, j);
      const t = types[i][j];
      g.fillStyle = theme === 'suburb' ? '#77736a' : '#6c6862';
      g.fillRect(X(x0), X(z0), L(B), L(SW)); g.fillRect(X(x0), X(z0 + B - SW), L(B), L(SW));
      g.fillRect(X(x0), X(z0), L(SW), L(B)); g.fillRect(X(x0 + B - SW), X(z0), L(SW), L(B));
      // placas de concreto
      g.strokeStyle = 'rgba(30,28,26,0.35)'; g.lineWidth = 1.2;
      for (let u = 0; u <= B; u += 1.2) {
        g.beginPath(); g.moveTo(X(x0 + u), X(z0)); g.lineTo(X(x0 + u), X(z0 + SW)); g.moveTo(X(x0 + u), X(z0 + B - SW)); g.lineTo(X(x0 + u), X(z0 + B)); g.stroke();
        g.beginPath(); g.moveTo(X(x0), X(z0 + u)); g.lineTo(X(x0 + SW), X(z0 + u)); g.moveTo(X(x0 + B - SW), X(z0 + u)); g.lineTo(X(x0 + B), X(z0 + u)); g.stroke();
      }
      // placas quebradas / manchadas
      for (let k = 0; k < 10; k++) {
        const side = (Math.random() * 4) | 0, u = rnd(0, B - 1.2);
        const px = side === 0 ? x0 + u : side === 1 ? x0 + u : side === 2 ? x0 : x0 + B - SW;
        const pz = side === 0 ? z0 : side === 1 ? z0 + B - SW : z0 + u;
        g.fillStyle = Math.random() < 0.5 ? 'rgba(20,18,16,0.25)' : 'rgba(120,115,105,0.25)';
        g.fillRect(X(px), X(pz), L(side < 2 ? 1.2 : SW), L(side < 2 ? SW : 1.2));
      }
      if (t === 'park' || t === 'houses') { // grama invadindo as frestas
        g.fillStyle = 'rgba(60,80,40,0.35)';
        for (let k = 0; k < 40; k++) g.fillRect(X(x0 + rnd(0, B)), X(z0 + rnd(0, SW)), L(rnd(0.1, 0.4)), L(0.08));
      }
    }
    // ----- asfalto -----
    g.fillStyle = col.road;
    for (let k = 0; k <= N; k++) {
      const a = -half + k * P;
      g.fillRect(X(a), 0, L(ROAD), SZ);
      g.fillRect(0, X(a), SZ, L(ROAD));
    }
    // agregado do asfalto (pedrinhas claras/escuras)
    for (let k = 0; k <= N; k++) {
      const a = X(-half + k * P), w = L(ROAD);
      for (let i = 0; i < 9000; i++) {
        const v = Math.random() < 0.5 ? 20 : 120;
        g.fillStyle = `rgba(${v},${v},${v},${0.08 + Math.random() * 0.12})`;
        const t2 = Math.random() * SZ, o2 = a + Math.random() * w, sz = 1 + Math.random() * 1.6;
        g.fillRect(o2, t2, sz, sz); g.fillRect(t2, o2, sz, sz);
      }
    }
    // remendos de asfalto
    for (let i = 0; i < 70; i++) {
      const k = (Math.random() * (N + 1)) | 0, vert = Math.random() < 0.5;
      const a = -half + k * P + rnd(0.5, ROAD - 3), t2 = rnd(-half, half);
      g.fillStyle = Math.random() < 0.5 ? 'rgba(15,15,17,0.35)' : 'rgba(80,80,82,0.25)';
      const w = rnd(1.2, 3), h = rnd(1.5, 5);
      if (vert) g.fillRect(X(a), X(t2), L(w), L(h)); else g.fillRect(X(t2), X(a), L(h), L(w));
    }
    // sinalização horizontal por trecho entre cruzamentos
    const paint = (alpha) => `rgba(235,235,225,${alpha})`;
    for (let k = 0; k <= N; k++) {
      const ra = -half + k * P; // borda da rua
      for (let j = 0; j < N; j++) {
        const s0 = -half + ROAD + j * P, s1 = s0 + B; // trecho
        const fade = 0.45 + Math.random() * 0.35;
        for (const vert of [true, false]) {
          const R0 = (u, v, w, h) => vert ? g.fillRect(X(ra + u), X(v), L(w), L(h)) : g.fillRect(X(v), X(ra + u), L(h), L(w));
          // faixa dupla amarela central
          g.fillStyle = `rgba(215,175,50,${fade})`;
          R0(ROAD / 2 - 0.22, s0 + 3.2, 0.12, B - 6.4); R0(ROAD / 2 + 0.1, s0 + 3.2, 0.12, B - 6.4);
          // bordas brancas
          g.fillStyle = paint(fade * 0.8);
          R0(0.45, s0 + 3.2, 0.1, B - 6.4); R0(ROAD - 0.55, s0 + 3.2, 0.1, B - 6.4);
          // faixas de pedestre (zebra) nas duas pontas + linha de retenção
          g.fillStyle = paint(fade);
          for (let z = 0; z < 7; z++) { R0(0.6 + z * 1.05, s0 + 0.35, 0.55, 2.2); R0(0.6 + z * 1.05, s1 - 2.55, 0.55, 2.2); }
          R0(ROAD / 2, s0 + 2.75, ROAD / 2 - 0.5, 0.25); R0(0.5, s1 - 3.0, ROAD / 2 - 0.5, 0.25);
          // setas de direção
          if (Math.random() < 0.5) {
            g.fillStyle = paint(fade * 0.7);
            const ax = vert ? X(ra + ROAD * 0.75) : X(s0 + B / 2), az = vert ? X(s0 + B / 2) : X(ra + ROAD * 0.25);
            g.save(); g.translate(ax, az); g.rotate(vert ? Math.PI : -Math.PI / 2);
            g.fillRect(-L(0.12), -L(1.2), L(0.24), L(1.6));
            g.beginPath(); g.moveTo(-L(0.45), L(0.35)); g.lineTo(L(0.45), L(0.35)); g.lineTo(0, L(0.95)); g.fill();
            g.restore();
          }
          // bueiros de sarjeta junto ao meio-fio
          g.fillStyle = 'rgba(10,10,10,0.8)';
          for (let d = s0 + 5; d < s1 - 4; d += rnd(8, 12)) {
            R0(0.05, d, 0.35, 1.0); R0(ROAD - 0.4, d + 3, 0.35, 1.0);
          }
        }
      }
    }
    // desgaste da pintura (salpica asfalto por cima)
    g.fillStyle = col.road;
    for (let i = 0; i < 9000; i++) g.fillRect(Math.random() * SZ, Math.random() * SZ, 2 + Math.random() * 3, 2 + Math.random() * 3);
    // tampas de bueiro
    for (let i = 0; i < 40; i++) {
      const k = (Math.random() * (N + 1)) | 0, vert = Math.random() < 0.5;
      const a = -half + k * P + rnd(1.5, ROAD - 1.5), t2 = rnd(-half + 2, half - 2);
      const cx = vert ? X(a) : X(t2), cz = vert ? X(t2) : X(a), rr = L(0.45);
      g.fillStyle = '#1e1e20'; g.beginPath(); g.arc(cx, cz, rr, 0, Math.PI * 2); g.fill();
      g.strokeStyle = '#4a4a4c'; g.lineWidth = 2; g.beginPath(); g.arc(cx, cz, rr * 0.85, 0, Math.PI * 2); g.stroke();
      g.strokeStyle = 'rgba(90,90,92,0.8)'; g.lineWidth = 1.2;
      for (let q = -2; q <= 2; q++) { g.beginPath(); g.moveTo(cx + q * rr * 0.3, cz - rr * 0.7); g.lineTo(cx + q * rr * 0.3, cz + rr * 0.7); g.stroke(); }
    }
    // buracos (alguns com poça d'água em 3D)
    for (const ph of potholes) {
      const cx = X(ph.x), cz = X(ph.z), rr = L(ph.r);
      g.fillStyle = 'rgba(70,68,64,0.9)'; g.beginPath(); g.ellipse(cx, cz, rr * 1.25, rr * 1.0, ph.a, 0, Math.PI * 2); g.fill();
      g.fillStyle = 'rgba(12,12,12,0.95)'; g.beginPath(); g.ellipse(cx, cz, rr, rr * 0.75, ph.a, 0, Math.PI * 2); g.fill();
    }
    // manchas de óleo e marcas de pneu
    for (let i = 0; i < 120; i++) {
      const k = (Math.random() * (N + 1)) | 0, vert = Math.random() < 0.5;
      const a = -half + k * P + rnd(1, ROAD - 1), t2 = rnd(-half, half);
      const cx = vert ? X(a) : X(t2), cz = vert ? X(t2) : X(a);
      const grd = g.createRadialGradient(cx, cz, 0, cx, cz, L(rnd(0.5, 1.4)));
      grd.addColorStop(0, 'rgba(5,5,8,0.55)'); grd.addColorStop(1, 'rgba(5,5,8,0)');
      g.fillStyle = grd; g.beginPath(); g.arc(cx, cz, L(1.4), 0, Math.PI * 2); g.fill();
    }
    g.strokeStyle = 'rgba(8,8,8,0.4)'; g.lineWidth = L(0.18);
    for (let i = 0; i < 25; i++) {
      const k = (Math.random() * (N + 1)) | 0, vert = Math.random() < 0.5;
      const a = -half + k * P + rnd(1.5, ROAD - 2.5), t2 = rnd(-half, half - 10), len = rnd(5, 12), bend = rnd(-1.5, 1.5);
      for (const off of [0, 1.6]) {
        g.beginPath();
        if (vert) { g.moveTo(X(a + off), X(t2)); g.quadraticCurveTo(X(a + off + bend), X(t2 + len / 2), X(a + off + bend * 1.6), X(t2 + len)); }
        else { g.moveTo(X(t2), X(a + off)); g.quadraticCurveTo(X(t2 + len / 2), X(a + off + bend), X(t2 + len), X(a + off + bend * 1.6)); }
        g.stroke();
      }
    }
    // folhas, papéis e lixo espalhado
    for (let i = 0; i < 1600; i++) {
      g.fillStyle = Math.random() < 0.5 ? `rgba(${90 + Math.random() * 60 | 0},${70 + Math.random() * 40 | 0},30,0.55)` : 'rgba(200,195,180,0.45)';
      g.save(); g.translate(Math.random() * SZ, Math.random() * SZ); g.rotate(Math.random() * 3);
      g.fillRect(0, 0, 2 + Math.random() * 5, 2 + Math.random() * 3); g.restore();
    }
    // rachaduras
    g.strokeStyle = 'rgba(10,10,10,0.5)'; g.lineWidth = 1.5;
    for (let i = 0; i < 600; i++) {
      let x = Math.random() * SZ, y = Math.random() * SZ;
      g.beginPath(); g.moveTo(x, y);
      for (let k = 0; k < 5; k++) { x += (Math.random() - 0.5) * 40; y += (Math.random() - 0.5) * 40; g.lineTo(x, y); }
      g.stroke();
    }
    // Marcas de arrasto e pegadas que se apagam no asfalto.
    if (mapDef.survival) {
      const roll = mulberry32(seed ^ 481516);
      for (let i=0;i<N;i++) for (let j=0;j<N;j++) {
        const {x0,z0} = blockOrigin(i,j);
        if (roll() < .25) continue;
        g.save();
        g.translate(X(x0+2+roll()*(B-4)),X(z0-.8));
        g.rotate(-.65+roll()*1.3);
        g.scale(ppu,ppu);
        for (let k=0;k<60;k++) {
          g.fillStyle = k%3 ? '#56171088' : '#35100b99';
          const x = (roll()-.5)*1.3, z = (roll()-.5)*1.9;
          g.beginPath(); g.ellipse(x,z,.05+roll()*.17,.08+roll()*.24,0,0,Math.PI*2); g.fill();
        }
        for (let step=0;step<14;step++) {
          g.globalAlpha = .88-step*.055;
          g.fillStyle = '#53130e';
          const side = step%2 ? 1 : -1;
          const x = .22*side + .28*Math.sin(step*.32), z = -step*.52;
          g.fillRect(x,z,.16,.24); g.fillRect(x,z+.29,.14,.08);
          for (let k=0;k<5;k++) g.fillRect(x+roll()*.35,z+roll()*.5,.04,.06);
        }
        g.restore();
      }
    }
    // manchas de sangue e queimado
    for (let i = 0; i < 90; i++) {
      const x = Math.random() * SZ, y = Math.random() * SZ, rr = 6 + Math.random() * 22;
      g.fillStyle = Math.random() < 0.6 ? 'rgba(90,10,10,0.45)' : 'rgba(10,8,6,0.5)';
      g.beginPath(); g.ellipse(x, y, rr, rr * (0.4 + Math.random() * 0.6), Math.random() * 3, 0, Math.PI * 2); g.fill();
    }
    const wear=mulberry32(seed ^ 77321);
    for(let i=0;i<N;i++)for(let j=0;j<N;j++){
      const {x0,z0}=blockOrigin(i,j);
      g.save();g.translate(X(x0),X(z0));g.scale(ppu,ppu);
      streetWear(g,B,types[i][j],theme,wear);
      g.restore();
    }
    for(const {x,z,d,front,drive} of homes){
      if(drive!==undefined){
        g.fillStyle='#736c5e';
        g.fillRect(X(drive-1.33),X(z+(front<0?-5.72:.66)),2.66*ppu,5.3*ppu);
        g.fillStyle='#443f3666';
        for(const s of [-1,1])g.fillRect(X(drive+s*.8),X(z+(front<0?-5.72:1.16)),.22*ppu,4.44*ppu);
      }
      g.save();g.translate(X(x),X(z));g.scale(ppu,ppu*front);
      for(let k=d/2;k<6.8;k+=.74){
        g.fillStyle=wear()<.45?'#7d7867':'#8c8773';g.fillRect(-.74,k,1.48,.7);
      }
      g.restore();
    }
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    return tex;
  }
  // relevo fino em mosaico sobre o chão pintado: o asfalto "pega" a luz (grão e microfissuras)
  if (!scenery.ready) groundTex.magFilter = THREE.NearestFilter; // pixels nítidos, como o resto do mundo em blocos
  const groundBump = asphaltBump(Math.round(S / 3));
  groundBump.magFilter = THREE.NearestFilter;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(S, S), withAsphalt(new THREE.MeshStandardMaterial(scenery.ready ? { map: groundTex, roughness: 0.92 } : { map: groundTex, roughness: 0.92, bumpMap: groundBump, bumpScale: lowPower ? 0.6 : 1.1 })));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true;
  group.add(ground);
  const shade = cloudShade(ground,S);
  // Uma única malha para a luz residual dos postes que têm lâmpada acesa.
  const lampMat = new THREE.ShaderMaterial({
    uniforms:{strength:{value:0}}, transparent:true, depthWrite:false, blending:THREE.AdditiveBlending,
    vertexShader:`varying vec2 local;
      void main(){
        local=uv*2.-1.;
        gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
      }`,
    fragmentShader:`uniform float strength;
      varying vec2 local;
      void main(){
        float halo=1.-smoothstep(.0,1.,length(local));
        gl_FragColor=vec4(vec3(.13,.067,.022)*halo*halo,strength);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const pools=new THREE.InstancedMesh(new THREE.PlaneGeometry(9,7).rotateX(-Math.PI/2),lampMat,workingLamps.length);
  workingLamps.forEach((l,i)=>pools.setMatrixAt(i,new THREE.Matrix4().makeTranslation(l.x+1,.024,l.z)));
  group.add(pools);
  function daylight(t,day) {
    shade(t,day);
    pools.visible=day<.98;
    lampMat.uniforms.strength=.44*(1-day);
  }
  const outer = new THREE.Mesh(new THREE.PlaneGeometry(S * 4, S * 4), new THREE.MeshStandardMaterial({ color: 0x1e1c1a, roughness: 1 }));
  outer.rotation.x = -Math.PI / 2; outer.position.y = -0.02;
  group.add(outer);

  // poças d'água refletindo o céu e as luzes
  {
    const pg = [];
    for (const ph of potholes) if (ph.water) {
      const c = new THREE.CircleGeometry(1, 18); c.rotateX(-Math.PI / 2); c.scale(ph.r * 1.15, 1, ph.r * 0.85); c.rotateY(-ph.a); c.translate(ph.x, 0.012, ph.z);
      pg.push(c);
    }
    for (let i = 0; i < N * 4; i++) { // poças rasas maiores perto do meio-fio
      const k = randi(0, N, r), vert = r() < 0.5, a = -half + k * P + (r() < 0.5 ? 0.9 : ROAD - 0.9), t2 = rand(-half + 3, half - 3, r);
      const c = new THREE.CircleGeometry(1, 20); c.rotateX(-Math.PI / 2); c.scale(vert ? 0.7 : rand(1.2, 2.5, r), 1, vert ? rand(1.2, 2.5, r) : 0.7);
      c.translate(vert ? a : t2, 0.012, vert ? t2 : a); pg.push(c);
    }
    if (pg.length) {
      const m = new THREE.Mesh(mergeGeometries(pg, false), new THREE.MeshStandardMaterial({ color: 0x2a323a, roughness: 0.05, metalness: 0.45, transparent: true, opacity: 0.7, polygonOffset: true, polygonOffsetFactor: -1 }));
      m.receiveShadow = true; group.add(m);
      pg.forEach((x) => x.dispose());
    }
  }

  street("gerador","gerador",safe.x-2.3,safe.z-8.4);
  kit.finish(safe);
  // ----- malhas estáticas agrupadas -----
  const facadeMat = new THREE.MeshStandardMaterial({ map: facadeTex, emissiveMap: facadeEmi, emissive: 0xffffff, emissiveIntensity: 0.6, vertexColors: true, roughness: 0.9 });
  const plainMat = withConcrete(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 }));
  const faceMats = {};
  const faceMat = (kind) => (scenery.ready ? faceMats[kind] ||= facadeMaterial(kind) : facadeMat);
  const glowMat = new THREE.MeshBasicMaterial({ vertexColors: true });
  const addMerged = (geos, material, shadow = true) => {
    if (!geos.length) return;
    // Spatial batches allow frustum and shadow culling across distant blocks.
    const cells = new Map();
    for (const geo of geos) {
      geo.computeBoundingBox();
      const {min,max}=geo.boundingBox;
      const key=Math.floor((min.x+max.x+2*half)/(2*P)) + 100*Math.floor((min.z+max.z+2*half)/(2*P));
      if (!cells.has(key)) cells.set(key,[]);
      cells.get(key).push(geo);
    }
    for (const parts of cells.values()) {
      const merged = mergeGeometries(parts,false);
      const m = new THREE.Mesh(merged, material);
      m.castShadow = shadow; m.receiveShadow = true;
      group.add(m);
    }
    geos.forEach((g) => g.dispose());
  };
  addMerged(facadeGeos, facadeMat);
  addMerged(plainGeos, plainMat);
  addMerged(glowGeos, glowMat, false);
  if (scenery.ready) addMerged(propGeos, propMaterial());
  for (const b of fadeBuildings) {
    const material = cloneSurface(b.plain ? plainMat : faceMat(b.face));
    material.transparent = true;
    material.opacity = 1;
    const mesh = new THREE.Mesh(b.geometry, material);
    mesh.castShadow = true; mesh.receiveShadow = true;
    group.add(mesh);
    b.mesh = mesh; b.targetOpacity = 1;
    mesh.userData.wholeBuilding = true;
    b.geometry.computeBoundingBox();
    b.bounds = b.geometry.boundingBox.clone();
    if (b.parts) {
      const trim = new THREE.Mesh(mergeParts(b.parts), cloneSurface(plainMat));
      b.parts = null;
      trim.geometry.computeBoundingBox();
      b.bounds.union(trim.geometry.boundingBox);
      trim.userData.wholeBuilding = true;
      trim.material.transparent = true;
      trim.castShadow = trim.receiveShadow = true;
      mesh.add(trim);
      b.trim = trim;
    }
    // objetos modelados e telhas acompanham a transparência do prédio
    b.skins = [];
    for (const [geos, make] of [[b.props, () => cloneSurface(propMaterial())], [b.tiles, roofMaterial]]) {
      if (!geos?.length) continue;
      const skin = new THREE.Mesh(mergeParts(geos), make());
      skin.geometry.computeBoundingBox();
      b.bounds.union(skin.geometry.boundingBox);
      skin.userData.wholeBuilding = true;
      skin.material.transparent = true;
      skin.castShadow = skin.receiveShadow = true;
      mesh.add(skin);
      b.skins.push(skin);
    }
    b.props = b.tiles = null;
    b.bounds.expandByScalar(0.32);
  }
  occluderGeos.length = 0;

  // ----- contêineres -----
  const containers = [];
  const sparkleGeo = new THREE.OctahedronGeometry(0.14);
  const sparkleMat = new THREE.MeshBasicMaterial({ color: 0xffd23f });
  for (const s of containerSpecs) {
    const { g, w, d, h } = containerMesh(s.type, r);
    g.position.set(s.x, 0, s.z);
    g.rotation.y = s.rot;
    group.add(g);
    const along = Math.abs(Math.sin(s.rot)) > 0.7;
    const hw = (along ? d : w) / 2, hd = (along ? w : d) / 2;
    addCollider(s.x - hw, s.z - hd, s.x + hw, s.z + hd, h);
    const sp = new THREE.Mesh(sparkleGeo, sparkleMat);
    sp.position.set(s.x, h + 0.6, s.z);
    group.add(sp);
    containers.push({ ...s, collider:colliders.at(-1), mesh: g, sparkle: sp, looted: false, h, radius: Math.max(hw, hd) + 1.3, def: CONTAINERS[s.type] });
  }

  function addTreasure(x, z) {
    const { g, w, d, h } = containerMesh('tesouro', r);
    g.traverse((o) => { if (o.isMesh) addOcclusion(o.material); });
    g.position.set(x, 0, z);
    group.add(g);
    const sp = new THREE.Mesh(sparkleGeo, sparkleMat);
    sp.position.set(x, h + 0.6, z); sp.scale.setScalar(2);
    group.add(sp);
    const c = { type: 'tesouro', x, z, rot: 0, mesh: g, sparkle: sp, looted: false, h, radius: 2.3, def: CONTAINERS.tesouro };
    containers.push(c);
    return c;
  }

  function markLooted(c) {
    c.looted = true;
    c.mesh.traverse((o) => { if (o.isMesh) o.material = darkVersion(o.material); });
    group.remove(c.sparkle);
  }

  // ----- ninhos -----
  const nestObjs = [];
  const makeNest = (x, z, mother) => {
    const nm = nestMesh(mother);
    nm.g.position.set(x, 0, z);
    group.add(nm.g);
    const rad = mother ? 3.2 : 1.6;
    addCollider(x - rad, z - rad, x + rad, z + rad, 2);
    const n = {
      x, z, mother, mesh: nm.g, core: nm.core, veins: nm.veins, flesh: nm.flesh, radius: rad + 0.4,
      maxHp: 0, hp: 0, alive: true, spawnT: rand(2, 5), children: 0, shield: null, phase: Math.random() * 6,
    };
    if (mother) {
      const sh = shieldMesh(5.5); // escudo facetado (low-poly), não mais uma esfera lisa
      sh.position.set(x, 2.5, z);
      group.add(sh);
      n.shield = sh;
    }
    nestObjs.push(n);
    return n;
  };
  for (const n of nests) makeNest(n.x, n.z, false);
  const mother = makeNest(motherPos.x, motherPos.z, true);

  // ----- luzes de fogo -----
  const fires = [];
  // chamas com textura (cartões cruzados) — a do acampamento é uma fogueira completa
  const lit = fireSpots.filter((f) => f.camp).concat(fireSpots.filter((f) => !f.camp).sort(() => r() - 0.5).slice(0, 5));
  for (const f of fireSpots) {
    const fx = f.camp ? makeFirePit(1.1) : makeFlames(3, 0.62);
    fx.group.position.set(f.x, f.camp ? 0 : f.y - 0.12, f.z);
    group.add(fx.group);
    if(f.cover)f.cover.flame=fx.group;
    const item = { ...f, flame: fx, light: null, ph: Math.random() * 10 };
    if (lit.includes(f)) {
      const L = new THREE.PointLight(0xff8a3a, f.camp ? 26 : 16, f.camp ? 16 : 12, 1.6);
      L.position.set(f.x, f.y + 1.2, f.z);
      group.add(L);
      item.light = L;
    }
    fires.push(item);
  }
  const motherLight = new THREE.PointLight(0xb040ff, 30, 22, 1.5);
  motherLight.position.set(motherPos.x, 4, motherPos.z);
  group.add(motherLight);

  // ----- grade de navegação -----
  const nearby = collisionIndex(colliders,half);
  const GW = Math.ceil(S / CELL);
  const blocked = new Uint8Array(GW * GW);
  const inflate = 0.5;
  for (const c of colliders) {
    const i0 = clamp(Math.floor((c.minX - inflate + half) / CELL), 0, GW - 1);
    const i1 = clamp(Math.floor((c.maxX + inflate + half) / CELL), 0, GW - 1);
    const j0 = clamp(Math.floor((c.minZ - inflate + half) / CELL), 0, GW - 1);
    const j1 = clamp(Math.floor((c.maxZ + inflate + half) / CELL), 0, GW - 1);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const wx = -half + (i + 0.5) * CELL, wz = -half + (j + 0.5) * CELL;
      if (wx > c.minX - inflate && wx < c.maxX + inflate && wz > c.minZ - inflate && wz < c.maxZ + inflate) blocked[j * GW + i] = 1;
    }
  }
  const cellOf = (x, z) => {
    const i = Math.floor((x + half) / CELL), j = Math.floor((z + half) / CELL);
    if (i < 0 || j < 0 || i >= GW || j >= GW) return -1;
    return j * GW + i;
  };
  const isBlocked = (x, z) => { const c = cellOf(x, z); return c < 0 || blocked[c] === 1; };
  const queue = new Int32Array(GW * GW);
  const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  function computeField(tx, tz, out, limit = 400) {
    out.fill(65535);
    let start = cellOf(tx, tz);
    if (start < 0) return out;
    if (blocked[start]) {
      // procura célula livre próxima
      const si = start % GW, sj = (start / GW) | 0;
      let found = -1;
      for (let rr = 1; rr < 4 && found < 0; rr++) for (let di = -rr; di <= rr && found < 0; di++) for (let dj = -rr; dj <= rr; dj++) {
        const i = si + di, j = sj + dj;
        if (i >= 0 && j >= 0 && i < GW && j < GW && !blocked[j * GW + i]) { found = j * GW + i; break; }
      }
      if (found < 0) return out;
      start = found;
    }
    let qh = 0, qt = 0;
    out[start] = 0; queue[qt++] = start;
    while (qh < qt) {
      const c = queue[qh++], ci = c % GW, cj = (c / GW) | 0, nd = out[c] + 1;
      if (nd > limit) continue;
      for (let k = 0; k < 8; k++) {
        const i = ci + DIRS[k][0], j = cj + DIRS[k][1];
        if (i < 0 || j < 0 || i >= GW || j >= GW) continue;
        const n = j * GW + i;
        if (blocked[n] || out[n] <= nd) continue;
        if (k >= 4 && (blocked[cj * GW + i] || blocked[j * GW + ci])) continue;
        out[n] = nd; queue[qt++] = n;
      }
    }
    return out;
  }
  function flowDir(field, x, z) {
    const c = cellOf(x, z);
    if (c < 0) return null;
    const ci = c % GW, cj = (c / GW) | 0;
    let best = field[c], bi = -1, bj = -1;
    for (let k = 0; k < 8; k++) {
      const i = ci + DIRS[k][0], j = cj + DIRS[k][1];
      if (i < 0 || j < 0 || i >= GW || j >= GW) continue;
      const v = field[j * GW + i];
      if (v < best) { best = v; bi = i; bj = j; }
    }
    if (bi < 0) return null;
    const wx = -half + (bi + 0.5) * CELL - x, wz = -half + (bj + 0.5) * CELL - z;
    const l = Math.hypot(wx, wz) || 1;
    return [wx / l, wz / l];
  }
  function hasLOS(x1, z1, x2, z2) {
    const d = Math.hypot(x2 - x1, z2 - z1), steps = Math.ceil(d / 0.6);
    for (let s = 1; s < steps; s++) {
      const t = s / steps;
      if (isBlocked(x1 + (x2 - x1) * t, z1 + (z2 - z1) * t)) return false;
    }
    return true;
  }
  function randomWalkable(avoid = [], minDist = 0, tries = 200) {
    for (let k = 0; k < tries; k++) {
      const x = rand(-half + 2, half - 2), z = rand(-half + 2, half - 2);
      if (isBlocked(x, z)) continue;
      let ok = true;
      for (const a of avoid) if (Math.hypot(a.x - x, a.z - z) < (a.r ?? minDist)) { ok = false; break; }
      if (ok) return { x, z };
    }
    return null;
  }
  function walkableNear(x, z, rad) {
    for (let k = 0; k < 30; k++) {
      const a = Math.random() * Math.PI * 2, d = rad * (0.4 + Math.random() * 0.6);
      const px = x + Math.cos(a) * d, pz = z + Math.sin(a) * d;
      if (!isBlocked(px, pz)) return { x: px, z: pz };
    }
    return null;
  }

  // Colisão física (círculo vs colisores). feetY = altura dos pés: objetos mais
  // baixos que os pés não bloqueiam (o jogador passa por cima ou está sobre eles).
  function collide(pos, rad, feetY = 0) {
    for (let iter = 0; iter < 2; iter++) {
      for (const b of nearby(pos.x,pos.z,rad)) {
        if (b.h <= feetY + 0.02) continue;
        if (pos.x + rad < b.minX || pos.x - rad > b.maxX || pos.z + rad < b.minZ || pos.z - rad > b.maxZ) continue;
        const cx = clamp(pos.x, b.minX, b.maxX), cz = clamp(pos.z, b.minZ, b.maxZ);
        let dx = pos.x - cx, dz = pos.z - cz;
        const d2 = dx * dx + dz * dz;
        if (d2 >= rad * rad) continue;
        if (d2 > 1e-8) { const d = Math.sqrt(d2); pos.x += (dx / d) * (rad - d); pos.z += (dz / d) * (rad - d); }
        else {
          const l = pos.x - b.minX, rr = b.maxX - pos.x, t = pos.z - b.minZ, bt = b.maxZ - pos.z, m = Math.min(l, rr, t, bt);
          if (m === l) pos.x = b.minX - rad; else if (m === rr) pos.x = b.maxX + rad; else if (m === t) pos.z = b.minZ - rad; else pos.z = b.maxZ + rad;
        }
      }
    }
    pos.x = clamp(pos.x, -half + rad, half - rad);
    pos.z = clamp(pos.z, -half + rad, half - rad);
  }
  // Altura do apoio sob os pés: topo do objeto mais alto (que já esteja abaixo dos pés)
  // sob o centro do personagem. 0 = chão. Permite pousar em carros, caixas, muretas...
  function supportHeight(x, z, rad, feetY) {
    const r = rad;
    let top = 0;
    for (const b of nearby(x,z,rad)) {
      if (b.h > feetY + 0.06 || b.h <= top) continue;
      const dx=x-clamp(x,b.minX,b.maxX), dz=z-clamp(z,b.minZ,b.maxZ);
      if(dx*dx+dz*dz >= r*r) continue;
      top = b.h;
    }
    return top;
  }
  // Sweep a segment against thin walls too. The target container's own box
  // can be ignored for interaction, but a wall between it and the player cannot.
  function clearPath(p,q,y=1,stop=0,ignore=null) {
    const dx=q.x-p.x,dz=q.z-p.z;
    const distance=Math.hypot(dx,dz);
    if(distance<=stop)return true;
    const ix=1/(dx||1e-10),iz=1/(dz||1e-10);
    const end=1-stop/distance;
    for(const b of nearby((p.x+q.x)*.5,(p.z+q.z)*.5,distance*.5)){
      if(b===ignore||b.h<=y)continue;
      const x0=(b.minX-p.x)*ix,x1=(b.maxX-p.x)*ix;
      const z0=(b.minZ-p.z)*iz,z1=(b.maxZ-p.z)*iz;
      if(Math.max(0,Math.min(x0,x1),Math.min(z0,z1)) <
         Math.min(end,Math.max(x0,x1),Math.max(z0,z1)))return false;
    }
    return true;
  }
  function pointBlocked(x, z, y = 1) {
    for (const b of nearby(x,z)) {
      if (x > b.minX && x < b.maxX && z > b.minZ && z < b.maxZ && y < b.h) return true;
    }
    return false;
  }

  let time = 0;
  // janela transparente (shader) em todo o cenário: prédios, muros, objetos, carros, árvores
  group.traverse((o) => { if (o.isMesh && !o.userData.wholeBuilding && o !== ground && o !== outer) [].concat(o.material).forEach(addOcclusion); });

  // Testa pés, tronco e cabeça no segmento exato entre câmera e jogador.
  const rays = [0.12, 1.05, 2.1].map(height => ({ height, ray: new THREE.Ray(), length: 0 }));
  const hit = new THREE.Vector3();
  function updateOcclusion(camera, playerPos, dt = 0.016, firstPerson = false) {
    for (const sample of rays) {
      const { ray, height } = sample;
      if (camera.isOrthographicCamera) {
        camera.getWorldDirection(ray.direction);
        ray.origin.copy(playerPos);
        ray.origin.y += height;
        ray.origin.addScaledVector(ray.direction, -38);
        sample.length = 38;
        continue;
      }
      ray.origin.copy(camera.position);
      ray.direction.copy(playerPos).sub(ray.origin);
      ray.direction.y += height;
      sample.length = ray.direction.length();
      ray.direction.normalize();
    }
    const sampleReach=rays[0].length+4;
    for (const b of fadeBuildings) {
      if (b.mesh.material.opacity===1 && b.bounds.distanceToPoint(playerPos)>sampleReach) continue;
      const home = b.home || b.facade;
      const inside = home && Math.abs(playerPos.x-home.x)<home.w/2+.55 && Math.abs(playerPos.z-home.z)<home.d/2+.55;
      const blocked = !firstPerson && (inside || (!b.facade && (b.bounds.containsPoint(rays[1].ray.origin) ||
        rays.some(({ ray, length }) => ray.intersectBox(b.bounds, hit) && hit.distanceTo(ray.origin) < length))));
      b.targetOpacity = blocked ? (home ? 0 : .045) : 1;
      const m = b.mesh.material;
      m.opacity = firstPerson ? 1 : THREE.MathUtils.damp(m.opacity, b.targetOpacity, blocked ? 22 : 10, dt);
      if (blocked) m.opacity=Math.min(m.opacity,home ? .12 : .085);
      m.depthWrite = m.opacity > 0.94;
      b.mesh.visible=m.opacity>.015;
      if(b.flame)b.flame.visible=m.opacity>.7;
      if (b.trim) {
        b.trim.material.opacity = m.opacity;
        b.trim.material.depthWrite = m.depthWrite;
      }
      for (const s of b.skins) { s.material.opacity = m.opacity; s.material.depthWrite = m.depthWrite; }
    }
  }
  function update(dt,playerPos=safe) {
    time += dt;
    kit.update(time,playerPos);
    for (const f of fires) {
      const fl = 0.8 + Math.sin(time * 13 + f.ph) * 0.12 + Math.sin(time * 27 + f.ph * 2) * 0.08;
      f.flame.update(time + f.ph, dt);
      if (f.light) f.light.intensity = (f.camp ? 26 : 16) * fl;
    }
    for (const n of nestObjs) {
      if (!n.alive) continue;
      const p = 1 + Math.sin(time * 2.4 + n.phase) * 0.05;
      n.core.scale.set(p, 1.25 * p, p);
      n.veins.scale.copy(n.core.scale);
      n.flesh.emissiveIntensity = 0.35 + Math.sin(time * 2.4 + n.phase) * 0.2;
      if (n.shield) { n.shield.visible = n.shieldOn; n.shield.rotation.y += dt * 0.3; n.shield.material.opacity = 0.14 + Math.sin(time * 3) * 0.05; }
    }
    motherLight.intensity = mother.alive ? 26 + Math.sin(time * 2) * 8 : 0;
    for (const c of containers) if (!c.looted) {
      if (mapDef.survival) {
        const d=(c.x-playerPos.x)**2+(c.z-playerPos.z)**2;
        c.sparkle.visible=d<10 && clearPath(playerPos,c,1.25,0,c.collider);
        if (!c.sparkle.visible) continue;
        c.sparkle.scale.setScalar(.55);
      }
      c.sparkle.rotation.y += dt * 2; c.sparkle.position.y = c.h + 0.6 + Math.sin(time * 3 + c.x) * 0.12; }
  }

  function dispose() {
    scene.remove(group);
    kit.dispose();
    group.traverse((o) => {
      if (o.isMesh) {
        if (o.geometry && !o.userData.sharedTrim && !geoShared(o.geometry)) o.geometry.dispose();
      }
    });
    for (const f of fires) f.flame.dispose(); // chamas/fogueira (materiais próprios)
    ground.material.dispose(); pools.dispose(); lampMat.dispose();
    groundTex.dispose(); groundBump.dispose();
    facadeMat.dispose(); plainMat.dispose(); glowMat.dispose();
    Object.values(faceMats).forEach((m) => m.dispose());
    for (const b of fadeBuildings) {
      b.mesh.material.dispose();
      b.trim?.material.dispose();
      b.skins.forEach((s) => s.material.dispose());
    }
  }
  const geoShared = (g) => g === sparkleGeo || g === wheelGeo || g === carBodyGeo || g === carCabinGeo || g === lightGeo || boxShared(g);
  const boxShared = (g) => g.type === 'BoxGeometry' && g.parameters && !g.attributes.color;

  return {
    seed, size: S, half, group, homes, colliders, containers, nests: nestObjs, mother, safe, extraction,
    types, N, P, ROAD, blockOrigin, GW, CELL, blocked,
    computeField, flowDir, hasLOS, clearPath, isBlocked, randomWalkable, walkableNear, collide, supportHeight, pointBlocked,
    newField: () => new Uint16Array(GW * GW), cellOf,
    // Cobertura gradual junto às fachadas e sob estruturas abertas.
    shelterAt(pos) {
      for (const h of homes) if (Math.abs(pos.x-h.x)<h.w/2 && Math.abs(pos.z-h.z)<h.d/2) return .8;
      let nearest = 3;
      for (const { home, facade, bounds: { min, max } } of fadeBuildings) {
        if(home || facade) continue;
        if (max.y < pos.y + 2.5) continue;
        const dx = Math.max(min.x - pos.x, pos.x - max.x, 0);
        const dz = Math.max(min.z - pos.z, pos.z - max.z, 0);
        if (dx < nearest && dz < nearest) nearest = Math.min(nearest, Math.hypot(dx, dz));
      }
      return 1 - THREE.MathUtils.smoothstep(nearest, 0, 3);
    },
    markLooted, addTreasure, update, daylight, updateOcclusion, dispose,
  };
}
