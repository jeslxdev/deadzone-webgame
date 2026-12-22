import * as T from "three";
import { unzlibSync } from "three/addons/libs/fflate.module.js";
import packed from "./salvageData.js";

// Blender mesh data: millimetre positions, indexed triangles, sRGB face palette.
function decode(name) {
  const bytes = unzlibSync(Uint8Array.from(atob(packed[name]), c => c.charCodeAt(0)));
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const vertices = view.getUint16(0, true), triangles = view.getUint16(2, true);
  let cursor = 5;
  const palette = Array.from({length:bytes[4]}, () =>
    new T.Color((bytes[cursor++] << 16) | (bytes[cursor++] << 8) | bytes[cursor++]));
  const base = cursor;
  cursor += vertices*6;
  if (cursor + triangles*7 !== bytes.length) throw new Error("Malha inválida: " + name);
  const pos = new Float32Array(triangles*9), rgb = new Float32Array(pos.length);

  for (let face=0; face<triangles; face++, cursor+=7) {
    const color = palette[bytes[cursor+6]];
    for (let corner=0; corner<3; corner++) {
      const index = view.getUint16(cursor+corner*2,true);
      if (index >= vertices) throw new Error("Índice inválido: " + name);
      const k = face*3+corner;
      for (let axis=0; axis<3; axis++)
        pos[k*3+axis] = view.getInt16(base+6*index+axis*2,true)*.001;
      color.toArray(rgb,k*3);
    }
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute("position",new T.BufferAttribute(pos,3));
  geo.setAttribute("color",new T.BufferAttribute(rgb,3));
  geo.name=name;
  geo.computeVertexNormals();
  return geo;
}


const cache = new Map();
export function salvage(name) {
  if (!cache.has(name)) cache.set(name,decode(name));
  return cache.get(name);
}

// The repeated props sit at street level. Rebuild the visible instance list
// only on larger movements, with a margin beyond the playable camera range.
export function streetKit(group) {
  const batches=new Map();
  const metal=new T.MeshStandardMaterial({vertexColors:true,metalness:.17,roughness:.76});
  const radar=new T.Mesh(salvage("radar"),metal);
  radar.name="Radar da zona segura";
  radar.castShadow=radar.receiveShadow=true;
  radar.userData.sharedTrim=true;
  group.add(radar);
  const temp=new T.Object3D();
  function place(name,x,z,yaw=0) {
    if(!batches.has(name)) batches.set(name,{items:[]});
    temp.position.set(x,0,z);
    temp.rotation.y=yaw;
    temp.updateMatrix();
    batches.get(name).items.push({matrix:temp.matrix.clone(),x,z});
  }
  let lastX=Infinity,lastZ=Infinity;
  function update(t,eye) {
    radar.rotation.y=t*.53;
    if ((eye.x-lastX)**2+(eye.z-lastZ)**2<36) return;
    lastX=eye.x;lastZ=eye.z;
    for(const {mesh,items} of batches.values()){
      let n=0;
      for (const p of items){
        if ((p.x-eye.x)**2+(p.z-eye.z)**2<95**2) mesh.setMatrixAt(n++,p.matrix);
      }
      mesh.count=n;
      mesh.visible=n>0;
      mesh.instanceMatrix.needsUpdate=true;
      mesh.computeBoundingSphere();
    }
  }
  function finish(safe) {
    radar.position.set(safe.x+8.9,4.57,safe.z-8.9);
    for(const [name,batch] of batches){
      const mesh=batch.mesh=new T.InstancedMesh(salvage(name),metal,batch.items.length);
      mesh.name=name;
      mesh.userData.sharedTrim=true;
      mesh.receiveShadow=mesh.castShadow=true;
      group.add(mesh);
    }
    update(0,safe);
  }
  function dispose(){
    for(const {mesh} of batches.values())mesh.dispose();
    batches.clear();
    metal.dispose();
  }
  return {place,finish,update,dispose};
}

// The half-mask rides on the jaw and leaves the glowing eye sockets free.
const rubber=new T.MeshStandardMaterial({vertexColors:true,roughness:.83});
export function respirator(rig) {
  const mask=new T.Mesh(salvage("filtro"),rubber);
  const width=rig.dims.head;
  mask.name="Respirador";
  mask.scale.setScalar(width/.38);
  mask.position.set(0,width*.193,width*.499);
  rig.head.add(mask);
}
