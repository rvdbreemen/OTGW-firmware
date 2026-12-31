// TASK-3999: the notice of a newer firmware stands out: a bar over the full width of the header, in readable text, with Install as a button.
// The REAL v2.html/v2.js/v2.css in headless Chrome; GitHub is answered by a stub in the page (no network).
// OTGW_DATA_DIR=<older data/> shows it red. OTGW_SHOT_DIR=<dir> saves a picture per case.
//
// Run: node --test tests/webui/update-notice-clear-3999.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const B = (v) => ({ value: v, type: 'b' });
const SETTINGS = { updatecheck: B(true), updatecheckasked: B(true), updatecheckbeta: B(false), ui_onboarded: B(true) };
const before = (theme) => `try{localStorage.setItem('otgw-theme','${theme}')}catch(e){}
  (function(){var st=window.setTimeout;window.setTimeout=function(f,ms){return st.call(window,f,ms===30000?300:ms)};
  var rf=window.fetch.bind(window);window.fetch=function(u,o){if(String(u).indexOf('https://api.github.com/')===0)
    return Promise.resolve(new Response(JSON.stringify([{tag_name:'v2.0.3',prerelease:false,draft:false}]),{status:200,headers:{'content-type':'application/json'}}));
    return rf(u,o)}})()`;
const MEASURE = `(function(){
  function rgb(c){var k=document.createElement('canvas');k.width=k.height=1;var x=k.getContext('2d');x.fillStyle=c;x.fillRect(0,0,1,1);return x.getImageData(0,0,1,1).data}
  function lum(c){var v=[c[0],c[1],c[2]].map(function(u){u/=255;return u<=.04045?u/12.92:Math.pow((u+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]}
  function ratio(f,b){var p=lum(rgb(f)),q=lum(rgb(b));return Math.round((Math.max(p,q)+.05)/(Math.min(p,q)+.05)*10)/10}
  var n=document.getElementById('hdrUpd'),a=n.children[0],i=document.getElementById('hdrUpdInstall'),x=n.querySelector('button'),hd=document.querySelector('.headerrow');
  var cs=getComputedStyle,r=n.getBoundingClientRect(),ir=i.getBoundingClientRect(),xr=x.getBoundingClientRect(),pad=parseFloat(cs(hd).paddingLeft)+parseFloat(cs(hd).paddingRight);
  return {full:Math.round(r.width)>=Math.floor(hd.clientWidth-pad)-1,size:parseFloat(cs(a).fontSize),textRatio:ratio(cs(a).color,cs(n).backgroundColor),barRatio:ratio(cs(n).backgroundColor,cs(hd).backgroundColor),
    installRatio:ratio(cs(i).color,cs(i).backgroundColor),crossTop:Math.round(xr.top-r.top),overlap:ir.right>xr.left&&ir.top<xr.bottom,installH:ir.height,xw:xr.width,xh:xr.height,inside:ir.left>=0&&ir.right<=innerWidth&&xr.right<=innerWidth,
    scroll:document.documentElement.scrollWidth>document.documentElement.clientWidth,text:a.textContent,href:i.getAttribute('href')}})()`;

for (const [width, theme] of [[1280, 'light'], [375, 'dark'], [320, 'light']]) {
  test(`${width} px ${theme}: the notice is a full bar with a readable text and a real button`, { skip: !CHROME && 'no Chrome' }, async () => {
    const h = await startPage({ width, height: 800, beforeScript: before(theme), api: (m, p) => {
      if (p.endsWith('/v2/settings') && m === 'GET') return SETTINGS;
      if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: '2.0.2+aaaaaaa', ipaddress: '192.0.2.10' } };
      return undefined;
    } });
    try {
      await h.evalJs(`document.documentElement.setAttribute('data-theme','${theme}')`);
      assert.ok(await h.until(`!!document.getElementById('hdrUpdInstall')`, 20000), 'the notice is there'); await sleep(400);
      if (process.env.OTGW_SHOT_DIR) await h.shot(path.join(process.env.OTGW_SHOT_DIR, `melding-${width}-${theme}.png`));
      const r = await h.evalJs(MEASURE); console.log('  ' + JSON.stringify(r));
      assert.equal(r.text, 'New version available: v2.0.3'); assert.match(r.href, /update#github$/);
      assert.ok(r.full, 'over the full width of the header'); assert.ok(r.size >= 16, 'text size');
      assert.ok(r.textRatio >= 4.5 && r.installRatio >= 4.5 && r.barRatio >= 3, 'contrast');
      assert.ok(r.installH >= 44 && r.xw >= 44 && r.xh >= 44, 'touch size'); assert.ok(r.crossTop <= 8 && !r.overlap, 'the cross is in the top corner'); assert.ok(r.inside && !r.scroll, 'inside the page');
      // the longest texts of a pack still fit
      await h.evalJs(`document.querySelector('#hdrUpd a').textContent='Neue Version verfügbar: Release Candidate 2 (2.1.0-beta.1044)';document.getElementById('hdrUpdInstall').textContent='Installieren'`);
      const long = await h.evalJs(MEASURE);
      if (process.env.OTGW_SHOT_DIR) await h.shot(path.join(process.env.OTGW_SHOT_DIR, `melding-lang-${width}-${theme}.png`));
      assert.ok(long.inside && !long.scroll && !long.overlap, 'long texts: ' + JSON.stringify(long));
      await h.evalJs(`document.querySelector('#hdrUpd button').click()`);
      assert.equal(await h.evalJs(`!!document.getElementById('hdrUpd')`), false, 'the cross still hides it');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
