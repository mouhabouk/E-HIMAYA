// The early-warning simulation of the presentation (Yamen, 2026-11-14): a thermal camera of a textile factory sees a
// fire; the safety officer has 60 s, then the owner 30 s more, then the operations room gets an automatic report. The
// slides play it stage by stage on 3D renders of the scene (assets/early-warning, made by early-warning/render.js from
// the interactive page early-warning/index.html), with a countdown that runs on each slide, the officer's two buttons
// on the phone (confirm, false alarm) that branch the story, the controls (next, back, restart) and the video of the
// whole chain in PowerPoint's own player (play, pause, seek). Every slide carries the amber [SIM] mark.
import {DISPM, MONO} from './deck-kit.mjs';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const ASSET = f => fileURLToPath(new URL(`./assets/early-warning/${f}`, import.meta.url));
const SHOT = (mode, k) => ASSET(`${mode}-${k}.png`);
const TOTAL = 90;

// the six stages of the chain; t is the time since the detection at the end of the stage, run the time the
// countdown covers on the slide
const STAGES = [
  {k: 'detect', name: 'الرصد', tone: 'red', t: 0, from: 0, big: '0 ث', cap: 'لحظة الرصد',
    head: 'الكاميرا الحرارية ترصد الخطر', body: 'حرارة فوق العتبة ودخان في مخزن الأقمشة. الكاميرا هي التي تكشف، فلا بث متواصل ولا حِمل على الخادم.',
    list: ['كاميرا حرارية واحدة على شبكة المؤسسة', 'عتبة حرارة تُضبط حسب المكان', 'دخان، ارتفاع في الحرارة، أو نار']},
  {k: 'bridge', name: 'الجسر', tone: 'amber', t: 2, from: 0, big: '2 ث', cap: 'من الرصد إلى المنظومة',
    head: 'الجسر يوقّع الإنذار ويرسله', body: 'حاسوب صغير على شبكة المؤسسة يأخذ صورة من الكاميرا، ويوقّع الإنذار بمفتاحها، ويرسله إلى المنظومة.',
    list: ['اتصال خارج فقط، لا منفذ مفتوح إلى المؤسسة', 'إنذار موقّع لا يُزوَّر ولا يُعاد', 'إن انقطع الخط، يُحفظ ويُرسل عند عودته']},
  {k: 'officer', name: 'مسؤول السلامة', tone: 'navy', t: 60, from: 2, big: '60 ث', cap: 'مهلة مسؤول السلامة', decide: true,
    head: 'المرحلة الأولى: مسؤول السلامة', body: 'هاتفه يرنّ حتى في الوضع الصامت، مع صورة اللقطة. أمامه زرّان على الشاشة:'},
  {k: 'owner', name: 'صاحب المؤسسة', tone: 'orange', t: 90, from: 60, big: '30 ث', cap: 'مهلة صاحب المؤسسة', decide: true,
    head: 'المرحلة الثانية: صاحب المؤسسة', body: 'لم يُجب مسؤول السلامة. يرنّ هاتف صاحب المؤسسة أيضا، ويبقى المسؤول قادرا على الرد:'},
  {k: 'room', name: 'القاعة', tone: 'red', t: 90, from: 90, big: '90 ث', cap: 'بلا جواب: القاعة آليا',
    head: 'بلاغ آلي في قاعة العمليات', body: 'بلاغ حريق مصدره «جهاز آلي»، باسم المؤسسة وموقعها على الخريطة، والشاحنة تنطلق.',
    list: ['بطاقة المؤسسة: النشاط والطاقة والمواد الخطرة', 'ممثل السلامة ورقم هاتفه', 'صورة اللقطة والبث الحي للكاميرا']},
  {k: 'message', name: 'الإعلام', tone: 'green', t: 90, from: 90, big: '✓', cap: 'المسؤولان على علم',
    head: 'رسالة للمسؤولين معا', body: 'تصل مسؤول السلامة وصاحب المؤسسة: «أُبلغت الحماية المدنية». وعند غلق التدخل تصلهما النتيجة.',
    list: ['«تمت السيطرة على الحريق»', 'أو «عملية بدون تدخل»', 'كل ذلك محفوظ في سجل المؤسسة']},
];
const FALSE = {k: 'false', name: 'كشف خاطئ', tone: 'green', head: 'أُغلق التنبيه: كشف خاطئ',
  body: 'اختار المسؤول سببا جاهزا (طبخ، تمرين، خلل في الكاميرا...). لم يصل شيء إلى القاعة، فلا خروج دون تدخل.',
  list: ['السبب محفوظ في سجل المؤسسة', 'ويظهر للقاعة في قائمة التنبيهات المسبقة', 'تكرار الكشف الخاطئ يدعو إلى ضبط العتبة']};
const CONFIRM = {k: 'confirm', name: 'تأكيد', tone: 'red', head: 'تأكيد الحريق: بلاغ فوري',
  body: 'ضغط المسؤول زر النجدة، فوصل البلاغ إلى القاعة في الحال، دون انتظار بقية المهلة.',
  list: ['الصورة والموقع وبطاقة المؤسسة مع البلاغ', 'كل ثانية وُفّرت تُحسب للتدخل', 'والرسالة نفسها تصل المسؤولين بعده']};

// adds the slides to the plan; returns their numbers
export function planEw(K) {
  const P = {intro: K.add('ewintro')};
  P.stage = STAGES.map(() => K.add('ew'));
  P.false = K.add('ew'); P.confirm = K.add('ew'); P.video = K.add('ewvideo');
  return P;
}

// draws them in the current colour set; back is the slide the simulation comes from, after the one it leads to
export function drawEw(K, P, {crumb, back, after}) {
  const {pres, A} = K, C = K.C, mode = K.MODE, night = mode === 'night';
  const amber = 'F5B400', on = night ? C.onTone : 'FFFFFF';

  // the frame of every slide: the [SIM] mark, the way back, the stage strip and the controls
  const sim = s => {
    K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x: 1.67, y: 0.14, w: 1.55, h: 0.28, rectRadius: 0.14, fill: {color: amber}, line: {color: amber}});
    K.text(s, '[SIM] محاكاة', {x: 1.67, y: 0.14, w: 1.55, h: 0.28, align: 'center', fontSize: 9.5, bold: true, color: '182038'});
  };
  const top = (s, n, title) => {
    sim(s); K.crumb(s, crumb); K.title(s, title);
    K.button(s, 'الفهرس', 0.5, 0.6, 1.0, K.home, true);
    K.button(s, 'المؤسسات', 1.62, 0.6, 1.15, back);
    K.foot(s); K.counter(s, n);
  };
  const strip = (s, cur) => {
    const sw = 12.33 / STAGES.length;
    STAGES.forEach((st, j) => {
      const x = 12.83 - (j + 1) * sw, here = j === cur, past = j < cur, col = K.tone(st.tone);
      A(K.shape(s, pres.shapes.LINE, {x: x + 0.04, y: 6.12, w: sw - 0.08, h: 0, line: {color: here ? col : past ? C.gold : C.edge, width: here ? 3 : 1.25}}), 'wipe', 200 + j * 60, 300, 'r');
      K.text(s, `${j + 1}  ${st.name}`, {x: x + 0.04, y: 6.17, w: sw - 0.08, h: 0.3, fontSize: 10.5, align: 'center', bold: here, color: here ? col : C.mute, fit: 'shrink', ...K.link(P.stage[j])});
    });
  };
  const controls = (s, next, prev, nextLabel = 'التالي ←') => {
    K.button(s, nextLabel, 0.5, 6.62, 1.55, next, true);
    if (prev) K.button(s, '→ السابق', 2.17, 6.62, 1.15, prev);
    K.button(s, '⟲ من البداية', 3.44, 6.62, 1.35, P.stage[0]);
    K.button(s, 'الفيديو', 4.91, 6.62, 1.0, P.video);
  };
  const scene = (s, k) => {
    A(K.panel(s, 0.45, 1.55, 7.85, 4.43, {fill: {color: night ? '1C2540' : 'FFFFFF'}}), 'fade', 0, 400);
    A(K.image(s, {path: SHOT(mode, k), x: 0.5, y: 1.58, w: 7.75, h: 4.36, altText: 'مشهد ثلاثي الأبعاد لمصنع نسيج: الكاميرا والجسر والخادم والهواتف والقاعة'}), 'fade', 100, 700);
  };
  // the countdown: 0 to 90 seconds right to left, the officer's and the owner's spans, and this stage's span running
  const clock = (s, st, x0, w, y) => {
    const X = t => x0 + w * (1 - t / TOTAL);
    A(K.text(s, st.big, {x: x0 + w - 1.9, y, w: 1.9, h: 0.62, fontSize: 30, fontFace: MONO, bold: true, color: K.tone(st.tone), align: 'right', ...(/ث/.test(st.big) ? {} : {rtlMode: false, lang: 'en-US'})}), 'zoom', 150, 500);
    A(K.text(s, st.cap, {x: x0, y: y + 0.12, w: w - 2.0, h: 0.4, fontSize: 12, bold: true, color: C.mute}), 'fade', 200, 400);
    const yb = y + 0.78;
    A(K.shape(s, pres.shapes.RECTANGLE, {x: x0, y: yb, w, h: 0.14, fill: {color: C.line}}), 'fade', 250, 300);
    [[0, 60, 'navy'], [60, 90, 'orange']].forEach(([a, b, t]) => {
      A(K.shape(s, pres.shapes.RECTANGLE, {x: X(b), y: yb + 0.16, w: X(a) - X(b), h: 0.04, fill: {color: K.tone(t)}}), 'fade', 250, 300);
    });
    if (st.t > 0) {
      const done = st.from, run = st.t - st.from;
      if (done > 0) A(K.shape(s, pres.shapes.RECTANGLE, {x: X(done), y: yb, w: X(0) - X(done), h: 0.14, fill: {color: C.gold}}), 'fade', 300, 300);
      // the stage's own span fills while the slide is shown: a tenth of the real time, so 60 s run in 6 s
      if (run > 0) A(K.shape(s, pres.shapes.RECTANGLE, {x: X(st.t), y: yb, w: X(done) - X(st.t), h: 0.14, fill: {color: K.tone(st.tone)}}), 'wipe', 500, Math.max(800, run * 100), 'r');
    }
    [[0, '0'], [60, '60'], [90, '90 ث']].forEach(([t, l]) => K.text(s, l, {x: X(t) - 0.4, y: yb + 0.22, w: 0.8, h: 0.26, fontSize: 9.5, fontFace: MONO, align: 'center', color: C.mute}));
  };
  // a pill of a tone with the label on it, linking to a slide
  const pill = (s, label, x, y, w, tone, to, dl) => {
    const col = tone ? K.tone(tone) : C.panel;
    A(K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x, y, w, h: 0.44, rectRadius: 0.22, fill: {color: col}, line: {color: tone ? col : C.line}, ...K.link(to)}), 'zoom', dl, 400);
    A(K.text(s, label, {x, y, w, h: 0.44, align: 'center', fontSize: 12.5, bold: true, color: tone ? on : C.ink, ...K.link(to)}), 'zoom', dl, 400);
  };
  const words = (s, st, x0, w, y, dl = 400) => {
    A(K.text(s, st.head, {x: x0, y, w, h: 0.5, fontSize: 18, fontFace: DISPM, color: K.tone(st.tone)}), 'fade', dl, 400);
    A(K.text(s, st.body, {x: x0, y: y + 0.52, w, h: 1.05, fontSize: 12.5, color: C.ink, valign: 'top'}), 'fade', dl + 100, 400);
  };
  const X0 = 8.55, WR = 4.28;

  // the introduction: what the institution gets, the two stages and the room, and the way in
  {
    const s = K.newSlide(P.intro);
    top(s, P.intro, 'الإنذار المبكر للمؤسسات');
    K.lead(s, 'كاميرا حرارية واحدة على شبكة المؤسسة، ثلاثون يوما تجريبيا: تنبّه المسؤولين أولا، ثم القاعة آليا إن لم يُجب أحد.');
    scene(s, 'message');
    [['60 ث', 'مسؤول السلامة', 'صورة وإنذار صوتي يتجاوز الوضع الصامت', 'navy'], ['30 ث', 'صاحب المؤسسة', 'إن لم يُجب المسؤول، ويبقى المسؤول قادرا على الرد', 'orange'],
      ['آليا', 'قاعة العمليات', 'بلاغ بموقع المؤسسة وبطاقتها وصورة الكاميرا', 'red']].forEach(([a, h, b, t], k) => {
      const y = 1.6 + k * 1.12, col = K.tone(t), dl = 400 + k * 250;
      A(K.panel(s, X0, y, WR, 0.95, {line: {color: col, width: 1.5}}), 'fade', dl, 400);
      A(K.text(s, a, {x: X0 + WR - 1.15, y, w: 1.0, h: 0.95, fontSize: 20, fontFace: MONO, bold: true, color: col, align: 'center'}), 'zoom', dl + 80, 400);
      A(K.text(s, h, {x: X0 + 0.15, y: y + 0.08, w: WR - 1.4, h: 0.4, fontSize: 14.5, bold: true, color: C.ink}), 'fade', dl + 100, 400);
      A(K.text(s, b, {x: X0 + 0.15, y: y + 0.46, w: WR - 1.4, h: 0.42, fontSize: 10.5, color: C.mute, valign: 'top'}), 'fade', dl + 120, 400);
      if (k < 2) A(K.shape(s, pres.shapes.DOWN_ARROW, {x: X0 + WR - 0.75, y: y + 0.95, w: 0.2, h: 0.17, fill: {color: C.gold}}), 'fade', dl + 200, 300);
    });
    A(K.text(s, 'بعد التجربة: طلب كتابي، ثم موافقة وسداد، ثم كود سري بالبريد يفعّل أجهزة أكثر لمدة محددة.', {x: X0, y: 4.98, w: WR, h: 0.5, fontSize: 11, color: C.mute, valign: 'top'}), 'fade', 1300, 400);
    K.button(s, 'ابدأ المحاكاة ←', X0 + WR - 2.35, 5.52, 2.35, P.stage[0], true);
    K.button(s, 'شاهد الفيديو', X0, 5.52, 1.75, P.video);
    strip(s, -1);
    K.button(s, 'متابعة العرض ←', 0.5, 6.62, 1.75, after, true);
  }

  // the six stages
  STAGES.forEach((st, i) => {
    const n = P.stage[i], s = K.newSlide(n);
    top(s, n, `محاكاة: حريق في مصنع نسيج  ·  ${i + 1}/${STAGES.length}`);
    scene(s, st.k);
    clock(s, st, X0, WR, 1.55);
    words(s, st, X0, WR, 2.7);
    if (st.decide) {
      // the phone's screen: the two buttons of the real alert, each opening its branch; no answer goes on
      const y = 4.0, dl = 600;
      A(K.panel(s, X0, y, WR, 1.95, {line: {color: K.tone('red'), width: 1.5}}), 'fade', dl, 400);
      A(K.text(s, '🔔 تنبيه مسبق · نار في المخزن · مصنع النسيج', {x: X0 + 0.2, y: y + 0.1, w: WR - 0.4, h: 0.36, fontSize: 11.5, bold: true, color: K.tone('red')}), 'fade', dl, 400);
      pill(s, 'تأكيد الحريق (النجدة)', X0 + WR / 2 + 0.05, y + 0.55, WR / 2 - 0.25, 'red', P.confirm, dl + 200);
      pill(s, 'كشف خاطئ', X0 + 0.2, y + 0.55, WR / 2 - 0.25, 'green', P.false, dl + 250);
      pill(s, i === 2 ? 'دون رد: تمرّ إلى صاحب المؤسسة ←' : 'دون رد: تُبلَّغ القاعة آليا ←', X0 + 0.2, y + 1.18, WR - 0.4, null, P.stage[i + 1], dl + 300);
    } else {
      K.list(s, st.list, X0, 4.25, WR, 0.5, K.tone(st.tone), 600, 12.5);
    }
    strip(s, i);
    const last = i === STAGES.length - 1;
    controls(s, last ? after : P.stage[i + 1], i ? P.stage[i - 1] : P.intro, last ? 'متابعة العرض ←' : 'التالي ←');
  });

  // the two branches of the officer's answer
  [[FALSE, P.false, 2], [CONFIRM, P.confirm, 4]].forEach(([b, n, at]) => {
    const s = K.newSlide(n);
    top(s, n, `محاكاة: حريق في مصنع نسيج  ·  ${b.name}`);
    scene(s, b.k);
    A(K.panel(s, X0, 1.55, WR, 1.0, {line: {color: K.tone(b.tone), width: 1.75}}), 'fade', 150, 400);
    A(K.text(s, b === FALSE ? 'لا شيء يصل القاعة' : 'القاعة في الحال', {x: X0 + 0.2, y: 1.55, w: WR - 0.4, h: 1.0, fontSize: 22, fontFace: DISPM, align: 'center', color: K.tone(b.tone)}), 'zoom', 250, 500);
    words(s, b, X0, WR, 2.7);
    K.list(s, b.list, X0, 4.25, WR, 0.5, K.tone(b.tone), 600, 12.5);
    strip(s, at);
    if (b === FALSE) controls(s, after, P.stage[2], 'متابعة العرض ←');
    else controls(s, P.stage[5], P.stage[2]);
    K.button(s, 'جرّب الجواب الآخر', 6.03, 6.62, 1.7, P.stage[2]);
  });

  // the video of the whole chain, in PowerPoint's own player
  {
    const s = K.newSlide(P.video);
    top(s, P.video, 'السلسلة كاملة في دقيقة');
    K.lead(s, 'اضغط على الفيديو للتشغيل أو الإيقاف المؤقت، ومرّر المؤشر عليه لشريط التقدّم.');
    const w = 8.6, h = w * 9 / 16, x = (13.333 - w) / 2, y = 1.7;
    K.panel(s, x - 0.06, y - 0.06, w + 0.12, h + 0.12, {line: {color: C.gold, width: 1.5}});
    s.addMedia({type: 'video', path: ASSET('early-warning-textile.mp4'), x, y, w, h,
      cover: 'data:image/png;base64,' + readFileSync(ASSET('video-cover.png')).toString('base64')});
    K.button(s, 'المحاكاة التفاعلية ←', 0.5, 6.62, 2.0, P.stage[0], true);
    K.button(s, 'متابعة العرض', 2.62, 6.62, 1.45, after);
  }
}
