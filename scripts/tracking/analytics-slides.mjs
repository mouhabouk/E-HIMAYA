// The analysis of the data and the AI that detects and foresees risk (Yamen, 2026-12-07: «الإشارة في التقارير والعرض
// لفكرة Grafana والقيمة المضافة في تحليل المعطيات واعتماد الذكاء الاصطناعي في كشف الخطر والتنبؤ، مع لقطات من Grafana»).
// Drawn with the deck kit (deck-kit.mjs) and shared by the system presentation (pitch-pptx.mjs, every slide) and the
// defence (defence-pptx.mjs, the compact set: the value, one picture slide, the AI).
//
// Facts: docs/monitoring/grafana.md and infra/grafana/build.py (ten dashboards as code, scopes, refresh 30 s),
// infra/monitoring/prometheus.yml (15 s), the model cards (services/api/app/modules/modelcards/texts.py),
// services/vision/EVALUATION.md, docs/decision-support.md, app/modules/forecast (Rothermel, flood advisory, GloFAS, SPI),
// app/modules/weather (FWI, daily readiness), app/modules/anomaly. Pictures: assets/grafana (grafana-shots.py), taken on a
// test platform under a generated load: every picture slide carries the amber [SIM] mark.
import {DISP, DISPM, MONO, ind} from './deck-kit.mjs';
import {fileURLToPath} from 'node:url';

const SHOT = (name, mode) => fileURLToPath(new URL(`./assets/grafana/${name}-${mode}.jpg`, import.meta.url));
// width / height of each picture (grafana-shots.py prints them)
const RATIO = {national: 1.706, regional: 1.837, operations: 2.043, admin: 1.5, intake: 2.029, 'inside-night': 2.711, 'inside-day': 2.098};

export const GF_VALUES = [
  ['مصدر واحد للرقم', 'كل لوحة تقرأ المقاييس نفسها التي تقرؤها لوحة القيادة والقاعة: لا نسخة ثانية للمعطيات، ولا جدول يُملأ باليد.'],
  ['لكل مسؤول لوحته', 'الوزير يرى الولايات كلها، والوالي ولايته، والقاعة نطاقها، ومدير النظام الجانب التقني. Grafana نفسه يرفض ما لا يحق للحساب فتحه.'],
  ['الاتجاه لا اللحظة', 'سلاسل زمنية تُظهر تطوّر مستوى الأزمة والحصيلة البشرية والبلاغات في الدقيقة، فيُقرأ المنحى قبل أن يصير أزمة.'],
  ['عتبات تُقرأ بنظرة', 'كل مؤشر بلونه مقابل هدفه: زمن استقبال البلاغ مقابل ثانيتين، وعمر النسخة الاحتياطية مقابل خمس دقائق، ومستوى الأزمة بألوانه.'],
  ['المقارنة وترتيب الأولويات', 'جدول يقارن الولايات في أزمة بمستواها وحصيلتها ووسائلها ونقائصها، وترتيب حسب الثقل يوجّه التعزيز إلى حيث يلزم.'],
  ['مفتوح ومحلي ومكتوب كرمز', 'عشر لوحات مكتوبة كرمز ومراجَعة باختبارات، تُستورد كما هي في أي Grafana. لا معطى شخصي فيها: أعداد ونسب وأزمنة فقط.'],
];
const GF_FIGURES = [['10', 'لوحات: 3 للقرار والعمليات و7 تقنية'], ['3', 'أماكن في المنظومة، لا صفحة مستقلة'], ['30 ث', 'تحيين كل لوحة'], ['0', 'معطى شخصي في أي لوحة']];

// the picture slides: title, lead, two pictures (name, caption), the band under them
export const GF_SHOTS = [
  {k: 'committees', title: 'حوصلة لجان الأزمة على Grafana', lead: 'المصدر نفسه، والنطاق حسب الصلاحية: الوزير يرى الولايات كلها ملوّنة بمستواها ومرتّبة حسب الثقل، والوالي يرى ولايته وحدها.',
    items: [['national', 'حوصلة اللجنة الوطنية (الوزير): الولايات في أزمة، الحصيلة، المقارنة'], ['regional', 'حوصلة اللجنة الجهوية (الوالي): ولايته وحدها']],
    band: 'قرار جماعي على أرقام واحدة تتحيّن آليا، بدل حصائل هاتفية تتأخر وتختلف من جهة إلى أخرى.'},
  {k: 'room', title: 'قاعة العمليات والشاشة الكبيرة', lead: 'عون القاعة يرى البلاغات والتدخلات والوسائل في نطاقه، والنافذة نفسها داخل لوحة القيادة وعلى الشاشة الكبيرة للقاعة.',
    items: [['operations', 'لوحة العمليات: البلاغات حسب الصنف، التدخلات، الوسائل، الطقس'], ['inside', 'نافذة Grafana داخل المنظومة (نبض المنظومة)']],
    band: 'من عدّ البلاغات إلى قراءة الضغط: أين يتركّز، وما الصنف الغالب، وهل تكفي الوسائل.'},
  {k: 'tech', title: 'عين مدير النظام على صحة المنظومة', lead: 'حالة كل خدمة، والخادم والحاويات، والدخول، والطوابير ومنها طابور الذكاء الاصطناعي، والنسخ الاحتياطي، مع التنبيهات.',
    items: [['admin', 'شاشة مدير النظام: الخدمات، الموارد، الحلقات الخلفية، التنبيهات'], ['intake', 'استقبال البلاغات ونداءات الاستغاثة: الزمن مقابل الهدف']],
    band: 'لوحة النسخ الاحتياطي كشفت أثناء الاختبار عطلا صامتا فأُصلح ودُوّن في دليل التنصيب: المراقبة تمنع العطل الذي لا يراه أحد.'},
];

// the AI that detects and foresees risk: three columns; tag says what kind of model it is
export const AI_RISK = [
  {name: 'الكشف', sub: 'ما يحدث الآن', tone: 'red', items: [
    ['النار والدخان', 'كاشف YOLOX مدرَّب للمشروع يلتقط 0.96 من صور النار، والتنبيه يتأكد في 3 إطارات من 5.', 'تعلّم آلي'],
    ['الأرواح في خطر', 'نموذج لغوي محلي (Qwen3) يقرأ نص البلاغ بالفصحى والدارجة والفرنسية، يرفع الأولوية ولا يخفّضها أبدا.', 'نموذج لغوي'],
    ['المؤشر غير العادي', 'البلاغات وزمن الوصول ونسبة الإنجاز مقارنة بالأيام نفسها في السنوات الثلاث الماضية.', 'إحصاء']]},
  {name: 'التنبؤ', sub: 'ما قد يحدث', tone: 'sky', items: [
    ['انتشار الحريق', 'نموذج Rothermel بنماذج الوقود الثلاثة عشر والريح والانحدار: مساحة متوقعة ترسم على الخريطة.', 'نموذج فيزيائي'],
    ['الفيضان', 'الأمطار المرصودة والمتوقعة على نموذج التضاريس، تكمّلها مصادر GloFAS ومؤشر الجفاف SPI.', 'تقدير استرشادي'],
    ['الخطر اليومي', 'مؤشر FWI مقارنة بتاريخ كل منطقة غابية، ونموذج غرق للشواطئ يبقى في الظل حتى تعتمده اللجنة.', 'مؤشر وتعلّم آلي']]},
  {name: 'القرار', sub: 'ما يُقترح', tone: 'purple', items: [
    ['الوسائل والمسار', 'الحاجة من الصنف والطقس والتنبؤ بعد طرح الملتزم، والوسائل مرتّبة حسب زمن الوصول.', 'قواعد معلّلة'],
    ['التصعيد والإنذار', 'مستوى أزمة مقترح، ونموذج إنذار معبّأ بمضلع التنبؤ يراجعه المحرر أو اللجنة.', 'قواعد معلّلة'],
    ['مساعد القائد', 'قرارات مرقّمة ومعلّلة، وقراءة الأوامر المملاة: 86.7٪ مطابقة تامة على 60 أمرا محجوزا [SIM].', 'نموذج لغوي']]},
];

// from the datum to the decision: one loop
export const LOOP = [
  ['الجمع', 'البلاغات والكاميرات والحساسات والطقس والتدخلات في سجل واحد.', 'navy'],
  ['الكشف والتنبؤ', 'النماذج المحلية تستخرج الإشارة: نار، أرواح في خطر، انتشار متوقع، مؤشر غير عادي.', 'red'],
  ['القياس', 'Prometheus يجمع المؤشرات كل 15 ثانية، وLoki السجلات، دون نسخة ثانية للمعطيات.', 'orange'],
  ['القراءة', 'Grafana يعرض لكل مسؤول لوحته: الاتجاه والعتبة والمقارنة، وتتحيّن كل 30 ثانية.', 'sky'],
  ['القرار والتعلّم', 'المسؤول يقرّر، وكل تصحيح يعود درسا لمركز التدريب الذاتي.', 'green'],
];

// adds the slides to the plan; compact keeps the value, the committees' pictures and the AI
export function planGf(K, {compact = false} = {}) {
  const P = {why: K.add('gfwhy')};
  P.shots = (compact ? GF_SHOTS.slice(0, 1) : GF_SHOTS).map(() => K.add('gfshot'));
  P.risk = K.add('airisk');
  if (!compact) P.loop = K.add('gfloop');
  return P;
}

// draws them in the current colour set; crumb is the eyebrow, back the slide of the button «الفهرس», after the next part
export function drawGf(K, P, {crumb, back, after, compact = false} = {}) {
  const {pres, A} = K, C = K.C, mode = K.MODE, night = mode === 'night';
  const shots = compact ? GF_SHOTS.slice(0, 1) : GF_SHOTS, order = [P.why, ...P.shots, P.risk, ...(P.loop ? [P.loop] : [])];
  const nav = (s, n) => {
    const i = order.indexOf(n), next = order[i + 1] || after;
    K.button(s, 'الفهرس', 0.5, 0.6, 1.0, back || K.home, true);
    if (i > 0) K.button(s, 'السابقة', 1.62, 0.6, 0.95, order[i - 1]);
    if (next) K.button(s, 'التالية', i > 0 ? 2.69 : 1.62, 0.6, 0.95, next);
    K.foot(s); K.counter(s, n);
  };
  const sim = s => {
    K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x: 1.67, y: 0.14, w: 1.55, h: 0.28, rectRadius: 0.14, fill: {color: 'F5B400'}, line: {color: 'F5B400'}});
    K.text(s, '[SIM] محاكاة', {x: 1.67, y: 0.14, w: 1.55, h: 0.28, align: 'center', fontSize: 9.5, bold: true, color: '182038'});
  };
  const band = (s, t, dl) => A(K.text(s, t, {x: 0.5, y: 6.38, w: 12.33, h: 0.5, fontSize: 13.5, bold: true, color: C.gold, align: 'center', valign: 'top'}), 'fade', dl, 600);

  // Grafana: the value it adds to the analysis of the data
  {
    const s = K.newSlide(P.why);
    K.crumb(s, crumb); K.title(s, 'Grafana: المعطيات تتحوّل إلى قراءة');
    K.lead(s, 'منصة تحليل وعرض مفتوحة المصدر على خوادم الديوان، تقرأ ما يجمعه Prometheus من مقاييس المنظومة وما يحفظه Loki من سجلاتها.', {w: 9.6, x: 2.45});
    GF_VALUES.forEach(([h, b], k) => {
      const col = k % 3, row = Math.floor(k / 3), w = 3.95, x = 12.83 - (col + 1) * w - col * 0.24, y = 1.75 + row * 2.0, dl = 300 + k * 130;
      A(K.panel(s, x, y, w, 1.85), 'fade', dl, 500);
      A(K.shape(s, pres.shapes.LINE, {x: x + 0.3, y: y + 0.25, w: w - 0.6, h: 0, line: {color: C.gold, width: 1.5}}), 'wipe', dl + 80, 500, 'l');
      A(K.text(s, [{text: ind(k + 1) + '  ', options: {color: C.gold, fontFace: DISP}}, {text: h, options: {}}], {x: x + 0.3, y: y + 0.33, w: w - 0.6, h: 0.42, fontSize: 16, fontFace: DISPM, color: C.ink}), 'fade', dl + 120, 400);
      A(K.text(s, b, {x: x + 0.3, y: y + 0.78, w: w - 0.6, h: 1.0, fontSize: 11.5, color: C.mute, valign: 'top'}), 'fade', dl + 160, 400);
    });
    const fw = (12.33 - 0.3 * 3) / 4;
    GF_FIGURES.forEach(([v, l], k) => K.figure(s, 12.83 - (k + 1) * fw - k * 0.3, 5.9, fw, v, l, 1200 + k * 130, C.gold, 22));
    nav(s, P.why);
  }

  // the pictures: two per slide, side by side at one height, each with its caption
  shots.forEach((d, k) => {
    const n = P.shots[k], s = K.newSlide(n);
    sim(s); K.crumb(s, crumb); K.title(s, d.title); K.lead(s, d.lead, {w: 9.6, x: 2.45, h: 0.6, valign: 'top', fontSize: 12.5});
    const top = 2.0, Hh = 3.75, gap = 0.3;
    const rs = d.items.map(([name]) => RATIO[name] || RATIO[`${name}-${mode}`]);
    const total = rs.reduce((a, r) => a + Hh * r, 0) + gap * (rs.length - 1), scale = Math.min(1, 12.33 / total), h = Hh * scale;
    let x = 0.5 + 12.33 - (12.33 - total * scale) / 2;
    d.items.forEach(([name, cap], i) => {
      const w = h * rs[i], dl = 250 + i * 250, y = top + (Hh - h) / 2; x -= w;
      A(K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x: x - 0.05, y: y - 0.05, w: w + 0.1, h: h + 0.1, rectRadius: 0.06, fill: {color: C.panel}, line: {color: C.edge, width: 1}}), 'fade', dl, 500);
      A(K.image(s, {path: SHOT(name, mode), x, y, w, h, altText: cap}), 'fade', dl, 500);
      A(K.text(s, cap, {x: x - 0.1, y: y + h + 0.1, w: w + 0.2, h: 0.36, fontSize: 11, bold: true, color: C.mute, align: 'center', fit: 'shrink'}), 'fade', dl + 100, 500);
      x -= gap * scale;
    });
    band(s, d.band, 900);
    nav(s, n);
  });

  // the AI: from detecting the risk to foreseeing it
  {
    const s = K.newSlide(P.risk);
    K.crumb(s, crumb); K.title(s, 'الذكاء الاصطناعي: من كشف الخطر إلى التنبؤ به');
    K.lead(s, 'كل نموذج يعمل على خوادم الديوان ويُعرض بطبيعته (تعلّم آلي، نموذج فيزيائي، إحصاء): يقترح ويعلّل، والإنسان يقرّر.', {w: 9.6, x: 2.45});
    const w = 3.95, g = 0.24, y0 = 1.72;
    AI_RISK.forEach((c, k) => {
      const x = 12.83 - (k + 1) * w - k * g, col = K.tone(c.tone), dl = 250 + k * 400;
      A(K.shape(s, pres.shapes.CHEVRON, {x, y: y0, w: w + 0.05, h: 0.58, fill: {color: col}, flipH: true}), 'wipe', dl, 500, 'l');
      A(K.text(s, [{text: c.name, options: {bold: true}}, {text: '  ·  ' + c.sub, options: {}}], {x: x + 0.2, y: y0, w: w - 0.4, h: 0.58, align: 'center', fontSize: 14, color: C.onTone}), 'fade', dl + 80, 400);
      c.items.forEach(([h, b, tag], j) => {
        const y = y0 + 0.75 + j * 1.3, d = dl + 150 + j * 130;
        A(K.panel(s, x, y, w, 1.18, {line: {color: col, width: 1}}), 'fade', d, 400);
        A(K.text(s, [{text: h, options: {bold: true, color: C.ink}}, {text: '   ' + tag, options: {fontSize: 9.5, color: col}}], {x: x + 0.2, y: y + 0.06, w: w - 0.4, h: 0.36, fontSize: 12.5, fit: 'shrink'}), 'fade', d + 40, 400);
        A(K.text(s, b, {x: x + 0.2, y: y + 0.44, w: w - 0.4, h: 0.7, fontSize: 10.5, color: C.mute, valign: 'top'}), 'fade', d + 80, 400);
      });
      if (k < AI_RISK.length - 1) A(K.shape(s, pres.shapes.LEFT_ARROW, {x: x - g + 0.02, y: y0 + 0.17, w: g - 0.04, h: 0.24, fill: {color: C.gold}}), 'fade', dl + 300, 300);
    });
    band(s, 'لا نموذج يفتح تدخلا أو يرسل إنذارا وحده: يقترح ويعلّل والإنسان يقرّر، وكل اقتراح مسجَّل وله بطاقة نموذج بأرقامه وحدوده.', 1700);
    nav(s, P.risk);
  }

  // Grafana and the AI: one loop from the datum to the decision
  if (P.loop) {
    const s = K.newSlide(P.loop);
    K.crumb(s, crumb); K.title(s, 'Grafana والذكاء الاصطناعي: حلقة واحدة');
    K.lead(s, 'الذكاء يستخرج الإشارة من المعطى، وGrafana يجعلها قراءة مشتركة، والإنسان يقرّر، ثم يعود القرار درسا.', {w: 9.6, x: 2.45});
    const n = LOOP.length, gap = 0.14, w = (12.33 - gap * (n - 1)) / n;
    LOOP.forEach(([h, b, tone], k) => {
      const x = 12.83 - (k + 1) * w - k * gap, col = K.tone(tone), dl = 250 + k * 220;
      A(K.shape(s, pres.shapes.CHEVRON, {x, y: 1.85, w: w + 0.05, h: 0.62, fill: {color: col}, flipH: true}), 'wipe', dl, 500, 'l');
      A(K.text(s, ind(k + 1) + '  ' + h, {x: x + 0.15, y: 1.85, w: w - 0.3, h: 0.62, align: 'center', fontSize: 13.5, bold: true, color: C.onTone, fit: 'shrink'}), 'fade', dl + 80, 400);
      A(K.panel(s, x, 2.65, w, 1.75, {line: {color: col, width: 1}}), 'fade', dl + 120, 400);
      A(K.text(s, b, {x: x + 0.18, y: 2.75, w: w - 0.36, h: 1.55, fontSize: 12, color: C.ink, valign: 'top'}), 'fade', dl + 160, 400);
    });
    const half = (12.33 - 0.24) / 2;
    [['ما يضيفه Grafana لتحليل المعطيات', 'قراءة واحدة للرقم في كل مستوى، الاتجاه والعتبة والمقارنة بين الولايات، شاشة حائطية للقاعة واللجنة، ومراقبة تقنية تمنع العطل الصامت.'],
     ['ما يضيفه الذكاء الاصطناعي', 'كشف مبكر في الصورة والنص والمؤشرات، وتنبؤ بالانتشار والفيضان والخطر اليومي، واقتراح معلّل للوسائل والتصعيد. وGrafana يراقب الذكاء نفسه: طابور التحليل وحلقته في شاشة مدير النظام.']]
      .forEach(([h, b], k) => {
        const x = 12.83 - (k + 1) * half - k * 0.24, dl = 1500 + k * 200;
        A(K.panel(s, x, 4.6, half, 1.65, {fill: {color: C.root}, line: {color: C.gold, width: 1.25}}), 'fade', dl, 500);
        A(K.text(s, h, {x: x + 0.3, y: 4.68, w: half - 0.6, h: 0.42, fontSize: 14, bold: true, color: C.gold}), 'fade', dl + 60, 400);
        A(K.text(s, b, {x: x + 0.3, y: 5.1, w: half - 0.6, h: 1.1, fontSize: 11.5, color: night ? C.ink : C.white, valign: 'top'}), 'fade', dl + 100, 400);
      });
    void MONO;
    nav(s, P.loop);
  }
}
