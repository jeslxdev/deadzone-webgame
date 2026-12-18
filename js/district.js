// Static colliders never move. Keep the original order even at cell boundaries.
export function collisionIndex(boxes, half, cell = 8, padding = 2) {
  const width = Math.ceil((half * 2) / cell);
  const bins = Array.from({ length: width * width }, () => []);
  const at = (x) => Math.max(0, Math.min(width - 1, Math.floor((x + half) / cell)));
  for (const b of boxes) {
    const x1 = at(b.maxX + padding),
      z1 = at(b.maxZ + padding);
    for (let z = at(b.minZ - padding); z <= z1; z++)
      for (let x = at(b.minX - padding); x <= x1; x++) bins[z * width + x].push(b);
  }
  return (x, z, r = 0) => (r > padding ? boxes : bins[at(z) * width + at(x)]);
}

// Panels and debris share the existing ground texture, with no extra draw calls.
export function streetWear(g, B, kind, theme, rnd) {
  const green = kind === 'park' || kind === 'houses';
  const verge = green
    ? ['#67703e', '#989356', '#4b5c30']
    : theme === 'port'
      ? ['#a96745', '#97765b', '#6a6557']
      : ['#96905c', '#857546', '#627047'];
  for (let edge = 0; edge < 4; edge++) {
    g.save();
    g.translate(B / 2, B / 2);
    g.rotate((edge * Math.PI) / 2);
    g.translate(-B / 2, -B / 2);
    const gutter = g.createLinearGradient(0, -0.85, 0, 0.23);
    gutter.addColorStop(0, '#14171000');
    gutter.addColorStop(0.76, '#1417109c');
    gutter.addColorStop(1, '#14171000');
    g.fillStyle = gutter;
    g.fillRect(0, -0.85, B, 1.08);
    for (let j = 0; j < 9; j++) {
      const x = rnd() * B,
        z = j % 3 === 0 ? 1.86 : -0.18;
      const width = 0.22 + rnd() * 0.97;
      g.fillStyle = '#29301866';
      g.beginPath();
      g.ellipse(x, z, width, 0.16, 0, 0, Math.PI * 2);
      g.fill();
      for (let i = 0; i < 24; i++) {
        g.fillStyle = verge[i % 3];
        g.fillRect(x + (rnd() - 0.5) * width * 2, z + (rnd() - 0.5) * 0.53, 0.05 + rnd() * 0.12, 0.09);
      }
    }
    // Drain grate below the kerb, papers collecting downstream.
    const x = 4 + rnd() * (B - 8);
    g.fillStyle = '#515249';
    g.fillRect(x, -0.62, 1.1, 0.52);
    g.fillStyle = '#171c1c';
    for (let i = 0; i < 7; i++) g.fillRect(x + 0.08 + i * 0.14, -0.56, 0.085, 0.39);
    for (let i = 0; i < 6; i++) {
      g.save();
      g.translate(x + 1 + rnd() * 2, -0.25 - rnd() * 1.6);
      g.rotate(rnd() * 4);
      g.fillStyle = i % 2 ? '#c9c4adbb' : '#998875bb';
      g.fillRect(0, 0, 0.23, 0.32);
      g.fillStyle = '#3d3b3888';
      g.fillRect(0.03, 0.03, 0.17, 0.06);
      g.fillRect(0.03, 0.15, 0.12, 0.03);
      g.restore();
    }
    g.restore();
  }
  if (kind === 'safehouse') {
    for (let n = 0; n < 60; n++) {
      const x = rnd() * B,
        z = rnd() * B;
      const mark = g.createRadialGradient(x, z, 0, x, z, 2.7);
      mark.addColorStop(0, n % 2 ? '#392f2355' : '#977a4c38');
      mark.addColorStop(1, '#392f2300');
      g.fillStyle = mark;
      g.fillRect(x - 2.7, z - 2.7, 5.4, 5.4);
    }
  }
  if (green) {
    for (let i = 0; i < 800; i++) {
      g.fillStyle = i % 2 ? '#17201666' : '#80834555';
      g.fillRect(2 + rnd() * (B - 4), 2 + rnd() * (B - 4), 0.08 + rnd() * 0.35, 0.08 + rnd() * 0.19);
    }
  }
}

// Local coordinates: +z always faces the street. Each floor plan keeps a
// two-metre route through the entrance. Only walls and furniture block movement.
export function cottage({ box, collider, roof, cutaway, x, z, w, d, front, color, burnt, variant }) {
  const X = w / 2,
    Z = d / 2,
    H = 3.05;
  const timber = burnt ? 0x3f3936 : 0x77573e,
    trim = burnt ? 0x564c41 : 0xbab39b;
  const part = (a, b, c, u, v, t, col, rot) => box(a, b, c, x + u, v, z + front * t, col, rot);
  function solid(a, b, c, u, t, col) {
    // A low sill stays visible when the camera-side wall drops away.
    if (b === H && ((u > 0 && c === d) || t * front > 0)) {
      part(a, 0.36, c, u, 0.18, t, col);
      cutaway(() => part(a, b - 0.36, c, u, 0.18 + b / 2, t, col));
    } else part(a, b, c, u, b / 2, t, col);
    collider(x + u - a / 2, z + front * t - c / 2, x + u + a / 2, z + front * t + c / 2, b);
  }
  // Worn boards and a separate tiled kitchen.
  for (let i = 0; i < 14; i++)
    part(
      w,
      0.045,
      d / 14 - 0.008,
      0,
      0.022,
      ((i - 6.5) * d) / 14,
      burnt ? 0x423735 : [0x85694d, 0x977558, 0x927154, 0x82634b][i % 4],
    );
  part(2.5, 0.015, 2.1, X - 1.35, 0.05, -Z + 1.16, 0x98937f);
  for (let j = 0; j < 6; j++) part(0.02, 0.015, 2.1, X - 2.6 + j * 0.49, 0.06, -Z + 1.16, 0x5c6156);
  for (let j = 0; j < 5; j++) part(2.5, 0.015, 0.02, X - 1.35, 0.06, -Z + 0.13 + j * 0.5, 0x5c6156);
  solid(w, H, 0.18, 0, -Z, color);
  for (const s of [-1, 1]) {
    solid(0.18, H, d, s * X, 0, color);
    const a = X - 1.04,
      u = s * (1.04 + a / 2);
    solid(a, H, 0.18, u, Z, color);
    const facade = front > 0 ? cutaway : (draw) => draw();
    facade(() => {
      part(0.13, 2.43, 0.25, s * 1.04, 1.215, Z, trim);
      for (const face of [-1, 1]) {
        part(1.38, 1.18, 0.06, u, 1.62, Z + face * 0.12, trim);
        part(1.24, 1.03, 0.06, u, 1.62, Z + face * 0.16, 0x273437);
        part(0.055, 1.1, 0.07, u, 1.62, Z + face * 0.2, trim);
        part(1.48, 0.08, 0.32, u, 1.04, Z + face * 0.23, trim);
        if (burnt || s === 1)
          for (let j = 0; j < 2; j++)
            part(1.6, 0.16, 0.07, u, 1.38 + j * 0.47, Z + face * 0.26, timber, { rotZ: j ? 0.18 : -0.24 });
      }
    });
    part(0.075, 0.13, d, s * (X - 0.12), 0.095, 0, timber);
  }
  const lintel = () => {
    part(2.1, 0.62, 0.18, 0, H - 0.31, Z, color);
    part(2.24, 0.13, 0.31, 0, 2.42, Z, trim);
  };
  if (front > 0) cutaway(lintel);
  else lintel();
  part(2.12, 0.04, 0.75, 0, 0.023, Z + 0.28, 0x82796b);
  // Water stains, cupboard pulls and the backs of the broken shutters.
  part(w, 0.13, 0.075, 0, 0.1, -Z + 0.12, timber);
  for (let j = 0; j < 5; j++)
    part(0.055, 0.5 + j * 0.21, 0.04, -X + 0.32 + j * 0.1, H - 0.4 - j * 0.1, -Z + 0.11, timber);
  part(1.26, 0.72, 0.055, -X + 1.1, 1.79, -Z + 0.13, timber);
  part(1.11, 0.58, 0.055, -X + 1.1, 1.79, -Z + 0.17, 0x867f62);
  part(1.11, 0.22, 0.055, -X + 1.1, 1.61, -Z + 0.2, 0x414d3c);
  // Split living room and kitchenette. Furniture sits against the perimeter.
  solid(1.56, 0.41, 0.81, -X + 0.99, -Z + 0.72, timber);
  part(1.56, 0.65, 0.2, -X + 0.99, 0.64, -Z + 0.39, 0x434938);
  for (const side of [-1, 1]) part(0.72, 0.16, 0.62, -X + 0.99 + side * 0.37, 0.49, -Z + 0.8, 0x62684e);
  solid(0.74, 1.81, 0.74, X - 0.58, -Z + 0.53, 0xaaa996);
  part(0.58, 0.055, 0.065, X - 0.58, 1.31, -Z + 0.91, 0x414742);
  part(0.055, 0.38, 0.06, X - 0.81, 0.98, -Z + 0.92, 0x54524b);
  solid(1.24, 0.81, 0.65, X - 1.63, -Z + 0.52, timber);
  part(1.31, 0.1, 0.71, X - 1.63, 0.85, -Z + 0.52, 0xc3bda6);
  for (const side of [-1, 1]) {
    part(0.54, 0.61, 0.045, X - 1.63 + side * 0.3, 0.43, -Z + 0.86, trim);
    part(0.15, 0.035, 0.035, X - 1.63 + side * 0.3, 0.61, -Z + 0.9, 0x232626);
  }
  part(0.59, 0.02, 0.41, X - 1.63, 0.91, -Z + 0.52, 0x3f4b48);
  part(0.06, 0.25, 0.065, X - 1.63, 1.03, -Z + 0.27, 0x7b817e);
  part(1.8, 0.018, 1.52, -X + 1.34, 0.058, 0.34, variant % 2 ? 0x753b30 : 0x495860);
  for (const s of [-1, 1]) part(1.69, 0.01, 0.07, -X + 1.34, 0.07, 0.34 + s * 0.63, 0xb39871);
  // Roof, fascia and chimney are a single independent cutaway.
  return roof(x, z, w, d, H, burnt, variant);
}
