// Builds the awareness booklets (docs/booklets/*.html) into the PDFs the API serves
// (services/api/app/modules/content/booklets/*.pdf). Usage: node scripts/booklets/build.js
// A new edition: edit the HTML, run this script, commit the HTML and the PDFs together.
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..', '..');
const BOOKLETS = ['community', 'facilitator'];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (const key of BOOKLETS) {
    await page.goto('file://' + path.join(ROOT, 'docs', 'booklets', `${key}.html`));
    await page.evaluate(() => document.fonts.ready);
    const out = path.join(ROOT, 'services', 'api', 'app', 'modules', 'content', 'booklets', `${key}.pdf`);
    await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
    console.log(out);
  }
  await browser.close();
})();
