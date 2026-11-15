// Records the one-minute video of the early-warning page (scenario «no answer»), for the presentation's video slide:
//   node video.js <three.min.js>   → raw.webm, then
//   ffmpeg -ss 0.6 -i raw.webm -vf scale=1280:-2 -c:v libx264 -pix_fmt yuv420p -crf 31 -preset slow -tune animation
//          -movflags +faststart ../assets/early-warning/early-warning-textile.mp4
// and the cover: ffmpeg -ss 2 -i <mp4> -frames:v 1 -vf scale=960:-2 ../assets/early-warning/video-cover.png
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({args:['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']});
  const ctx = await b.newContext({viewport:{width:1280,height:720}, recordVideo:{dir:'vid', size:{width:1280,height:720}}});
  const p = await ctx.newPage();
  await p.route('**/three.min.js', r=>r.fulfill({path:process.argv[2], contentType:'application/javascript'}));
  const html = fs.readFileSync('index.html','utf8');
  await p.setContent('<!doctype html><html lang="ar"><head><meta charset="utf-8"></head><body>'+html+'</body></html>');
  await p.addStyleTag({content:`
    body{border:0!important;overflow:hidden}
    .stage{position:fixed!important;inset:0!important;height:100vh!important;z-index:50;border:8px solid #152D78;box-shadow:inset 0 0 0 1px #C9A24A}
    .hud{max-width:440px!important;top:20px!important;right:20px!important}
    .clock b{font-size:34px} .now{font-size:17px!important;line-height:1.7!important}
    .lbl{font-size:15px!important;padding:3px 11px!important}
    .hint{display:none}
    #card{position:fixed;inset:0;z-index:60;display:grid;place-items:center;background:#0B1A3F;color:#fff;font-family:"IBM Plex Sans Arabic",Tahoma,sans-serif;direction:rtl;transition:opacity .8s;text-align:center}
    #card h1{font-size:46px;margin:0 0 12px} #card p{font-size:22px;color:#C9D3F0;margin:0 auto;max-width:900px;line-height:1.8}
    #card .gold{width:120px;height:3px;background:#C9A24A;margin:18px auto}
    #card .sim{display:inline-block;margin-top:18px}
  `});
  await p.evaluate(()=>{ const d=document.createElement('div'); d.id='card'; d.innerHTML='<div><h1>الإنذار المبكر للمؤسسات</h1><div class="gold"></div><p>مثال: مصنع نسيج. كاميرا حرارية ترصد الحريق، ثم مسؤول السلامة 60 ثانية، ثم صاحب المؤسسة 30 ثانية، ثم قاعة العمليات آليا.</p><span class="sim">[SIM] محاكاة توضيحية</span></div>'; document.body.appendChild(d); });
  await p.waitForTimeout(4500);
  await p.evaluate(()=>{ document.getElementById('card').style.opacity=0; window.__autoOrbit=0.05; });
  await p.waitForTimeout(1500);
  await p.evaluate(()=>document.getElementById('play').click());
  await p.waitForTimeout(50000);
  await p.evaluate(()=>{ const d=document.getElementById('card'); d.innerHTML='<div><h1>ء-حماية</h1><div class="gold"></div><p>«كشف خاطئ» في أي لحظة يغلق التنبيه دون إزعاج القاعة. «تأكيد» يُبلغها فورا. ودون جواب، تُبلَّغ آليا بعد 90 ثانية، بموقع المؤسسة وبطاقتها وصورة الكاميرا.</p><p style="margin-top:14px;font-size:18px">من المواطن (البلاغ) إلى القيادة (أخذ القرار)</p></div>'; d.style.opacity=1; });
  await p.waitForTimeout(5500);
  const v = p.video(); await ctx.close(); fs.renameSync(await v.path(), 'raw.webm');
  await b.close();
})();
