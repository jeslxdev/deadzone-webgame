// Índices do layout standard da Gamepad API (Xbox USB e Bluetooth).
const normal = ['Space', 'ShiftLeft', 'KeyE', 'KeyX'];
const skills = ['KeyQ', 'KeyF', 'KeyG', 'KeyV'];
const keys = { 5:'KeyR', 8:'Tab', 9:'Escape', 10:'KeyH', 11:'KeyB',
  12:'Digit1', 13:'Digit2', 14:'Digit3', 15:'Digit4' };

export function stick(x = 0, y = 0, curve = 1) {
  const r = Math.hypot(x, y);
  if (r <= 0.17) return [0, 0];
  const k = ((Math.min(1, r) - 0.17) / 0.83) ** curve / r;
  return [x * k, y * k];
}

export function controller() {
  let previous = [], index = null;
  const held = new Set(), pressed = new Set();
  const state = { held, pressed, active:false, aim:[0,1] };
  return function poll(pads, blocked = false) {
    const devices = Array.from(pads).filter(p => p?.connected && p.mapping === 'standard');
    const pad = devices.find(p => p.index === index) ?? devices[0];
    state.lost = index !== null && pad?.index !== index && state.active;
    if (index !== pad?.index) previous = [];
    index = pad?.index ?? null;
    const axes = blocked ? [] : pad?.axes ?? [];
    state.move = stick(axes[0], axes[1]);
    state.look = stick(axes[2], axes[3], 1.5);
    const down = pad?.buttons.map(b => b.pressed) ?? [];
    state.hit = down.map((v, i) => !blocked && v && !previous[i]);
    previous = down;
    held.clear();
    pressed.clear();
    if (!pad || blocked) state.active = false;
    if (state.hit.some(Boolean) || state.move.some(Boolean) || state.look.some(Boolean)) state.active = true;
    if (!blocked) down.forEach((v, i) => {
      if (!v) return;
      const code = i < 4 ? (down[4] ? skills : normal)[i] : keys[i];
      if (code) held.add(code);
      if (code && state.hit[i]) pressed.add(code);
    });
    state.modifier = !!down[4];
    state.attack = !blocked && !!down[7];
    state.heavy = !blocked && !!down[6];
    if (state.look.some(Boolean)) {
      const [x,y] = state.look, length = Math.hypot(x,y);
      state.aim = [x / length, y / length];
    }
    return state;
  };
}

const poll = controller();
let unavailable = false, lastRoot;
function keyboard() {
  document.body.classList.remove('using-pad');
  lastRoot = null;
}
if (typeof window !== 'undefined') {
  for (const event of ['keydown', 'pointerdown', 'pointermove']) window.addEventListener(event, keyboard);
}

function navigate(root, hit) {
  const step = hit[12] || hit[14] ? -1 : hit[13] || hit[15] ? 1 : 0;
  if (!step && !hit[0] && root === lastRoot) return;
  const options = [...root.querySelectorAll('button:enabled,input:enabled,select:enabled,[tabindex="0"]')]
    .filter(b => b.getClientRects().length && getComputedStyle(b).visibility !== 'hidden');
  if (!options.length) return;
  let i = options.indexOf(document.activeElement);
  if (i < 0) i = Math.max(0, options.findIndex(b => b.matches('[data-go], [data-act="play"], [data-act="new"], [data-act="resume"]')));
  else if (step) i = (i + step + options.length) % options.length;
  lastRoot = root;
  const target = options[i];
  target.focus({preventScroll:true});
  target.scrollIntoView({block:'nearest', inline:'nearest'});
  if (hit[0]) target.click();
}

export function updateController(app, dt) {
  if (unavailable || !navigator.getGamepads) return;
  let pads;
  try { pads = navigator.getGamepads(); } catch { unavailable = true; pads = []; }
  const pad = poll(pads, document.hidden || !document.hasFocus());
  const game = app.screenName === 'game' ? app.screen : null;
  if (game) game.input.pad = null;
  if (pad.lost) {
    keyboard();
    if (game && !game.uiBlocking) game.hud.togglePause(true);
  }
  if (!pad.active) return;
  if (pad.hit.some(Boolean) || pad.move.some(Boolean) || pad.look.some(Boolean))
    document.body.classList.add('using-pad');
  if (!document.body.classList.contains('using-pad')) return;
  const hit = pad.hit;
  const settings = document.getElementById('settings-modal');
  if (settings) {
    if (hit[1] || hit[9]) settings.querySelector('#set-close')?.click();
    else navigate(settings, hit);
    return;
  }
  if (!game || game.uiBlocking) {
    if (game?.paused && (hit[9] || hit[1])) return game.hud.togglePause(false);
    if (game?.invOpen && (hit[8] || hit[1] || hit[9])) return game.hud.toggleInventory(false);
    const root = document.querySelector('.id-gate, dialog[open], .modal:not(.hidden)') || app.screen.root || document.body;
    if (hit[1]) root.querySelector('.mm-x,[data-act="close"],[aria-label="Fechar"]')?.click();
    else navigate(root, hit);
    return;
  }
  lastRoot = null;
  const input = game.input;
  input.pad = pad;
  if (game.survival && hit[10] && !pad.modifier) {
    pad.pressed.delete('KeyH');
    pad.pressed.add('KeyZ');
  }
  if (game.fps) {
    input.lookDX += pad.look[0] * dt * 1130;
    input.lookDY += pad.look[1] * dt * 820;
  }
}
