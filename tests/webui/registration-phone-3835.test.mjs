// TASK-3835: the wizard step, the one-time card and the Settings card on a phone, in six languages, light and dark: nothing runs outside
// the screen, every control is at least 44 px high, and OK stays in reach. OTGW_SHOT=<prefix> saves screenshots (invented data).
//
// Run: node --test tests/webui/registration-phone-3835.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p); if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json'); if (!fs.existsSync(f)) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
// Italian is not on the gateway: the page fetches it from GitHub Pages (I18N_REMOTE). Here that address gives the pack of this repository, nothing leaves the computer.
const PAGES = `(() => { const f = window.fetch.bind(window); window.fetch = (u, o) => { const s = String(u && u.url || u), m = /^https:\\/\\/rvdbreemen\\.github\\.io\\/.*\\/([a-z]+)\\.json$/.exec(s); if (!/^https:\\/\\/rvdbreemen\\.github\\.io\\//.test(s)) return f(u, o); return m && m[1].length === 2 ? f('/i18n/' + m[1] + '.json') : Promise.reject(new TypeError('no network in this test')); }; })();`;
const TITLE = (l) => l === 'en' ? 'Register your gateway' : JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', l + '.json'), 'utf8')).reg.title;
const b = (v) => ({ value: v, type: 'b' });
const api = (onboarded) => (m, p) => {
  if (p.endsWith('/v2/settings')) return m === 'POST' ? {} : { settings: { ui_onboarded: b(onboarded), hostname: { value: 'otgw', type: 's', maxlen: 32 }, locationlat: { value: 52.1, type: 'f' }, locationlon: { value: 5.4, type: 'f' }, ui_locationoptout: b(false),
    mqttenable: b(false), satsource: { value: 1, type: 'i' }, updatecheck: b(false), updatecheckasked: b(true), statistics: b(false), statisticsasked: b(false), statisticsreported: { value: '', type: 'r', maxlen: 32 } } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: { id: 'abcdefg234', psram: true, optin: 2, consent_ver: 0, ask: false } } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: '2.0.0-beta.900+abc1234', hardwaremode: 'OT-Direct' } };
  return undefined;
};
const MEASURE = (sel) => `(function () { var r = document.querySelector('${sel}'), vw = document.documentElement.clientWidth, out = [], low = [];
  [].forEach.call(r.querySelectorAll('*'), function (e) { var c = e.getBoundingClientRect(); if (c.width && (c.right > vw + 0.5 || c.left < -0.5)) out.push(e.tagName + ' ' + e.textContent.slice(0, 40)); });
  [].forEach.call(r.querySelectorAll('button, label.rtel-switch'), function (e) { var c = e.getBoundingClientRect(); if (c.width && c.height < 43.5) low.push(e.textContent.trim() + ' ' + c.height); });
  return { out: out, low: low, wide: document.documentElement.scrollWidth > vw }; })()`;
const ok = (m, where) => assert.deepEqual(m, { out: [], low: [], wide: false }, where);

for (const lang of ['en', 'nl', 'de', 'el', 'it', 'et']) for (const theme of ['light', 'dark']) {
  test(`registration on a phone: ${lang}, ${theme}`, { skip: !CHROME && 'no Chrome' }, async () => {
    const before = PAGES + `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {} (() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 35000 ? 1500 : ms === 20000 ? 1000 : ms, ...a); })();`;
    const dark = `document.documentElement.setAttribute('data-theme', '${theme}'); document.body.classList.toggle('dark', ${theme === 'dark'})`;
    const widths = async (h, name, sel) => { for (const w of [390, 375]) { await h.resize(w, 844); await sleep(250); ok(await h.evalJs(MEASURE(sel)), `${name} at ${w} px`); if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-${name}-${lang}-${theme}-${w}.png`); } };
    const click = (h, a) => h.evalJs(`document.querySelector('[data-act="${a}"]').click()`);
    let h = await startPage({ api: api(false), asset, beforeScript: before, width: 390, height: 844 });
    try {
      assert.ok(await h.until(`!!document.getElementById('onbBack')`, 20000)); await h.evalJs(dark);
      await click(h, 'begin'); await click(h, 'to-mqtt'); assert.ok(await h.until(`!!document.querySelector('[data-act="loc-keep"]')`, 8000)); await click(h, 'loc-keep'); await click(h, 'finish');
      assert.ok(await h.until(`document.getElementById('onbBack').textContent.indexOf(${JSON.stringify(TITLE(lang))}) >= 0`, 8000), 'the text of this language');
      await widths(h, 'wizard', '#onbBack');
      // TASK-3955: No is as easy to find as Yes. Both are on the screen when the step opens, equally high, and the last sentence can be read above them.
      for (const high of [844, 667]) {
        await h.resize(375, high); await h.evalJs(`document.getElementById('onbBack').scrollTop = 0`); await sleep(250);
        const box = `(function () { var q = function (s) { var r = document.querySelector('#onbBack ' + s).getBoundingClientRect(); return { left: Math.round(r.left), right: Math.round(r.right), top: r.top, bottom: r.bottom, high: Math.round(r.height), wide: Math.round(r.width) }; }; return { yes: q('.reg-yes'), no: q('.reg-no'), acts: q('.reg-acts'), until: q('.reg-until'), back: q('[data-act="back-reg"]'), view: window.innerHeight }; })()`;
        const at = await h.evalJs(box), say = `${lang} 375x${high}: ${JSON.stringify(at)}`;
        assert.equal(at.view, high); assert.ok(at.yes.top >= 0 && at.yes.bottom <= high && at.no.top >= 0 && at.no.bottom <= high, 'both buttons on the screen: ' + say);
        assert.equal(at.yes.high, at.no.high, 'equally high: ' + say); for (const b of [at.yes, at.no]) assert.deepEqual([b.left, b.right], [at.until.left, at.until.right], 'as wide as the text: ' + say);
        if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-wizard-${lang}-${theme}-375x${high}-top.png`);
        await h.evalJs(`document.getElementById('onbBack').scrollTop = 99999`); await sleep(150);
        const end = await h.evalJs(box); assert.ok(end.until.top >= 0 && end.until.bottom <= end.acts.top + 1 && end.no.bottom <= end.back.top + 1 && end.back.bottom <= high, 'free after scrolling: ' + lang + JSON.stringify(end));
        if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-wizard-${lang}-${theme}-375x${high}-end.png`);
      }
    } finally { await h.close(); }
    h = await startPage({ api: api(true), asset, beforeScript: before, width: 390, height: 844 });
    try {
      assert.ok(await h.until(`!!document.getElementById('regAsk')`, 20000)); await h.evalJs(dark);
      for (const w of [390, 375]) {
        await h.resize(w, 844); await sleep(250); await h.evalJs(`if (document.getElementById('regAskPop').hidden) document.querySelector('#regAsk > button').click()`); await sleep(150);
        ok(await h.evalJs(MEASURE('#regAskPop')), `card at ${w} px`);
        const m = await h.evalJs(`(function () { var c = document.getElementById('regAskPop').getBoundingClientRect(); return { left: c.left, right: window.innerWidth - c.right, bar: window.innerWidth - document.documentElement.clientWidth }; })()`);
        if (!m.bar) assert.ok(Math.abs(m.left - m.right) <= 1, 'the card is in the middle: ' + JSON.stringify(m)); else assert.ok(m.right - m.bar >= 8, 'free of the scroll bar: ' + JSON.stringify(m));
        const r = await h.evalJs(`(function () { var o = document.querySelector('[data-act="reg-no"]').getBoundingClientRect(); return { bottom: o.bottom, top: o.top, title: document.getElementById('regAskTitle').textContent }; })()`);
        assert.ok(r.top >= 0 && r.bottom <= 844, 'both buttons are on the screen: ' + JSON.stringify(r)); assert.equal(r.title, TITLE(lang));
        const u = JSON.parse(await h.evalJs(`JSON.stringify({ until: document.querySelector('#regAskPop .reg-until').getBoundingClientRect().bottom, acts: document.querySelector('#regAskPop .acts').getBoundingClientRect().top })`));
        assert.ok(u.until <= u.acts + 1, 'nothing is sent unless you agree: readable without scrolling: ' + JSON.stringify(u));
        const same = await h.evalJs(`(function () { var a = document.querySelector('#regAskPop .reg-acts'), y = a.querySelector('.reg-yes').getBoundingClientRect(), n = a.querySelector('.reg-no').getBoundingClientRect(), u = document.querySelector('#regAskPop .reg-until').getBoundingClientRect(), eq = function (b) { return Math.abs(b.left - u.left) < 1 && Math.abs(b.right - u.right) < 1; }; return { text: eq(y) && eq(n), grid: getComputedStyle(a).display, high: Math.round(y.height) === Math.round(n.height), wide: Math.round(y.width) === Math.round(n.width) }; })()`);
        assert.deepEqual(same, { text: true, grid: 'grid', high: true, wide: true }, 'the two buttons of the card are equal, and as wide as the text');
        if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-card-${lang}-${theme}-${w}.png`);
        await h.evalJs(`document.querySelector('#regAsk > button').click()`);
      }
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`); assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`); assert.ok(await h.until(`!!document.getElementById('regId')`, 20000));
      await h.evalJs(`document.getElementById('setcard-reg').scrollIntoView()`);
      await widths(h, 'settings', '#setcard-reg');
    } finally { await h.close(); }
  });
}
