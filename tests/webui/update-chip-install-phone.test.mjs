// TASK-3242: the "new version available" header chip has an Install link next to the release link and the dismiss
// button. Drives the REAL v2.html/v2.js in headless Chrome with mobile emulation at 390 and 320 px: the chip must show
// the Install link, keep the page free of horizontal scroll, and Install must point at the update page.
// GitHub is answered by a stub in the page (no network). Point OTGW_DATA_DIR at an older data/ to see it red.
//
// Run: node --test tests/webui/update-chip-install-phone.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const B = (v) => ({ value: v, type: 'b' });
const SETTINGS = { updatecheck: B(true), updatecheckasked: B(true), updatecheckbeta: B(false), ui_onboarded: B(true) };
const FAST = `(function(){var st=window.setTimeout;window.setTimeout=function(f,ms){return st.call(window,f,ms===30000?300:ms)};
  var rf=window.fetch.bind(window);
  window.fetch=function(u,o){ if(String(u).indexOf('https://api.github.com/')===0){
    return Promise.resolve(new Response(JSON.stringify([{tag_name:'v2.0.0',prerelease:false,draft:false}]),{status:200,headers:{'content-type':'application/json'}})); }
    return rf(u,o); };})()`;

for (const W of [390, 320]) {
  test('update chip with Install at ' + W + ' px: shown, no horizontal scroll, Install goes to the update page', { skip: !CHROME && 'no Chrome' }, async () => {
    const H = 844;
    const h = await startPage({ width: W, height: H, beforeScript: FAST, api: (m, p) => {
      if (p.endsWith('/v2/settings') && m === 'GET') return SETTINGS;
      if (p.endsWith('/v2/device/info') && m === 'GET') return { device: { fwversion: '2.0.0-beta.520+aaaaaaa' } };
      return undefined;
    } });
    try {
      await h.send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 2, mobile: true });
      await h.send('Page.reload', { ignoreCache: true });
      assert.ok(await h.until(`!!document.getElementById('hdrUpdInstall')`, 15000), 'the Install link is shown');
      const r = await h.evalJs(`(function(){ var a = document.getElementById('hdrUpdInstall'), b = a.getBoundingClientRect();
        return { href: a.getAttribute('href'), text: a.textContent, l: Math.round(b.left), r: Math.round(b.right), w: Math.round(b.width),
          iw: innerWidth, sw: document.documentElement.scrollWidth }; })()`);
      assert.equal(r.text, 'Install');
      assert.match(r.href, /update#github$/, JSON.stringify(r));
      assert.ok(r.l >= 0 && r.r <= W, 'Install is on screen: ' + JSON.stringify(r));
      assert.ok(r.sw <= W, 'no horizontal scroll: ' + JSON.stringify(r));
      assert.deepEqual(h.exceptions, []);
      if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-chip-' + W + '.png');
    } finally { await h.close(); }
  });
}
