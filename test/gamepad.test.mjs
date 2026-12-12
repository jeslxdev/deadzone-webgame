import test from 'node:test';
import assert from 'node:assert/strict';
import { controller, stick } from '../js/gamepad.js';
import { groundDirection } from '../js/expedition.js';

function xbox() {
  return { connected:true, index:1, mapping:'standard', axes:[0,0,0,0],
    buttons:Array.from({length:17}, () => ({pressed:false})) };
}

test('Analógicos ignoram deriva e normalizam diagonais', () => {
  assert.deepEqual(stick(.1,-.1), [0,0]);
  assert.ok(Math.abs(Math.hypot(...stick(1,1)) - 1) < 1e-6);
  assert.ok(stick(.5,0,1.5)[0] < stick(.5,0)[0]);
  assert.deepEqual(groundDirection(1,0,true), [Math.SQRT1_2,-Math.SQRT1_2]);
  assert.deepEqual(groundDirection(0,-1,true), [-Math.SQRT1_2,-Math.SQRT1_2]);
  assert.deepEqual(groundDirection(0,-1,false), [0,-1]);
});

test('X sustenta o saque, LB + X aciona a habilidade sem repetir', () => {
  const read = controller(), pad = xbox();
  pad.buttons[2].pressed = true;
  assert.ok(read([null,pad]).pressed.has('KeyE'));
  const held = read([null,pad]);
  assert.ok(held.held.has('KeyE'));
  assert.ok(!held.pressed.has('KeyE'));
  pad.buttons[2].pressed = false;
  read([pad]);
  pad.buttons[2].pressed = pad.buttons[4].pressed = true;
  const combo = read([pad]);
  assert.ok(combo.pressed.has('KeyG'));
  assert.ok(!combo.held.has('KeyE'));
  assert.ok(!read([pad]).pressed.has('KeyG'));
});

test('Mira persistente, gatilhos e desconexão sem entradas residuais', () => {
  const read = controller(), pad = xbox();
  pad.axes = [1,0,0,-1];
  pad.buttons[7].pressed = true;
  assert.ok(read([pad]).attack);
  pad.axes.fill(0);
  assert.deepEqual(read([pad]).aim, [0,-1]);
  const lost = read([]);
  assert.ok(lost.lost && !lost.attack && !lost.heavy);
  assert.deepEqual(lost.move, [0,0]);
  assert.ok(!read([]).lost);
});

test('Sem foco não há movimento, ataque nem ativação de menus', () => {
  const read = controller(), pad = xbox();
  pad.buttons[7].pressed = pad.buttons[9].pressed = true;
  pad.axes[1] = 1;
  const blocked = read([pad], true);
  assert.ok(!blocked.attack && !blocked.pressed.size && !blocked.active);
  assert.deepEqual(blocked.move, [0,0]);
  assert.ok(!read([pad]).pressed.has('Escape'));
});
