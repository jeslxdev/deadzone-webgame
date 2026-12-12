import { MAPS, CONTAINERS } from './data.js';

export function expedition(map, survival = false) {
  return {
    ...map, survival,
    roomId: map.id + (survival ? '-sim' : ''),
    blocks: map.blocks + (survival ? 3 : 1),
    density: map.density * (survival ? 0.52 : 1),
  };
}

export function roomMap(id) {
  const map = MAPS.find(m => id === m.id || id === m.id + '-sim');
  return map && expedition(map, id !== map.id);
}

export const supplies = {
  caixa: 'food', lixeira: 'food', carro: 'water', armario: 'water',
  militar: 'both', cofre: 'both', tesouro: 'both',
};
export const provisionNames = { food: 'ração', water: 'água', both: 'água e ração' };
export const rankAt = count => Math.min(4, Math.floor(count / 5));
export const lootXp = (type, count) => 4 + CONTAINERS[type].tier * 3 + (count % 5 === 0 ? 18 : 0);

export class Survival {
  hunger = 0;
  thirst = 0;
  fatigue = 0;
  food = 1;
  water = 1;
  hour = 8;
  day = 1;
  exposure = 0;
  moving = false;
  clockOffset = 0;
  dawns = 0;

  objective(count) {
    if (count < 5) return 'Busque suprimentos · ' + count + '/5';
    if (!this.dawns) return 'Sobreviva até as 06h';
    return 'Amanheceu · extraia na base ou continue';
  }

  collect(type) {
    const supply = supplies[type];
    if (supply === 'both' || supply === 'food') this.food = Math.min(6, this.food + 1);
    if (supply === 'both' || supply === 'water') this.water = Math.min(6, this.water + 1);
  }

  use(item) {
    const need = item === 'food' ? 'hunger' : 'thirst';
    if (!this[item] || this[need] < 5) return false;
    this[item]--;
    this[need] = Math.max(0, this[need] - 48);
    return true;
  }

  get critical() { return Math.max(this.thirst, this.hunger) >= 100; }
  get pace() {
    return 0.9 - this.fatigue * 0.0025 - (this.thirst >= 75 ? 0.12 : 0) - (this.hunger >= 75 ? 0.08 : 0);
  }

  tick(dt, time, safe, load) {
    const clock = 8 + (time + this.clockOffset) / 25;
    this.dawns = Math.floor((clock - 6) / 24);
    this.day = 1 + Math.floor(clock / 24);
    this.hour = clock % 24;
    const effort = this.moving ? 1.3 + load * 0.5 : 1;
    this.hunger = Math.min(100, this.hunger + dt * effort * 0.21);
    this.thirst = Math.min(100, this.thirst + dt * effort * 0.32);
    const strain = this.moving ? 0.62 + load * 0.65 : safe ? -6 : -1.7;
    this.fatigue = Math.max(0, Math.min(100, this.fatigue + dt * strain));
    this.exposure = this.critical ? this.exposure + dt : 0;
    if (this.exposure >= 2) {
      this.exposure -= 2;
      return true;
    }
    return false;
  }
}

// Base da câmera diagonal: direita da tela aponta para +X e -Z.
export function groundDirection(x, z, diagonal) {
  return diagonal ? [(x + z) * Math.SQRT1_2, (z - x) * Math.SQRT1_2] : [x, z];
}
