// ============================================================
//  CENÁRIO MODELADO NO BLENDER
//  models/props.glb: carros, árvores, contêineres, postes, sacos de areia…
//  num único atlas (tools/blender/props.py). textures/: fachadas e tramas de
//  superfície (tools/blender/surfaces.py). world.js posiciona tudo; se os
//  arquivos faltarem, scenery.ready fica falso e o mapa usa as formas simples.
// ============================================================
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { lowPower } from './device.js';

export const scenery = { ready: false, props: new Map(), tex: {}, nest: null };
const ROUGH = { base: 0.86, paint: 0.62, glass: 0.14, leaf: 0.95 };
const FACADES = ['tijolo', 'concreto', 'galpao'];

export async function loadScenery() {
  const texLoader = new THREE.TextureLoader();
  const load = async (name, srgb = true) => {
    const t = await texLoader.loadAsync('textures/' + name + '.webp');
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = lowPower ? 2 : 8;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    scenery.tex[name] = t;
  };
  try {
    const [gltf] = await Promise.all([
      new GLTFLoader().loadAsync('models/props.glb'),
      ...FACADES.flatMap((f) => [load('fachada_' + f), load('fachada_' + f + '_n', false), load('fachada_' + f + '_e')]),
      ...['asfalto', 'concreto', 'telha'].flatMap((f) => [load(f, false), load(f + '_n', false)]),
    ]);
    readProps(gltf);
    scenery.ready = scenery.props.size > 0;
    // ninho esculpido: { nó: { camada: geometria } } — opcional, nest.js mantém a versão em blocos
    const nest = await new GLTFLoader().loadAsync('models/ninho.glb').catch(() => null);
    if (nest) readNest(nest);
  } catch (e) { console.warn('[models] cenário modelado indisponível, usando formas simples', e?.message || e); }
  return scenery.ready;
}

function readNest(gltf) {
  const parts = {}; let map = null, normalMap = null;
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const node = o.parent !== gltf.scene && o.parent.name ? o.parent.name : o.name;
    (parts[node] ||= {})[o.material.name.replace(/[._]\d+$/, '')] = o.geometry;
    map ||= o.material.map; normalMap ||= o.material.normalMap;
  });
  for (const t of [map, normalMap]) t.anisotropy = lowPower ? 2 : 8;
  scenery.nest = { parts, map, normalMap };
}

function readProps(gltf) {
  const nodes = new Map();
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const node = o.parent !== gltf.scene && o.parent.name && o.parent.children.every((c) => c.isMesh) ? o.parent : o;
    if (!nodes.has(node.name)) nodes.set(node.name, []);
    nodes.get(node.name).push(o);
    scenery.map ||= o.material.map; scenery.normalMap ||= o.material.normalMap; scenery.normalScale ||= o.material.normalScale.clone();
  });
  for (const t of [scenery.map, scenery.normalMap]) t.anisotropy = lowPower ? 2 : 8;
  for (const [name, meshes] of nodes) {
    let nv = 0; const index = [], slots = [];
    for (const m of meshes) nv += m.geometry.attributes.position.count;
    const position = new Float32Array(nv * 3), normal = new Float32Array(nv * 3), uv = new Float32Array(nv * 2); let v = 0;
    for (const m of meshes) {
      const a = m.geometry.attributes;
      position.set(a.position.array, v * 3); normal.set(a.normal.array, v * 3); uv.set(a.uv.array, v * 2);
      for (const i of m.geometry.index.array) index.push(i + v);
      slots.push({ slot: m.material.name.replace(/[._]\d+$/, ''), v0: v, v1: v + a.position.count });
      v += a.position.count; m.geometry.dispose();
    }
    scenery.props.set(name, { position, normal, uv, index, slots });
  }
}

const _c = new THREE.Color(), _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(), _p = new THREE.Vector3(), _s = new THREE.Vector3();
/** Cópia posicionada de um objeto. tint: cor única das partes pintadas ou {paint, leaf, base}. */
export function propGeometry(name, { x = 0, y = 0, z = 0, rotX = 0, rotY = 0, rotZ = 0, scale = 1, tint = null } = {}) {
  const src = scenery.props.get(name);
  if (!src) throw new Error('objeto sem modelo: ' + name);
  const n = src.position.length / 3, g = new THREE.BufferGeometry(), col = new Uint16Array(n * 4);
  const T = tint === null ? {} : typeof tint === 'object' && !tint.isColor ? tint : { paint: tint };
  for (const s of src.slots) {
    _c.set(T[s.slot] ?? 0xffffff);
    const rgba = [_c.r * 65535, _c.g * 65535, _c.b * 65535, (ROUGH[s.slot] ?? 0.85) * 65535];
    for (let i = s.v0; i < s.v1; i++) col.set(rgba, i * 4);
  }
  g.setAttribute('position', new THREE.BufferAttribute(src.position.slice(), 3));
  g.setAttribute('normal', new THREE.BufferAttribute(src.normal.slice(), 3));
  g.setAttribute('uv', new THREE.BufferAttribute(src.uv.slice(), 2));
  g.setAttribute('color', new THREE.BufferAttribute(col, 4, true));
  g.setIndex(src.index);
  if (Array.isArray(scale)) _s.fromArray(scale); else _s.setScalar(scale);
  g.applyMatrix4(_m.compose(_p.set(x, y, z), _q.setFromEuler(_e.set(rotX, rotY, rotZ, 'YXZ')), _s));
  return g;
}

// ---------- materiais ----------
// clone() do three perde os ajustes de shader: cada material guarda como refazê-los.
export function cloneSurface(m) {
  const c = m.clone();
  m.userData.patch?.(c);
  return c;
}
const patchable = (m, patch) => { patch(m); return m; };

function propPatch(m) {
  m.onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vColor.a;'); };
  m.customProgramCacheKey = () => 'prop';
  m.userData = { patch: propPatch };
}
let shared = null;
/** Material único de todos os objetos modelados. */
export function propMaterial() {
  if (!shared) {
    shared = patchable(new THREE.MeshStandardMaterial({ map: scenery.map, normalMap: scenery.normalMap, vertexColors: true, roughness: 1, metalness: 0 }), propPatch);
    if (scenery.normalScale) shared.normalScale.copy(scenery.normalScale);
  }
  return shared;
}

// Trama projetada pelos três eixos do mundo: dá textura e relevo a qualquer caixa sem UV.
function grainPatch(tex, size, amount, relief) {
  const patch = (m) => {
    m.onBeforeCompile = (sh) => {
      sh.uniforms.uGrain = { value: scenery.tex[tex] }; sh.uniforms.uGrainN = { value: scenery.tex[tex + '_n'] };
      sh.vertexShader = 'varying vec3 vGrainP; varying vec3 vGrainN;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n  vGrainP = (modelMatrix * vec4(transformed, 1.0)).xyz;\n  vGrainN = mat3(modelMatrix) * objectNormal;');
      sh.fragmentShader = 'uniform sampler2D uGrain; uniform sampler2D uGrainN; varying vec3 vGrainP; varying vec3 vGrainN;\n' + sh.fragmentShader
        .replace('#include <color_fragment>', `#include <color_fragment>
  vec3 grainA = abs(vGrainN);
  bool grainTop = grainA.y > max(grainA.x, grainA.z), grainSide = grainA.x > grainA.z;
  vec2 grainUV = (grainTop ? vGrainP.xz * vec2(1.0, 2.0) : grainSide ? vGrainP.zy : vGrainP.xy) / ${size.toFixed(2)};
  diffuseColor.rgb *= mix(vec3(1.0), vec3(texture2D(uGrain, grainUV).r * 2.0), ${amount.toFixed(2)});`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
  vec2 grainD = (texture2D(uGrainN, grainUV).xy * 2.0 - 1.0) * ${relief.toFixed(2)};
  vec3 grainW = grainTop ? vec3(grainD.x, 0.0, grainD.y) : grainSide ? vec3(0.0, grainD.y, grainD.x) : vec3(grainD, 0.0);
  normal = normalize(normal + (viewMatrix * vec4(grainW, 0.0)).xyz);`);
    };
    m.customProgramCacheKey = () => 'grain-' + tex + size + amount + relief;
    m.userData = { patch };
  };
  return patch;
}
const concretePatch = grainPatch('concreto', 3.6, 0.85, 0.75);
const asphaltPatch = grainPatch('asfalto', 4.3, 0.9, 0.9);
export const withConcrete = (m) => (scenery.ready ? patchable(m, concretePatch) : m);
export const withAsphalt = (m) => (scenery.ready ? patchable(m, asphaltPatch) : m);

export function facadeMaterial(kind) {
  const T = scenery.tex, k = 'fachada_' + kind;
  return new THREE.MeshStandardMaterial({ map: T[k], normalMap: T[k + '_n'], emissiveMap: T[k + '_e'], emissive: 0xffffff, emissiveIntensity: 0.4, vertexColors: true, roughness: 0.88 });
}
export function roofMaterial() {
  return new THREE.MeshStandardMaterial({ map: scenery.tex.telha, normalMap: scenery.tex.telha_n, vertexColors: true, roughness: 0.9 });
}
