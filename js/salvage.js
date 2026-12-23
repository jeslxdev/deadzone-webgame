import * as T from "three";
import packed from "./salvageData.js";

// Decode the six local buffers without requesting another Three.js addon.
const raw = new Map();
await Promise.all(Object.entries(packed).map(async ([name,data]) => {
  const stream = new Blob([Uint8Array.from(atob(data), c => c.charCodeAt(0))])
    .stream().pipeThrough(new DecompressionStream("deflate"));
  raw.set(name,new Uint8Array(await new Response(stream).arrayBuffer()));
}));

// Blender mesh data: millimetre positions, indexed triangles, sRGB face palette.
function decode(name) {
  const bytes = raw.get(name);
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
  const sites=[];
  let wrecks=0;
  let smoke;
  const temp=new T.Object3D();
  // drawn=false: only the smoke; the textured model is placed by world.js.
  function place(name,x,z,yaw=0,drawn=true) {
    if(name==="sucata" && wrecks++%4===0)
      sites.push([x+Math.sin(yaw)*1.53,1.1,z+Math.cos(yaw)*1.53,1]);
    if(name==="gerador")sites.push([x-.453,1.25,z-.15,.56]);
    if(!drawn) return;
    if(!batches.has(name)) batches.set(name,{items:[]});
    temp.position.set(x,0,z);
    temp.rotation.y=yaw;
    temp.updateMatrix();
    batches.get(name).items.push({matrix:temp.matrix.clone(),x,z});
  }
  let lastX=Infinity,lastZ=Infinity;
  function update(t,eye) {
    radar.rotation.y=t*.53;
    smoke.update(t);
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
    smoke=exhaust(group,sites);
    update(0,safe);
  }
  function dispose(){
    for(const {mesh} of batches.values())mesh.dispose();
    smoke.dispose();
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
  if(rig.modeled){ // sculpted head: narrower face, mouth just under the eyes
    mask.scale.setScalar(.5);
    mask.position.set(0,.14,.078);
  } else {
    mask.scale.setScalar(width/.38);
    mask.position.set(0,width*.193,width*.499);
  }
  rig.head.add(mask);
}

// One depth-tested draw for the exhaust and a few smouldering engine bays.
// Keep particles small and fade beyond the nearby street, including at night.
export function exhaust(parent, sites) {
  const points=[], clocks=[];
  for(const [x,y,z,radius] of sites){
    for(let i=0;i<9;i++){
      points.push(x,y,z);
      clocks.push(i/9+(x+z)*.413,radius);
    }
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute("position",new T.Float32BufferAttribute(points,3));
  geo.setAttribute("plume",new T.Float32BufferAttribute(clocks,2));
  const time={value:0};
  const material=new T.ShaderMaterial({
    uniforms:{t:time},transparent:true,depthWrite:false,
    vertexShader:`
      attribute vec2 plume;
      varying float alpha;
      uniform float t;
      void main(){
        float age=fract(plume.x+t*(.31+.09*cos(position.x)));
        float scale=plume.y;
        vec3 p=position+scale*vec3(age*age*.76+age*.12*cos(t*2.+plume.x*5.),age*1.93,
          age*.21*sin(t*1.56+plume.x*5.));
        vec4 view=modelViewMatrix*vec4(p,1.);
        alpha=sin(age*3.14159)*.14*(1.-smoothstep(18.,34.,-view.z))*smoothstep(.3,1.8,-view.z);
        gl_Position=projectionMatrix*view;
        gl_PointSize=clamp(500.*scale*(.18+age*.89)/max(1.,-view.z),1.,104.);
      }`,
    fragmentShader:`
      varying float alpha;
      void main(){
        vec2 p=gl_PointCoord-.5;
        float falloff=1.-smoothstep(.04,.5,length(p)*(1.+.12*sin(p.x*13.+p.y*8.)));
        gl_FragColor=vec4(.33,.31,.29,alpha*falloff);
      }`
  });
  const cloud=new T.Points(geo,material);
  cloud.frustumCulled=false;
  parent.add(cloud);
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");
  return {
    update(t){cloud.visible=!reduced.matches;time.value=t},
    dispose(){cloud.removeFromParent();geo.dispose();material.dispose()}
  };
}
