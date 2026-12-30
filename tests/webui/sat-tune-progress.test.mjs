// TASK-1881 (U9) guard: the heating curve card shows the self-tune progress from the sat/status object curve_tune:
// counted hours in the window out of 12 (TASK-1889, ADR-260), the last hourly record in words, and the hours each reason kept
// out of the window (non-zero only, largest first). Off, or a firmware without curve_tune, shows "off" or nothing.
//
// Runs the REAL satRenderTune(), satTuneReasonText() and esc() cut out of data/v2.js by brace matching, with the
// built-in English of I18N_EN, against a small DOM stub. The fixture is the curve_tune object as the firmware emits it
// (SATcontrol.ino satSendStatusJSON, keys pinned by tests/test_sat_curve_selftune.py ProgressWiring).
// Point OTGW_V2_JS / OTGW_V2_HTML at older copies (git show HEAD:... > file) to see it red.
//
// Run: node --test tests/webui/sat-tune-progress.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { i18nEn } from './lib/i18n-en.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const V2JS = process.env.OTGW_V2_JS || path.join(DATA, 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');
const HTML = fs.readFileSync(process.env.OTGW_V2_HTML || path.join(DATA, 'v2.html'), 'utf8');

function extractFunction(src, name) {
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error(name + ' not found in ' + V2JS);
  let i = src.indexOf('{', start), depth = 0;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
    } else if (c === '/' && src[i + 1] === '/') {
      i = src.indexOf('\n', i);
    } else if (c === '/' && src[i + 1] === '*') {
      i = src.indexOf('*/', i) + 1;
    } else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced braces in ' + name);
}

const { t } = i18nEn(SRC);
// esc() is a one-liner with a regex literal holding a quote, which the brace matcher would read as a string: take
// the page-scope esc() (two-space indent, the one satRenderTune() sees) by its line.
function pageEsc(src) {
  const m = /\n  (function esc\(s\) \{[^\n]*\})\r?\n/.exec(src);
  if (!m) throw new Error('page-scope esc() not found in ' + V2JS);
  return m[1];
}
// TASK-3949: the slope history lines and the button; absent in an older page.
const STORY = 'var satTuneSaving = false;\n' + ['satTuneRun', 'satTuneDay', 'satTuneStory', 'satTuneBack', 'satTuneDraw']
  .filter((n) => SRC.includes('function ' + n + '(')).map((n) => extractFunction(SRC, n)).join('\n') + '\n';
// TASK-3179: opts.weather = the last v2/sat/weather answer (null = not read), opts.optout = the user chose not to use a location.
function render(status, opts) {
  opts = opts || {};
  const box = opts.box || { hidden: true, innerHTML: 'stale', hintParts: null, clicks: 0, onClick: null };
  box.querySelector = (sel) => (sel === '#satTuneNeedsLoc' && /id="satTuneNeedsLoc"/.test(box.innerHTML))
    ? { appendChild(n) { (box.hintParts = box.hintParts || []).push(n); } } : null;
  const body = 'var document = { getElementById: function (id) { return id === "satTuneProgress" ? box : null; },' +
    ' createElement: function (tag) { var el = { tag: tag, addEventListener: function (e, f) { box.onClick = f; } }; return el; } };\n' +
    'var i18nLang = "en"; var satLastWeather = weather; function locOptedOut() { return optout; } function locIsUnset() { return false; } function locOpenDialog() { box.clicks++; }\n' +
    pageEsc(SRC) + '\n' + extractFunction(SRC, 'satTuneReasonText') + '\n' + extractFunction(SRC, 'satTuneNeedsLoc') + '\n' +
    STORY + extractFunction(SRC, 'satRenderTune') + '\nsatRenderTune(status);';
  new Function('box', 't', 'status', 'weather', 'optout', body)(box, t, status, opts.weather || null, !!opts.optout);
  const lines = [...box.innerHTML.matchAll(/<div[^>]*>([^<]*)<\/div>/g)].map((m) => m[1]);
  const hint = box.hintParts ? box.hintParts.map((n) => (n.tag === 'button' ? '[' + n.textContent + ']' : n.innerHTML.replace(/<[^>]*>/g, ''))).join('') : null;
  return { hidden: box.hidden, html: box.innerHTML, lines, hint, box };
}

const REASONS = ['not_sat', 'dhw', 'no_sun', 'sun', 'pwm', 'flame_off', 'min_mod', 'coeff_changed', 'no_ticks',
  'not_controlling', 'few_ticks', 'no_room', 'diag_event', 'target_change', 'no_demand'];
function fixture(over) {
  const excluded_hours = Object.fromEntries(REASONS.map((r) => [r, 0]));
  return Object.assign({
    curve_self_tune: true,
    curve_tune: {
      running: true, window_hours: 5, window_hours_needed: 12,   // TASK-1889 (ADR-260)
      last_decision: 'hold', last_reason: 'few_days', excluded_hours,
    },
  }, over || {});
}

test('the curve card has the progress box, hidden until data arrives', () => {
  assert.match(HTML, /<div class="curve-legend" id="satCurveLegend"><\/div>\s*(<div class="sat-hint" id="satCurveRec"><\/div>\s*)?<div class="sat-tune-progress" id="satTuneProgress"[^>]* hidden><\/div>/);
  assert.match(SRC, /satRenderMaxMod\(d\);\s*\n\s*satRenderTune\(d\);/);
});

test('progress: counted hours in the window, last hour in words', () => {
  const r = render(fixture());
  assert.equal(r.hidden, false);
  assert.deepEqual(r.lines, [
    'Self-tune',
    '5/12 counted hours in the window',
    'Last hour: held (window not full yet)',
    'No hours left out',
  ]);
});

test('excluded hours: only the non-zero reasons, largest first, in words', () => {
  const f = fixture();
  Object.assign(f.curve_tune.excluded_hours, { dhw: 3, sun: 11, no_room: 1 });
  f.curve_tune.last_decision = 'raise'; f.curve_tune.last_reason = 'phases_agree';
  const r = render(f);
  assert.equal(r.lines[2], 'Last hour: raised (warm-up and at-target agree)');
  assert.equal(r.lines[3], 'Hours not counted: sun too high 11 h, hot water 3 h, room temperature lost 1 h');
});

test('every reason the firmware sends has a text', () => {
  for (const code of REASONS.concat(['few_days', 'day_not_counted', 'no_phases', 'no_warmup', 'no_floating',
    'inside_band', 'phases_disagree', 'phases_agree', 'at_limit',
    'few_parts', 'parts_disagree', 'pending', 'no_clock_legacy'])) {
    assert.notEqual(t('tools.sat_tune_r_' + code), 'tools.sat_tune_r_' + code, code + ' has no English text');
  }
});

test('an unknown reason shows its code, an unknown decision counts as no day yet', () => {
  const f = fixture();
  f.curve_tune.excluded_hours.new_reason = 2;
  f.curve_tune.last_decision = 'none'; f.curve_tune.last_reason = 'none';
  const r = render(f);
  assert.equal(r.lines[2], 'No hour closed yet');
  assert.equal(r.lines[3], 'Hours not counted: new_reason 2 h');
});

test('self-tune off or not running: one "off" line', () => {
  assert.deepEqual(render(fixture({ curve_self_tune: false })).lines, ['Self-tune', 'Self-tune is off']);
  const f = fixture(); f.curve_tune.running = false;
  assert.deepEqual(render(f).lines, ['Self-tune', 'Self-tune is off']);
});

test('a firmware without curve_tune hides the box', () => {
  const r = render({ curve_self_tune: true });
  assert.equal(r.hidden, true);
  assert.equal(r.html, '');
});

test('device text is escaped', () => {
  const f = fixture(); f.curve_tune.last_reason = '<b>x';
  assert.match(render(f).html, /&lt;b>x/);
});

// TASK-3179: Latitude and Longitude 0,0 and no sun from Home Assistant: say what is missing, next to the symptom.
const NOLOC = { latitude: 0, longitude: 0 };
function noSunFixture() {
  const f = fixture();
  f.curve_tune.excluded_hours.no_sun = 5; f.curve_tune.last_decision = 'hold'; f.curve_tune.last_reason = 'no_sun';
  return f;
}

test('3179: 0,0 and no external sun: the consequence and a Set location button, and the reason reads "no location set"', () => {
  const r = render(noSunFixture(), { weather: NOLOC });
  assert.equal(r.lines[0], 'Self-tune');
  assert.equal(r.lines[1], '');   // the hint block sits directly under the heading
  assert.equal(r.hint, 'No hours counted. The self-tune needs your location to know where the sun is. [Set location]');
  assert.equal(r.lines[3], 'Last hour: held (no location set)');
  assert.equal(r.lines[4], 'Hours not counted: no location set 5 h');
});

test('3179: the user chose not to use a location: says so, still one button', () => {
  const r = render(noSunFixture(), { weather: NOLOC, optout: true });
  assert.equal(r.hint, 'Self-tune is off because you chose not to use a location. [Set location]');
});

test('3179: the button opens the location dialog (TASK-3227)', () => {
  const r = render(noSunFixture(), { weather: NOLOC });
  r.box.onClick();
  assert.equal(r.box.clicks, 1);
});

test('3179: no hint with a location, a fresh external sun, unknown weather, or one coordinate 0', () => {
  for (const [name, o, d] of [
    ['location set', { weather: { latitude: 52.37, longitude: 4.9 } }, {}],
    ['external sun', { weather: NOLOC }, { sun_elevation_source: 'external' }],
    ['weather not read', { weather: null }, {}],
    ['on the meridian', { weather: { latitude: 51.5, longitude: 0 } }, {}],
  ]) {
    const r = render(Object.assign(noSunFixture(), d), o);
    assert.equal(r.hint, null, name);
    assert.doesNotMatch(r.html, /satTuneNeedsLoc/, name);
    assert.match(r.html, /no sun position/, name);   // the old reason text stays
  }
});

test('3179: self-tune off: no hint even at 0,0', () => {
  assert.deepEqual(render(fixture({ curve_self_tune: false }), { weather: NOLOC }).lines, ['Self-tune', 'Self-tune is off']);
});

test('3179: self-tune on but not running: no hint even at 0,0', () => {
  const f = noSunFixture(); f.curve_tune.running = false;
  assert.deepEqual(render(f, { weather: NOLOC }).lines, ['Self-tune', 'Self-tune is off']);
});

test('3179: a stale external source (none) at 0,0 still shows the hint', () => {
  const r = render(Object.assign(noSunFixture(), { sun_elevation_source: 'none' }), { weather: NOLOC });
  assert.match(r.hint, /^No hours counted/);
});

test('3179: an unchanged card is not redrawn, so the keyboard focus stays on the link; a change redraws it', () => {
  const box = { hidden: true, innerHTML: 'stale', hintParts: null, clicks: 0, onClick: null };
  let writes = 0, html = box.innerHTML;
  Object.defineProperty(box, 'innerHTML', { get: () => html, set: (v) => { writes++; html = v; } });
  render(noSunFixture(), { weather: NOLOC, box });
  assert.equal(writes, 1);
  const parts = box.hintParts.length;
  render(noSunFixture(), { weather: NOLOC, box });   // the next poll, same data
  assert.equal(writes, 1);
  assert.equal(box.hintParts.length, parts);
  const f = noSunFixture(); f.curve_tune.window_hours = 6;
  render(f, { weather: NOLOC, box });                  // the counted hours changed
  assert.equal(writes, 2);
});

test('3179: the weather answer re-renders the self-tune card with that answer', () => {
  const calls = [];
  const body = 'var satLastWeather = null, satLastData = { curve_tune: {} };\n' +
    'function satUpdateLocHint() {} function satKv() {} function txt() {} function satFmt(v) { return String(v); }\n' +
    'function satRenderTune(d) { calls.push({ d: d, w: satLastWeather }); }\n' +
    'var document = { getElementById: function () { return null; } };\n' +
    extractFunction(SRC, 'renderSatWeather') + '\nrenderSatWeather(w);';
  const w = { enabled: false, latitude: 0, longitude: 0 };
  new Function('calls', 't', 'w', body)(calls, t, w);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].w, w);   // the card is drawn after the weather answer is stored
});

// TASK-3949: the slope the self-tune came from, why, and the button that puts it back.
const DAY = 86400, T0 = Date.UTC(2026, 11, 14, 12) / 1000;   // noon UTC: the same date in every European time zone
const steps = (list) => ({ count: list.length, history: list.map(([o, n], i) => ({ at: T0 + i * DAY, old: o, new: n, step: n - o, dir: n > o ? 'raise' : 'lower' })) });
function story(coefficient, list, over) {
  const f = fixture(Object.assign({ coefficient, simulation: false }, over));
  f.curve_tune.steps = steps(list); f.curve_tune.last_reason = 'inside_band';
  return f;
}
const button = (r) => { const m = /<button [^>]*id="satTuneBack"[^>]*>([^<]*)<\/button>/.exec(r.html); return m && m[1]; };
const WHY_LOWER = 'Last step down: the control asked for cooler water than the heating curve gave.';
const WHY_RAISE = 'Last step up: the control asked for warmer water than the heating curve gave.';
const LAST = ['5/12 counted hours in the window', 'Last hour: held (curve fits)', 'No hours left out'];

for (const [name, coeff, list, lines, back] of [
  ['A: down to the limit', 0.10, [[1, 0.8], [0.8, 0.6], [0.6, 0.4], [0.4, 0.2], [0.2, 0.1]],
    ['Heating curve slope: 1.00 → 0.10 (coefficient at its limit)', '2026-12-14 - 2026-12-18', WHY_LOWER], '1.00'],
  ['B: set by hand after the last step', 1.00, [[1, 0.8], [0.8, 0.6]], ['Heating curve slope: 1.00'], null],
  ['C: set by hand in between', 1.30, [[1, 0.8], [1.5, 1.4], [1.4, 1.3]], ['Heating curve slope: 1.50 → 1.30', '2026-12-15 - 2026-12-16', WHY_LOWER], '1.50'],
  ['D: down after up', 1.05, [[1, 1.1], [1.1, 1.05]], ['Heating curve slope: 1.00 → 1.05', '2026-12-14 - 2026-12-15', WHY_LOWER], '1.00'],
  ['E: no steps', 2.00, [], ['Heating curve slope: 2.00'], null],
  ['F: back at the start by itself', 1.00, [[1, 1.05], [1.05, 1]], ['Heating curve slope: 1.00'], null],
  ['one step up, one date', 1.20, [[1, 1.2]], ['Heating curve slope: 1.00 → 1.20', '2026-12-14', WHY_RAISE], '1.00'],
  ['float noise in the status', 0.30000001, [[0.4, 0.3]], ['Heating curve slope: 0.40 → 0.30', '2026-12-14', WHY_LOWER], '0.40'],
]) {
  test('3949 ' + name, () => {
    const r = render(story(coeff, list));
    assert.deepEqual(r.lines, ['Self-tune', ...lines, ...LAST]);
    assert.equal(button(r), back && 'Set slope back to ' + back);
  });
}

test('3949: a step without a clock: no dates line', () => {
  const f = story(0.8, [[1, 0.9], [0.9, 0.8]]); f.curve_tune.steps.history[0].at = null;
  assert.deepEqual(render(f).lines.slice(1, 3), ['Heating curve slope: 1.00 → 0.80', WHY_LOWER]);
});

test('3949: self-tune off: the story and the button stay, then "off"; an unchanged card is not redrawn', () => {
  const box = { hidden: true, hintParts: null }; let writes = 0, html = '';
  Object.defineProperty(box, 'innerHTML', { get: () => html, set: (v) => { writes++; html = v; } });
  const f = story(0.85, [[1, 0.85]], { curve_self_tune: false });
  const r = render(f, { box });
  assert.deepEqual(r.lines, ['Self-tune', 'Heating curve slope: 1.00 → 0.85', '2026-12-14', WHY_LOWER, 'Self-tune is off']);
  assert.equal(button(r), 'Set slope back to 1.00');
  render(f, { box });
  assert.equal(writes, 1);
});

test('3949: simulation, a missing history or a slope that is no number: the card stays as it was', () => {
  const sim = story(0.8, [[1, 0.8]], { simulation: true }), old = story(0.8, []), nan = story(null, [[1, 0.8]]);
  delete old.curve_tune.steps;
  for (const f of [sim, old, nan]) assert.deepEqual(render(f).lines, ['Self-tune', ...LAST]);
});
