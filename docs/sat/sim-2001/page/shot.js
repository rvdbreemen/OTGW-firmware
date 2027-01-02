// Screenshots of the built page, to check the layout before publishing.
// Usage: node docs/sat/sim-2001/page/shot.js <index.html> <out dir>
// Needs the playwright package with a Chromium it can start.
// Writes desktop-light.png and mobile-dark.png (full page) and prints
// scroll width, viewport width and page height: the first two must be equal,
// otherwise the page scrolls sideways.
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [page, out] = process.argv.slice(2).map(p => path.resolve(p));
  const browser = await chromium.launch();
  for (const [name, width, scheme] of [['desktop-light', 1200, 'light'], ['mobile-dark', 380, 'dark']]) {
    const p = await browser.newPage({ viewport: { width, height: 900 }, colorScheme: scheme });
    p.on('pageerror', e => console.log('ERR', e.message));
    await p.goto('file://' + page.replace(/\\/g, '/'));
    await p.waitForTimeout(800);
    const size = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth, document.body.scrollHeight].join());
    console.log(name, size);
    await p.screenshot({ path: path.join(out, name + '.png'), fullPage: true });
  }
  await browser.close();
})();
