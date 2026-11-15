// Renders the 3D scene of the early-warning page (index.html) at each stage, night and day, for the presentation
// (early-warning-slides.mjs). three.js r128 is served from a local copy, since the page loads it from cdnjs:
//   npm pack three@0.128.0 && tar xzf three-0.128.0.tgz
//   node render.js <out dir> package/build/three.min.js [index.html]
// then resize to 1600x900 and quantize to 256 colours into ../assets/early-warning/<mode>-<stage>.png
const { chromium } = require('playwright');
const fs = require('fs');
const OUT = process.argv[2];
const FRAMES = [
  ['detect', 'none', 0.4, 0], ['bridge', 'none', 1.6, 0], ['officer', 'none', 25, 0], ['owner', 'none', 72, 0],
  ['room', 'none', 90.5, 2200], ['message', 'none', 90.5, 7500], ['false', 'false', 23, 300], ['confirm', 'confirm', 18.5, 2300],
];
(async () => {
  fs.mkdirSync(OUT, {recursive: true});
  const b = await chromium.launch({args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist']});
  for (const mode of ['night', 'day']) {
    const p = await b.newPage({viewport: {width: 1600, height: 900}, deviceScaleFactor: 1.5});
    await p.route('**/three.min.js', r => r.fulfill({path: process.argv[3], contentType: 'application/javascript'}));
    const html = fs.readFileSync(process.argv[4] || 'index.html', 'utf8');
    await p.setContent(`<!doctype html><html lang="ar"${mode === 'night' ? ' data-theme="dark"' : ''}><head><meta charset="utf-8"></head><body>${html}</body></html>`);
    await p.addStyleTag({content: `html,body{background:transparent!important;border:0!important;box-shadow:none!important;overflow:hidden}
      .stage{position:fixed!important;inset:0!important;height:100vh!important;z-index:50;background:transparent!important}
      .hud,.simtag,.hint,header.top,.scene-top,.steps,.wrap>section:not(.scene-card),footer{display:none!important} .scene-card{border:0!important;box-shadow:none!important;background:transparent!important} .lbl{font-size:17px!important;padding:4px 12px!important}`});
    await p.waitForTimeout(1500);
    await p.evaluate(m => window.__theme(m), mode);
    for (const [name, sc, t, wait] of FRAMES) {
      await p.evaluate(([sc, t]) => window.__ff(sc, t), [sc, t]);
      await p.waitForTimeout(400 + wait);
      await p.evaluate(() => { window.__hold(); document.querySelectorAll('.lbl').forEach(l => { if (/^يرنّ · /.test(l.textContent)) l.textContent = 'يرنّ'; }); });
      await p.waitForTimeout(250);
      await p.locator('#stage').screenshot({path: `${OUT}/${mode}-${name}.png`, omitBackground: true});
      console.log(mode, name);
    }
    await p.close();
  }
  await b.close();
})();
