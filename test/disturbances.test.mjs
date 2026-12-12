import test from 'node:test';
import assert from 'node:assert/strict';
import { Disturbances, perceive, investigate } from '../js/disturbances.js';

function setup() {
  const z = { pos:{x:0,z:0}, facing:0, R:{aggro:19}, rank:'normal', wake(){this.aggro=true;} };
  const p = { pos:{x:0,z:7}, netShot:0, netAtk:0, vel:{x:5,z:0} };
  const g = { time:0, inSafe:()=>false, zombies:[z], world:{hasLOS:()=>true} };
  return {p,z,g};
}

test('A furtividade silencia passos. O ruído de combate atrai até a origem fixa',()=>{
  const {p,z,g}=setup(), sounds=new Disturbances();
  p.quiet=true;
  sounds.listen(g,p);
  assert.equal(z.search,undefined);
  p.netShot++;
  sounds.listen(g,p);
  p.pos.z=21;
  assert.equal(z.search.z,7);
  assert.deepEqual(investigate(z,g),[0,1]);
  g.time=30;
  investigate(z,g);
  assert.equal(z.search,null);
});

test('Parede abafa passos e impede detecção visual, mesmo de perto',()=>{
  const {p,z,g}=setup(), sounds=new Disturbances();
  g.world.hasLOS=()=>false;
  sounds.listen(g,p);
  assert.equal(z.search,undefined);
  p.pos.z=1;
  assert.equal(perceive(z,g,p,1,.1),false);
  assert.ok(!z.aggro);
});

test('Ao perder contato o infectado procura onde viu o jogador pela última vez',()=>{
  const {p,z,g}=setup();
  assert.ok(perceive(z,g,p,7,.1));
  g.world.hasLOS=()=>false;
  p.pos.x=9;
  perceive(z,g,p,11,.5);
  assert.equal(z.aggro,false);
  assert.equal(z.search.x,0);
  assert.equal(z.search.z,7);
});

test('Visão frontal, alcance noturno e segurança da base',()=>{
  const {p,z,g}=setup();
  p.pos.z=-6;
  assert.equal(perceive(z,g,p,6,.1),false);
  p.pos.z=16;
  g.visibilityLight=0;
  assert.equal(perceive(z,g,p,16,.1),false);
  g.inSafe=()=>true;
  p.netShot++;
  new Disturbances().listen(g,p);
  assert.ok(!z.search);
});
