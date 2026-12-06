// Renders the concept mockups of «ء-حماية شريك» (docs/partners/mockups/*.html, written by build.py) to
// docs/partners/shots/*.png at scale 2: phones 390×844, sheets 1600 wide. Run from the repo root:
//   python3 -I docs/partners/build.py && node docs/partners/render.mjs
import { createRequire } from 'module';
import { readdirSync, mkdirSync } from 'fs';
import { dirname, join } from 'path';
import { fileURLToPath, pathToFileURL } from 'url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, 'mockups'), out = join(here, 'shots');
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const files = readdirSync(src).filter(f => f.endsWith('.html')).sort((a, b) => (a.startsWith('d') ? 1 : 0) - (b.startsWith('d') ? 1 : 0) || a.localeCompare(b));  // sheets last: they show the phones
for (const f of files) {
  const sheet = f.startsWith('d');
  const page = await browser.newPage({ viewport: sheet ? { width: 1600, height: 900 } : { width: 390, height: 844 }, deviceScaleFactor: 2 });
  await page.goto(pathToFileURL(join(src, f)).href);
  await page.evaluate(() => document.fonts.ready);
  const el = await page.$(sheet ? '.sheet' : '.phone');
  await el.screenshot({ path: join(out, f.replace('.html', '.png')), omitBackground: !sheet });
  await page.close();
}
await browser.close();
console.log(`${files.length} shots → ${out}`);
