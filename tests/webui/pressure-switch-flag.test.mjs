// TASK-1734 guard: the web UI shows the CH water pressure exactly as decoded from MsgID 18,
// like MQTT, REST and Home Assistant do (Robert, 2026-11-08). The TASK-1682 "switch?" mark for
// a fixed 0.1 bar is gone: no time window, no dash, no tooltip, no special colour.
//
// Checks every pressure readout in data/v2.js and runs the REAL fmt() and pressClass().
// Point OTGW_V2_JS at an older copy (git show HEAD~1:... > file) to see it red.
//
// Run: node --test tests/webui/pressure-switch-flag.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { i18nEn } from './lib/i18n-en.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');
// TASK-1764: labels are t('key') calls; read them as the built-in English the page shows without a pack.
const { i18nString } = i18nEn(SRC);
const EN_SRC = SRC.replace(/\bt\('([\w.]+)'\)/g, (m, k) => (i18nString(k) === undefined ? m : "'" + i18nString(k) + "'"));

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

test('no pressure-switch mark is left in v2.js', () => {
  assert.ok(!/PRESS_SWITCH|pressFlatSince|trackPressSwitch|pressIsSwitch|pressText|setPress/.test(SRC),
    'TASK-1682 switch code still present');
});

test('every pressure readout shows the decoded value', () => {
  // TASK-3976: a readout shows the value of an override, else the decoded value; ovrVal() gives the one that counts.
  const shown = "ovrVal('pressure', model.pressure)";
  const readout = (id) => {
    const m = SRC.match(new RegExp("txt\\('" + id + "', fmt\\((\\w+), 2, ' bar'\\)\\)"));
    assert.ok(m, '#' + id + ' shows two decimals and bar');
    assert.ok(SRC.slice(0, m.index).lastIndexOf(m[1] + ' = ' + shown) > SRC.slice(0, m.index).lastIndexOf('\n  function '), '#' + id + ' gets ' + shown + ' in its own function');
  };
  readout('aPress'); readout('bPress');
  assert.ok(EN_SRC.includes("l: 'Pressure', v: fmt(" + shown + ", 2, ' bar')"), 'mobile chip');
  assert.match(EN_SRC, /press = ovrVal\('pressure', model\.pressure\);(?:(?!\n  function )[^])*\['PRESSURE', fmt\(press, 2, ' bar'\), pressClass\(press\), 'pressure'\]/, 'grid cell keeps the normal colour band');
  assert.match(SRC, /function ovrVal\(field, own\) \{ var o = ovrOn\(field\); return o && o\.active && o\.value !== null \? o\.value : own; \}/, 'without an override it is the decoded value');
  assert.ok(/case 18: if \(isAck\) \{ model\.pressure = f88\(u16\); changed = true; \} break;/.test(SRC), 'MsgID 18 stores the decoded value only');
});

test('0.1 bar reads as 0.10 bar in the normal low-pressure band', () => {
  const api = new Function([extractFunction(SRC, 'fmt'), extractFunction(SRC, 'pressClass'),
    'return { fmt, pressClass };'].join('\n'))();
  assert.equal(api.fmt(0.1, 2, ' bar'), '0.10 bar');
  assert.equal(api.pressClass(0.1), 'alert');
});
