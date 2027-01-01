// TASK-4024: what the page draws once, from an answer of the gateway, follows a language change.
// Before, the SAT page waited for its next poll (up to 5 s) and Advanced > Debug stayed in the old language until the
// tab was opened again. The same happened when a language pack arrived after the answer.
//
// Runs the shipped renderers and the shipped applyI18n() + i18nRerender(), cut out of data/v2.js, against a small DOM.
// Each part is drawn in English, then the language changes. The result must equal a part that was drawn in Dutch from
// the start, and no request may go out. Names that are not under test are empty functions.
// Not covered here: fetchConn, the header and the real page in a browser.
// Point OTGW_V2_JS at an older copy to see it red.
//
// Run: node --test tests/webui/i18n-redraw-4024.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const V2JS = process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8').replace(/\r\n/g, '\n');
const NL = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'nl.json'), 'utf8'));

// Top-level members of the page's function have an indent of two spaces, so the closing line is exact.
function fn(name) {
  const a = SRC.indexOf('\n  function ' + name + '(');
  if (a < 0) return '';
  const line = SRC.slice(a + 1, SRC.indexOf('\n', a + 1));
  if (/\}\s*(\/\/.*)?$/.test(line)) return line + '\n';
  return SRC.slice(a + 1, SRC.indexOf('\n  }', a + 1) + 4) + '\n';
}
function decl(name) {
  const a = SRC.indexOf('\n  var ' + name + ' = ');
  assert.ok(a >= 0, name + ' not found');
  const line = SRC.slice(a + 1, SRC.indexOf('\n', a + 1));
  if (/;\s*(\/\/.*)?$/.test(line)) return line + '\n';
  return SRC.slice(a + 1, SRC.indexOf(';\n', a + 1) + 1) + '\n';
}

function el(tag) {
  const attrs = {};
  return {
    tagName: tag, children: [], style: {}, dataset: {}, attrs, title: '', _text: '',
    get textContent() { return this._text + this.children.map((c) => c.textContent).join(''); },
    set textContent(v) { this._text = String(v); this.children = []; },
    appendChild(c) { this.children.push(c); return c; },
    setAttribute(k, v) { attrs[k] = String(v); if (k === 'title') this.title = String(v); },
    getAttribute(k) { return k in attrs ? attrs[k] : null; },
    removeAttribute(k) { delete attrs[k]; },
    addEventListener() {}, closest() { return null; }, querySelector() { return null; },
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
  };
}
const walk = (e, f) => { f(e); e.children.forEach((c) => walk(c, f)); };
const seen = (e) => { const out = []; walk(e, (n) => out.push([n._text, n.title, n.attrs['aria-label'] || ''].join('|'))); return out.join('\n'); };

const DECLS = ['I18N_EN', 'PIC_SET_GROUPS', 'SAT_MODE_LABELS', 'SAT_BOILER_LABELS', 'SAT_PRESET_NAMES', 'SAT_CYCLE_LABELS', 'SAT_STALE_STATES', 'FS_PROTECTED', 'satHist', 'PIC_FLASH_LEGACY_OK', 'picPendingPolls', 'boilerUnsup'];
const FNS = ['i18nLookup', 'i18nString', 't', 'applyI18n', 'i18nText', 'i18nRerender', 'txt', 'statMuted', 'statRow', 'yesno',
  'satRedraw', 'renderSatPage', 'renderSatWeather', 'satHistPush', 'satNum', 'satFmt', 'satLbl', 'satKv', 'satRenderZones', 'satRenderMarkerList',
  'fetchDhwBounds', 'fetchMaxTSetBounds', 'renderDebugGroups', 'renderDiagRec', 'diagRecSize', 'renderOtdStatus', 'renderOtdOvr', 'fetchStatsPanels',
  'renderPicFiles', 'renderPicBanner', 'renderPicSettings', 'picSettingsNote', 'picIcon', 'picSay', 'picModeText', 'picSetPresent', 'fmtPicSetting',
  'pollPicFlash', 'picFlashOutcome', 'fetchSatPage', 'renderFsList', 'renderFsError', 'fsFmtBytes', 'fsFullPath', 'drawLogPause'];

function page(answers) {
  const byId = {}, requests = [];
  const document = {
    hidden: false, activeElement: null, documentElement: el('html'), body: el('body'), createElement: el,
    createTextNode: (s) => { const e = el('#text'); e._text = String(s); return e; },
    getElementById: (id) => byId[id] || (byId[id] = el('div')),
    querySelector: () => null,
    querySelectorAll(q) {
      const m = /^\[([\w-]+)\]$/.exec(q), hit = [];
      if (m) Object.values(byId).forEach((e) => walk(e, (n) => { if (m[1] in n.attrs) hit.push(n); }));
      return hit;
    },
  };
  const body = DECLS.map(decl).join('') +
    "var i18nLang = 'en', i18nPack = null, setData = {}, satLastData = null, satLastWeather = null, satMarkers = [], i18nAgain = {};\n" +
    "var fsCurrentPath = '/', diagRecBusy = false, picBusy = false, logPaused = false, ovrIface = null, dialOffShown = '', APIGW = '/api/';\n" +
    'var SAT_DHW_SETPOINT_MIN = 30, SAT_DHW_SETPOINT_MAX = 60, SAT_MAXTSET_MIN = 20, SAT_MAXTSET_MAX = 80, SAT_HIST_MAX = 100, sat = {}, CONN = {};\n' +
    FNS.map(fn).join('') +
    `return { run: function (code) { return eval(code); },
      lang: function (l, p) { i18nLang = l; i18nPack = p; applyI18n(document); i18nRerender(); } };`;
  const given = {
    document,
    fetchWithRetry: (u) => {
      requests.push(u);
      const k = Object.keys(answers || {}).find((x) => u.includes(x));
      return Promise.resolve({ ok: !!k, status: k ? 200 : 500, json: () => Promise.resolve((answers || {})[k]) });
    },
    fetch: (u) => given.fetchWithRetry(u),
    setTimeout: () => 0, clearTimeout: () => {},   // no later polls in this test
  };
  // Everything that is neither given, cut out nor a JavaScript global is an empty function.
  const env = new Proxy(given, {
    has: (o, k) => typeof k === 'string' && (k in o || !(k in globalThis)),
    get: (o, k) => (k === Symbol.unscopables ? undefined : k in o ? o[k] : () => undefined),
  });
  const api = new Function('env', 'with (env) { return (function () {\n' + body + '\n})(); }')(env);
  return { ...api, byId, requests };
}

const settle = async () => { for (let i = 0; i < 10; i++) await new Promise((r) => setImmediate(r)); };
// Draws in English and changes to Dutch; the other page is Dutch before it draws.
async function follows(code, ids, answers) {
  const a = page(answers), b = page(answers);
  a.run(code); await settle();
  const english = ids.map((i) => seen(a.byId[i])), asked = a.requests.length;
  a.lang('nl', NL);
  b.lang('nl', NL); b.run(code); await settle();
  ids.forEach((id, i) => {
    const want = seen(b.byId[id]);
    assert.notEqual(want, english[i], id + ': the sample has no translated text, so it proves nothing');
    assert.equal(seen(a.byId[id]), want, id + ' keeps the old language');
  });
  await settle();
  assert.equal(a.requests.length, asked, 'a language change asks the gateway nothing');
  return a;
}

const SAT = '{ enabled: true, active: true, control_mode: 1, boiler_status: 1, active_preset: 1, cycle_count: 3, last_cycle_class: 1, final_setpoint: 41, flow_temp: 40, zones: [{ index: 1, room_temp: 20.5, setpoint: 21, active: true }] }';

test('SAT page: the values of the last sat/status answer', async () => {
  const p = await follows('satLastData = ' + SAT + '; renderSatPage(satLastData);', ['satControlStatus', 'satPwmKv', 'satSmartKv', 'satExtKv']);
  assert.equal(p.run('satHist.set.length'), 1, 'the same answer again is no new point in the chart');
});
test('a redraw of an old SAT answer leaves the shared model alone (Home reads sat.roomLost)', () => {
  const p = page();
  p.run('satLastData = { enabled: true, active: true, room_temp_lost: true }; renderSatPage(satLastData);');
  assert.equal(p.run('sat.roomLost'), true);
  p.run('sat.roomLost = false;');   // a newer sat/status answer, read on Home
  p.lang('nl', NL);
  assert.equal(p.run('sat.roomLost'), false);
});
test('the messages button adds no point to the SAT chart', () => {
  assert.match(SRC, /satMsgUserOpen = !satMsgUserOpen;\n\s*if \(satLastData\) renderSatPage\(satLastData, true\);/);
});
test('SAT page: a click on Raw data changes the arrow and leaves the translated text in place', () => {
  assert.doesNotMatch(fn('wireSat'), /rt\.textContent = /);
  assert.match(fn('wireSat'), /rt\.firstChild\.nodeValue = open/);
});
test('Monitor > Log: a paused log still says Resume', () => {
  const p = page();
  p.byId.logPause = el('button'); p.byId.logPause.setAttribute('data-i18n', 'tools.log_pause');   // as in v2.html
  p.run('logPaused = true;');
  p.lang('nl', NL);
  assert.equal(p.byId.logPause.textContent, '▶ ' + NL.sat.log_resume);
});
// The markup gives these two elements a text of their own, which applyI18n() puts back. That text would be false here.
test('Advanced > PIC: a failed flash keeps its error, in the new language', async () => {
  const p = page({ 'flash-status': { flashstatus: { flashing: false, progress: -1, filename: 'gateway.hex', error: 'checksum' } } });
  p.byId.picProgTxt = el('div'); p.byId.picProgTxt.setAttribute('data-i18n', 'h_set.pic_ready');   // as in v2.html
  p.run('picSawRunning = true; pollPicFlash();'); await settle();
  assert.match(p.byId.picProgTxt.textContent, /checksum/);
  p.lang('nl', NL);
  assert.equal(p.byId.picProgTxt.textContent, NL.adv.pic_flash_error.replace('{{reason}}', 'checksum'));
});
test('SAT page: no answer yet does not become "unavailable on this device"', async () => {
  const p = page();   // every request fails with a 500
  p.byId.satNoDataMsg = el('div'); p.byId.satNoDataMsg.setAttribute('data-i18n', 'h_mon.sat_nodata');   // as in v2.html
  p.run('fetchSatPage();'); await settle();
  p.lang('nl', NL);
  assert.equal(p.byId.satNoDataMsg.textContent, NL.tools.sat_status_retrying);
});
test('and back: Dutch to English', () => {
  const p = page(), en = page(), code = "renderDebugGroups({ fwversion: '2.0.5', wifi_stored: true })";
  en.run(code); p.lang('nl', NL); p.run(code); p.lang('en', null);
  assert.equal(seen(p.byId.dbgGroups), seen(en.byId.dbgGroups));
});
test('SAT page: weather', () => follows('renderSatWeather({ enabled: true, valid: true, temperature: 7, humidity: 80, wind_speed: 9, age_seconds: 200, latitude: 0, longitude: 0 })', ['satWeatherKv', 'satCoords']));
test('SAT page: marker list', () => follows('satRenderMarkerList()', ['satMarkerList']));
test('SAT page: the range in the title of both sliders', () => follows('fetchDhwBounds(); fetchMaxTSetBounds()', ['satDhwSlider', 'satMaxSlider'], { v2: {} }));

test('Advanced > Debug: the groups', () => follows("renderDebugGroups({ fwversion: '2.0.5', wifi_stored: true, psram_found: true, psram_size: 8388608, psram_free: 8000000, mqttconnected: true })", ['dbgGroups']));
test('Advanced > Debug: the recorder', () => follows("renderDiagRec({ state: 'stopped', has_data: true, psram: true })", ['diagRecStatus']));
test('Advanced > PIC: files, banner and settings', () => follows("renderPicFiles([{ name: 'gateway.hex', version: '6.8', size: 2048 }]); renderPicBanner({ status: 'ready', current: '6.8' }); renderPicSettings({}, { otgwmode: 'G' })", ['picFiles', 'picBanner', 'picPrTable']));
test('Advanced > File System: the list', () => follows("renderFsList([{ name: 'a.txt', size: 10, type: 'file' }], { usedBytes: 1, totalBytes: 2, freeBytes: 1 })", ['fsTableBody', 'fsCrumb']));
test('Advanced > File System: the read error', () => follows("renderFsError(t('adv.fs_read_failed'))", ['fsTableBody']));

test('Monitor > Connection: OT-Direct status and overrides', () => follows("renderOtdStatus({ mode: 'gateway', ot_online: true }); renderOtdOvr({})", ['otdStatusRows', 'otdOvrList']));
test('Monitor > Statistics: what the boiler does not support', () => follows('fetchStatsPanels()', ['boilerUnsupList'], { 'boiler-support': { unsupported_read: [{ msgid: 5, friendly: '', label: 'x' }], unsupported_write: [] } }));
