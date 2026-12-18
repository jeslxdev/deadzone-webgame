import { SKILLS } from './data.js';

// Stable ids preserve assigned slots, progression and the server's rank checks.
// [name, description, pose, preparation in seconds, recovery, fatigue]
const techniques = {
  investida: ['Estocada', 'Avance um passo e perfure o alvo à frente.', 'thrust', 0.19, 0.31, 5],
  tempestade: ['Abrir espaço', 'Empurre a horda à sua frente com os dois braços.', 'push', 0.23, 0.42, 7],
  onda: ['Varredura', 'Corte em arco curto, sem atravessar paredes.', 'slash', 0.29, 0.39, 6],
  sismico: ['Quebra-guarda', 'Desça a arma com força e atordoe de perto.', 'chop', 0.46, 0.5, 9],
  milcortes: ['Corte duplo', 'Dois ataques alternados, mantendo a direção inicial.', 'slash', 0.18, 0.57, 8],
  furia: ['Segundo fôlego', 'Pare e recupere parte da fadiga.', 'rest', 1.25, 0.25, 0],
  granada: [
    'Arremesso',
    'Arremesse uma granada até 9 m em área livre. A explosão atrai a horda.',
    'throw',
    0.44,
    0.4,
    6,
  ],
  rajada: ['Tiro duplo', 'Dois disparos rápidos, consumindo duas balas.', 'aim', 0.18, 0.35, 3],
  chumbo: ['Tiro de contenção', 'Dispare para afastar um inimigo de perto. Gasta uma bala.', 'aim', 0.24, 0.37, 3],
  mina: ['Armadilha', 'Ajoelhe e arme uma mina aos seus pés.', 'place', 0.95, 0.36, 5],
  perfurante: [
    'Tiro alinhado',
    'Firme os pés para um tiro preciso e perfurante. Gasta uma bala.',
    'aim',
    0.62,
    0.34,
    4,
  ],
  torreta: [
    'Isca sonora',
    'Jogue uma lata para desviar a atenção dos infectados que ainda não o viram.',
    'throw',
    0.35,
    0.36,
    3,
  ],
  chute: ['Chute', 'Afaste os infectados que estão ao alcance do pé.', 'kick', 0.22, 0.38, 5],
  grito: ['Provocar', 'Faça barulho para atrair infectados até sua posição.', 'call', 0.25, 0.44, 2],
  adrenalina: [
    'Respiração',
    'Controle o fôlego para aliviar a fadiga e ganhar velocidade por alguns segundos.',
    'rest',
    0.66,
    0.22,
    0,
  ],
};
export function skillInfo(id, simulation) {
  const skill = SKILLS[id];
  if (!simulation || !skill) return skill;
  const [name, desc, pose, wind, recover, cost] = techniques[id];
  return { ...skill, name, desc, pose, wind, recover, cost };
}

export function beginAction(p, id, rank, angle, target) {
  const sim = p.game.survival;
  if (
    !sim ||
    p.action ||
    p.airborne ||
    p.dashT > 0 ||
    p.swapT > 0 ||
    p.reloadT > 0 ||
    p.atkCd > 0 ||
    p.game.channel ||
    p.dead ||
    p.game.uiBlocking
  )
    return false;
  const basic = id === 'strike' || id === 'heavy';
  const heavy = id === 'heavy';
  const spec = basic
    ? {
        pose: heavy ? (p.isGun ? 'push' : 'chop') : 'slash',
        wind: heavy ? 0.32 : 0.19,
        recover: heavy ? 0.47 : 0.26,
        cost: heavy ? 4 : 1.5,
      }
    : skillInfo(id, true);
  const warn = (msg) => {
    p.game.hud.toast(msg, 'warn', 1300);
    return false;
  };
  if (spec.pose === 'aim' && !p.isGun) return warn('Equipe uma arma de fogo [X]');
  if (!basic && ['slash', 'thrust', 'chop'].includes(spec.pose) && p.isGun) return warn('Equipe uma lâmina [X]');
  if (spec.pose === 'aim' && p.ammo < (id === 'rajada' ? 2 : 1)) return warn('Recarregue a arma [R]');
  if (!basic && spec.cost && sim.fatigue + spec.cost > 100) return warn('Pare para recuperar o fôlego');
  const exertion = 1 + sim.fatigue * 0.004;
  const scale = basic ? exertion * Math.max(0.84, Math.min(1.65, 2.6 / (p.w.rate * p.stats.atkSpeed))) : exertion;
  const wind = spec.wind * scale,
    duration = wind + spec.recover * scale;
  p.action = {
    id,
    rank,
    angle,
    pose: spec.pose,
    wind,
    duration,
    t: 0,
    stage: 0,
    distance: Math.min(9, Math.hypot(target.x - p.pos.x, target.z - p.pos.z)),
  };
  p.atkCd = duration;
  p.quiet = false;
  p.swingDir *= -1;
  sim.fatigue = Math.min(100, sim.fatigue + spec.cost);
  return true;
}

// Dispatch precisely once per contact, even if a slow frame crosses two events.
export function advanceAction(p, dt, contact) {
  const a = p.action;
  if (!a) return;
  a.t += dt;
  if (!a.stage && a.t >= a.wind) {
    a.stage = 1;
    contact(p, a);
  }
  if (
    a.stage === 1 &&
    (a.id === 'rajada' || a.id === 'milcortes') &&
    a.t >= a.wind + (a.id === 'rajada' ? 0.115 : 0.265)
  ) {
    a.stage = 2;
    p.swingDir *= -1;
    contact(p, a);
  }
  if (a.t >= a.duration) p.action = null;
}

// Short arcs, weight transfer, then a return to guard. This pass runs after IK.
export function actionPose(r, a) {
  let k = Math.min(1, a.t / a.wind);
  let down = Math.max(0, (a.t - a.wind) / (a.duration - a.wind));
  const hold = k * (1 - down * down);
  if (a.id === 'milcortes' && a.t > a.wind + 0.11) {
    k = Math.min(1, (a.t - a.wind - 0.11) / 0.155);
    down = Math.max(0, (a.t - a.wind - 0.265) / (a.duration - a.wind - 0.265));
  }
  const pulse = Math.sin(Math.PI * 0.5 * Math.max(0, k - down));
  const hit = pulse;
  const arm = (side, x, y, bend) => {
    const limb = r['arm' + side],
      joint = r['elbow' + side];
    limb.rotation.x += (x - limb.rotation.x) * hold;
    limb.rotation.y += (y - limb.rotation.y) * hold;
    joint.rotation.x += (bend - joint.rotation.x) * hold;
  };
  r.torso.rotation.x += 0.18 * pulse;
  r.kneeL.rotation.x += 0.27 * pulse;
  r.legL.rotation.x -= 0.32 * pulse;
  if (a.pose === 'aim') {
    r.body.position.y -= 0.09 * hold;
    r.kneeR.rotation.x += 0.4 * hold;
  } else if (a.pose === 'kick') {
    r.legR.rotation.x = -1.5 * hit;
    r.kneeR.rotation.x = 1.1 * (1 - hit);
    r.torso.rotation.x -= 0.48 * hit;
  } else if (a.pose === 'rest' || a.pose === 'place') {
    const bend = a.pose === 'place' ? 0.41 : 0.13;
    r.body.position.y -= bend * hold;
    r.kneeR.rotation.x += bend * 3.4 * hold;
    r.legL.rotation.x -= bend * 1.55 * hold;
    r.torso.rotation.x += 0.48 * hold;
    arm('R', -0.49, 0.1, -0.26);
    arm('L', -0.37, -0.1, -0.33);
  } else if (a.pose === 'throw' || a.pose === 'chop') {
    const sweep = Math.max(0, Math.min(1, (k - 0.65) * 2.86 + down));
    arm('R', -2.99 + 1.88 * sweep, 0.13, -0.46 + 0.39 * sweep);
    arm('L', -1.15, -0.21, -0.6);
    r.torso.rotation.x += (-0.4 + 0.66 * sweep) * hold;
  } else if (a.pose === 'call') {
    arm('L', -1.09, -0.3, -1.92);
    r.torso.rotation.x -= 0.39 * hold;
  } else if (a.pose === 'push' || a.pose === 'thrust') {
    arm('R', -1.5, 0.02, -1.4 * (1 - hit));
    arm('L', -1.5, -0.13, -1.4 * (1 - hit));
    r.torso.rotation.x += 0.21 * hit;
  } else {
    const turn = (a.id === 'milcortes' && a.t > a.wind + 0.11 ? -1 : 1) * (1.25 - 1.5 * k - 0.9 * down);
    arm('R', -1.7, turn, -0.63 + 0.58 * hit);
    arm('L', -0.81, -0.47, -0.94);
    r.torso.rotation.y += turn * hold;
  }
}
