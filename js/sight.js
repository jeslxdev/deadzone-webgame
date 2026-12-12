// Campo de visão do Simulador. Oclusão física independe da transparência da câmera.
export class Sight {
  walls = [];
  outline = new Float32Array(192 * 2);

  update(p, angle, light, colliders, eye = 1.5) {
    this.x = p.x;
    this.z = p.z;
    this.fx = Math.sin(angle);
    this.fz = Math.cos(angle);
    this.light = light;
    this.radius = 11 + 12 * light;
    this.walls.length = 0;
    for (const b of colliders) {
      if (b.h < eye || b.minX > p.x + this.radius || b.maxX < p.x - this.radius ||
          b.minZ > p.z + this.radius || b.maxZ < p.z - this.radius) continue;
      this.walls.push(b);
    }
    for (let i = 0; i < this.outline.length; i += 2) {
      const a = Math.PI * 2 * i / this.outline.length;
      const dx = Math.sin(a), dz = Math.cos(a);
      const d = this.range(dx, dz);
      this.outline[i] = this.x + dx * d;
      this.outline[i + 1] = this.z + dz * d;
    }
  }

  range(dx, dz) {
    // Percepção curta atrás, visão periférica e foco da lanterna à frente.
    const dot = dx * this.fx + dz * this.fz;
    const peripheral = Math.min(1, Math.max(0, (dot + 0.25) * 2));
    const beam = Math.max(0, (dot - 0.8) * 5);
    let end = 2.6 + peripheral * (2.4 + this.light * 14 + beam * (6 - 2 * this.light));
    const ix = 1 / (dx || 1e-10), iz = 1 / (dz || 1e-10);
    for (const b of this.walls) {
      const x0 = (b.minX - this.x) * ix, x1 = (b.maxX - this.x) * ix;
      const z0 = (b.minZ - this.z) * iz, z1 = (b.maxZ - this.z) * iz;
      const near = Math.max(Math.min(x0, x1), Math.min(z0, z1));
      if (near >= 0 && near < end && near <= Math.min(Math.max(x0, x1), Math.max(z0, z1))) end = near;
    }
    return end;
  }

  sees(pos, margin = 0) {
    const x = pos.x - this.x, z = pos.z - this.z;
    const d = Math.hypot(x, z);
    return d === 0 || (d <= this.radius + margin && d <= this.range(x / d, z / d) + margin);
  }
}
