// Everything drawn on the porcelain: pyrite cubes, the heap, the luck line and the streak.
const FONT = '"Mona Sans", system-ui, sans-serif';
export const INK = '#182622', SOFT = '#475752', RED = '#b5331f';
const still = matchMedia('(prefers-reduced-motion: reduce)');
export const calm = () => still.matches;

export function random(seed) {                // small seeded generator, so a redraw looks the same
  let a = seed >>> 0;
  return () => { a = a + 0x6d2b79f5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

export function fit(canvas) {
  const dpr = Math.min(2.5, devicePixelRatio || 1), w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  const c = canvas.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { c, w, h, dpr };
}

const footing = canvas => canvas.parentElement.querySelector('figcaption')?.offsetHeight || 0;
function sheet(w, h, dpr) {
  const s = document.createElement('canvas'); s.width = Math.ceil(w * dpr); s.height = Math.ceil(h * dpr);
  const c = s.getContext('2d'); c.scale(dpr, dpr); return [s, c];
}

// Pyrite grows in cubes with fine parallel lines on each face, turned a quarter turn on the next face.
const TONES = [['#c4b980', '#efe9c9', '#6d6843', '#8c8350'], ['#b9ae76', '#e6dfb9', '#625e3c', '#7f7747'], ['#cfc692', '#f6f2d9', '#77724c', '#989060'], ['#aea46d', '#ddd5ad', '#595636', '#756e42']];
const DEPTH = 0.34;

function cube(size, kind, dpr) {
  const d = size * DEPTH, pad = 2, [s, c] = sheet(size + d + pad * 2, size + d + pad * 2, dpr), rnd = random(kind * 97 + 5);
  const [front, top, side, low] = TONES[kind % TONES.length], across = kind % 2 === 0, tilt = 0.18 + rnd() * 0.2;
  c.translate(pad, pad + d);
  const trace = points => { c.beginPath(); points.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](...p)); c.closePath(); };
  const FRONT = [[0, 0], [size, 0], [size, size], [0, size]], TOP = [[0, 0], [d, -d], [size + d, -d], [size, 0]], SIDE = [[size, 0], [size + d, -d], [size + d, size - d], [size, size]];
  // Polished metal: a bright band slides across the face, with hard falls on either side.
  const metal = c.createLinearGradient(0, 0, size, size * (0.55 + tilt)); metal.addColorStop(0, front); metal.addColorStop(tilt, top); metal.addColorStop(tilt + 0.1, '#fdfbea'); metal.addColorStop(tilt + 0.2, front); metal.addColorStop(0.78, low); metal.addColorStop(1, front);
  trace(FRONT); c.fillStyle = metal; c.fill();
  const lid = c.createLinearGradient(0, 0, size + d, -d); lid.addColorStop(0, top); lid.addColorStop(0.55, '#fffef4'); lid.addColorStop(1, top); trace(TOP); c.fillStyle = lid; c.fill();
  const wall = c.createLinearGradient(size, 0, size + d, size); wall.addColorStop(0, low); wall.addColorStop(0.5, side); wall.addColorStop(1, '#43422a'); trace(SIDE); c.fillStyle = wall; c.fill();
  const stroke = (x1, y1, x2, y2, style, width) => { c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.strokeStyle = style; c.lineWidth = width; c.stroke(); };
  const lines = Math.max(4, Math.round(size / 2.6)), fine = Math.max(0.35, size / 90);
  for (let i = 1; i < lines; i++) {
    const t = (i + (rnd() - 0.5) * 0.9) / lines, from = rnd() < 0.4 ? rnd() * 0.5 : 0, to = rnd() < 0.4 ? 0.5 + rnd() * 0.5 : 1, dark = `rgba(66,64,34,${0.1 + rnd() * 0.24})`, light = `rgba(255,255,240,${0.18 + rnd() * 0.32})`;
    if (across) { stroke(from * size, t * size, to * size, t * size, dark, fine); stroke(from * size, t * size + fine, to * size, t * size + fine, light, fine); stroke(size + t * d, -t * d, size + t * d, size - t * d, 'rgba(30,30,14,.24)', fine); stroke(t * size, 0, t * size + d, -d, 'rgba(122,114,66,.24)', fine); }
    else { stroke(t * size, from * size, t * size, to * size, dark, fine); stroke(t * size + fine, from * size, t * size + fine, to * size, light, fine); stroke(size, t * size, size + d, t * size - d, 'rgba(30,30,14,.24)', fine); stroke(t * d, -t * d, size + t * d, -t * d, 'rgba(122,114,66,.24)', fine); }
  }
  const edge = Math.max(0.7, size / 38);
  c.lineJoin = 'round'; stroke(size, size, size + d, size - d, '#3b3a25', edge * 0.8); stroke(size + d, size - d, size + d, -d, '#4d4b30', edge * 0.8); stroke(0, size, size, size, '#55523a', edge * 0.8);
  stroke(0, size, 0, 0, 'rgba(255,255,244,.8)', edge); stroke(0, 0, size, 0, '#fffef2', edge); stroke(size, 0, size + d, -d, '#fffef2', edge * 0.8); stroke(size, 0, size, size, 'rgba(255,255,240,.55)', edge * 0.8); stroke(0, 0, d, -d, 'rgba(140,132,86,.8)', edge * 0.7); stroke(d, -d, size + d, -d, 'rgba(140,132,86,.8)', edge * 0.7);
  s.pad = pad; s.size = size; s.depth = d; return s;
}

function nugget(size, dpr) {                  // gold has no flat faces and no lines
  const [s, c] = sheet(size * 1.6, size * 1.6, dpr), rnd = random(11), n = 13, m = size * 0.8; c.translate(m, m);
  const pts = [...Array(n)].map((_, i) => { const a = i / n * Math.PI * 2, r = size * (0.5 + rnd() * 0.16) * (1 - 0.14 * Math.abs(Math.sin(a))); return [Math.cos(a) * r, Math.sin(a) * r]; });
  const path = k => { c.beginPath(); pts.forEach((p, i) => { const q = pts[(i + 1) % n], mx = (p[0] + q[0]) / 2 * k, my = (p[1] + q[1]) / 2 * k; if (!i) { const z = pts[n - 1]; c.moveTo((z[0] + p[0]) / 2 * k, (z[1] + p[1]) / 2 * k); } c.quadraticCurveTo(p[0] * k, p[1] * k, mx, my); }); c.closePath(); };
  const g = c.createRadialGradient(-size * 0.2, -size * 0.24, size * 0.04, 0, 0, size * 0.72); g.addColorStop(0, '#fff3b0'); g.addColorStop(0.3, '#ffcf33'); g.addColorStop(0.72, '#e39f00'); g.addColorStop(1, '#a86a00');
  path(1); c.fillStyle = g; c.fill(); c.strokeStyle = 'rgba(110,66,0,.5)'; c.lineWidth = 1; c.stroke(); c.save(); path(1); c.clip();
  for (let i = 0; i < 16; i++) { const a = rnd() * 6.3, r = rnd() * size * 0.42, q = size * (0.05 + rnd() * 0.1), x = Math.cos(a) * r, y = Math.sin(a) * r; c.beginPath(); c.arc(x, y, q, 0, 7); c.fillStyle = 'rgba(150,90,0,.22)'; c.fill(); c.beginPath(); c.arc(x - q * 0.25, y - q * 0.3, q * 0.7, 0, 7); c.fillStyle = 'rgba(255,238,150,.45)'; c.fill(); }
  c.restore(); s.centre = m; return s;
}

const sprites = new Map();
const sprite = (size, kind, dpr) => { const k = size + '|' + kind + '|' + dpr; if (!sprites.has(k)) sprites.set(k, kind === 'gold' ? nugget(size, dpr) : cube(size, kind, dpr)); return sprites.get(k); };
export function drawCube(c, x, y, size, kind, dpr, turn = 0) {       // x, y: centre of the front face
  const s = sprite(size, kind, dpr);
  c.save(); c.translate(x, y); if (turn) c.rotate(turn);
  if (kind === 'gold') c.drawImage(s, -s.centre, -s.centre, s.width / dpr, s.height / dpr);
  else c.drawImage(s, -size / 2 - s.pad, -size / 2 - s.depth - s.pad, s.width / dpr, s.height / dpr);
  c.restore();
}

// ---- The heap. A true histogram: sideways is the score, one cube is one try. ----
export function layout(sharpes, w, h, range, foot = 0) {
  const narrow = w < 560, left = narrow ? 14 : 34, right = w - (narrow ? 20 : 40), base = h - foot - 34, room = base - (narrow ? 96 : 84);
  const [lo, hi] = range, x = v => left + (v - lo) / (hi - lo) * (right - left);
  let best;
  for (let size = narrow ? 24 : 40; size >= 5; size -= 1) {
    const bins = Math.floor((right - left) / size), counts = new Map(), width = (hi - lo) / bins;
    const spots = sharpes.map(s => { const b = Math.min(bins - 1, Math.max(0, Math.floor((s - lo) / width))), n = counts.get(b) || 0; counts.set(b, n + 1); return [b, n]; });
    if (Math.max(...counts.values()) * size > room) continue;
    const rnd = random(3), step = (right - left) / bins;
    best = { size, x, base, lo, hi, left, right, narrow, w, h, spots: spots.map(([b, n], i) => ({ x: left + (b + 0.5) * step, y: base - (n + 0.5) * size, row: n, bin: b, kind: Math.floor(rnd() * 12), turn: (rnd() - 0.5) * 0.05, i })) };
    break;
  }
  return best;
}

function text(c, words, x, y, { size = 15, weight = 650, color = INK, align = 'left', halo = true } = {}) {
  c.font = `${weight} ${size}px ${FONT}`; c.textAlign = align; c.textBaseline = 'alphabetic';
  if (halo) { c.lineJoin = 'round'; c.lineWidth = 5; c.strokeStyle = '#f8faf9'; c.strokeText(words, x, y); }
  c.fillStyle = color; c.fillText(words, x, y); return c.measureText(words).width;
}

export function axis(c, l) {
  c.strokeStyle = '#8fa1a6'; c.lineWidth = 1; c.beginPath(); c.moveTo(l.left, l.base + 0.5); c.lineTo(l.right, l.base + 0.5); c.stroke();
  const rough = (l.hi - l.lo) / (l.narrow ? 4 : 6), tens = 10 ** Math.floor(Math.log10(Math.max(rough, 0.45))), step = rough <= 0.45 ? 0.5 : [1, 2, 5, 10].map(k => k * tens).find(k => k >= rough) || 1;
  for (let v = Math.ceil(l.lo / step) * step; v <= l.hi + 1e-9; v += step) { const x = l.x(v); c.beginPath(); c.moveTo(x, l.base); c.lineTo(x, l.base + 5); c.stroke(); text(c, v === 0 ? '0' : v.toFixed(1).replace('-', '−'), x, l.base + 21, { size: 13, weight: 450, color: SOFT, align: 'center', halo: false }); }
}

export function luckLine(c, l, value, alpha = 1) {
  if (!(value > 0)) return;
  const x = l.x(value), top = l.narrow ? 46 : 62; c.save(); c.globalAlpha = alpha;
  c.strokeStyle = RED; c.lineWidth = 2.5; c.beginPath(); c.moveTo(x, top); c.lineTo(x, l.base); c.stroke();
  const words = l.narrow ? ['Best to expect', 'from luck: ' + value.toFixed(2)] : ['Best to expect from', 'luck alone: ' + value.toFixed(2)], room = l.w - x - 8;
  const side = room > (l.narrow ? 92 : 150) ? 'left' : 'right', at = side === 'left' ? x + 9 : x - 9, y = top + 12;
  words.forEach((t, i) => text(c, t, at, y + i * (l.narrow ? 16 : 19), { size: l.narrow ? 13 : 15, color: RED, align: side })); c.restore();
}

export function bestLabel(c, l, spot, words, lift, dpr) {              // lift goes from 0 (in the heap) to 1 (held up)
  const s = Math.round(l.size * (1 + 0.55 * lift)), y = spot.y - lift * l.size * 2.1, x = spot.x + lift * l.size * 0.3;
  if (lift > 0) { c.fillStyle = '#f8faf9'; c.fillRect(spot.x - l.size / 2 + 1, spot.y - l.size / 2 + 1, l.size - 2, l.size - 2); c.save(); c.shadowColor = 'rgba(40,54,58,.4)'; c.shadowBlur = 12 * lift * dpr; c.shadowOffsetY = 7 * lift * dpr; drawCube(c, x, y, s, spot.kind, dpr); c.restore(); }
  else { c.strokeStyle = INK; c.lineWidth = 2; c.strokeRect(x - s / 2 - 3, y - s / 2 - s * DEPTH - 3, s * (1 + DEPTH) + 6, s * (1 + DEPTH) + 6); }
  text(c, words, x > l.w * 0.8 ? Math.min(x + s, l.w - 12) : x + s * 0.17, y - s * (0.5 + DEPTH) - 9, { size: l.narrow ? 13 : 16, weight: 700, align: x > l.w * 0.8 ? 'right' : 'center' });
  return [x, y, s];
}

export class Heap {
  constructor(canvas) { this.canvas = canvas; this.shown = 0; this.falling = []; this.lift = 0; this.hold = true; }
  set(sharpes, luck, range) { this.sharpes = sharpes; this.luck = luck; this.range = range; this.shown = 0; this.falling = []; this.lineAt = 0; this.still = null; this.lift = 0; this.resize(); }
  resize() { const { w, h } = fit(this.canvas); if (w < 40 || h < 40) return; this.l = layout(this.sharpes, w, h, this.range, footing(this.canvas)); this.still = null; }
  settled(dpr) {                               // cubes at rest are painted once and reused
    const at = this.shown - this.falling.length;
    if (!this.still || this.still.count !== at || this.still.dpr !== dpr) {
      const [s, c] = sheet(this.l.w, this.l.h, dpr); s.count = at; s.dpr = dpr;
      this.l.spots.slice(0, at).sort((a, b) => a.bin - b.bin || a.row - b.row).forEach(p => drawCube(c, p.x, p.y, this.l.size, p.kind, dpr, p.turn)); this.still = s;
    }
    return this.still;
  }
  bestAt(n) { let b = -1; for (let i = 0; i < n; i++) if (b < 0 || this.sharpes[i] > this.sharpes[b]) b = i; return b; }
  drop(count, now, spread) { const from = this.shown; this.shown = Math.min(this.sharpes.length, from + count); if (calm()) return; for (let i = from; i < this.shown; i++) this.falling.push({ i, at: now + (i - from) * spread, rest: 380 }); }
  sweep(t, to, size, kind) {                   // the losers slide off the tile and the winner stays
    const { c, w, h, dpr } = fit(this.canvas), l = this.l, e = t * t * (3 - 2 * t), [x, y, s] = this.held, b = l.spots[this.bestAt(this.shown)]; c.clearRect(0, 0, w, h);
    c.save(); c.globalAlpha = 1 - t * 0.35; c.translate(0, h * 1.05 * t * t); c.drawImage(this.settled(dpr), 0, 0, w, h); c.fillStyle = '#f8faf9'; c.fillRect(b.x - l.size / 2 + 1, b.y - l.size / 2 + 1, l.size - 2, l.size - 2); c.restore();
    c.save(); c.shadowColor = 'rgba(40,54,58,.38)'; c.shadowBlur = 12 * dpr; c.shadowOffsetY = 7 * dpr; c.translate(x + (to[0] - x) * e, y + (to[1] - y) * e); const k = (s + (size - s) * e) / size; c.scale(k, k); drawCube(c, 0, 0, size, kind, dpr); c.restore();
  }
  frame(now) {
    if (!this.l) this.resize(); if (!this.l) return false;
    const { c, w, h, dpr } = fit(this.canvas), l = this.l; c.clearRect(0, 0, w, h);
    const landed = this.falling.filter(f => now >= f.at + f.rest).length;
    if (landed) this.falling.splice(0, landed);            // they land in the order they were tried
    axis(c, l); c.drawImage(this.settled(dpr), 0, 0, w, h);
    for (const f of this.falling) { const t = (now - f.at) / f.rest; if (t < 0) continue; const p = l.spots[f.i], e = t * t; drawCube(c, p.x, -l.size + (p.y + l.size) * e, l.size, p.kind, dpr, p.turn + (1 - t) * 0.5 * (f.i % 2 ? 1 : -1)); }
    const visible = this.shown - this.falling.filter(f => now < f.at + f.rest).length, target = visible ? this.luck[visible - 1] : 0;
    this.lineAt += (target - this.lineAt) * (calm() ? 1 : 0.16); const moving = Math.abs(target - this.lineAt) > 0.002; if (!moving) this.lineAt = target;
    if (visible === this.sharpes.length) luckLine(c, l, this.lineAt);     // shown last, or it gives the answer away
    if (visible > 1) { const b = this.bestAt(visible); const all = visible === this.sharpes.length && !this.falling.length; if (all && this.hold) this.lift = calm() ? 1 : Math.min(1, this.lift + (1.02 - this.lift) * 0.14); this.held = bestLabel(c, l, l.spots[b], (all ? 'The best: ' : 'Best so far: ') + this.sharpes[b].toFixed(2), this.lift, dpr); if (all && this.hold && this.lift < 0.995) return true; }
    return this.falling.length > 0 || moving;
  }
}

// ---- The streak. The line a cube leaves is that strategy's growth, day by day. ----
const money = v => '$' + (v >= 100 ? Math.round(v).toLocaleString('en-US') : v.toFixed(2));
export class Streak {
  constructor(canvas) { this.canvas = canvas; }
  set(result, gold, kind) { this.r = result; this.kind = kind; this.gold = gold; this.p = 0; this.want = 0; this.painted = 0; this.resize(); }
  resize() {
    const { w, h, dpr } = fit(this.canvas); if (w < 40 || h < 40) return; const g = this.r.growth, narrow = w < 560; this.w = w; this.h = h; this.dpr = dpr; this.narrow = narrow;
    this.size = narrow ? 34 : 50; this.left = narrow ? 34 : 60; this.right = w - (narrow ? 38 : 66); this.top = narrow ? 92 : 124; this.bottom = h - footing(this.canvas) - (narrow ? 34 : 48);
    const logs = g.map(Math.log), lo = Math.min(...logs), hi = Math.max(...logs); this.logs = logs; this.lo = lo; this.hi = hi;
    [this.paint, this.pc] = sheet(w, h, dpr); const done = this.painted; this.painted = 0; this.rub(done);
  }
  at(i) { const n = this.r.growth.length - 1, k = Math.min(n, Math.max(0, i)), a = Math.floor(k), b = Math.min(n, a + 1), v = this.logs[a] + (this.logs[b] - this.logs[a]) * (k - a); return [this.left + k / n * (this.right - this.left), this.bottom - (v - this.lo) / (this.hi - this.lo || 1) * (this.bottom - this.top)]; }
  index(x) { return (x - this.left) / (this.right - this.left) * (this.r.growth.length - 1); }
  rub(to) {                                    // powder: many faint dabs, thinner where the cube skips
    const c = this.pc, split = this.r.split, wide = this.narrow ? 8 : 13, end = Math.floor(to);
    for (let i = this.painted; i < end; i++) {
      const [x1, y1] = this.at(i), [x2, y2] = this.at(i + 1), rnd = random(i * 131 + 7), len = Math.hypot(x2 - x1, y2 - y1), n = Math.ceil((len + 1.2) * (this.narrow ? 7 : 10));
      const past = Math.min(1, Math.max(0, (i - split) / 7)), press = 0.72 + 0.28 * Math.sin(i * 0.21) * Math.sin(i * 0.047 + 1);
      const from = [150, 138, 98], into = this.gold ? [238, 172, 0] : [31, 50, 41], rgb = from.map((v, k) => Math.round(v + (into[k] - v) * past)).join();
      for (let k = 0; k < n; k++) { const t = rnd(), spread = (rnd() + rnd() + rnd() - 1.5) / 1.5, q = 0.5 + rnd() * (this.narrow ? 1.1 : 1.7); c.fillStyle = `rgba(${rgb},${(0.16 + rnd() * 0.42 + past * 0.12) * press})`; c.fillRect(x1 + (x2 - x1) * t + (rnd() - 0.5) * 1.5, y1 + (y2 - y1) * t + spread * wide, q * 1.5, q); }
    }
    this.painted = Math.max(this.painted, end);
  }
  get done() { return this.p >= this.r.growth.length - 1; }
  spot() { return this.at(this.p); }
  frame(dt) {
    const { c, w, h, dpr } = fit(this.canvas), n = this.r.growth.length - 1; if (!this.paint) this.resize(); if (!this.paint) return;
    const fastest = n / 1100 * dt; this.p = calm() ? this.want : Math.min(n, this.p + Math.min(fastest, Math.max(0, (this.want - this.p) * 0.35 + (this.want > this.p ? 0.05 : 0)))); if (n - this.p < 0.2) this.p = n;
    this.rub(this.p); c.clearRect(0, 0, w, h);
    const sx = this.at(this.r.split)[0], [, y1] = this.at(0), f = { size: this.narrow ? 13 : 15, color: SOFT, weight: 550, halo: false };
    c.fillStyle = 'rgba(195,206,210,.34)'; c.fillRect(sx, 0, w - sx, h);
    c.strokeStyle = '#71847f'; c.lineWidth = 1.5; c.beginPath(); c.moveTo(sx, 0); c.lineTo(sx, h); c.stroke();
    c.setLineDash([2, 6]); c.beginPath(); c.moveTo(this.left, y1); c.lineTo(this.right, y1); c.stroke(); c.setLineDash([]);
    if (this.narrow) { text(c, 'The ten years it was picked on', this.left - 20, 26, f); text(c, 'Five fresh', sx + 10, 26, { ...f, color: INK, weight: 700 }); text(c, 'years', sx + 10, 42, { ...f, color: INK, weight: 700 }); }
    else { text(c, 'The ten years it was picked on', this.left - 26, 38, f); text(c, 'Five fresh years', sx + 18, 38, { ...f, color: INK, weight: 700 }); text(c, 'it has never seen', sx + 18, 58, { ...f, color: INK }); }
    c.drawImage(this.paint, 0, 0, w, h);
    const [x, y] = this.spot(), i = Math.round(this.p), past = this.p > this.r.split + 6;
    c.save(); c.shadowColor = 'rgba(40,54,58,.38)'; c.shadowBlur = 14; c.shadowOffsetY = 9 * dpr / 1.5; drawCube(c, x, y, this.size, this.gold && past ? 'gold' : this.kind, dpr, Math.sin(this.p * 0.35) * 0.09 * (this.done ? 0 : 1)); c.restore();
    const label = i ? '$1 is now ' + money(this.r.growth[i]) : 'Start: $1', edge = 74; text(c, label, Math.min(w - edge, Math.max(edge, x)), Math.max(this.narrow ? 62 : 82, y - this.size * 1.05), { size: this.narrow ? 14 : 17, weight: 700, align: 'center' });
  }
}
