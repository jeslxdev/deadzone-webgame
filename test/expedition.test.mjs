import test from 'node:test';
import assert from 'node:assert/strict';
import { MAPS, CONTAINERS, defaultAppearance } from '../js/data.js';
import { Survival, expedition, roomMap, lootXp, rankAt } from '../js/expedition.js';
import { createProfile, rollLoot, itemInfo } from '../js/rpg.js';
import authority from '../authority.js';

const player = { name: 'Teste', cls: 'samurai', appearance: defaultAppearance() };

test('A sala recria a mesma zona e o modo sem alterar o mapa original', () => {
  for (const map of MAPS) {
    const arcade = expedition(map), simulator = expedition(map, true);
    assert.equal(arcade.blocks, map.blocks + 1);
    assert.equal(simulator.blocks, map.blocks + 3);
    for (const m of [arcade, simulator]) assert.deepEqual(roomMap(m.roomId), m);
  }
  assert.equal(roomMap('inexistente'), undefined);
});

test('Carga aumenta fadiga, parada recupera e provisões aliviam as necessidades', () => {
  const full = new Survival(), light = new Survival();
  full.moving = light.moving = true;
  full.tick(60, 60, false, 1);
  light.tick(60, 60, false, 0);
  assert.ok(full.fatigue > light.fatigue && full.pace < light.pace);
  full.moving = false;
  full.tick(20, 80, true, 1);
  assert.equal(full.fatigue, 0);
  assert.ok(full.use('food') && full.use('water'));
  assert.equal(full.water, 0);
  full.collect('militar');
  assert.equal(full.food, 1);
  assert.equal(full.water, 1);
  assert.equal(full.tick(600, 680, false, 0), true);
  assert.equal(full.day, 2);
  assert.ok(full.critical);
  assert.ok(full.use('food') && full.use('water'));
  assert.equal(full.critical, false);
});

test('Todas as tabelas mantêm o número de itens e identificadores válidos', () => {
  const p = createProfile(player);
  for (const [type, def] of Object.entries(CONTAINERS)) {
    for (let i = 0; i < 50; i++) {
      const items = rollLoot(type, 1, p);
      const count = items.filter(it => it.kind !== 'weapon').length;
      assert.ok(count >= def.rolls[0] && count <= def.rolls[1]);
      for (const it of items) assert.ok(itemInfo(it).name);
    }
  }
});

test('Servidor reconhece os modos e concede XP por recipiente e marco sem duplicação', async () => {
  await authority.init();
  for (const survival of [true, false]) {
    const p = createProfile(player);
    const run = authority.startRun('test', p, expedition(MAPS[0], survival).roomId, false);
    assert.equal(run.survival, survival);
    assert.equal(run.map.id, MAPS[0].id);
    for (let idx = 0; idx < 5; idx++) {
      run.lastLoot = 0;
      const claim = { kind: 'loot', ctype: 'carro', idx };
      const reward = authority.claim(run, p, claim);
      assert.equal(reward.xp, lootXp('carro', idx + 1));
      assert.throws(() => authority.claim(run, p, claim), /saqueado/);
    }
    assert.equal(p.xp, 53);
    assert.equal(rankAt(run.loot.size), 1);
    assert.equal(rankAt(55), 4);
  }
});
