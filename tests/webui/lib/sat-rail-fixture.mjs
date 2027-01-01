// TASK-3345: shared fixture of the SAT Settings rail tests: a fake device with the 77 SAT setting rows of a gas-boiler unit, the six topics the
// rail must show (PROPOSAL section 4, option B) and a few helpers. Synthetic data only.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));

const BOOL = new Set(['satsimulation', 'satweatherenable', 'satcurveselftune', 'satovershootprotection', 'satpvboostenabled', 'satmultiarea',
  'satpushsetpoint', 'satfollowthermostat', 'satfireplace', 'satmqttfallback', 'satpresetsync', 'satwindowdetect', 'satsummersimmer', 'saterrormon']);

// The topics the rail shows, in order. keys: the .srow[data-key] rows of each card in the order the card shows them (gas source, location known).
export const TOPICS = [
  { id: 'system', short: 'System', title: 'System & boiler', count: 16, cards: [
    ['Your system', ['satsystem', 'satsource', 'satmanufacturer', 'satheatingmode']],
    ['Boiler data', ['satboilerratedkw', 'satboilerefficiency', 'satminconsumption', 'satmaxconsumption', 'satboilercapacity', 'satboilerminpower', 'satdhwcapacity',
      'satmaxsetpoint', 'satminstartsetpoint', 'satminpressure', 'satmaxpressure', 'satmaxpressdrop']]] },
  { id: 'rooms', short: 'Rooms', title: 'Rooms & sensors', count: 15, cards: [
    ['Room temperature', ['satroomsource', 'satexternaltemp', 'satsensormaxage']],
    ['Averaged room sensors', ['satmultiarea', 'satmultiareacount', 'satsensorarea0', 'satareaweight0', 'satsensorarea1', 'satareaweight1',
      'satsensorarea2', 'satareaweight2', 'satsensorarea3', 'satareaweight3']],
    ['Zones', ['satzonecount', 'satzonetimeout']]] },
  { id: 'thermostat', short: 'Thermostat', title: 'Thermostat & presets', count: 13, cards: [
    ['Thermostat behaviour', ['satpushsetpoint', 'satfollowthermostat', 'satfireplace', 'satmqttfallback', 'satconfirmtimeout']],
    ['Presets', ['satpresetcomfort', 'satpreseteco', 'satpresetaway', 'satpresetsleep', 'satpresetactivity', 'satpresethome', 'satpresetsync', 'satpresetsynctopic']]] },
  { id: 'weather', short: 'Weather', title: 'Weather & sun', count: 12, cards: [
    ['Weather', ['satweatherenable', 'satweatherinterval']],
    ['Summer and windows', ['satsummersimmer', 'satsummerthreshold', 'satsummerminhours', 'satwindowdetect', 'satwindowminsec']],
    ['Solar gain', ['satsolargain', 'satsolarminrise', 'satsolaroffset', 'satsolarminelev', 'satsolarfreezeint']]] },
  { id: 'heating', short: 'Heating', title: 'Heating curve & burner', count: 18, cards: [
    ['Heating curve', ['satcoefficient', 'satcurveselftune']],
    ['Burner cycling (PWM)', ['satpwmswitchmargin', 'satovershootprotection', 'satcyclesperhour', 'satafterstop', 'satinterval', 'satflameoffset', 'satflowoffset', 'satmodsupdelay', 'satmodsupoffset']],
    ['PV boost', ['satpvboostenabled', 'satpvboostthresholdw', 'satpvboostholds', 'satpvboostdeltac', 'satpvboostmaxindoorc', 'satpvboostmaxdurationmin', 'satpvsurplusmaxage']]] },
  { id: 'extras', short: 'Extras', title: 'Extras', count: 3, cards: [
    ['Simulation', ['satsimulation', 'satsimheatrate', 'satsimcoolrate']]] },
];
export const ROWS = TOPICS.flatMap((t) => t.cards.flatMap((c) => c[1]));   // keys that are settings
const LEFT_OUT = ['sattempstep', 'satvalveoffset', 'saterrormon', 'satflushtreshold', 'satweatherlat', 'satweatherlon', 'satthermalcoeff', 'sathpcycle'];

// extra: more or fewer keys. { drop: [keys], add: { key: {value,type} } }
export function makeSettings(extra = {}) {
  const S = {};
  for (const k of [...new Set([...ROWS, ...LEFT_OUT])]) S[k] = { value: BOOL.has(k) ? 'false' : '1', type: BOOL.has(k) ? 'b' : 'i' };
  Object.assign(S, { satsource: { value: 1, type: 'i' }, satweatherlat: { value: 52.09, type: 'f' }, satweatherlon: { value: 5.12, type: 'f' },
    satthermalcoeff: { value: '0.42', type: 'f' }, satenabled: { value: 'true', type: 'b' }, satroomsource: { value: 0, type: 'i' },
    ui_onboarded: { value: true, type: 'b' }, sat_onboarded: { value: true, type: 'b' }, hostname: { value: 'otgw-test', type: 's' } });
  for (const k of extra.drop || []) delete S[k];
  Object.assign(S, extra.add || {});
  return S;
}
export const STATUS = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5, simulation: false, sim_available: true };

// The fake device. ref: { settings, enabled, status (merged into the SAT status), weather (the /v2/sat/weather answer), failSettings (the settings GET answers 500), extra (a function (m, p, s, body) answered first) }; POST /v2/settings
// stores the value so a refetch answers it. ref.posts lists every settings POST body, ref.gets counts the settings GETs.
export function device(ref) {
  ref.posts = ref.posts || []; ref.gets = 0;
  return (m, p, s, body) => {
    if (ref.extra) { const r = ref.extra(m, p, s, body); if (r !== undefined) return r; }   // routes of one test (device info, a failing POST)
    if (p.endsWith('/v2/settings') && m === 'GET') { ref.gets++; return ref.failSettings ? { __status: 500 } : { settings: ref.settings }; }
    if (p.endsWith('/v2/settings') && m === 'POST') {
      ref.posts.push(body);
      try { const j = JSON.parse(body); if (ref.settings[j.name]) ref.settings[j.name].value = '' + j.value; } catch (e) { /* not JSON */ }
      return {};
    }
    if (p.endsWith('/v2/sat/status')) return Object.assign({}, STATUS, ref.status || {}, { enabled: ref.enabled !== false });
    if (p.endsWith('/v2/sat/weather') && ref.weather) return ref.weather;
    return undefined;
  };
}

// Serves the repository's i18n packs (nl, de, el) the way the gateway serves them from LittleFS.
const PACKS = path.join(HERE, '..', '..', '..', 'i18n');
export function packAsset(p, q, s) {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
}

export const SATVIEW_SETTINGS = "try { localStorage.setItem('otgw-v2-satview', 'settings'); } catch (e) {}";
export const bs = (...parts) => parts.join('\n');

// Opens the SAT page on the SAT Settings tab and waits for the first rows.
export async function openSat(h) {
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 20000), 'the SAT settings rendered');
}
// What the SAT Settings tab shows now: { rail: [{ topic, lbl, cnt, active, cur }], cards: [[title, [keys]]], head, rows }
export async function seen(h) {
  return JSON.parse(await h.evalJs(`(function(){
    var rail = [].map.call(document.querySelectorAll('#satSetRail .rail-item'), function (b) { var c = b.querySelector('.cnt'), l = b.querySelector('.ri-lbl');
      return { topic: b.dataset.topic, lbl: l ? l.textContent : null, cnt: c ? c.textContent : null, active: b.classList.contains('active'), cur: b.getAttribute('aria-current'),
        dirty: !!b.querySelector('.ri-dirty') }; });
    var cards = [].map.call(document.querySelectorAll('#satSetL4 .set-group'), function (g) {
      return [g.querySelector('h3').textContent, [].map.call(g.querySelectorAll('.srow:not(.loc-row)'), function (r) { return r.dataset.key; })]; });
    var head = document.querySelector('#satSetL4 .set-cat-title');
    return JSON.stringify({ rail: rail, cards: cards, head: head ? head.textContent : '', rows: document.querySelectorAll('#satSetL4 .srow:not(.loc-row)').length }); })()`));   // TASK-3346: the pointer row is not a setting
}
export const clickTopic = (h, id) => h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="${id}"]').click()`);
