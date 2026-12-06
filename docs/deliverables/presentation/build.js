// e-Himaya presentation for senior officials (Arabic, right to left). Run from this folder after prep.js:
//   node build.js e-Himaya_Presentation.pptx
// Updated at the end of every phase with the other deliverables (docs/phase-end.md).
const pptxgen = require('pptxgenjs');
const { applyTheme } = require(process.env.PPTX_SKILL + '/scripts/apply_theme.js');
const fs = require('fs');
const { applyTransitions, mmss } = require('../lib/transitions');

const THEME = {
  name: 'e-Himaya',
  headFontFace: 'Arial',
  bodyFontFace: 'Arial',
  colors: {
    dk1: '182038', lt1: 'FFFFFF', dk2: '0E1426', lt2: 'F3F5FA',
    accent1: '1F3FA0', accent2: 'D7141A', accent3: 'F08C00', accent4: '188038', accent5: '7838A0', accent6: '00806A',
    hlink: '1F3FA0', folHlink: '5E2A80',
  },
};
// Hex values for options that take hex only (shadows, chart grid lines).
const HEX = { navy: '1F3FA0', ink: '182038', muted: '5B6478', line: 'E3E7EF', page: 'F3F5FA', amber: 'F5B400', teal: '00806A', pink: 'C2185B', sky: '1976D2', slate: '5B6478' };
// Tones of the design system: fill for icon tiles.
const TONE = { navy: '1F3FA0', red: 'D7141A', orange: 'C25E00', green: '188038', purple: '7838A0', teal: '00806A', amber: 'F5B400', pink: 'C2185B', sky: '1976D2', slate: '5B6478' };

const pres = new pptxgen();
// Minutes per slide (seconds, about 14 minutes): written into the notes and as each slide's "After" time with a fade, the
// way PowerPoint writes them, so the Transitions tab can change both (lib/transitions.js). The show waits for clicks
// until "Use Timings" is ticked.
const MIN = [30, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60];
{
  const add = pres.addSlide.bind(pres);
  let n = 0;
  pres.addSlide = (...a) => {
    const s = add(...a); const k = n++;
    const own = s.addNotes.bind(s);
    s.addNotes = t => {
      const done = MIN.slice(0, k + 1).reduce((x, y) => x + y, 0), all = MIN.reduce((x, y) => x + y, 0);
      return own(`⏱ ${mmss(MIN[k])} لهذه الشريحة · ${mmss(done)} من ${mmss(all)} عند نهايتها\n\n${t}`);
    };
    return s;
  };
}
pres.layout = 'LAYOUT_WIDE'; // 13.333 x 7.5 in
pres.rtlMode = true;
pres.title = 'ء-حماية: عرض تقديمي';
pres.author = 'e-Himaya';
pres.subject = 'المنظومة الوطنية الذكية للتبليغ والوقاية وإدارة المخاطر';
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333, M = 0.6;
const AR = { rtlMode: true, lang: 'ar-TN' };
const img = n => 'img/' + n;
const shadow = () => ({ type: 'outer', color: HEX.ink, opacity: 0.1, blur: 8, offset: 2, angle: 90 });

// ---------- Layouts ----------
const FOOT = 'ء-حماية · الديوان الوطني للحماية المدنية';
pres.defineSlideMaster({
  title: 'COVER',
  background: { color: C.text2 },
  objects: [],
});
pres.defineSlideMaster({
  title: 'CONTENT',
  background: { color: C.background2 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { image: { x: W - M - 0.42, y: 7.5 - 0.52, w: 0.34, h: 0.34, path: img('logo.png') } },
    { text: { text: FOOT, options: { x: W - M - 6.5, y: 7.5 - 0.53, w: 6.0, h: 0.36, fontSize: 10, color: HEX.muted, align: 'right', valign: 'middle', margin: 0, ...AR } } },
    { placeholder: { options: { name: 'title', type: 'title', x: M, y: 0.4, w: W - 2 * M, h: 0.85, fontSize: 32, bold: true, color: C.text1, align: 'right', valign: 'middle', margin: 0, ...AR }, text: '' } },
    { placeholder: { options: { name: 'kicker', type: 'body', x: M, y: 1.22, w: W - 2 * M, h: 0.45, fontSize: 15, color: HEX.muted, align: 'right', valign: 'top', margin: 0, ...AR }, text: '' } },
  ],
  slideNumber: { x: M, y: 7.5 - 0.53, w: 0.6, h: 0.36, fontSize: 10, color: HEX.muted, align: 'left', valign: 'middle' },
});
pres.defineSlideMaster({
  title: 'DARK',
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: M, y: 0.55, w: W - 2 * M, h: 0.9, fontSize: 34, bold: true, color: C.background1, align: 'right', valign: 'middle', margin: 0, ...AR }, text: '' } },
  ],
  slideNumber: { x: M, y: 7.5 - 0.53, w: 0.6, h: 0.36, fontSize: 10, color: 'A6AFC4', align: 'left', valign: 'middle' },
});

// ---------- Helpers ----------
function text(s, t, o) {
  s.addText(t, { isTextBox: true, margin: 0, align: 'right', valign: 'top', color: C.text1, fontSize: 15, ...AR, ...o });
}
function card(s, x, y, w, h, o = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.14, fill: { color: o.fill || C.background1 },
    line: { color: o.line || HEX.line, width: 0.75 }, shadow: o.flat ? undefined : shadow(), objectName: o.name });
}
function tile(s, x, y, size, tone, icon, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: size, h: size, rectRadius: size * 0.22, fill: { color: TONE[tone] }, line: { color: TONE[tone], width: 0 }, objectName: name });
  const p = size * 0.2;
  s.addImage({ path: img('w-' + icon + '.png'), x: x + p, y: y + p, w: size - 2 * p, h: size - 2 * p, altText: '' });
}
function simBadge(s, x, y) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 1.55, h: 0.36, rectRadius: 0.18, fill: { color: HEX.amber }, line: { color: HEX.amber, width: 0 } });
  text(s, 'بيانات تجريبية [SIM]', { x, y, w: 1.55, h: 0.36, fontSize: 10, bold: true, align: 'center', valign: 'middle', color: C.text1 });
}
function content(section, title, kicker) {
  const s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: section });
  s.addText(title, { placeholder: 'title', ...AR });
  if (kicker) s.addText(kicker, { placeholder: 'kicker', ...AR });
  return s;
}

// ---------- 1. Cover ----------
pres.addSection({ title: 'الافتتاح' });
{
  const s = pres.addSlide({ masterName: 'COVER', sectionTitle: 'الافتتاح' });
  s.addImage({ path: img('logo-disc.png'), x: W - M - 2.3, y: 1.35, w: 2.3, h: 2.3, altText: 'شعار الديوان الوطني للحماية المدنية' });
  text(s, 'ء-حماية', { x: M, y: 1.35, w: W - 2 * M - 2.75, h: 1.2, fontSize: 60, bold: true, color: C.background1, valign: 'middle' });
  text(s, 'المنظومة الوطنية الذكية للتبليغ والمشاركة المجتمعية والمؤسساتية في الوقاية والسلامة وإدارة المخاطر',
    { x: M, y: 2.6, w: W - 2 * M - 2.75, h: 1.0, fontSize: 20, color: 'E8ECF5' });
  text(s, 'من التبليغ إلى أخذ القرار', { x: M, y: 4.25, w: W - 2 * M, h: 0.6, fontSize: 26, bold: true, color: 'FFA733' });
  text(s, 'الديوان الوطني للحماية المدنية · الجمهورية التونسية', { x: M, y: 6.1, w: W - 2 * M, h: 0.4, fontSize: 14, color: 'A6AFC4' });
  text(s, 'عرض تقديمي · أكتوبر 2026', { x: M, y: 6.5, w: W - 2 * M, h: 0.4, fontSize: 14, color: 'A6AFC4' });
  s.addNotes('أصحاب المعالي والسعادة، نقدّم لكم منظومة ء-حماية: منصة وطنية واحدة تربط المواطن والمؤسسة وقاعات العمليات، هدفها أن يتحول كل بلاغ إلى قرار سريع ومدروس.');
}

// ---------- 2. In one minute ----------
pres.addSection({ title: 'الرؤية' });
{
  const s = content('الرؤية', 'ء-حماية في دقيقة', 'منصة وطنية واحدة تربط المواطن والمؤسسة وقاعات العمليات، وتحوّل كل بلاغ إلى قرار سريع ومدروس');
  const stats = [
    ['24', 'ولاية', 'مغطاة بالمرجع الإداري، مع 279 معتمدية وقاعات عمليات جهوية', 'map', 'navy'],
    ['3', 'واجهات', 'تطبيق المواطن، بوابة المؤسسات، لوحات القيادة المركزية والجهوية', 'dashboard', 'red'],
    ['3', 'لغات', 'العربية والفرنسية والإنجليزية، مع دعم كامل للكتابة من اليمين', 'translate', 'green'],
    ['100%', 'سيادة', 'نماذج مفتوحة المصدر على خوادم وطنية، دون إرسال معطيات شخصية إلى الخارج', 'shield', 'purple'],
  ];
  const cw = 2.83, gap = 0.3, y = 2.1, h = 4.15;
  stats.forEach(([n, u, d, ic, tone], i) => {
    const x = W - M - cw - i * (cw + gap);
    card(s, x, y, cw, h, { name: 'stat-' + i });
    tile(s, x + cw - 0.3 - 0.75, y + 0.35, 0.75, tone, ic);
    text(s, [{ text: n, options: { fontSize: 54, bold: true, color: TONE[tone] } }], { x: x + 0.3, y: y + 1.3, w: cw - 0.6, h: 1.0, valign: 'middle' });
    text(s, u, { x: x + 0.3, y: y + 2.3, w: cw - 0.6, h: 0.45, fontSize: 20, bold: true });
    text(s, d, { x: x + 0.3, y: y + 2.85, w: cw - 0.6, h: 1.1, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('أربعة أرقام تلخص المنظومة: تغطية وطنية لكل الولايات، ثلاث واجهات لكل المتداخلين، ثلاث لغات، وسيادة كاملة على المعطيات والذكاء الاصطناعي.');
}

// ---------- 3. The challenge ----------
{
  const s = content('الرؤية', 'ما تعالجه المنظومة', 'كل دقيقة في حالة الطوارئ تُحتسب، والمعلومة الموحّدة هي أساس القرار');
  const items = [
    ['بلاغات من قنوات متفرقة', 'مكالمات ورسائل وصور تصل منفصلة، ويصعب جمعها في صورة واحدة للحادثة', 'campaign', 'red'],
    ['الموقع والأولوية', 'تحديد مكان الحادث ودرجة خطورته يستهلك وقتاً ثميناً في الدقائق الأولى', 'location_on', 'orange'],
    ['صورة وطنية موحّدة', 'المؤشرات الجهوية والمركزية تحتاج مصدراً واحداً محيّناً في الزمن الحقيقي', 'insights', 'navy'],
    ['مشاركة المواطن والمؤسسة', 'الوقاية تبدأ قبل الحادث: ملفات السلامة، المتطوعون، التنبيهات والنصائح', 'groups', 'green'],
  ];
  const cw = (W - 2 * M - 0.3) / 2, ch = 2.05;
  items.forEach(([t, d, ic, tone], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = W - M - cw - col * (cw + 0.3), y = 2.0 + row * (ch + 0.3);
    card(s, x, y, cw, ch, { name: 'challenge-' + i });
    tile(s, x + cw - 0.35 - 0.85, y + 0.35, 0.85, tone, ic);
    text(s, t, { x: x + 0.35, y: y + 0.38, w: cw - 1.65, h: 0.5, fontSize: 20, bold: true });
    text(s, d, { x: x + 0.35, y: y + 0.95, w: cw - 1.65, h: 0.9, fontSize: 15, color: HEX.muted });
  });
  s.addNotes('المنظومة تعالج أربعة تحديات: تشتت قنوات التبليغ، والوقت الذي يضيع في تحديد الموقع والأولوية، وغياب صورة موحدة للمؤشرات، والحاجة إلى إشراك المواطن والمؤسسة في الوقاية.');
}

// ---------- 4. The value chain ----------
{
  const s = content('الرؤية', 'سلسلة واحدة: من التبليغ إلى أخذ القرار', 'كل وظيفة في المنظومة تخدم حلقة من هذه الحلقات الست');
  const steps = [
    ['التبليغ', 'تطبيق، رسالة قصيرة، مكالمة، بث مباشر', 'sos', 'red'],
    ['المعالجة', 'تكفّل القاعة الجهوية وتجميع البلاغات في حادثة', 'account_tree', 'orange'],
    ['التحليل', 'تصنيف وأولوية مفسّرة من 0 إلى 100', 'psychology', 'purple'],
    ['المؤشرات', 'لوحة حية حسب الولاية والصنف والحالة', 'analytics', 'navy'],
    ['التنبؤ', 'الطقس ونماذج انتشار الحرائق', 'thunderstorm', 'teal'],
    ['القرار', 'اللجنة الجهوية برئاسة السيد والي الجهة، والمركزية برئاسة السيد وزير الداخلية', 'gavel', 'green'],
  ];
  const n = steps.length, span = W - 2 * M, sw = span / n, d = 1.15, cy = 2.35;
  steps.forEach(([t, desc, ic, tone], i) => {
    const cx = W - M - sw * i - sw / 2;
    if (i < n - 1) s.addShape(pres.shapes.LINE, { x: cx - sw + d / 2 + 0.12, y: cy + d / 2, w: sw - d - 0.24, h: 0, line: { color: HEX.line, width: 2.5, beginArrowType: 'triangle' } });
    s.addShape(pres.shapes.OVAL, { x: cx - d / 2, y: cy, w: d, h: d, fill: { color: TONE[tone] }, line: { color: TONE[tone], width: 0 }, objectName: 'step-' + i });
    s.addImage({ path: img('w-' + ic + '.png'), x: cx - 0.3, y: cy + d / 2 - 0.3, w: 0.6, h: 0.6, altText: '' });
    text(s, String(i + 1), { x: cx - sw / 2, y: cy - 0.55, w: sw, h: 0.4, fontSize: 14, bold: true, color: TONE[tone], align: 'center' });
    text(s, t, { x: cx - sw / 2 + 0.08, y: cy + d + 0.25, w: sw - 0.16, h: 0.5, fontSize: 20, bold: true, align: 'center' });
    text(s, desc, { x: cx - sw / 2 + 0.1, y: cy + d + 0.8, w: sw - 0.2, h: 1.3, fontSize: 14, color: HEX.muted, align: 'center' });
  });
  card(s, M, 5.85, W - 2 * M, 0.85, { fill: 'E8EDFA', line: 'E8EDFA', flat: true, name: 'chain-note' });
  text(s, 'البلاغ يظهر في قاعة العمليات خلال أقل من نصف ثانية من إرساله (0.45 ثانية في الاختبار)',
    { x: M + 0.35, y: 5.85, w: W - 2 * M - 0.7, h: 0.85, fontSize: 16, bold: true, color: C.accent1, valign: 'middle' });
  s.addNotes('هذه هي الفكرة الجوهرية: سلسلة قيمة واحدة. المواطن يبلّغ، القاعة الجهوية تتكفل، الذكاء الاصطناعي يصنّف ويقترح الأولوية، المؤشرات تُحدَّث آلياً، نماذج الطقس والانتشار تتنبأ، واللجان الجهوية والمركزية تقرر.');
}

// ---------- 5. Three interfaces ----------
pres.addSection({ title: 'المنظومة' });
{
  const s = content('المنظومة', 'ثلاث واجهات لكل المتداخلين', 'لغة بصرية واحدة في كل الواجهات، وكلها تعمل بالعربية والفرنسية والإنجليزية');
  const cols = [
    ['تطبيق المواطن', 'أندرويد و iOS', ['المواطن، المجهول والمسجّل', 'المتطوعون والأطباء', 'فرق السلامة في المؤسسات'], 'smartphone', 'red'],
    ['بوابة المؤسسات', 'موقع واب', ['ملف السلامة والوثائق', 'فريق السلامة والمواد الخطرة', 'شهادة رقمية موقّعة برمز QR'], 'apartment', 'teal'],
    ['لوحات القيادة', 'مركزية وجهوية', ['قاعات العمليات والقادة', 'اللجان الجهوية والمركزية', 'تحقق بخطوتين إجباري لكل عون'], 'dashboard', 'navy'],
  ];
  const cw = (W - 2 * M - 0.6) / 3, y = 2.0, h = 4.55;
  cols.forEach(([t, sub, pts, ic, tone], i) => {
    const x = W - M - cw - i * (cw + 0.3);
    card(s, x, y, cw, h, { name: 'iface-' + i });
    tile(s, x + cw - 0.35 - 0.9, y + 0.35, 0.9, tone, ic);
    text(s, t, { x: x + 0.35, y: y + 1.45, w: cw - 0.7, h: 0.5, fontSize: 22, bold: true });
    text(s, sub, { x: x + 0.35, y: y + 1.95, w: cw - 0.7, h: 0.4, fontSize: 14, color: TONE[tone], bold: true });
    text(s, pts.map((p, k) => ({ text: p, options: { bullet: { indent: 18 }, breakLine: k < pts.length - 1 } })),
      { x: x + 0.35, y: y + 2.55, w: cw - 0.7, h: 1.7, fontSize: 15, paraSpaceAfter: 8 });
  });
  s.addNotes('ثلاث واجهات: تطبيق المواطن، وبوابة المؤسسات، ولوحات القيادة المركزية والجهوية. وتطبيق خاص بقادة الفرق الميدانية يُستعمل بالأزرار دون كتابة تقريباً، أجزاؤه الأربعة جاهزة (P4a إلى P4d): الثالث يحمل وحدة الوقاية للمفقِّد في الموقع، والرابع يجعله يعمل دون شبكة، وهو اليوم تطبيق مستقل «ء-حماية التدخل الميداني».');
}

// ---------- 6. Citizen app ----------
{
  const s = content('المنظومة', 'تطبيق المواطن: النجدة في ثلاث لمسات', 'صُمّم للحظة الخطر: زر واحد كبير، ويعمل حتى دون إنترنت');
  const ph = { x: M + 0.5, y: 1.85, h: 5.1 }; ph.w = ph.h * 540 / 1170;
  card(s, ph.x - 0.12, ph.y - 0.12, ph.w + 0.24, ph.h + 0.24, { fill: HEX.ink, line: HEX.ink, name: 'phone-frame' });
  s.addImage({ path: img('phone.png'), x: ph.x, y: ph.y, w: ph.w, h: ph.h, altText: 'الشاشة الرئيسية لتطبيق ء-حماية: زر النجدة وأرقام الطوارئ' });
  const rows = [
    ['نجدة فورية', 'زر النجدة يرسل الموقع مباشرة، والمكالمة إلى 198 بلمسة واحدة', 'sos', 'red'],
    ['يعمل دون إنترنت', 'البلاغ يُحفظ مشفّراً ويُرسل آلياً عند عودة الشبكة؛ الأرقام والنصائح متاحة دائماً', 'wifi_off', 'slate'],
    ['تبليغ بالصورة والصوت والبث', 'صورة أو تسجيل صوتي أو بث مباشر من مكان الحادث', 'videocam', 'navy'],
    ['السلامة الشخصية', 'فحص السلامة، وتنبيه الأقارب، ومشاركة الموقع لمدة محددة', 'shield', 'green'],
    ['المتطوعون والأطباء', 'استنفار المتطوع الأقرب حسب اختصاصه وبموافقته', 'medical_services', 'purple'],
  ];
  const x0 = ph.x + ph.w + 0.7, w = W - M - x0, rh = 0.98;
  rows.forEach(([t, d, ic, tone], i) => {
    const y = 1.95 + i * rh;
    tile(s, W - M - 0.7, y, 0.7, tone, ic);
    text(s, t, { x: x0, y: y - 0.02, w: w - 0.95, h: 0.4, fontSize: 18, bold: true });
    text(s, d, { x: x0, y: y + 0.38, w: w - 0.95, h: 0.5, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('التطبيق صُمّم للحظة الخطر. البلاغ المجهول ممكن بحصة محدودة لمنع الإساءة، أما الاستغاثة فلا تُمنع أبداً. التطبيق يعمل دون إنترنت ويزامن آلياً.');
}

// ---------- 7. Dashboards ----------
{
  const s = content('المنظومة', 'لوحات القيادة: صورة حية لكل ولاية وللوطن', 'كل عون يرى ما يخصه: الصلاحية تجمع الدور والنطاق، والاختصاص بموقع الحادث');
  const iw = 7.4, ih = iw * 370 / 1280, ix = M, iy = 2.1;
  card(s, ix - 0.1, iy - 0.1, iw + 0.2, ih + 0.2, { name: 'dash-frame' });
  s.addImage({ path: img('dash-kpi.png'), x: ix, y: iy, w: iw, h: ih, altText: 'لوحة المؤشرات الرئيسية في لوحة القيادة المركزية' });
  simBadge(s, ix + 0.15, iy + ih - 0.5);
  const nh = iw * 230 / 1280, ny = iy + ih + 0.35;
  card(s, ix - 0.1, ny - 0.1, iw + 0.2, nh + 0.2, { name: 'nav-frame' });
  s.addImage({ path: img('dash-nav.png'), x: ix, y: ny, w: iw, h: nh, altText: 'قائمة لوحة القيادة بمربعات أيقونات ملوّنة' });
  const rows = [
    ['خريطة حية وبث مباشر', 'البلاغات والحوادث والوحدات على خريطة واحدة', 'map', 'teal'],
    ['مركزي وجهوي', 'كل ولاية تعالج حوادثها، والمركز يرى الوطن كله', 'hub', 'navy'],
    ['مهلة التكفل والتصعيد', 'البلاغ غير المعالج في الأجل يُصعَّد آلياً إلى المركز', 'timer', 'orange'],
    ['المستويات التشغيلية', 'عادي، أزمة، كارثة، مع اللجان المحلية والمركزية', 'flag', 'red'],
  ];
  const x0 = ix + iw + 0.6, w = W - M - x0, rh = 1.12;
  rows.forEach(([t, d, ic, tone], i) => {
    const y = 2.1 + i * rh;
    tile(s, W - M - 0.7, y, 0.7, tone, ic);
    text(s, t, { x: x0, y: y - 0.02, w: w - 0.95, h: 0.4, fontSize: 18, bold: true });
    text(s, d, { x: x0, y: y + 0.38, w: w - 0.95, h: 0.6, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('لوحة القيادة تعطي صورة حية. الأرقام في الصورة بيانات تجريبية. الاختصاص يُحدَّد بموقع الحادث، والبلاغ الذي لا يُعالج في الأجل يُصعَّد آلياً إلى القاعة المركزية.');
}

// ---------- 8. Sovereign AI ----------
pres.addSection({ title: 'الذكاء والثقة' });
{
  const s = content('الذكاء والثقة', 'ذكاء اصطناعي سيادي في خدمة القرار', 'كل النماذج مفتوحة المصدر وتعمل على خوادم وطنية، ولا يغادر أي معطى شخصي البلاد');
  const items = [
    ['تحويل الصوت إلى نص', 'البلاغ الصوتي يُقرأ فوراً في القاعة', 'mic', 'navy'],
    ['الترجمة والدارجة', 'من الفرنسية والإنجليزية إلى العربية، مع قاموس للدارجة', 'translate', 'teal'],
    ['التصنيف والأولوية', 'أولوية من 0 إلى 100 مع تفسير، ودرجة مصداقية', 'psychology', 'purple'],
    ['تجميع البلاغات', 'البلاغات المتشابهة تُقترح في حادثة واحدة', 'account_tree', 'orange'],
    ['كشف الحريق والدخان', 'في البث وأبراج المراقبة؛ الإصدار 3 يلتقط 96٪ من صور النار', 'local_fire_department', 'red'],
    ['الطقس وانتشار الحرائق', 'تنبيهات جوية مقترحة ونماذج انتشار على التضاريس', 'thunderstorm', 'sky'],
  ];
  const cw = (W - 2 * M - 0.6) / 3, ch = 2.1;
  items.forEach(([t, d, ic, tone], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = W - M - cw - col * (cw + 0.3), y = 2.0 + row * (ch + 0.3);
    card(s, x, y, cw, ch, { name: 'ai-' + i });
    tile(s, x + cw - 0.3 - 0.75, y + 0.3, 0.75, tone, ic);
    text(s, t, { x: x + 0.3, y: y + 1.12, w: cw - 0.6, h: 0.42, fontSize: 18, bold: true });
    text(s, d, { x: x + 0.3, y: y + 1.52, w: cw - 0.6, h: 0.5, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('الذكاء الاصطناعي يساعد العون ولا يعوّضه: يقترح ويفسّر، والقرار للإنسان. كل النماذج برخص مفتوحة وتعمل محلياً. كاشف الحرائق في إصداره الثالث: دُرّب على بطاقة رسومية بإضافة مجموعة D-Fire، فصار يلتقط 96 بالمائة من صور النار في مجموعة التقييم بدل 87، بنفس الدقة. ولكل نموذج بطاقة تقول ما يُخطئ فيه حسب الظروف واللغة، ولا تُعتمد عتباته إلا بمحضر اللجنة الفنية.');
}

// ---------- 9. Security and trust ----------
{
  const s = content('الذكاء والثقة', 'الأمن وحماية المعطيات الشخصية', 'مصمّمة منذ البداية وفق القانون الأساسي عدد 63 لسنة 2004 المتعلق بحماية المعطيات الشخصية');
  const bw = 4.6, bx = M, by = 2.0, bh = 4.6;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: bx, y: by, w: bw, h: bh, rectRadius: 0.16, fill: { color: C.accent1 }, line: { color: HEX.navy, width: 0 }, objectName: 'medical-callout' });
  s.addShape(pres.shapes.OVAL, { x: bx + bw - 0.4 - 1.0, y: by + 0.4, w: 1.0, h: 1.0, fill: { color: '3A57B5' }, line: { color: '3A57B5', width: 0 } });
  s.addImage({ path: img('w-lock.png'), x: bx + bw - 0.4 - 0.8, y: by + 0.6, w: 0.6, h: 0.6, altText: '' });
  text(s, 'الملف الطبي للمواطن', { x: bx + 0.4, y: by + 1.65, w: bw - 0.8, h: 0.5, fontSize: 20, bold: true, color: C.background1 });
  text(s, 'لا يستطيع الخادم قراءته', { x: bx + 0.3, y: by + 2.1, w: bw - 0.6, h: 0.6, fontSize: 24, bold: true, color: 'FFC933' });
  text(s, 'يُقفل على هاتف المواطن نفسه، ولا يفتحه إلا أطباء الحماية المدنية في ولاية البلاغ واللجنة الطبية. كل فتح مسجَّل، والمواطن يرى من اطّلع على ملفه ومتى.',
    { x: bx + 0.4, y: by + 2.95, w: bw - 0.8, h: 1.45, fontSize: 14, color: 'E8ECF5' });
  const rows = [
    ['تحقق بخطوتين إجباري', 'لكل حساب من حسابات الأعوان، مع إلغاء فوري للجلسات', 'verified', 'navy'],
    ['تشفير المعطيات الحساسة', 'رقم بطاقة التعريف والمعطيات الطبية مشفّرة (AES-256)', 'lock', 'purple'],
    ['سجل تدقيق لا يُعدَّل', 'كل اطلاع وكل قرار مسجَّل: من، متى، ماذا، ولماذا', 'policy', 'slate'],
    ['أدلة موثوقة', 'بصمة رقمية لكل صورة وفيديو، وختم دوري لا يمكن تزويره', 'fact_check', 'green'],
    ['عزل معطيات كل ولاية', 'قاعدة البيانات نفسها تمنع الاطلاع خارج النطاق', 'database', 'teal'],
  ];
  const x0 = bx + bw + 0.5, w = W - M - x0, rh = 0.93;
  rows.forEach(([t, d, ic, tone], i) => {
    const y = 2.0 + i * rh;
    tile(s, W - M - 0.66, y, 0.66, tone, ic);
    text(s, t, { x: x0, y: y - 0.02, w: w - 0.9, h: 0.4, fontSize: 18, bold: true });
    text(s, d, { x: x0, y: y + 0.38, w: w - 0.9, h: 0.45, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('الثقة شرط النجاح. الملف الطبي مثال واضح: يُشفَّر على الهاتف، والخادم لا يملك مفتاحه. قبل الإطلاق نحتاج ترخيص الهيئة الوطنية لحماية المعطيات الشخصية وتدقيق الوكالة الوطنية للأمن السيبراني.');
}

// ---------- 10. Progress ----------
pres.addSection({ title: 'الإنجاز' });
{
  const s = content('الإنجاز', 'ما أُنجز: 104 مراحل مكتملة', 'كل مرحلة مرّت بالمراجعة ثم إعادة التصميم ثم التطوير، وانتهت بتقرير واختبارات آلية');
  const groups = [
    ['الأساس ومسار البلاغ', 'البنية، الهوية والصلاحيات، البلاغ من الهاتف إلى القاعة، الطبقة الأولى من الذكاء الاصطناعي', 'المراحل 1 إلى 3', 'navy'],
    ['المؤسسات والعمليات', 'البوابة والشهادة، التدخلات وتطبيق التدخل الميداني، محور الكارثة والتفقّدات، الربط مع الجهات وخريطة التدخل، إدارة الأزمة وتمثيلية الجهات، الأسطول والوقود', 'المراحل 4 إلى 5.5 و P و L و OS و CR', 'teal'],
    ['البث والذكاء الاصطناعي', 'مساعد القائد المحلي يتعلم من القرارات، البث وكشف الحرائق، الحساسات والأبراج والدرون للقراءة فقط، تفريغ المكالمات واللغات، الطقس ونجاعة التنبؤ، الذاكرة الوطنية', 'المراحل 6 إلى 8 و L5 و AI5 و EX', 'orange'],
    ['الصلاحيات والتحصين والوثائق', 'فصل القاعات، التحقق بخطوتين، النسخ والاستعادة، التحصين المقيس، كراس الشروط، 61 محورا بيد مدير النظام، نافذة المدقق، والمزامنة والسجل المغلق والتصدير والأزرار', 'المراحل 9 و10 و T و G و AX', 'purple'],
    ['تجربة المواطن والأطباء', 'الاستقبال والدخول بالهاتف، مركز الطوارئ، السلامة الشخصية، محور الأطباء، نظام التصميم وشريط البيئة وحماية المسودات، والنفاذ لذوي الإعاقة في التطبيق بالقراءة الصوتية والوميض والوضع المبسّط', 'A و B و C1 و UI و P3c و P5', 'red'],
  ];
  const rh = 0.86, gap = 0.12, y0 = 1.95, w = W - 2 * M;
  groups.forEach(([t, d, ph, tone], i) => {
    const y = y0 + i * (rh + gap);
    card(s, M, y, w, rh, { name: 'phase-' + i });
    tile(s, W - M - 0.2 - 0.56, y + 0.15, 0.56, tone, 'check_circle');
    text(s, t, { x: W - M - 4.0, y: y + 0.08, w: 3.1, h: 0.4, fontSize: 17, bold: true });
    text(s, ph, { x: W - M - 4.0, y: y + 0.46, w: 3.1, h: 0.32, fontSize: 12, bold: true, color: TONE[tone] });
    text(s, d, { x: M + 1.75, y: y + 0.1, w: w - 5.85, h: rh - 0.2, fontSize: 14, color: HEX.muted, valign: 'middle' });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M + 0.25, y: y + 0.24, w: 1.3, h: 0.38, rectRadius: 0.19, fill: { color: 'E6F4EA' }, line: { color: 'E6F4EA', width: 0 } });
    text(s, 'مكتملة 100%', { x: M + 0.25, y: y + 0.24, w: 1.3, h: 0.38, fontSize: 12, bold: true, color: '166B2E', align: 'center', valign: 'middle' });
  });
  s.addNotes('أُنجزت مائة وأربع مراحل، مجمّعة هنا في خمسة محاور. آخرها مرحلة إدارة الأزمة وتوصيات التمارين: رئيس القاعة المركزية يفعّل إدارة الأزمة، ولجنة الأزمة تصدر تعليماتها للقاعات أو للجهات الشريكة فتصل هاتف عضو الجهة بإشعار فوري، ولكل جهة تحتاجها الأزمة تمثيلية في اللجنة تنشر فيها ما أنجزت وما تحتاج، والبلاغات الداخلة في حيّز الأزمة تُلحق بها وتُوجَّه إلى الجهة المعنية بالوقائع وحدها. والقائد وحده يغلق المحور، جزئيا ليعيد فتحه إن عادت الأزمة أو نهائيا، فيصير المحور المغلق ذاكرة وطنية تقرؤها الجهات، وتُصدَّر حوصلته PDF وExcel. ثم جرّبنا المنظومة في تمرين وطني متصل للفيضان على المعطيات التجريبية، وفي سبعة تقارير تمارين أخرى، فأُصلح ما ظهر بين المراحل في أربع دفعات: الوسائل الجوية، والزلزال، والجهة الدولية، والتنبيه «قصوى» وتحيينه، وحساسات الغابة، وتفريغ تسجيل المكالمات وترجمة اللغات الأخرى محليا. وتبقى أربع نقاط من مقترح دور الجهات تنتظر القرار: الطلب المباشر بين الجهات، ورؤية الجهة لمواقع فرقنا، وأول جهة للتجربة باتفاقية ممضاة، والمنظومة المستقلة للجهات. وقبلها مرحلة تشغيل القاعات: القاعة تبلغ الجهات بالهاتف أو بالربط الآلي الموقّع مع الجهات التي تملك منظومة، وترسم مع القائد الميداني على خريطة تدخل واحدة تنذر الفرق التي لم تسجّل في نداء الحضور داخل المنطقة الساخنة، وترى حياة كل بلاغ من وروده إلى غلقه وتأخره عن المهلة بالبرتقالي. ولكل مركز شاشة كبيرة تُربط برمز، وللتأمينات تقرير غلق مختوم، وللأعوان تبادل المناوبات والتكوين المستمر دون شبكة، وللأسطول التتبع بخادم Traccar والعداد والوقود والزيوت. وكل فكرة محور بيد مدير النظام يكشفه أو يحجبه لحساب أو مجموعة أو دور أو للجميع دون أن يفقد شيئا، ومدقق يقرأ ولا يغيّر. وصارت لكل المنظومة قواعد ثابتة: المعلومة الواحدة نفسها في اللوحة وكل التطبيقات، والسجل المغلق لا يُحيَّن، وكل جدول يُصدَّر CSV وExcel وPDF، ولكل صفحة أزرار البحث والتحيين والإضافة والحذف، ولا سرّ يصل إلى GitHub. وقبلها I، التفقّدات الدورية: المتفقّدية العامة تضبط نموذج الاحتساب وتصدر أمر المهمة لوحدة أو لقاعة عمليات، ويتلقّى المتفقّد إعلاما قبل خمسة عشر يوما ثم تذكيرا قبل يومين. في المكان يضغط «وصلت» ثم يملأ التقرير بندا بندا ويُمضيه مع المسؤول ثم «غادرت»، ولو دون شبكة، فيُرسل كل شيء عند عودتها مرّة واحدة ويُختم التقرير فلا يُعدَّل. ولا تقرأ القاعات إلا ما أُفصح عنه من تفقّد القاعات. وقبلها تشغيل القاعات: بطاقة الاستقبال التي تقترح المستوى والوسائل، وأمر المهمة المطبوع، والبلاغ من المكالمة، والأسطول والتغطية الحية، وتحذيرات العنوان. وقبلها H: كشف النار على مرحلتين وسجل التغييرات. وقبلها G: مدير النظام يضبط أزرار ونوافذ تطبيق التدخل الميداني وتطبيق المواطن والبوابة دون إصدار جديد، مع حدود ثابتة وخصائص سلامة لا تُخفى، ورسالة تظهر على كل الأسطح، والنموذج العلائقي لقاعدة البيانات. وقبلها T، الوثائق والأمن: كراس الشروط من الوضع الحالي إلى الهدف مع خصائص الأجهزة والخوادم، والبطاقات الوظيفية وغير الوظيفية والتقنية مع ثلاثة مسارات بترميز BPMN، وقاموس بيانات من 219 جدولا مستخرج من القاعدة نفسها، وملف تقني وأمني موحد بالمنافذ والأسرار والبروتوكولات، وسكريبت تحصين قيس قبله وبعده: مؤشر Lynis من 57 إلى 82، ومنفذ واحد للمستعملين، و TLS دون ثغرة معروفة. وعرض للجنة بأسلوب الخريطة والتكبير. وقبلها D: العرض أمام اللجنة على حاسوب واحد وهاتفين دون إنترنت. كاميرا المؤسسة تنبّه صاحبها أولا، فإن قال «إنذار كاذب» لم تُزعَج القاعة، وإن لم يجب في تسعين ثانية وصل البلاغ إلى القاعة مع الصورة الحية. الفريق يبث المهمة مباشرة من هاتفه، والقاعة ترى كل وسائط التدخل في معرض واحد، وتملي النصوص الحرّة بصوتها. والمتطوع يجيب على الاستنفار برسالة قصيرة موقّعة حين لا يجد الإنترنت. وقبلها F: رئيس القاعة يضيف أعوان ولايته ويسلّم كلا منهم رمزا يعمل مرة واحدة يفعّل به هاتفه، والهاتف الضائع يُعطَّل من اللوحة فيُمسح عند اتصاله التالي. ويوافق العون على ميثاق المهنة قبل أول استعمال. والمراحل زر دائري كبير بلون كل مرحلة يُسجَّل بضغط مطوّل مع تراجع لعشر ثوان، و«بدون تدخل» بسبب وتأكيد مزدوج. والقاعة تضع نقطة المهمة على الخريطة فتصل الفريق، والقائد يملي الحصيلة ومحضر التدخل فيُفرَّغ الصوت ويُحذف ويصحّح النص. وهاتف القائد وحده يسجّل وبقية الأعوان يقرؤون. وقبلها S2: صار كل تدخل يُسجَّل بتواقيته من الأمر إلى الرجوع للوحدة، وبعدد أعوانه وما استعمله من ماء ورغوة ومسحوق وغيرها، بأزرار تطبيق التدخل الميداني أو برسالة قصيرة أو من القاعة. والمنظومة تراقب التواقيت فلا يُقبل رجوع قبل الخروج، وتنبّه إلى ما لا يُعقل كطريق أسرع مما تسمح به الطرقات، ولا يُصحَّح توقيت أعطاه الفريق إلا بسبب. والفريق الذي أنهى مهمته يعلن «متاحون في طريق العودة» فتُكلَّف آليته بحادث قريب قبل أن تصل إلى ثكنتها. والقاعة تعتمد بضغطة توقيتا قُرئ من ملاحظاتها أو من سجل اللاسلكي. ومن هذه السجلات تُبنى سنوات مخطط تحليل المخاطر وتغطيتها دون انتظار ملفات الأرشيف. وقبلها S: صار للمنظومة محور «الاستراتيجيات»، وفيه مخطط تحليل المخاطر وتغطيتها المبني على أرشيف تدخلات الديوان لثلاث سنوات: لكل معتمدية عدد تدخلاتها لكل ألف ساكن، وأجل الوصول الذي يتحقق في تسعين بالمائة من الحالات، ونسبة التدخلات ضمن الهدف، فتظهر على الخريطة المعتمديات ذات الأولوية؛ ومعه سجل المخاطر الخاصة، ومخطط تعدّه اللجنة الجهوية أو الوطنية وتعتمده، على منهج القانون 91-39 والأمر 93-942 والمخططات الفرنسية والبريطانية ومعيار NFPA وإطار سنداي. ويجمع المحور مخططات التدخل والبرامج الموسمية والعمليات البيضاء والدروس المستفادة، ويضيف إليه مدير النظام ما تقرره الإدارة. وقبلها N: صارت اللجنة الجهوية واللجنة الوطنية مكان الوالي والوزير في كل المنظومة، ولهما واجهة كوارث مستقلة تريان فيها خلاصة الكوارث المختارة وأماكنها وحدها على الخريطة؛ والقاعة تُدخل البلاغ الذي يصلها بالهاتف أو اللاسلكي فيُعامل كغيره؛ والمتطوع والطبيب يضبطان رزنامة توفرهما من الهاتف فلا يُستنفر من قال إنه غائب؛ وأرقام العمل اليومي صارت إعدادات يغيّرها المسؤول دون إصدار جديد. وقبلها M: الخريطة صارت تعرف كل معتمدية وعمادة وبلدية بعدد سكانها من مرجع Map Tunisia، فتُلوَّن المعتمديات حسب البلاغات لكل عشرة آلاف ساكن ويُرسل الإنذار إلى معتمديات بعينها؛ ولكل نوع حادث رمز زجاجي بلونه، والنقر المزدوج يرفع مكان الحادث بالأبعاد الثلاثة؛ والقاعة تسجّل الأماكن الحرجة والهامة لتعود إليها؛ وكل ذلك من خادم خرائط داخل شبكة الديوان دون أي طلب خارجها. وقبلها AI5: مساعد للقائد يعمل محليا بالكامل، يقترح عليه في صفحة الحادث بتعليل وبما فعله القادة في حوادث مشابهة، ويقرأ أوامره المكتوبة أو المملاة بالدارجة والفصحى والفرنسية، والقائد وحده يعتمد أو يرفض بسبب. وكل قرار يُربط بنتيجة الحادث فيتعلم منه مرتِّب يبقى في الظل حتى تقرّر اللجنة. وقبلها L5: عملية بيضاء رقمية تقيس المنظومة تحت آلاف البلاغات ومحاولات الاختراق على نسخة معزولة، وتقيس الموارد والقاعات أمام سيناريو بحقن مؤرّخة، بموافقة كل ولاية وزر إيقاف لا يُحجب، ولا يصل شيء منها إلى مواطن. ومعها الحساسات وأبراج المراقبة والدرون على الشبكة المحلية وحدها، والدرون للقراءة فقط دون أي أمر طيران. وصار لكل نموذج ذكاء اصطناعي بطاقة بأخطائه حسب الظروف واللغة، يعتمد عتباتها محضر اللجنة. والذكاء الاصطناعي يقرأ المخطط فيقترح مهاما، ويقترح أنشطة في البرمجة، وينبّه إلى ما خرج عن المعتاد، والقرار دائما للإنسان.');
}

// ---------- 11. Quality in numbers ----------
{
  const s = content('الإنجاز', 'الجودة بالأرقام', 'كل تعديل يمر بفحوص آلية قبل قبوله، ولا يُدمج إلا إذا نجحت كلها');
  const cx = M, cw = 7.0, cy = 1.95, chh = 4.75;
  card(s, cx, cy, cw, chh, { name: 'chart-card' });
  s.addChart(pres.charts.BAR, [{ name: 'الاختبارات الآلية', labels: ['الخلفية', 'لوحة القيادة', 'تطبيق الهاتف', 'الخدمات المساعدة', 'البوابة', 'مزود الهوية'], values: [1621, 883, 666, 205, 123, 44] }], {
    x: cx + 0.25, y: cy + 0.2, w: cw - 0.5, h: chh - 0.4, barDir: 'bar', chartColors: [HEX.navy],
    showTitle: true, title: 'الاختبارات الآلية حسب المكوّن (أكثر من 3500)', titleFontSize: 14, titleColor: HEX.ink, titleFontFace: '+mn-lt',
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFontSize: 12, dataLabelColor: HEX.ink, dataLabelFontFace: '+mn-lt',
    catAxisLabelColor: HEX.muted, catAxisLabelFontSize: 12, catAxisLabelFontFace: '+mn-lt', catAxisOrientation: 'maxMin',
    valAxisHidden: true, valGridLine: { style: 'none' }, catGridLine: { style: 'none' }, showLegend: false, barGapWidthPct: 60,
  });
  const stats = [
    ['27', 'فحصاً آلياً قبل دمج أي تعديل', 'navy'],
    ['16', 'بلاغ نجدة في الثانية في اختبار الحمل، بزمن استجابة 0.33 ثانية', 'red'],
    ['0', 'مخالفة في فحص النفاذ لذوي الإعاقة (WCAG 2.2) في الويب والتطبيق', 'green'],
    ['86.7%', 'قراءة أوامر القائد على نصوص محجوزة لم يُضبط عليها (الهدف 95%)', 'orange'],
  ];
  const x0 = cx + cw + 0.4, w = W - M - x0, sh = 1.04;
  stats.forEach(([n, d, tone], i) => {
    const y = cy + i * (sh + 0.2);
    card(s, x0, y, w, sh, { name: 'q-' + i });
    text(s, n, { x: W - M - 0.3 - 1.5, y: y + 0.1, w: 1.5, h: sh - 0.2, fontSize: 34, fit: 'shrink', bold: true, color: TONE[tone], valign: 'middle', align: 'center' });
    text(s, d, { x: x0 + 0.3, y: y + 0.1, w: w - 2.2, h: sh - 0.2, fontSize: 14, valign: 'middle' });
  });
  s.addNotes('أكثر من ثلاثة آلاف وخمسمائة اختبار آلي، وسبعة وعشرون فحصاً لكل تعديل. في اختبار الحمل استقبلت المنظومة ست عشرة استغاثة في الثانية مع زمن استجابة في حدود ثلث ثانية. ومساعد القائد يقرأ ستة وثمانين ونصفا في المائة من أوامر لم يُضبط عليها قط، والهدف خمسة وتسعون، وكل خطأ يصبح مثالا جديدا يتعلم منه.');
}

// ---------- 12. What is needed ----------
pres.addSection({ title: 'الخطوات القادمة' });
{
  const s = content('الخطوات القادمة', 'ما يحتاجه المشروع من الديوان', 'مدخلات لا تُنجز تقنياً، وهي شرط للانتقال إلى التجربة الميدانية');
  const items = [
    ['بوابة رسائل قصيرة رسمية', 'لرموز الدخول والتنبيهات والتبليغ بالرسائل', 'sms', 'navy'],
    ['مركز بيانات داخل تونس', 'للاستضافة وخادم الخرائط، والنسخ الاحتياطي في موقع ثانٍ', 'dns', 'teal'],
    ['ترخيص حماية المعطيات', 'من الهيئة الوطنية، خاصة للمعطيات الصحية وسجل المواقع', 'gavel', 'purple'],
    ['تدقيق الأمن السيبراني', 'من الوكالة الوطنية قبل الإطلاق', 'policy', 'slate'],
    ['مصادقة طبية', 'على محتوى الإسعافات الأولية الموجّه للمواطن', 'medical_services', 'red'],
    ['قوائم ونماذج واتفاقيات', 'المراكز وأصناف المؤسسات، والختم الرسمي، وشبكة التفقد، واتفاقيات الجهات الشريكة وأول جهة للتجربة، وخادم Traccar وبطاقات Agilis والمعايير الحقيقية بدل [SIM]', 'location_on', 'orange'],
  ];
  const cw = (W - 2 * M - 0.6) / 3, ch = 2.1;
  items.forEach(([t, d, ic, tone], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = W - M - cw - col * (cw + 0.3), y = 2.0 + row * (ch + 0.3);
    card(s, x, y, cw, ch, { name: 'need-' + i });
    tile(s, x + cw - 0.3 - 0.75, y + 0.3, 0.75, tone, ic);
    text(s, t, { x: x + 0.3, y: y + 1.12, w: cw - 0.6, h: 0.42, fontSize: 18, bold: true });
    text(s, d, { x: x + 0.3, y: y + 1.52, w: cw - 0.6, h: 0.5, fontSize: 14, color: HEX.muted });
  });
  s.addNotes('هذه المدخلات خارج نطاق الفريق التقني، وهي ما يفصلنا عن التجربة الميدانية: بوابة الرسائل، ومركز البيانات، والتراخيص، والمصادقة الطبية، والقوائم المرجعية.');
}

// ---------- 13. Roadmap ----------
{
  const s = content('الخطوات القادمة', 'خارطة الطريق نحو الإطلاق', 'خمس خطوات متتالية، ولا يُنتقل إلى خطوة إلا بعد موافقة الديوان');
  const steps = [
    ['تجربة النفاذ', 'قارئ الشاشة والأصوات العربية والوضع المبسّط مع جمعيات ذوي الإعاقة، ببروتوكول جاهز', 'smartphone', 'navy'],
    ['تطبيق التدخل الميداني والعرض', 'مكتمل، وجاهز للعرض أمام اللجنة على حاسوب واحد دون إنترنت؛ تبقى التجربة مع فرق حقيقية', 'engineering', 'orange'],
    ['الخريطة والقرار', 'الخريطة بخادمها المحلي، ومحور الكارثة وإدارة الأزمة مع الجهات والسجل والموارد ونافذة القرار والعملية البيضاء [SIM] أُنجزت', 'map', 'purple'],
    ['التحصين', 'سكريبت التحصين مقيس (Lynis من 57 إلى 82)؛ يبقى اختبار الاختراق وتدقيق الأمن واعتماد عتبات النماذج بمحضر اللجنة', 'shield', 'purple'],
    ['التجربة الميدانية', 'في ولاية واحدة بالحساسات والأبراج والدرونات الحقيقية، بتقرير قبل التعميم', 'rocket_launch', 'green'],
  ];
  const span = W - 2 * M, n = steps.length, sw = span / n, ly = 2.55;
  s.addShape(pres.shapes.LINE, { x: M + sw / 2, y: ly, w: span - sw, h: 0, line: { color: HEX.line, width: 3 } });
  steps.forEach(([t, d, ic, tone], i) => {
    const cx = W - M - sw * i - sw / 2;
    s.addShape(pres.shapes.OVAL, { x: cx - 0.5, y: ly - 0.5, w: 1.0, h: 1.0, fill: { color: TONE[tone] }, line: { color: 'FFFFFF', width: 3 }, objectName: 'road-' + i });
    s.addImage({ path: img('w-' + ic + '.png'), x: cx - 0.27, y: ly - 0.27, w: 0.54, h: 0.54, altText: '' });
    const x = cx - sw / 2 + 0.12, w = sw - 0.24, y = ly + 0.85;
    card(s, x, y, w, 2.85, { name: 'road-card-' + i });
    text(s, 'الخطوة ' + (i + 1), { x: x + 0.25, y: y + 0.25, w: w - 0.5, h: 0.35, fontSize: 12, bold: true, color: TONE[tone] });
    text(s, t, { x: x + 0.2, y: y + 0.6, w: w - 0.4, h: 0.45, fontSize: 16, bold: true, fit: 'shrink' });
    text(s, d, { x: x + 0.2, y: y + 1.15, w: w - 0.4, h: 1.6, fontSize: 13, color: HEX.muted });
  });
  s.addNotes('خمس خطوات نحو الإطلاق. كل خطوة تبدأ بموافقة الديوان، والتجربة الميدانية في ولاية واحدة تسبق أي تعميم.');
}

// ---------- 14. Every body a partner (concept, Yamen 2026-12-05) ----------
{
  const s = content('الخطوات القادمة', 'كل جهة شريك: اليوم بالهاتف، وغدا بضغطة زر', 'تطبيق «ء-حماية شريك» في التصور العام: تصوّر لا برمجة، يُفعَّل عند الاتفاقية مع كل جهة');
  const pts = [
    ['الفكرة', 'الحرس والشرطة والجيش والصحة والغابات والتجهيز واللجان شركاء في المنظومة: تستلم الطلب في هاتفها وتقبل أو ترفض وتسجّل حالتها، والقاعة ولجنة الأزمة تريان ردّها في اللحظة نفسها', 'handshake', 'teal'],
    ['التنسيق', 'القاعة تستقبل وتوجّه، لجنة إدارة الأزمة تأمر، والجهة تنفّذ وتردّ، من مصدر واحد؛ والخادم يفرض مجال كل جهة وخصوصيتها', 'hub', 'navy'],
    ['اليوم وغدا', 'اليوم جهة اتصال بالهاتف دون اتفاقية؛ غدا بضغطة زر على البنية الأساسية المنجزة، والجزئيات تُبرمج حسب خصوصية كل جهة', 'rocket_launch', 'green'],
  ];
  const rx = W / 2 + 0.1, rw = W - M - rx;
  pts.forEach(([t, d, ic, tone], i) => {
    const y = 1.95 + i * 1.62;
    card(s, rx, y, rw, 1.45, { name: 'ptn-' + i });
    tile(s, rx + rw - 0.25 - 0.7, y + 0.25, 0.7, tone, ic);
    text(s, t, { x: rx + 0.25, y: y + 0.18, w: rw - 1.3, h: 0.4, fontSize: 17, bold: true });
    text(s, d, { x: rx + 0.25, y: y + 0.56, w: rw - 1.3, h: 0.85, fontSize: 12.5, color: HEX.muted, fit: 'shrink' });
  });
  const ph = 3.8, pw = ph * 390 / 844, gap = 0.2;
  [['c2-ringing', 'طلب يرنّ'], ['p05-health-samu', 'الصحة · SAMU'], ['p07-committee-governor', 'اللجنة الجهوية']].forEach(([f, cap], i) => {
    const x = W / 2 - 0.3 - pw - i * (pw + gap);
    s.addImage({ path: "../../partners/shots/" + f + ".png", x, y: 2.1, w: pw, h: ph, rounding: false, altText: 'لقطة تصوّر [SIM] من «ء-حماية شريك»: ' + cap });
    text(s, cap, { x, y: 2.1 + ph + 0.05, w: pw, h: 0.3, fontSize: 11, bold: true, align: 'center', color: HEX.muted });
  });
  simBadge(s, M, 1.45);
  s.addNotes('كل جهة متدخلة شريك في المنظومة. اليوم ليست لدينا اتفاقيات، فالجهة تبقى جهة اتصال تطلبها القاعة بالهاتف. البنية الأساسية جاهزة: حسابات الجهات، الإشعار الفوري، تعليمات لجنة الأزمة ومقاعد الجهات. وغدا، عند إمضاء اتفاقية، يفعّل مدير النظام الجهة بضغطة زر، ولا تُبرمج إلا جزئياتها حسب خصوصيتها، في تطبيق واحد اسمه ء-حماية شريك. اللقطات تصوّر بمعطيات تجريبية.');
}

// ---------- 15. Closing ----------
{
  const s = pres.addSlide({ masterName: 'DARK', sectionTitle: 'الخطوات القادمة' });
  s.addText('الخطوات المقترحة', { placeholder: 'title', ...AR });
  const asks = [
    ['1', 'اختيار ولاية التجربة الميدانية'],
    ['2', 'توفير المدخلات: الرسائل القصيرة، مركز البيانات، التراخيص'],
    ['3', 'تعيين فريق متابعة من الديوان لمرافقة التجربة'],
  ];
  asks.forEach(([n, t], i) => {
    const y = 1.85 + i * 1.05;
    s.addShape(pres.shapes.OVAL, { x: W - M - 0.75, y, w: 0.75, h: 0.75, fill: { color: 'FFA733' }, line: { color: 'FFA733', width: 0 } });
    text(s, n, { x: W - M - 0.75, y, w: 0.75, h: 0.75, fontSize: 24, bold: true, color: C.text2, align: 'center', valign: 'middle' });
    text(s, t, { x: M + 2.7, y, w: W - 2 * M - 3.7, h: 0.75, fontSize: 22, color: C.background1, valign: 'middle' });
  });
  s.addImage({ path: img('logo-disc.png'), x: M, y: 1.85, w: 2.1, h: 2.1, altText: 'شعار الديوان الوطني للحماية المدنية' });
  text(s, 'ء-حماية · من التبليغ إلى أخذ القرار', { x: M, y: 5.35, w: W - 2 * M, h: 0.7, fontSize: 28, bold: true, color: 'FFA733', align: 'center', valign: 'middle' });
  text(s, 'شكراً لحسن انتباهكم', { x: M, y: 6.1, w: W - 2 * M, h: 0.5, fontSize: 18, color: 'E8ECF5', align: 'center' });
  s.addNotes('نقترح ثلاث خطوات عملية للمرور إلى التجربة الميدانية. شكراً لحسن انتباهكم، ونحن على ذمتكم للأسئلة.');
}

(async () => {
  const out = process.argv[2] || 'deck.pptx';
  // Content objects (not the placeholders, not full-width bands) fade in one after the other, timed in the Animations tab.
  pres._slides.forEach((sl, k) => {
    let a = 0;
    sl._slideObjects.forEach(o => {
      const op = o.options || {};
      if (op.placeholder || o._type === 'placeholder' || typeof op.w !== 'number' || op.w > W * 0.9) return;
      op.objectName = `anim ${++a} ${op.objectName || ''}`.trim();
    });
  });
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  const r = await applyTransitions(out, MIN.map((sec, k) => ({ effect: 'fade', durMs: k ? 700 : 1000, afterSec: sec })));
  console.log('ok', out, `${r.slides} slides, ${mmss(r.total)}`);
})();
