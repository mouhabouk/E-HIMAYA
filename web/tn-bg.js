/* The agreed background of e-Himaya (Yamen, 2026-11-14, cover of the committee deck, "شبكة الولايات"):
   Tunisia drawn by its own points, twinkling; a wave of gold light leaves the national room in Tunis and crosses the
   country; the Civil Protection units ringed in gold; the 24 governorate seats joined to the national room, a report
   running along every link; the national room breathing. Same drawing as scripts/tracking/trust-backgrounds.py,
   live on a canvas. Data: tn-points.js. Honours prefers-reduced-motion (one still frame). */
(function () {
  const PAL = {
    night: { dot: [143, 168, 255], gold: [201, 162, 74], line: 0.22, dotA: 0.22, k: 1 },
    day: { dot: [31, 63, 160], gold: [156, 122, 34], line: 0.28, dotA: 0.16, k: 0.9 },
  };
  const LOOP = 9000; // ms: the wave crosses the country in 9 s
  function mount(cv, opt) {
    opt = opt || {};
    const P = window.TN_POINTS, ctx = cv.getContext('2d');
    const rnd = (() => { let s = 7; return () => ((s = (s * 16807) % 2147483647) / 2147483647); })();
    const tw = P.land.map(() => rnd()), starts = P.seats.map(() => rnd());
    let W = 0, H = 0, dpr = 1, pj, land, units, seats, hub, reach;
    function layout() {
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = cv.clientWidth; H = cv.clientHeight;
      cv.width = W * dpr; cv.height = H * dpr;
      let cx = W * (typeof opt.cx === 'function' ? opt.cx() : (opt.cx ?? 0.5));
      let h = H * (opt.h ?? 0.94), top = (H - h) / 2;
      if (opt.anchor) { const el = document.querySelector(opt.anchor); if (el && el.offsetWidth) { const r = el.getBoundingClientRect(); cx = r.left + r.width / 2; h = r.height * (opt.h ?? 0.92); top = r.top + (r.height - h) / 2; } }
      const k = h / (37.6 - 30.2), c34 = Math.cos(34 * Math.PI / 180);
      pj = ([lon, lat]) => [cx + (lon - 9.55) * k * c34, top + (37.6 - lat) * k];
      land = P.land.map(pj); units = P.units.map(pj); seats = P.seats.map(pj); hub = seats[0];
      reach = Math.max(...land.map(([x, y]) => Math.hypot(x - hub[0], y - hub[1])));
      land = land.map(([x, y], i) => [x, y, Math.hypot(x - hub[0], y - hub[1]), tw[i]]);
    }
    const A = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${Math.max(0, Math.min(1, a)).toFixed(3)})`;
    const ease = (u) => u * u * (3 - 2 * u);
    function frame(ms) {
      const t = (ms % LOOP) / LOOP, c = PAL[document.documentElement.classList.contains('light') ? 'day' : 'night'];
      const sc = Math.max(0.8, H / 900);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
      ctx.lineWidth = 1; ctx.strokeStyle = A(c.gold, c.line);
      ctx.beginPath(); for (let i = 1; i < seats.length; i++) { ctx.moveTo(seats[i][0], seats[i][1]); ctx.lineTo(hub[0], hub[1]); } ctx.stroke();
      ctx.strokeStyle = A(c.gold, 0.45); ctx.beginPath(); for (const [x, y] of units) { ctx.moveTo(x + 3.5 * sc, y); ctx.arc(x, y, 3.5 * sc, 0, 7); } ctx.stroke();
      const front = t * reach * 1.25, band = 34 * sc;
      for (const [x, y, d, w] of land) {
        const g = Math.exp(-(((d - front) / band) ** 2));
        const a = c.dotA + 0.12 * Math.sin(2 * Math.PI * (t * 4 + w)) + 0.62 * g;
        const r = (1.4 + 1.6 * g) * sc;
        ctx.fillStyle = A(g < 0.5 ? c.dot : c.gold, a * c.k);
        ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
      }
      for (let i = 1; i < seats.length; i++) {
        const [x, y] = seats[i], u = (t * 2 + starts[i]) % 1, e = ease(u);
        ctx.fillStyle = A(c.gold, 0.9 * Math.sin(Math.PI * u));
        ctx.beginPath(); ctx.arc(x + (hub[0] - x) * e, y + (hub[1] - y) * e, 2.6 * sc, 0, 7); ctx.fill();
        ctx.fillStyle = A(c.gold, 0.8); ctx.beginPath(); ctx.arc(x, y, 3.4 * sc, 0, 7); ctx.fill();
      }
      for (let k = 0; k < 2; k++) {
        const ph = (t * 3 + k / 2) % 1; ctx.strokeStyle = A(c.gold, 0.7 * (1 - ph));
        ctx.beginPath(); ctx.arc(hub[0], hub[1], (8 + 34 * ph) * sc, 0, 7); ctx.stroke();
      }
      ctx.fillStyle = A(c.gold, 1); ctx.beginPath(); ctx.arc(hub[0], hub[1], (5.5 + 1.5 * Math.sin(2 * Math.PI * t * 3)) * sc, 0, 7); ctx.fill();
    }
    layout(); addEventListener('resize', layout);
    new MutationObserver(layout).observe(document.documentElement, { attributes: true, attributeFilter: ['dir'] });
    const hm = location.hash.match(/bgt=([\d.]+)/); if (hm) opt.at = LOOP * +hm[1];
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (still || opt.at != null) { frame(opt.at ?? LOOP * 0.3); new MutationObserver(() => frame(opt.at ?? LOOP * 0.3)).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] }); return; }
    let last = 0;
    (function loop(ms) { if (ms - last > 33) { frame(ms); last = ms; } requestAnimationFrame(loop); })(0);
  }
  window.TNBG = { mount };
})();
