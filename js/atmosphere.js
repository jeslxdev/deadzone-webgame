import * as THREE from 'three';
import { sfx } from './audio.js';

// Bancos baixos de neblina. A malha fica no mundo e respeita o teste de profundidade.
export function makeMist(scene) {
  const c = document.createElement('canvas');
  c.width = 256; c.height = 128;
  const ctx = c.getContext('2d');
  for (let i=0; i<95; i++) {
    const x = 128 + (Math.random()-.5)*180, y = 64 + (Math.random()-.5)*58;
    const radius = 12 + Math.random()*23;
    const patch = ctx.createRadialGradient(x,y,0,x,y,radius);
    patch.addColorStop(0,'rgba(255,255,255,.20)');
    patch.addColorStop(1,'rgba(255,255,255,0)');
    ctx.fillStyle = patch;
    ctx.fillRect(x-radius,y-radius,2*radius,2*radius);
  }
  const map = new THREE.CanvasTexture(c);
  const mat = new THREE.MeshBasicMaterial({ map, color:0x9bafbc, transparent:true, depthWrite:false, side:THREE.DoubleSide });
  const geo = new THREE.PlaneGeometry(1,1);
  const fog = new THREE.InstancedMesh(geo,mat,36);
  fog.frustumCulled = false;
  scene.add(fog);
  const layer = new THREE.Object3D();
  return {
    update(p,time,light,cover,dusk,fps) {
      mat.opacity = (.032 + .065*(1-light) + .055*dusk)*(1-.96*cover);
      mat.color.setHex(0x8295ad).lerp(scene.fog.color,.4);
      const ox = Math.floor((p.x - time*.48)/11), oz = Math.floor(p.z/9);
      let index = 0;
      for (let i=ox-2;i<=ox+3;i++) for (let j=oz-2;j<=oz+3;j++) {
        const phase = i*17+j*43;
        layer.position.set(i*11+time*.48+Math.sin(phase)*4,.3+.19*Math.sin(time*.51+phase),j*9+3*Math.cos(phase));
        layer.rotation.set(fps ? -.23 : -Math.PI/2,fps ? phase : .025,fps ? .013 : Math.sin(phase)*.6,'YXZ');
        layer.scale.set(21+4*Math.cos(phase),fps ? 2.2 : 8+2*Math.sin(phase),1);
        layer.updateMatrix();
        fog.setMatrixAt(index++,layer.matrix);
      }
      fog.instanceMatrix.needsUpdate = true;
    },
    dispose() { scene.remove(fog); fog.dispose(); map.dispose(); mat.dispose(); geo.dispose(); }
  };
}

export function updateTension(g,dt) {
  const p = g.player.pos, t = g.time;
  const safe = g.inSafe(p) || g.player.dead || g.ended;
  let pressure = 0, closest = 12, hidden = null;
  for (const z of g.zombies) {
    const wasVisible = z.inSight;
    z.inSight = g.sight.sees(z.pos);
    z.rig.root.visible = z.inSight;
    if (safe || z.dead || z.state === 'dormant') continue;
    const d = Math.hypot(z.pos.x-p.x,z.pos.z-p.z);
    if (d >= 14) continue;
    if (!z.inSight && d < closest) { closest = d; hidden = z; }
    pressure += (1-d/14)**2 * (z.inSight ? .76 : .34);
    if (wasVisible === false && z.inSight && d < 5.2 && t > g.nextShock) {
      z.playVoice('startle');
      g.nextShock = t + 12;
      g.fear = Math.max(.78,g.fear);
    }
  }
  const goal = Math.min(1,pressure);
  g.fear = THREE.MathUtils.damp(g.fear,goal,goal > g.fear ? 4 : .75,dt);
  if (safe) return;
  if (hidden && t >= g.nextWhisper) {
    hidden.playVoice('zombie',closest+4);
    g.nextWhisper = t+3+Math.random()*4;
  }
  if (g.fear > .18 && t >= g.nextBeat) {
    sfx.pulse(g.fear);
    g.lastBeat = t;
    g.nextBeat = t + .97 - .52*g.fear;
  }
}
