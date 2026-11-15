// Prints the approved guide (scripts/guide/build.py) to an A4 PDF with Playwright's Chromium.
//   node scripts/guide/pdf.mjs <page.html> <out.pdf>
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const [src, out] = process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage();
await page.emulateMedia({ colorScheme: 'light', media: 'print' });
await page.goto(pathToFileURL(src).href, { waitUntil: 'networkidle', timeout: 120000 });
await page.pdf({
  path: out, format: 'A4', printBackground: true, preferCSSPageSize: true, timeout: 0,
  displayHeaderFooter: true, headerTemplate: '<span></span>',
  footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#5B6478"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
});
await browser.close();
