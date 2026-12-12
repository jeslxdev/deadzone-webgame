// Cada ruído guarda uma posição fixa. Todos os ouvintes compartilham a rota.
export class Disturbances {
  sources = new WeakMap();

  listen(g, actor) {
    const shot = actor.netShot ?? actor.shot;
    const attack = actor.netAtk ?? actor.atk;
    const speed = actor.vel ? Math.hypot(actor.vel.x, actor.vel.z) : actor.t?.sp || 0;
    const last = this.sources.get(actor) || { shot, attack, next: 0 };
    const loud = shot !== last.shot;
    const strike = attack !== last.attack;
    last.shot = shot;
    last.attack = attack;
    this.sources.set(actor, last);
    if (g.inSafe(actor.pos) || actor.dead) return;
    const radius = loud ? 39 : strike ? 13 : actor.quiet ? 0 : speed > 7 ? 17 : speed > 1 ? 9 : 0;
    if (!radius || (g.time < last.next && radius <= last.radius)) return;
    last.next = g.time + (loud ? .46 : .68);
    last.radius = radius;
    this.emit(g, actor.pos, radius);
  }

  emit(g, pos, radius) {
    const echo = { x: pos.x, z: pos.z, until: g.time + 4 + radius * .25 };
    for (const z of g.zombies) {
      if (z.dead || z.remote || z.aggro || z.rank !== 'normal' || z.state === 'dormant') continue;
      const d = Math.hypot(z.pos.x-pos.x, z.pos.z-pos.z);
      if (d > radius || (d > radius*.58 && !g.world.hasLOS(z.pos.x,z.pos.z,pos.x,pos.z))) continue;
      z.search = echo;
    }
  }
}

export function perceive(z, g, p, distance, dt) {
  const dx = p.pos.x-z.pos.x, dz = p.pos.z-z.pos.z;
  const forward = dx*Math.sin(z.facing) + dz*Math.cos(z.facing);
  const range = z.R.aggro * (.72 + .28*(g.visibilityLight ?? 1)) * (p.quiet ? .55 : 1);
  const close = distance < (p.quiet ? 1.7 : 3);
  const watching = z.aggro ? distance < 32 : close || (distance < range && forward > distance * -.12);
  const sees = watching && !p.dead && !g.inSafe(p.pos) && g.world.hasLOS(z.pos.x,z.pos.z,p.pos.x,p.pos.z);
  if (sees) {
    if (!z.aggro) z.wake();
    z.search = null;
    z.lostFor = 0;
    z.lastSeen = { x:p.pos.x, z:p.pos.z };
  } else if (z.aggro && !z.fuse) {
    z.lostFor = (z.lostFor || 0) + dt;
    if (z.lostFor > .45) {
      z.aggro = false;
      z.windup = 0;
      z.state = 'wander';
      if (z.lastSeen) z.search = { ...z.lastSeen, until:g.time+7 };
      z.lastSeen = null;
    }
  }
  return sees;
}

export function investigate(z, g) {
  const s = z.search, w = g.world;
  const dx = s.x-z.pos.x, dz = s.z-z.pos.z, d = Math.hypot(dx,dz);
  if (g.time >= s.until || d < .85) {
    z.search = null;
    z.wanderT = 0;
    return [0,0];
  }
  if (w.hasLOS(z.pos.x,z.pos.z,s.x,s.z)) return [dx/d,dz/d];
  s.field ??= w.computeField(s.x,s.z,w.newField(),48);
  return w.flowDir(s.field,z.pos.x,z.pos.z) || [0,0];
}
