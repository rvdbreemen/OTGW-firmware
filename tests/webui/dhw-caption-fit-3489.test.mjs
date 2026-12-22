// TASK-3489: the short caption under the DHW value in the schematic ("FLOW, NO SENSOR") stays inside its box, in all
// five languages. The proposed long label is measured too and reported (no assertion: it is not used in that box).
// OTGW_DATA_DIR=<dir> serves an older data dir (old-vs-fix runs).
// Run: node --test tests/webui/dhw-caption-fit-3489.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, DATA, sleep } from './lib/page-harness.mjs';
import { i18nEn } from './lib/i18n-en.mjs';

const skip = !CHROME && 'no Chrome';
const PACKS = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');
const E = (v) => ({ value: String(v), epoch: 1700000000 });
let FLOW = '70.0';   // boiler flow temperature the fake device reports
const api = (m, p) => {
  if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: { boilertemperature: E(FLOW), returnwatertemperature: E('55.0'), flamestatus: E('on'), dhwmode: E('on'), chmodus: E('off') } };
  if (p.endsWith('/v2/otgw/ot-support')) return { msgids: [{ id: 5, tsR: 1700000000, tsW: 0, blAR: 0, blAW: 0, blUR: 0, blUW: 0 }] };   // 26 never seen
  if (p.endsWith('/v2/sat/status')) return { enabled: false };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC', fwversion: '2.0.0-beta.720+synthetic' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, rest_max_inflight: 2 } };
  return undefined;
};
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m || !fs.existsSync(path.join(PACKS, m[1] + '.json'))) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(path.join(PACKS, m[1] + '.json'))); return true;
};
// Italian is a remote pack (GitHub Pages): that one URL is answered with the file of the tree.
const REMOTE_IT = `;(function(){var real=window.fetch,pack=${JSON.stringify(fs.readFileSync(path.join(PACKS, 'it.json'), 'utf8'))};window.fetch=function(u,i){var s=String(u&&u.url||u);if(/github\\.io\\/.*it\\.json/.test(s))return Promise.resolve(new Response(pack,{status:200}));if(/github\\.io/.test(s))return Promise.resolve(new Response('{}',{status:200}));return real(u,i);};})();`;

const home = (lang) => (lang === 'en' ? i18nEn(fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8')).EN.home
  : JSON.parse(fs.readFileSync(path.join(PACKS, lang + '.json'), 'utf8')).home);

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  for (const width of [320, 375, 1280]) test(`${lang} ${width}px: the DHW caption fits inside its box`, { skip, timeout: 90000 }, async (t) => {
    const h = await startPage({ api, asset, width, height: 1000,
      beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` + (lang === 'it' ? REMOTE_IT : '') });
    try {
      const chip = home(lang).dhw_flow_chip;
      const q = `document.querySelector('[data-i18n="h_home.svg_dhw"]')`;
      assert.ok(await h.until(`(function(){var e=${q};return !!e && e.textContent===${JSON.stringify(chip)}})()`, 40000), 'the flow caption is shown in this language');
      await sleep(500);
      const r = JSON.parse(await h.evalJs(`(function(){ var e = ${q}, b = e.getBBox(), rect = e.parentNode.querySelector('rect'), box = rect.getBBox();
        // the box has rounded corners: at the text baseline it is narrower than its bounding box
        var rx = Number(rect.getAttribute('rx')) || 0, dy = Math.max(0, Number(e.getAttribute('y')) - (box.y + box.height - rx)), inset = dy ? rx - Math.sqrt(rx * rx - dy * dy) : 0;
        var keep = e.textContent, len = e.getAttribute('textLength');
        e.removeAttribute('textLength'); var natural = e.getComputedTextLength();
        e.textContent = ${JSON.stringify(home(lang).dhw_flow_label)}; var long = e.getComputedTextLength();
        e.textContent = keep; if (len) e.setAttribute('textLength', len);
        return JSON.stringify({ left: b.x, right: b.x + b.width, boxLeft: box.x + inset, boxRight: box.x + box.width - inset, width: b.width, natural: natural, long: long }); })()`));
      assert.ok(r.width > 0, 'the schematic is drawn at this width');
      t.diagnostic(`${lang} ${width}px "${chip}" drawn ${r.width.toFixed(0)} of box ${(r.boxRight - r.boxLeft).toFixed(0)}, natural ${r.natural.toFixed(0)}; long label "${home(lang).dhw_flow_label}" natural ${r.long.toFixed(0)}`);
      assert.ok(r.left >= r.boxLeft && r.right <= r.boxRight, `caption ${r.left.toFixed(1)}..${r.right.toFixed(1)} inside box ${r.boxLeft.toFixed(1)}..${r.boxRight.toFixed(1)}`);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

// The boiler display (LCD) in the schematic: "Boiler flow 100°" inside the 124 units wide screen, 2 units free each side.
for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  for (const [temp, width] of [['70.0', 1280], ['100.0', 1280], ['100.0', 375], ['100.0', 320]]) {
    test(`${lang} ${temp} ${width}px: the display line fits inside the screen`, { skip, timeout: 90000 }, async (t) => {
      FLOW = temp;
      const h = await startPage({ api, asset, width, height: 1000,
        beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` + (lang === 'it' ? REMOTE_IT : '') });
      try {
        const want = home(lang).lcd_dhw_flow.replace('{{temp}}', String(Math.round(Number(temp))));
        const q = `document.getElementById('aLcd')`;
        assert.ok(await h.until(`(function(){var e=${q};return !!e && e.textContent===${JSON.stringify(want)}})()`, 40000), 'the display shows the flow line in this language');
        await sleep(500);
        const r = JSON.parse(await h.evalJs(`(function(){ var e = ${q}, b = e.getBBox(), box = e.parentNode.querySelector('rect.lcd').getBBox(), len = e.getAttribute('textLength');
          e.removeAttribute('textLength'); var natural = e.getComputedTextLength(); if (len) e.setAttribute('textLength', len);
          return JSON.stringify({ left: b.x, right: b.x + b.width, boxLeft: box.x, boxRight: box.x + box.width, width: b.width, natural: natural }); })()`));
        assert.ok(r.width > 0, 'the schematic is drawn at this width');
        t.diagnostic(`${lang} ${width}px "${want}" drawn ${r.width.toFixed(0)} of screen ${(r.boxRight - r.boxLeft).toFixed(0)}, natural ${r.natural.toFixed(0)}`);
        assert.ok(r.left >= r.boxLeft + 2 && r.right <= r.boxRight - 2, `text ${r.left.toFixed(1)}..${r.right.toFixed(1)} inside screen ${r.boxLeft.toFixed(1)}..${r.boxRight.toFixed(1)} with 2 units free`);
        assert.deepEqual(h.exceptions, []);
      } finally { await h.close(); }
    });
  }
}
