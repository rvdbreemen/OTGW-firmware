// TASK-3427 AC4 and AC5: the location save and the opt-out must follow the firmware rule of TASK-3341.
//   Rule: while a user is opted out ("Do not use a location") every place write is ignored by the gateway, only an explicit
//   ui_locationoptout=false ends it, and an opt-out empties the stored place.
//   AC5: locSave() posts ui_locationoptout=false FIRST when the user is opted out, then satweatherlat, then satweatherlon, one
//        after the other; when a later POST fails the opt-out is set again (best effort), the original error is what the
//        caller gets, a failing lon still puts lat back, and a user who is not opted out sees the old order and no flag POST.
//   AC4: locOptOut() reads the settings back after the accepted POST, so the model holds the emptied place (the Location row
//        draws from it); a failing read back after an accepted POST does not turn the opt-out into an error.
//
// Runs the REAL shipped locSave(), locOptOut(), locPost(), locReadBack(), locOptedOut() and locNum() cut out of data/v2.js
// against a fake device that models the firmware rule. OTGW_V2_JS points at an older v2.js for the red run.
//
// Not covered here (needs Chrome, headless page test T7 and T8 of tests/webui/sat-settings-refetch-3427.test.mjs, later):
// the Location row and the SAT pointer row showing the opted-out state after the opt-out, and the dialog going to its
// 'savefail' state. Not covered at all: the firmware side of the rule (TASK-3341).
//
// Run: node --test tests/webui/location-save-order-3427.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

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

const NAMES = ['locNum', 'locKey', 'locOptedOut', 'locPost', 'locReadBack', 'locSave', 'locOptOut'];
const CODE = NAMES.map(n => extractFunction(SRC, n)).join('\n') + '\nreturn { locSave: locSave, locOptOut: locOptOut };';
const make = new Function('setData', 'APIGW', 'fetch', 'var fetchWithRetry = function (u, o) { return fetch(u, o); };\n' + CODE);

const OLD = { lat: 52.37, lon: 4.90 };     // synthetic place already stored
const NEW = { lat: 52.09, lon: 5.12 };     // synthetic place the user saves

// A fake gateway. rule 'new' is the TASK-3341 rule, 'legacy' accepts place writes while opted out and keeps the place on opt-out.
// fail: { '<name>=<value>': 'http' | 'net' | 'lost' }; http answers 500 (nothing applied), net throws (nothing applied),
// lost applies the write and then throws (the answer got lost); ignored answers 200 and applies nothing.
function device({ rule = 'new', optout = false, fail = {} } = {}) {
  const dev = { optout, lat: OLD.lat, lon: OLD.lon, log: [], inflight: 0, maxInflight: 0 };
  const json = () => ({ settings: { satweatherlat: { value: dev.lat }, satweatherlon: { value: dev.lon }, ui_locationoptout: { value: dev.optout } } });
  function apply(name, value) {
    if (name === 'ui_locationoptout') { dev.optout = value; if (rule === 'new' && value === true) { dev.lat = 0; dev.lon = 0; } return; }
    if (rule === 'new' && dev.optout) return;               // the place write is ignored while opted out
    if (name === 'satweatherlat') dev.lat = value;
    if (name === 'satweatherlon') dev.lon = value;
  }
  dev.fetch = async (url, opts) => {
    dev.inflight++; dev.maxInflight = Math.max(dev.maxInflight, dev.inflight);
    try {
      await new Promise(r => setTimeout(r, 1));
      if (!opts || !opts.method) {
        dev.log.push('GET');
        if (fail.GET === 'http') return { ok: false, status: 500 };
        return { ok: true, status: 200, json: async () => json() };
      }
      const b = JSON.parse(opts.body), entry = b.name + '=' + b.value;
      dev.log.push('POST ' + entry);
      const f = fail[entry];
      if (f === 'net') throw new TypeError('network down');
      if (f === 'http') return { ok: false, status: 500 };
      if (f === 'ignored') return { ok: true, status: 200 };
      apply(b.name, b.value);
      if (f === 'lost') throw new TypeError('answer lost');
      return { ok: true, status: 200 };
    } finally { dev.inflight--; }
  };
  dev.setData = () => ({ satweatherlat: { value: dev.lat }, satweatherlon: { value: dev.lon }, ui_locationoptout: { value: dev.optout } });
  return dev;
}
function lib(dev) {
  const setData = dev.setData();
  return Object.assign({ setData }, make(setData, 'http://192.168.1.2/api/', dev.fetch));
}
const posts = dev => dev.log.filter(l => l !== 'GET');
const httpErr = e => { assert.deepEqual(e, { http: 500 }); return true; };

test('AC5: an opted-out user saves a place: flag false FIRST, then lat, then lon, then one read back', async () => {
  const dev = device({ optout: true }), l = lib(dev);
  const r = await l.locSave(NEW.lat, NEW.lon);
  assert.deepEqual(dev.log, ['POST ui_locationoptout=false', 'POST satweatherlat=' + NEW.lat, 'POST satweatherlon=' + NEW.lon, 'GET']);
  assert.deepEqual(r, NEW);
  assert.equal(dev.optout, false); assert.equal(dev.lat, NEW.lat); assert.equal(dev.lon, NEW.lon);
  assert.equal(l.setData.satweatherlat.value, NEW.lat, 'the model holds the new place after the read back');
  assert.equal(l.setData.ui_locationoptout.value, false);
});

test('AC5: a user who is not opted out keeps the old order and posts no flag', async () => {
  const dev = device({ optout: false }), l = lib(dev);
  const r = await l.locSave(NEW.lat, NEW.lon);
  assert.deepEqual(dev.log, ['POST satweatherlat=' + NEW.lat, 'POST satweatherlon=' + NEW.lon, 'GET']);
  assert.deepEqual(r, NEW);
});

test('AC5: the requests go one after the other (never two in flight)', async () => {
  const dev = device({ optout: true }), l = lib(dev);
  await l.locSave(NEW.lat, NEW.lon);
  assert.equal(dev.maxInflight, 1);
});

test('AC5: opted out, lat fails: the opt-out is set again, the caller gets the lat error, nothing is half saved', async () => {
  const dev = device({ optout: true, fail: { ['satweatherlat=' + NEW.lat]: 'http' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), httpErr);
  assert.deepEqual(posts(dev), ['POST ui_locationoptout=false', 'POST satweatherlat=' + NEW.lat, 'POST ui_locationoptout=true']);
  assert.equal(dev.optout, true, 'the user is opted out again, not un-opted-out without a place');
  assert.equal(l.setData.ui_locationoptout.value, true, 'the failure path reads the device back into the model');
});

test('AC5: opted out, lon fails: lat is put back, then the opt-out is set again, the caller gets the lon error', async () => {
  const dev = device({ optout: true, fail: { ['satweatherlon=' + NEW.lon]: 'http' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), httpErr);
  assert.deepEqual(posts(dev), ['POST ui_locationoptout=false', 'POST satweatherlat=' + NEW.lat, 'POST satweatherlon=' + NEW.lon,
    'POST satweatherlat=' + OLD.lat, 'POST ui_locationoptout=true']);
  assert.equal(dev.optout, true);
  assert.notEqual(dev.lat, NEW.lat, 'the new lat does not stay behind');
});

test('AC5: opted out, the device refuses the flag POST (HTTP error): nothing changed, so no restore POST', async () => {
  const dev = device({ optout: true, fail: { 'ui_locationoptout=false': 'http' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), httpErr);
  assert.deepEqual(posts(dev), ['POST ui_locationoptout=false']);
  assert.equal(dev.optout, true);
});

test('AC5: opted out, the answer to the flag POST is lost but the device applied it: the opt-out is set again', async () => {
  const dev = device({ optout: true, fail: { 'ui_locationoptout=false': 'lost' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), e => e instanceof TypeError);
  assert.deepEqual(posts(dev), ['POST ui_locationoptout=false', 'POST ui_locationoptout=true']);
  assert.equal(dev.optout, true, 'a lost answer must not leave the user un-opted-out without a place');
});

test('AC5: not opted out, lon fails: lat is put back and no flag is posted (unchanged behaviour)', async () => {
  const dev = device({ optout: false, fail: { ['satweatherlon=' + NEW.lon]: 'http' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), httpErr);
  assert.deepEqual(posts(dev), ['POST satweatherlat=' + NEW.lat, 'POST satweatherlon=' + NEW.lon, 'POST satweatherlat=' + OLD.lat]);
  assert.equal(dev.lat, OLD.lat);
});

test('AC5: when the restore itself fails the caller still gets the ORIGINAL error', async () => {
  const dev = device({ optout: true, fail: { ['satweatherlat=' + NEW.lat]: 'http', 'ui_locationoptout=true': 'net' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), httpErr);
  assert.deepEqual(posts(dev), ['POST ui_locationoptout=false', 'POST satweatherlat=' + NEW.lat, 'POST ui_locationoptout=true']);
});

test('AC5: the new order also works against a gateway without the rule (legacy: writes accepted while opted out)', async () => {
  const dev = device({ rule: 'legacy', optout: true }), l = lib(dev);
  const r = await l.locSave(NEW.lat, NEW.lon);
  assert.deepEqual(r, NEW);
  assert.equal(dev.optout, false);
});

test('AC4: the opt-out reads the settings back: the model holds the emptied place', async () => {
  const dev = device({ optout: false }), l = lib(dev);
  assert.equal(l.setData.satweatherlat.value, OLD.lat);
  await l.locOptOut();
  assert.deepEqual(dev.log, ['POST ui_locationoptout=true', 'GET']);
  assert.equal(l.setData.ui_locationoptout.value, true);
  assert.equal(l.setData.satweatherlat.value, 0, 'the old latitude is gone from the model');
  assert.equal(l.setData.satweatherlon.value, 0, 'the old longitude is gone from the model');
});

test('AC4: a read back that fails after the accepted POST does not turn the opt-out into an error', async () => {
  const dev = device({ optout: false, fail: { GET: 'http' } }), l = lib(dev);
  await l.locOptOut();                                   // resolves
  assert.deepEqual(dev.log, ['POST ui_locationoptout=true', 'GET']);
  assert.equal(l.setData.ui_locationoptout.value, true, 'the accepted POST still decides the flag');
});

test('AC4: when the opt-out POST itself fails the call rejects and the model is untouched', async () => {
  const dev = device({ optout: false, fail: { 'ui_locationoptout=true': 'http' } }), l = lib(dev);
  await assert.rejects(l.locOptOut(), httpErr);
  assert.deepEqual(dev.log, ['POST ui_locationoptout=true']);
  assert.equal(l.setData.ui_locationoptout.value, false);
  assert.equal(l.setData.satweatherlat.value, OLD.lat);
});

// TASK-3342: "your earlier location is unchanged" is only said when that is certain; else the error is marked unconfirmed.
const unconfirmed = want => e => { assert.equal(!!e.unconfirmed, want, 'unconfirmed'); return true; };

test('a lost latitude answer is unconfirmed: the gateway may hold the new latitude', async () => {
  const dev = device({ fail: { ['satweatherlat=' + NEW.lat]: 'lost' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), unconfirmed(true));
  assert.equal(dev.lat, NEW.lat, 'the earlier location is in fact changed');
  const refused = device({ fail: { ['satweatherlat=' + NEW.lat]: 'http' } });   // contrast: an HTTP refusal stored nothing
  await assert.rejects(lib(refused).locSave(NEW.lat, NEW.lon), unconfirmed(false));
});

test('a lost longitude answer is unconfirmed, also when the latitude is put back', async () => {
  const dev = device({ fail: { ['satweatherlon=' + NEW.lon]: 'lost' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), unconfirmed(true));
  assert.deepEqual([dev.lat, dev.lon], [OLD.lat, NEW.lon], 'half changed');
});

test('a read back that differs from what was sent is unconfirmed', async () => {
  const dev = device({ fail: { ['satweatherlon=' + NEW.lon]: 'ignored' } }), l = lib(dev);
  await assert.rejects(l.locSave(NEW.lat, NEW.lon), unconfirmed(true));
});

test('opted out, a lost latitude answer is unconfirmed too, also when the opt-out is set again', async () => {
  const out = device({ optout: true, fail: { ['satweatherlat=' + NEW.lat]: 'lost' } });
  await assert.rejects(lib(out).locSave(NEW.lat, NEW.lon), unconfirmed(true));
  assert.deepEqual([out.optout, out.lat, out.lon], [true, 0, 0]);
});
