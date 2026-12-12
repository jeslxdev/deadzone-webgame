import test from 'node:test';
import assert from 'node:assert/strict';
import { Sight } from '../js/sight.js';

const start = { x: 0, z: 0 };
const wall = { minX: -1, maxX: 1, minZ: 1, maxZ: 1.15, h: 3 };

test('A parede bloqueia até alvos próximos e não esconde quem saiu da esquina', () => {
  const view = new Sight();
  view.update(start, 0, 1, [wall]);
  assert.equal(view.sees({ x: 0, z: 2 }), false);
  assert.equal(view.sees({ x: 5, z: 3 }), true);
  assert.ok(view.outline.every(Number.isFinite));
});

test('A lanterna estende o alcance à noite e acompanha a direção do jogador', () => {
  const view = new Sight();
  view.update(start, 0, 0, []);
  assert.equal(view.sees({ x: 0, z: 9 }), true);
  assert.equal(view.sees({ x: 7, z: 7 }), false);
  assert.equal(view.sees({ x: 0, z: -2 }), true);
  assert.equal(view.sees({ x: 0, z: -4 }), false);
  view.update(start, Math.PI, 0, []);
  assert.equal(view.sees({ x: 0, z: 9 }), false);
  view.update(start, 0, 1, []);
  assert.equal(view.sees({ x: 7, z: 7 }), true);
  assert.equal(view.sees({ x: 0, z: 20 }), true);
});

test('Agachar atrás de cobertura baixa impede enxergar por cima', () => {
  const view = new Sight();
  const cover = [{ ...wall, h: 1.35 }];
  view.update(start, 0, 1, cover);
  assert.equal(view.sees({ x: 0, z: 4 }), true);
  view.update(start, 0, 1, cover, 1.25);
  assert.equal(view.sees({ x: 0, z: 4 }), false);
});
