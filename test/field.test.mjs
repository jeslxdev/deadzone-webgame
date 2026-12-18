import test from 'node:test';
import assert from 'node:assert/strict';
import { collisionIndex, cottage } from '../js/district.js';
import { skillInfo, beginAction, advanceAction } from '../js/techniques.js';
import { SKILLS } from '../js/data.js';

const actor = () => ({
  game: { survival: { fatigue: 0 }, hud: { toast() {} } },
  w: { rate: 2.6 },
  stats: { atkSpeed: 1 },
  swingDir: 1,
  pos: { x: 0, z: 0 },
  ammo: 2,
});
const aim = { x: 0, z: 4 };

test('as duas modalidades reconhecem as mesmas habilidades aprendidas', () => {
  for (const [id, arcade] of Object.entries(SKILLS)) {
    assert.equal(skillInfo(id, false), arcade);
    const sim = skillInfo(id, true);
    assert.ok(sim.wind > 0 && sim.recover > 0 && sim.cost >= 0 && sim.pose);
    assert.equal(sim.cls, arcade.cls);
    assert.equal(sim.cd, arcade.cd);
  }
});

test('só há dano no contato e o corte duplo independe da taxa de quadros', () => {
  for (const dt of [1 / 24, 1 / 60, 1 / 144, 0.9]) {
    const p = actor();
    assert.ok(beginAction(p, 'milcortes', 2, 0, aim));
    const hits = [];
    const hit = (_, a) => hits.push(a.stage);
    advanceAction(p, 0.16, hit);
    assert.deepEqual(hits, []);
    for (let t = 0; t < 1.25; t += dt) advanceAction(p, dt, hit);
    assert.deepEqual(hits, [1, 2]);
    assert.equal(p.action, null);
  }
});

test('cansaço atrasa ataques e reserva de munição limita o tiro duplo', () => {
  const p = actor(),
    q = actor();
  p.game.survival.fatigue = 98;
  assert.equal(beginAction(p, 'tempestade', 1, 0, aim), false);
  assert.ok(beginAction(p, 'strike', 1, 0, aim));
  assert.ok(beginAction(q, 'strike', 1, 0, aim));
  assert.ok(p.action.duration > q.action.duration);
  const gun = actor();
  assert.equal(beginAction(gun, 'rajada', 1, 0, aim), false);
  gun.isGun = true;
  gun.ammo = 1;
  assert.equal(beginAction(gun, 'rajada', 1, 0, aim), false);
  gun.ammo = 2;
  assert.ok(beginAction(gun, 'rajada', 1, 0, aim));
  assert.equal(beginAction(gun, 'torreta', 1, 0, aim), false);
});

test('a grade preserva a ordem e todos os obstáculos que podem tocar o personagem', () => {
  const boxes = Array.from({ length: 125 }, (_, i) => {
    const x = ((i * 17) % 62) - 31,
      z = ((i * 13) % 61) - 30;
    return { minX: x, maxX: x + (i % 9), minZ: z, maxZ: z + 1 };
  });
  const nearby = collisionIndex(boxes, 32);
  for (let x = -32; x <= 32; x += 1.25)
    for (let z = -32; z <= 32; z += 1.25) {
      for (const r of [0, 0.45, 1.1, 2, 3]) {
        const touches = (b) => x + r >= b.minX && x - r <= b.maxX && z + r >= b.minZ && z - r <= b.maxZ;
        assert.deepEqual(nearby(x, z, r).filter(touches), boxes.filter(touches));
      }
    }
});

test('o acesso à sala fica livre nas duas orientações das casas', () => {
  for (const front of [1, -1])
    for (const w of [6.2, 7.1]) {
      const solids = [];
      cottage({
        x: 0,
        z: 0,
        w,
        d: 6,
        front,
        variant: 1,
        box() {},
        roof() {},
        cutaway: (fn) => fn(),
        collider: (...b) => solids.push(b),
      });
      const blocked = (x, z) =>
        solids.some(([a, b, c, d]) => x + 0.45 > a && x - 0.45 < c && z + 0.45 > b && z - 0.45 < d);
      for (let i = 0; i <= 45; i++) assert.ok(!blocked(0, (front * i) / 10));
      assert.ok(blocked(1.7, front * 3));
      assert.ok(blocked(0, -front * 3));
    }
});
