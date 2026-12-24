import { Heap, Streak, calm } from './draw.js';

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const percent = (v, digits = 0) => { const n = Math.abs(v) * 100; return (n >= 1000 ? Math.round(n).toLocaleString('en-US') : n.toFixed(digits)) + '%'; };
const sure = p => p > 0.999 ? 'more than 99.9%' : percent(p, 1);
const pair = (a, b) => { const d = a.toFixed(2) === b.toFixed(2) ? 3 : 2; return [a.toFixed(d), b.toFixed(d)]; };   // 0.61 against 0.61 explains nothing
const score = p => p > 0.949 && p < 0.95 ? '94.9%' : sure(p);      // 94.96% must not look like the 95% that passes
const say = words => { $('announce').textContent = words; };

async function read(url) {
  for (let i = 0; ; i++) {
    try { const r = await fetch(url, i ? { cache: 'reload' } : {}); if (!r.ok) throw new Error(url + ' ' + r.status); return r; }
    catch (e) { if (i === 3) throw e; await new Promise(f => setTimeout(f, 500 * 2 ** i)); }
  }
}

// ---- Python in a worker. Started only when it is needed. ----
let worker, pythonReady = false, nextId = 1;
const waiting = new Map();
function python() {
  if (worker) return worker;
  worker = new Worker('worker.js', { type: 'module' });
  const fail = message => { for (const w of waiting.values()) w.reject(new Error(message)); waiting.clear(); worker?.terminate(); worker = undefined; pythonReady = false; };
  worker.onmessage = ({ data }) => {
    if (data.ready) { pythonReady = true; return; }
    if (data.failed) return fail(data.failed);
    const w = waiting.get(data.id); waiting.delete(data.id); if (!w) return;
    if ('ok' in data) w.resolve(data.ok); else w.reject(Object.assign(new Error(data.bad || data.error), { bad: !!data.bad }));
  };
  worker.onerror = e => fail(e.message || 'The worker stopped');
  return worker;
}
const run = (name, ...args) => new Promise((resolve, reject) => { const id = nextId++; waiting.set(id, { resolve, reject }); python().postMessage({ id, name, args }); });

// ---- The experiment: dig, rub, verdict. ----
const heap = new Heap($('tile')), streak = new Streak($('tile'));
const HEAP = [-1.15, 1.35], WITH_GOLD = [-1.15, 2.7], FIRST = 40, OPENING = 2;
let noise, planted, result, live = false, stage = 'start', ticking = false, last = 0;

function tick(now) {
  const dt = Math.min(50, Math.max(4, now - last)); last = now;    // a frame can be stamped before the click that asked for it
   let more = false;
  if (stage === 'dig' || stage === 'found') {
    more = heap.frame(now);
    if (!more && stage === 'dig' && heap.shown === result.sharpes.length) found();
  } else if (stage === 'sweep') {
    const t = Math.min(1, (now - swept) / 620); heap.sweep(Math.max(0, t), streak.at(0), streak.size, streak.kind); more = true;
    if (t === 1) { stage = 'rub'; ready(); }
  } else if (stage === 'rub' || stage === 'verdict') {
    if (auto && !streak.done) streak.want = Math.min(result.growth.length - 1, streak.want + (result.growth.length - 1) / 4600 * dt);
    streak.frame(dt); place(); more = streak.p < streak.want - 0.01;
    if (streak.done && stage === 'rub') verdict();
  }
  if (more || stage === 'sweep' || (auto && stage === 'rub')) requestAnimationFrame(tick); else ticking = false;
}
const wake = () => { if (!ticking) { ticking = true; last = performance.now(); requestAnimationFrame(tick); } };

let auto = false, swept = 0;
const buttons = (...list) => $('actions').replaceChildren(...list.map(([words, act, quiet]) => el('button', { type: 'button', className: quiet ? 'quiet' : '', textContent: words, onclick: act })));
function words(title, paragraphs, className = '') {
  $('headline').textContent = title; $('headline').className = className;
  $('words').replaceChildren(...paragraphs.map(p => { const e = el('p'); e.innerHTML = p; return e; }));
}

function start(r, isLive = false) {
  result = r; live = isLive; stage = 'dig'; auto = false; $('slider').hidden = true; $('extra').replaceChildren();
  $('scale').textContent = 'Sharpe ratio: how much a strategy earned, compared with how bumpy the ride was.';
  heap.set(r.sharpes, r.luck, r.planted ? WITH_GOLD : HEAP);
  if (r.planted) words('One of these strategies really works. Will it stand out?', ['It is hidden among the same 192 useless ones. Nothing marks it, and the test is not told.']);
  else words('Every strategy here is worthless. Watch one look brilliant.', ['This market is random numbers, so nothing can predict it. Each cube is one trading strategy, tried on ten years of it. The further right it lands, the better it looked.']);
  $('origin').textContent = live ? `Random market ${r.seed}, worked out just now by Python in your browser.` : `Random market ${r.seed}, worked out ahead of time by the same code.`;
  $('tile').setAttribute('aria-label', 'A heap of cubes on a porcelain tile. Each cube is one strategy, placed by its score.');
  heap.drop(FIRST, performance.now() + 150, 26); digButtons(); wake();
}
function digButtons() {
  const left = result.sharpes.length - heap.shown;
  if (left > 0) buttons([`Try the other ${left}`, all], ['Try one more', one, true]); else buttons();
}
function one() { heap.drop(1, performance.now(), 0); const i = heap.shown - 1; say(`Try ${i + 1} scored ${result.sharpes[i].toFixed(2)}. The best so far is ${result.sharpes[heap.bestAt(heap.shown)].toFixed(2)}.`); if (heap.shown < result.sharpes.length) { const b = $('actions').firstChild; b.textContent = `Try the other ${result.sharpes.length - heap.shown}`; } else digButtons(); wake(); }
function all() { heap.drop(result.sharpes.length - heap.shown, performance.now(), 11); $('panel').focus({ preventScroll: true }); digButtons(); wake(); }

function describe([fast, slow, side]) {
  return side === 'trend' ? `Buy when the ${fast}-day average price is above the ${slow}-day average, and bet on a fall when it is below.` : `Bet on a fall when the ${fast}-day average price is above the ${slow}-day average, and buy when it is below.`;
}
function found() {
  stage = 'found'; const r = result.report, n = r.n_trials, t = result.tries[result.best];
  words(`The best one made ${percent(result.gain)} in ten years.`, [
    (t[0] ? describe(t) + ' ' : '') + `On its own, it scores <b>${sure(r.psr)}</b> on the usual test. Most people stop at 95%.`,
    result.planted ? `But ${n} were tried. The red line is what the best of that many scores on average if none of them work.` : `But you tried ${n}. The red line is what the best of that many scores on average if none of them work.`]);
  buttons(['Rub it on the tile', rub]); say(`All ${n} tried. The best scored ${r.sharpe.toFixed(2)}. By luck alone, the best of that many scores about ${r.luck_threshold.toFixed(2)} on average.`);
}

function rub() {
  auto = false;
  words('Real gold leaves a gold streak. Fool’s gold leaves a dark one.', ['Drag the cube across the tile. It draws what $1 in this strategy became.', 'The first ten years are the ones it was picked on. After the line come five fresh years it has never seen.']);
  buttons(['Rub it for me', () => { auto = true; streak.want = streak.p || 0; $('actions').firstChild.disabled = true; wake(); }]);
  $('scale').textContent = 'The line is how $1 grew. The dots mark $1, where it breaks even.';
  $('tile').setAttribute('aria-label', 'A porcelain tile with the winning cube on it. Rubbing the cube to the right draws how its money grew.');
  streak.set(result, result.planted && result.best === result.sharpes.length - 1, heap.l.spots[result.best].kind);
  if (calm()) { stage = 'rub'; ready(); } else { stage = 'sweep'; swept = performance.now(); wake(); }
  if (innerWidth < 861) $('plate').scrollIntoView({ block: 'center', behavior: calm() ? 'instant' : 'smooth' });
}
function ready() {
  const s = $('slider'); s.hidden = false; s.tabIndex = 0; streak.frame(16); place(); s.focus({ preventScroll: true }); if (auto) wake();
}
function place() {
  const s = $('slider'), [x, y] = streak.spot(); s.style.left = x + 'px'; s.style.top = y + 'px';
  const year = streak.p / (result.growth.length - 1) * 15; s.setAttribute('aria-valuenow', year.toFixed(1)); s.setAttribute('aria-valuetext', `Year ${year.toFixed(1)}, $1 is now $${result.growth[Math.round(streak.p)].toFixed(2)}`);
}
const reach = i => { auto = false; if (stage !== 'rub') return; streak.want = Math.min(result.growth.length - 1, Math.max(streak.want, i)); wake(); };
let grabbed = null;
const grab = e => { if (stage !== 'rub' || e.button) return; const box = $('tile').getBoundingClientRect(); grabbed = e.clientX - box.left - streak.spot()[0]; e.target.setPointerCapture(e.pointerId); };
const move = e => { if (grabbed === null) return; const box = $('tile').getBoundingClientRect(); reach(streak.index(e.clientX - box.left - grabbed)); };
const drop = () => { grabbed = null; };
$('slider').addEventListener('pointerdown', grab); $('slider').addEventListener('pointermove', move); for (const n of ['pointerup', 'pointercancel']) $('slider').addEventListener(n, drop);
$('slider').addEventListener('keydown', e => { const step = { ArrowRight: 20, ArrowUp: 20, PageDown: 100, PageUp: 100, End: 1e6 }[e.key]; if (step) { e.preventDefault(); reach(streak.want + step); } });

const TITLES = { PASS: 'Real gold.', "FOOL'S GOLD": 'Fool’s gold.', UNPROVEN: 'Not proven.' };
function verdict() {
  stage = 'verdict'; auto = false; grabbed = null; const r = result.report, gain = result.after.gain, s = $('slider'); s.hidden = true; s.tabIndex = -1;
  const fresh = Math.abs(gain) < 0.005 ? 'On five fresh years it made nothing.' : gain < 0 ? `On five fresh years it lost ${percent(gain)}.` : `On five fresh years it made ${percent(gain)}` + (result.planted ? '.' : '. Luck can strike twice, but the market is still random numbers.');
  const [mark, line] = pair(r.sharpe, r.luck_threshold), why = { PASS: `It scored ${r.sharpe.toFixed(2)}. Luck alone should reach about ${r.luck_threshold.toFixed(2)}. Counting every try, it still scores <b>${sure(r.dsr)}</b> on the test. Passing takes 95%.`,
    "FOOL'S GOLD": `It scored ${mark}, but the best of that many useless strategies should reach about ${line} by luck. Counting all ${r.n_trials} tries, the ${sure(r.psr)} falls to <b>${score(r.dsr)}</b>. Passing takes 95%.`,
    UNPROVEN: `It scored ${mark}, past the ${line} that luck should reach. Counting all ${r.n_trials} tries, the ${sure(r.psr)} falls to <b>${score(r.dsr)}</b>. Passing takes 95%.` }[r.verdict];
  words(TITLES[r.verdict], [fresh, why, 'The verdict used only the first ten years. The streak is the answer: we built this market, so we know what is real.'], 'verdict' + (r.verdict === 'PASS' ? ' gold' : ''));
  if (result.planted) buttons(['New random market', another], ['Check your own', () => { location.hash = '#check'; }, true]); else buttons(['Now hide a real one in the pile', hide], ['New random market', another, true]);
  $('extra').replaceChildren(el('details', {}, el('summary', { textContent: 'Full report from foolsgold' }), el('pre', { className: 'report', tabIndex: 0, textContent: result.text })));
  $('panel').focus({ preventScroll: true }); say(`${TITLES[r.verdict]} ${fresh}`);
  if (innerWidth < 861) $('headline').scrollIntoView({ block: 'start', behavior: calm() ? 'instant' : 'smooth' });
}

let turn = 0;
async function hide() {
  const button = $('actions').firstChild; button.disabled = true; button.textContent = 'Hiding one…';
  try {
    if (live) return start(await run('search', result.seed, true), true);
    planted ||= (await (await read('data/planted.json')).json()).markets; start(planted.find(m => m.seed === result.seed));
  } catch { retry('The second search did not load.', hide); }
}
async function another() {
  if (pythonReady) {
    const first = $('actions'); first.querySelectorAll('button').forEach(b => { b.disabled = true; }); const slow = el('p', { className: 'note', textContent: 'Python is trying 192 strategies on a new market…' }); first.append(slow);
    try { return start(await run('search', 1000 + Math.floor(Math.random() * 99000)), true); } catch { /* fall back to the prepared markets */ }
  }
  python(); turn = (turn + 1) % noise.length; start(noise[turn]);
}
function retry(problem, again) { $('actions').replaceChildren(el('p', { textContent: problem + ' Check your connection.' }), el('button', { type: 'button', textContent: 'Try again', onclick: again })); }

async function load() {
  try { noise = (await (await read('data/noise.json')).json()).markets; } catch { return retry('The strategies did not load.', load); }
  await Promise.race([document.fonts.load('650 15px "Mona Sans"'), new Promise(r => setTimeout(r, 1200))]);
  const asked = noise.findIndex(m => String(m.seed) === new URLSearchParams(location.search).get('market')); turn = asked < 0 ? OPENING : asked; start(noise[turn]);
}
let width = 0;
new ResizeObserver(() => { const w = $('tile').clientWidth + 'x' + $('tile').clientHeight; if (w === width || !result) return; width = w; if (stage === 'rub' || stage === 'verdict') streak.resize(); else heap.resize(); wake(); }).observe($('tile'));

// ---- A visitor's own file. ----
let mine;
async function check(name, text) {
  const box = $('result'); box.replaceChildren(el('p', { className: 'empty', textContent: pythonReady ? `Checking ${name}…` : `Loading Python, then checking ${name}…` }));
  try {
    const r = await run('check_csv', text, document.querySelector('[name=kind]:checked').value, Number($('per').value)), v = r.report, n = v.n_trials;
    const title = n === 1 ? (v.verdict === 'PASS' ? 'It passes, if this was your only try.' : TITLES[v.verdict]) : v.verdict === 'PASS' ? 'It passes.' : TITLES[v.verdict];
    const lines = [`You tried ${n} ${n === 1 ? 'strategy' : 'strategies'}. The best, <b></b>, scored ${v.sharpe.toFixed(2)}.` + (n > 1 ? ` By luck alone, the best of that many would average ${v.luck_threshold.toFixed(2)}.` : ''),
      n > 1 ? `On its own, it scores ${sure(v.psr)} on the usual test. Counting every try, it scores ${score(v.dsr)}. Passing takes 95%.` : `It scores ${score(v.dsr)} on the usual test, and passing takes 95%. Add every other strategy you tried, or this number is too kind.`];
    if (r.repeats) lines.push(`${r.repeats} ${r.repeats === 1 ? 'column was an exact copy, so it was' : 'columns were exact copies, so they were'} not counted.`);
    if (r.dropped) lines.push(`${r.dropped} ${r.dropped === 1 ? 'day was' : 'days were'} left out because a strategy had no number that day.`);
    const paragraphs = lines.map(l => { const p = el('p'); p.innerHTML = l; const b = p.querySelector('b'); if (b) b.textContent = r.names[r.best]; return p; });
    const canvas = el('canvas', { role: 'img', ariaLabel: `A heap of ${n} cubes, one for each strategy, placed by score.` });
    canvas.setAttribute('role', 'img');
    box.replaceChildren(el('h3', { textContent: title }), ...paragraphs, canvas, el('details', {}, el('summary', { textContent: 'Full report' }), el('pre', { className: 'report', tabIndex: 0, textContent: r.text })));
    const all = [...r.sharpes, v.luck_threshold, 0], lo = Math.min(...all), hi = Math.max(...all), gap = Math.max(0.3, (hi - lo) * 0.12);
    mine = new Heap(canvas); mine.set(r.sharpes, r.sharpes.map(() => v.luck_threshold), [lo - gap, hi + gap]); mine.shown = n; mine.lineAt = v.luck_threshold; mine.frame(0);
  } catch (e) {
    box.replaceChildren(el('p', { className: 'wrong', textContent: e.bad ? 'This file can’t be checked yet.' : 'Python did not load.' }), el('p', { textContent: e.bad ? e.message : 'Check your connection, then try again.' }));
    if (!e.bad) box.append(el('div', { className: 'actions' }, el('button', { type: 'button', textContent: 'Try again', onclick: () => check(name, text) })));
  }
}
const open = async file => { if (!file) return; if (file.size > 2e7) { $('result').replaceChildren(el('p', { className: 'wrong', textContent: 'This file can’t be checked yet.' }), el('p', { textContent: 'It is over 20 MB. Keep one row per day and remove columns that are not strategies.' })); return; } check(file.name, await file.text()); };
$('file').onchange = e => { open(e.target.files[0]); e.target.value = ''; };
$('sample').onclick = async () => { try { document.querySelector('[name=kind][value=returns]').checked = true; $('per').value = '252'; check('the sample', await (await read('data/sample.csv')).text()); } catch { $('result').replaceChildren(el('p', { className: 'wrong', textContent: 'The sample did not load. Try again.' })); } };
for (const n of ['dragover', 'dragleave', 'drop']) $('drop').addEventListener(n, e => { e.preventDefault(); $('drop').classList.toggle('over', n === 'dragover'); if (n === 'drop') open(e.dataTransfer.files[0]); });
addEventListener('resize', () => { if (mine) { mine.resize(); mine.frame(0); } });

load();
