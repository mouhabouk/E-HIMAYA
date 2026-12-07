// The defence of the end-of-studies project before the committee (Yamen, 2026-11-30): the look of the system
// presentation (pitch-pptx.mjs: the blue grid, the cover with the emblem and the three header lines, the gold thanks)
// carrying the content of the final report: the problem and the method, the institutional frame, the diagnosis of the
// seven directorates, the e-Himaya solution, then the evaluation, the limits and the perspectives. The present system
// is never put down: e-Himaya is «رافد وسند» that supports it with smart layers.
//
//   node scripts/tracking/defence-pptx.mjs <out.pptx>            (DECK_SETS=day or night for one set alone)
//
// Look, colour sets and writer: deck-kit.mjs. Figures: the final report (docs/report), the operations of 2022-2025.
import {createKit, DISP, DISPM, MONO, SYSTEM, ind} from './deck-kit.mjs';
import {fileURLToPath} from 'node:url';
import {planGf, drawGf} from './analytics-slides.mjs';

const SHOT = name => fileURLToPath(new URL(`./assets/defence/${name}.jpg`, import.meta.url));
const BG = (kind, mode) => fileURLToPath(new URL(`./assets/trust-${kind}-${mode}.gif`, import.meta.url));
const [out] = process.argv.slice(2);
if (!out) { console.error('usage: defence-pptx.mjs <out.pptx>'); process.exit(2); }

// ---------------------------------------------------------------- 1. the content (the final report)
const ACTS = [
  {name: 'المقدمة', title: 'الإشكالية والمنهج', lead: 'لماذا هذا المشروع، وما السؤال الذي يجيب عنه، وكيف أُنجز.'},
  {name: 'الإطار', title: 'الديوان ودور المعلومة', lead: 'الإطار المؤسساتي والقانوني للحماية المدنية، ومكان المعلومة في إدارة الأزمات.'},
  {name: 'التشخيص', title: 'منظومة التدخل الحالية', lead: 'مسار البلاغ اليوم، وما تقوله الأرقام، وعزلة المعلومة بين الإدارات السبع.'},
  {name: 'الحل', title: 'منظومة ء-حماية', lead: 'رافد وسند للمنظومة الحالية: سجل مشترك تتغذّى منه الإدارات السبع، وطبقات ذكية تدعم القرار.'},
  {name: 'التقييم', title: 'النتائج والحدود والآفاق', lead: 'ما قيس، وما تحقق من الأهداف والفرضيات، وما بقي للميدان، والطريق إلى التعميم.'},
];
const YEARS = [
  {y: 2022, ops: 143308, out: 7248, night: 2926}, {y: 2023, ops: 151600, out: 6930, night: 2868},
  {y: 2024, ops: 163682, out: 7783, night: 3191}, {y: 2025, ops: 181546, out: 8358, night: 3502},
];
const sum = f => YEARS.reduce((a, r) => a + f(r), 0);
const OPS = sum(r => r.ops), OUT = sum(r => r.out), NIGHT = sum(r => r.night), DAYS = 4 * 365 + 1;
const num = n => Math.round(n).toLocaleString('en-US').replace(/,/g, ' ');
const pct = (a, b, d = 0) => (100 * a / b).toFixed(d);
const PROBLEM = 'كيف يمكن توظيف تكنولوجيا الهواتف الذكية والويب لتطوير منظومة رقمية ذكية موحّدة تمكّن الديوان الوطني للحماية المدنية من تحسين إدارة البلاغات والتدخلات الميدانية، وتربط غرفة العمليات بسائر الإدارات المعنية، وتعزّز التواصل الوقائي مع المواطنين، مع احترام حماية المعطيات الشخصية والإطار القانوني التونسي؟';
const STAKES = [['مؤسساتيا', 'تشخيص الثغرات الوظيفية واقتراح حلول تخدم استمرارية المرفق العام وجودته.'],
  ['مجتمعيا', 'سلامة المواطن وثقته في قدرة الإدارة على الاستجابة السريعة والفعّالة.'],
  ['أكاديميا', 'الحوكمة الرقمية وتحديث الإدارة العمومية، والتحول الرقمي أداة لإصلاح المرفق العام.']];
const GOALS = ['ضبط الإطار المؤسساتي والمفاهيمي للحماية المدنية ودور المعلومة في إدارة الأزمات.',
  'تشخيص منظومة التدخل الحالية وتقييمها بالوقوف على أهم إشكالياتها وتحدياتها الميدانية.',
  'تصميم حل رقمي متكامل وإنجازه، يقترح نموذجا عمليا قابلا للتطبيق.'];
const METHOD = [['المنهج الوصفي التحليلي', 'للإطار المؤسساتي والقانوني', 'navy'],
  ['التشخيص الميداني', 'ملاحظة مسار البلاغ، وأرقام 2022–2025، وتحليل الفجوة وSWOT', 'orange'],
  ['علم التصميم (Design Science)', 'بناء الأداة ثم تقييمها في سياقها (Hevner، 2004)', 'green']];
const HISTORY = [['1894', 'جمعية الإسعاف ورجال الإطفاء المتطوعين بتونس'], ['1968', 'المصلحة الوطنية للحماية المدنية'],
  ['1991', 'القانون 39: تفادي الكوارث ومجابهتها وتنظيم النجدة'], ['1993', 'القانون 121: إحداث الديوان الوطني للحماية المدنية'],
  ['2019', 'الأمر 757: الهيكل التنظيمي الحالي، 24 إدارة جهوية']];
const CYCLE = [['الوقاية والحد من المخاطر', 'سجل المؤسسات والشهادة الرقمية ومصفوفة المخاطر'], ['الاستعداد', 'المخططات والتمارين الرقمية والمتطوعون'],
  ['الاستجابة', 'البلاغ والتوجيه والفريق الميداني والقيادة'], ['التعافي', 'التقرير والدروس وتحيين الملفات والمخططات']];
const PEERS = [['فرنسا', 'FR-Alert', 'إنذار موجّه جغرافيا بالبث الخلوي'], ['الولايات المتحدة', 'WEA · IPAWS', 'إنذار لاسلكي في نطاق مستهدف'],
  ['السعودية', 'سلامتي', 'إبلاغ المواطن عن المخاطر ومتابعته'], ['معايير', 'CAP 1.2 · EDXL', 'تبادل الإنذارات والمعطيات بين الهياكل']];
const TODAY = [['المواطن يتصل بـ198', 'وقد يجد الخط مشغولا في الذروة'], ['العون يسأل عن المكان', 'وصف شفوي، وعنوان يُبحث عنه'],
  ['يسجّل البلاغ', 'من السماع، دون صورة ولا موقع'], ['يقدّر الوسائل', 'من كلام المبلّغ'],
  ['يُعلم الوحدة', 'بالهاتف أو اللاسلكي'], ['الفريق يكتشف الوضع', 'عند الوصول'], ['الحدث يُسجَّل ويُتابَع', 'تسجيل للمتابعة']];
const DIRS = [['العمليات', 'الحوادث والتدخلات', 'red'], ['الخدمات الوقائية', 'المؤسسات والشهادات', 'teal'],
  ['الدراسات والأزمات', 'المخططات ودراسات المخاطر', 'purple'], ['التكوين', 'المتطوعون والتمارين', 'green'],
  ['الصيانة والإسناد', 'الوسائل وحالتها', 'amber'], ['الموارد البشرية', 'الأعوان وجاهزيتهم', 'navy'], ['اللجنة الطبية', 'الفريق الطبي والملف الطبي', 'pink']];
const ISOLATION = ['تدخل دون معطيات المبنى', 'توجيه دون صورة الموارد', 'شهادات لا تتحيّن بعد الحادث', 'مخططات لا تتغذّى من الواقع', 'شبكة متطوعين غير مرئية', 'قيادة دون صورة موحّدة'];
const CAPS = [['دورة حياة الحادثة', 'معطيات متفرقة', 'مراحل مؤرخة مرتبطة بالحادثة'], ['البلاغ والحادثة', 'كل مكالمة على حدة', 'بلاغات تتجمّع في حادثة واحدة'],
  ['المعلومة', 'وصف شفاهي يُدوَّن', 'موقع آلي وصور وفيديو'], ['الصورة العملياتية', 'كل حادث بمعزل', 'خريطة حية للحوادث والفرق والموارد'],
  ['الصلة بالمواطن', 'تنتهي بانتهاء المكالمة', 'رقم تتبع وحالة مبسّطة'], ['المؤشرات', 'أعداد إجمالية', 'حسب النوع والجهة والفترة والمرحلة'],
  ['الربط بين الإدارات', 'هاتف ومراسلات', 'سجل مشترك حسب الصلاحيات'], ['المعطى في خدمة الوقاية', 'لا يعود إلى الوقاية', 'التدخل المغلق يحيّن ملف المؤسسة']];
const SWOT = [
  ['نقاط القوة', 'green', ['منظومة واحدة تربط العمليات بالوقاية', 'بلاغ موقّع آليا بالصور والفيديو، ويعمل دون اتصال', 'شهادة سلامة رقمية يُتحقق منها', 'تقنيات مفتوحة المصدر و3600 اختبار آلي']],
  ['نقاط الضعف', 'orange', ['نماذج مدرّبة على معطيات غير تونسية', 'فهم الدارجة أضعف نقطة', 'التوقيع غير مصادق عليه وفق القانون 83-2000', 'لم يُجرَّب بعد في ولاية حقيقية']],
  ['الفرص', 'navy', ['البث الخلوي للإنذار مجرّب دوليا', 'الموقع الآلي AML في أكثر من 30 دولة', 'الربط بالأرقام 190 و197 و193', 'شبكة متطوعين ومؤسسات مستعدة']],
  ['التهديدات', 'red', ['هجمات سيبرانية على منظومة حساسة', 'التراخيص المسبقة للمعطيات الحساسة', 'مقاومة التغيير', 'غياب ميزانية تشغيل وفريق داخلي']]];
const LAYERS = [['الواجهات', 'تطبيق المواطن والتدخل الميداني (Flutter) · لوحة القيادة وبوابة المؤسسات (React)', 'red'],
  ['الخدمات', 'خلفية FastAPI في أكثر من 50 وحدة · ناقل الأحداث NATS · الهاتف 198 والبث والحساسات والذكاء', 'orange'],
  ['المعطيات', 'PostgreSQL مع PostGIS وpgvector · Valkey · SeaweedFS · OpenSearch', 'teal'],
  ['الهوية والأمن', 'Keycloak بمجالين · تحقق متعدد العوامل · صلاحيات بنطاق ترابي', 'purple'],
  ['التشغيل والمراقبة', 'Caddy · Prometheus · Loki · إصدارات موقّعة وفحص آلي', 'navy']];
const FLOW = [['الإرسال', 'موقع آلي وصور وبث، ورقم تتبع'], ['الاستقبال', 'في القاعة المختصة خلال ثوان'], ['المعالجة الأولية', 'تفريغ وتصنيف وتجميع وأولوية'],
  ['القرار في القاعة', 'الإنسان يصادق ويوجّه'], ['التنفيذ الميداني', 'المهمة والمراحل، حتى دون اتصال'], ['التنسيق', 'الهياكل الشريكة والإنذار CAP'], ['الإغلاق والوقاية', 'التقرير يحيّن ملف المؤسسة']];
const GAINS = [['العمليات', 'استقبال البلاغات والمكالمات، الخريطة، التوجيه، حياة البلاغ، إعلام الهياكل', 'red'],
  ['الخدمات الوقائية', 'ملفات المؤسسات، المعاينات، الشهادة الرقمية، التنبيهات الموجّهة', 'teal'],
  ['الدراسات والأزمات', 'المخططات، سجل المخاطر SNACR، الكارثة واللجان، الجاهزية للحرائق', 'purple'],
  ['التكوين', 'المتطوعون ورزنامتهم، التمرين الرقمي، التكوين الذاتي والمستمر', 'green'],
  ['الصيانة والإسناد', 'الأسطول والصيانة، التغطية الحية، شهر الوقود وبطاقات Agilis، والكلفة التقديرية لكل تدخل', 'amber'],
  ['الموارد البشرية', 'فضاء الأعوان، الاختصاصات، المناوبات والحضور', 'navy'],
  ['اللجنة الطبية', 'الملف الطبي المشفّر، الإحالة والرأي، طاقة المستشفيات', 'pink']];
const VALUES = [['المواطن', 'شريك لا متصل: يرى أثر بلاغه', 'red'], ['قاعة العمليات', 'تقرّر بمعطى دقيق لا بالتقدير وحده', 'navy'],
  ['الفريق الميداني', 'يصل وهو يعرف، والقاعة تعرف أين هو', 'orange'], ['المؤسسات', 'العون يعرف المكان قبل أن يصله', 'teal'],
  ['المتطوعون والأطباء', 'شبكة معروفة تُستنفر في دقائق', 'green'], ['الموارد والأسطول', 'تسخير بقدر الحاجة، وكلفة معروفة لكل تدخل', 'amber'],
  ['القيادة', 'قرار مبني على صورة واحدة محيّنة', 'purple'], ['الثقة', 'المعطى محمي وكل اطلاع مسجَّل', 'sky']];
const TRUST = [['الإنسان يقرّر', 'كل اقتراح آلي يصادق عليه إنسان، والنماذج تعمل في الظل قبل اعتمادها.'],
  ['ذكاء محلي سيادي', 'التفريغ والترجمة والتصنيف وكشف النار داخل خوادم الديوان، ببطاقة لكل نموذج.'],
  ['حماية منذ التصميم', 'القانون الأساسي 63 لسنة 2004: موافقة مسجّلة، وتقليل المعطيات، ومدد حفظ محددة.'],
  ['الملف الطبي مشفّر', 'على مستوى الحقل، لا يفتحه إلا الفريق الطبي المأذون له.'],
  ['صلاحيات بنطاق', 'أدوار بنطاق ترابي وتشغيلي، وأقل صلاحية لازمة، وتحقق بخطوتين.'],
  ['أثر لا يُمحى', 'سجل نفاذ وقرارات غير قابل للتعديل، ونافذة قراءة فقط للمدقق.']];
const PERF = [['0.45 ث', 'ظهور البلاغ في القاعة', 'الهدف أقل من 3 ثوان'], ['328 ms', 'زمن الاستجابة p95', 'بعد 4.91 ث قبل فصل المعالج'],
  ['16', 'بلاغ استغاثة في الثانية', 'الذروة الوطنية 1.4 / ث'], ['2 ث / 1 ث', 'RTO و RPO', 'في تمرين الاسترجاع'],
  ['57 → 82', 'تحصين الخادم (Lynis)', 'منفذان فقط: 80 و443'], ['0.96', 'استرجاع كاشف النار', 'بدقة 0.69 عند العتبة 0.45']];
const HYPS = [['ف1', 'بطاقة مؤسسة مشتركة تحسّن جاهزية التدخل', 'ready'], ['ف2', 'البلاغ الرقمي يختصر مدة الاستقبال', 'signal'],
  ['ف3', 'المراجعة البشرية مع التصنيف الآلي تحدّ من البلاغات الكاذبة', 'ready'], ['ف4', 'إرجاع نتائج التدخل يوجّه المعاينات', 'ready'],
  ['ف5', 'الخريطة تجعل تحيين المخططات مبنيا على المعطيات', 'partial'], ['ف6', 'ربط سجل التكوين يسرّع استدعاء المتطوع', 'ready'],
  ['ف7', 'حالة الوسائل والأعوان تحسّن ملاءمة القوة الموجّهة', 'ready']];
const STATUS = {ready: ['الأداة جاهزة، الإثبات في الميدان', 'navy'], signal: ['مؤشر أولي إيجابي: 0.45 ث', 'green'], partial: ['جزئيا: سنة 2022 حقيقية', 'amber']};
const ROLLOUT = [['الإعداد', '2–3 أشهر', 'القرارات والتراخيص، تدقيق الوكالة الوطنية للأمن السيبراني، الاستضافة الحكومية'],
  ['التجربة', '3–6 أشهر', 'ولاية واحدة بمخاطر متنوعة، قياس المؤشرات، تقرير'],
  ['التوسع', '6–12 شهرا', 'موجات من 4 إلى 6 ولايات، البث الخلوي والربط بالأرقام الأخرى'],
  ['التعميم', 'بعد ذلك', 'كل الولايات، المرصد الوطني، التبادل الدولي']];
const LIMITS = ['نموذج متكامل جاهز للتجربة، لا منظومة مشغّلة وطنيا.', 'القياسات في بيئة اختبار، والحمل الحقيقي لم يُقس بعد.',
  'بعض المكونات محاكاة [SIM] في انتظار المعدات والاتفاقيات.', 'نماذج الذكاء مقيّمة جزئيا على معطيات غير تونسية.',
  'أسماء الإدارات ومهامها تحتاج المطابقة مع الهيكل الرسمي.', 'الأمن مقيّم داخليا في انتظار التدقيق الرسمي.'];
const OUTPUTS = ['نموذج مرجعي لتبادل المعطيات بين الإدارات السبع', 'منظومة مفتوحة المصدر: 360 متطلبا، 98.9٪، و3600 اختبار', 'ذكاء اصطناعي محلي يساعد ولا يقرّر',
  'أمن وحماية معطيات منذ التصميم', 'خطة تعميم بأربع مراحل و13 مقترحا'];
const HORIZONS = [['القريب', ['التراخيص وتدقيق الوكالة', 'التجربة في ولاية واحدة', 'قياس المؤشرات']],
  ['المتوسط', ['الإنذار عبر شبكات الهاتف', 'الموقع الآلي للمتصل بـ198', 'نموذج للدارجة وكاشف تونسي']],
  ['البعيد', ['التعميم على كل الولايات', 'مرصد وطني للمخاطر', 'التبادل الإقليمي بمعيار CAP']]];

// ---------------------------------------------------------------- 2. the plan
// the system in pictures: real screenshots of the report's «المنظومة في صور» (name, width / height, caption)
const SHOTS = [
  {title: 'المنظومة في صور: تطبيق المواطن', lead: 'البلاغ بصورة وموقع آلي، والتنبيه حسب المكان، ووضع مبسّط لكبار السن.',
    band: 'المواطن يرى أثر بلاغه: رقم تتبع وحالة تتحيّن.',
    items: [['citizen-home', 540 / 1170, 'الواجهة الرئيسية وزر «نجدة»'], ['citizen-alert', 540 / 1170, 'تنبيه موجّه حسب الموقع'],
      ['citizen-simple', 540 / 1170, 'الوضع المبسّط لكبار السن'], ['citizen-report', 2, 'تقديم بلاغ مرفق بالصورة والبث']]},
  {title: 'المنظومة في صور: قاعة العمليات', lead: 'البلاغ يصل مع موقعه وبثّه المباشر، والقيادة ترى الصورة الموحّدة على الشاشة الكبيرة.',
    band: 'معطى دقيق في الوقت الحقيقي، والقرار يبقى للإنسان.',
    items: [['ops-live', 1.6, 'البث المباشر من موقع التدخل'], ['ops-bigscreen', 16 / 9, 'عرض الشاشة الكبيرة للقيادة']]},
  {title: 'المنظومة في صور: الميدان والوقاية', lead: 'العون يتلقى مهمته على هاتفه، والوقاية تتغذّى من المعاينة ومن خريطة المخاطر.',
    band: 'التدخل المغلق يعود إلى الوقاية: حلقة واحدة لا جزر منفصلة.',
    items: [['field-mission', 720 / 1600, 'شاشة المهمة للعون الميداني'], ['field-inspection', 738 / 1600, 'شبكة المعاينة الوقائية'],
      ['map-hospitals', 1389 / 1600, 'خريطة المستشفيات ومراكز الإيواء'], ['risk-matrix', 1280 / 1172, 'مصفوفة المخاطر (SNACR)']]},
  {title: 'المنظومة في صور: الوقود والبطاقات وكلفة التدخل', lead: 'المكتوب يُقابَل بـGPS، ويُعتمد ما يُحتسب، فتُعرف كلفة كل تدخل تمهيدا للمحاسبة التحليلية.',
    band: 'الكلفة التقديرية = المواد × سعر الوحدة + لترات الوقود × سعر لتر وقود الوسيلة. [SIM] معطيات توضيحية.',
    items: [['fuel-month', 1800 / 1062, 'شهر الوقود: المقابلة والاعتماد'], ['fuel-consumption', 1800 / 1014, 'الاستهلاك حسب الوحدة والتدخل'],
      ['fuel-cards', 1300 / 1160, 'بطاقات Agilis: البطاقة الأساسية وبطاقات الوسائل']]},
];

const K = await createKit({title: 'ء-حماية: مناقشة مشروع ختم الدروس', footer: 'ء-حماية · من التبليغ إلى أخذ القرار · مناقشة مشروع ختم الدروس', motion: true,
  dict: fileURLToPath(new URL(`./assets/defence/${process.env.DECK_LANG || 'ar'}.json`, import.meta.url))});
const P = {cover: K.add('cover'), agenda: K.add('agenda'), act: []};
P.act.push(K.add('act')); P.context = K.add('big'); P.problem = K.add('problem'); P.method = K.add('method');
P.act.push(K.add('act')); P.history = K.add('history'); P.theory = K.add('theory');
P.act.push(K.add('act')); P.today = K.add('journey'); P.outings = K.add('big'); P.islands = K.add('islands'); P.caps = K.add('caps'); P.swot = K.add('swot');
P.act.push(K.add('act')); P.layer = K.add('layer'); P.archi = K.add('archi'); P.flow = K.add('journey'); P.gains = K.add('gains'); P.shots = [K.add('shots'), K.add('shots'), K.add('shots'), K.add('shots')];
const GF = planGf(K, {compact: true}); // Grafana and the AI that detects and foresees risk (analytics-slides.mjs)
P.values = K.add('values'); P.trust = K.add('trust');
P.act.push(K.add('act')); P.perf = K.add('perf'); P.hyps = K.add('hyps'); P.rollout = K.add('rollout'); P.limits = K.add('limits'); P.end = K.add('end'); P.thanks = K.add('thanks');
K.home = P.agenda;
const actOf = n => P.act.filter(a => a <= n).length - 1;

// ---------------------------------------------------------------- 3. the slides
for (const mode of K.MODES) {
  K.begin(mode);
  const {pres, A} = K, C = K.C, night = mode === 'night', onRoot = night ? C.ink : C.white;
  const crumbOf = n => `مناقشة مشروع ختم الدروس · ${ind(actOf(n) + 1)} ${ACTS[actOf(n)].name}`;
  const nav = (s, n) => { K.button(s, 'الفهرس', 0.5, 0.6, 1.0, P.agenda, true); K.counter(s, n); K.foot(s); };
  const head = (n, title, lead) => { const s = K.newSlide(n); K.crumb(s, crumbOf(n)); K.title(s, title); if (lead) K.lead(s, lead); return s; };
  const card = (s, x, y, w, h, col, t, b, dl, fs = 12.5) => {
    A(K.panel(s, x, y, w, h), 'fade', dl, 400);
    A(K.shape(s, pres.shapes.RECTANGLE, {x: x + w - 0.07, y: y + 0.15, w: 0.07, h: h - 0.3, fill: {color: col}}), 'fade', dl, 400);
    A(K.text(s, t, {x: x + 0.22, y: y + 0.1, w: w - 0.45, h: 0.42, fontSize: 14, bold: true, color: col}), 'fade', dl + 60, 400);
    A(K.text(s, b, {x: x + 0.22, y: y + 0.52, w: w - 0.45, h: h - 0.6, fontSize: fs, color: C.ink, valign: 'top'}), 'fade', dl + 100, 400);
  };
  const band = (s, t, dl = 1800) => A(K.text(s, t, {x: 0.5, y: 6.3, w: 12.33, h: 0.42, fontSize: 14.5, bold: true, color: C.gold, align: 'center'}), 'fade', dl, 600);

  // cover: the seven directorates in orbit round one register, the header lines, the emblem and the wordmark
  {
    const s = K.newSlide(P.cover, BG('network', mode)), cx = 3.2, cy = 3.75, R = 2.35;
    A(K.shape(s, pres.shapes.OVAL, {x: cx - R - 0.42, y: cy - R - 0.42, w: 2 * (R + 0.42), h: 2 * (R + 0.42), line: {color: C.gold, width: 1.5, dashType: 'sysDot', transparency: 55}}), 'fade', 0, 900);
    A(K.shape(s, pres.shapes.OVAL, {x: cx - R, y: cy - R, w: 2 * R, h: 2 * R, line: {color: C.edge, width: 0.75, dashType: 'dash'}}), 'fade', 0, 900);
    DIRS.forEach(([name, , tone], i) => {
      const a = -Math.PI / 2 + i * 2 * Math.PI / DIRS.length, x = cx + R * Math.cos(a), y = cy + R * Math.sin(a), r = 0.55, col = K.tone(tone), d0 = 300 + i * 110;
      const x0 = cx + 1.1 * Math.cos(a), y0 = cy + 1.1 * Math.sin(a), x1 = x - r * Math.cos(a), y1 = y - r * Math.sin(a);
      A(K.shape(s, pres.shapes.LINE, {x: Math.min(x0, x1), y: Math.min(y0, y1), w: Math.max(0.01, Math.abs(x1 - x0)), h: Math.max(0.01, Math.abs(y1 - y0)),
        flipH: (Math.cos(a) < 0) !== (Math.sin(a) < 0), line: {color: col, width: 1.25, transparency: 40}}), 'fade', d0, 400);
      A(K.shape(s, pres.shapes.OVAL, {x: x - r, y: y - r, w: 2 * r, h: 2 * r, fill: {color: col}, line: {color: C.bg, width: 2}}), 'zoom', d0 + 100, 400);
      A(K.text(s, name, {x: x - r + 0.04, y: y - r, w: 2 * r - 0.08, h: 2 * r, align: 'center', fontSize: 9.5, bold: true, color: C.onTone, fit: 'shrink'}), 'zoom', d0 + 100, 400);
    });
    A(K.shape(s, pres.shapes.OVAL, {x: cx - 1.1, y: cy - 1.1, w: 2.2, h: 2.2, fill: {color: C.root}, line: {color: C.gold, width: 3}, ...K.link(P.agenda)}), 'zoom', 0, 600);
    A(K.text(s, [{text: 'ء-حماية', options: {fontSize: 26, fontFace: DISP, bold: true, color: C.white, breakLine: true}}, {text: 'سجل مشترك واحد', options: {fontSize: 12, color: C.gold}}],
      {x: cx - 1.1, y: cy - 0.62, w: 2.2, h: 1.24, align: 'center', ...K.link(P.agenda)}), 'zoom', 0, 600);
    A(K.text(s, 'e-HIMAYA · 2026–2027', {x: 0.5, y: 6.95, w: 3.4, h: 0.28, fontSize: 10, fontFace: MONO, color: C.gold, rtlMode: false, lang: 'en-US', align: 'left', charSpacing: 2}), 'fade', 0, 600);
    A(K.text(s, 'الجمهورية التونسية', {x: 6.6, y: 0.26, w: 5.2, h: 0.28, fontSize: 12, bold: true, color: C.mute}), 'fade', 50, 600);
    A(K.text(s, 'وزارة الداخلية', {x: 6.6, y: 0.52, w: 5.2, h: 0.28, fontSize: 12, bold: true, color: C.mute}), 'fade', 100, 600);
    A(K.emblem(s, 11.93, 0.3, 0.9), 'zoom', 0, 600);
    A(K.text(s, 'الديوان الوطني للحماية المدنية', {x: 6.6, y: 0.78, w: 5.2, h: 0.36, fontSize: 15, bold: true, color: C.ink}), 'fade', 150, 600);
    K.wordmark(s, 9.63, 1.32, 3.2);
    A(K.text(s, 'مناقشة مشروع ختم الدروس', {x: 6.3, y: 3.05, w: 6.53, h: 0.4, fontSize: 15, bold: true, color: C.gold}), 'fade', 400, 700);
    A(K.text(s, [{text: 'من التبليغ إلى ', options: {color: C.ink}}, {text: 'أخذ القرار', options: {color: C.gold}}], {x: 6.3, y: 3.45, w: 6.53, h: 0.8, fontSize: K.LTR ? 28 : 34, fontFace: DISP, bold: true}), 'fade', 450, 800);
    A(K.text(s, SYSTEM, {x: 6.3, y: 4.3, w: 6.53, h: 0.8, fontSize: 13.5, lineSpacingMultiple: 1.05, bold: true, color: C.ink, valign: 'top'}), 'fade', 600, 800);
    A(K.shape(s, pres.shapes.LINE, {x: 6.3, y: 5.2, w: 6.53, h: 0, line: {color: C.edge, width: 1}}), 'fade', 700, 600);
    A(K.text(s, [{text: 'إعداد: ', options: {color: C.mute}}, {text: 'محمد', options: {color: C.ink, bold: true}}], {x: 9.6, y: 5.3, w: 3.23, h: 0.36, fontSize: 13}), 'fade', 800, 600);
    A(K.text(s, [{text: 'إشراف: ', options: {color: C.mute}}, {text: 'معز', options: {color: C.ink, bold: true}}], {x: 6.3, y: 5.3, w: 3.2, h: 0.36, fontSize: 13}), 'fade', 800, 600);
    A(K.text(s, 'السنة الجامعية 2026–2027', {x: 6.3, y: 5.7, w: 6.53, h: 0.32, fontSize: 12, color: C.mute}), 'fade', 900, 600);
    K.button(s, 'ابدأ العرض', 10.73, 6.3, 2.1, P.agenda, true);
  }

  // agenda: the five parts, each a link
  {
    const s = K.newSlide(P.agenda);
    K.crumb(s, 'مناقشة مشروع ختم الدروس · خطة العرض'); K.title(s, 'خطة العرض');
    K.lead(s, 'خمسة أجزاء تتبع بناء التقرير: من السؤال إلى الجواب، ثم تقييم الجواب.');
    ACTS.forEach((a, k) => {
      const y = 1.85 + k * 1.0, dl = 250 + k * 150;
      A(K.panel(s, 0.5, y, 12.33, 0.84, {...K.link(P.act[k])}), 'fade', dl, 400);
      A(K.text(s, ind(k + 1), {x: 11.95, y, w: 0.7, h: 0.84, align: 'center', fontSize: 30, fontFace: DISP, color: C.gold, ...K.link(P.act[k])}), 'fade', dl, 400);
      A(K.text(s, a.title, {x: 7.2, y, w: 4.6, h: 0.84, fontSize: 18, fontFace: DISPM, color: C.ink, ...K.link(P.act[k])}), 'fade', dl + 80, 400);
      A(K.text(s, a.lead, {x: 0.8, y, w: 6.2, h: 0.84, fontSize: 12, color: C.mute, ...K.link(P.act[k])}), 'fade', dl + 120, 400);
    });
    K.counter(s, P.agenda); K.foot(s);
  }

  const divider = k => {
    const n = P.act[k], s = K.newSlide(n);
    A(K.text(s, ind(k + 1), {x: 9.0, y: 1.3, w: 3.83, h: 3.0, fontSize: 200, fontFace: DISP, color: C.gold, align: 'right'}), 'zoom', 0, 700);
    A(K.text(s, `الجزء ${ind(k + 1)} · ${ACTS[k].name}`, {x: 0.5, y: 2.0, w: 8.3, h: 0.4, fontSize: 14, bold: true, color: C.gold}), 'fade', 200, 500);
    A(K.text(s, ACTS[k].title, {x: 0.5, y: 2.45, w: 8.3, h: 1.0, fontSize: K.LTR ? 32 : 40, fontFace: DISP, bold: true, color: C.ink}), 'fade', 300, 600);
    A(K.text(s, ACTS[k].lead, {x: 0.5, y: 3.55, w: 8.3, h: 0.9, fontSize: 16, color: C.mute, valign: 'top'}), 'fade', 450, 600);
    const w = 12.33 / 5;
    ACTS.forEach((a, j) => {
      const x = 12.83 - (j + 1) * w, on = j === k;
      A(K.shape(s, pres.shapes.LINE, {x: x + 0.05, y: 5.9, w: w - 0.1, h: 0, line: {color: on ? C.gold : C.edge, width: on ? 3 : 1.25}}), 'wipe', 600 + j * 80, 400, 'l');
      A(K.text(s, `${ind(j + 1)}  ${a.name}`, {x: x + 0.05, y: 6.0, w: w - 0.1, h: 0.36, fontSize: 12, bold: on, color: on ? C.gold : C.mute, ...K.link(P.act[j])}), 'fade', 600 + j * 80, 400);
    });
    K.button(s, 'الفهرس', 0.5, 0.6, 1.0, P.agenda, true); K.counter(s, n);
  };

  const journey = (n, title, lead, steps, tone, mark) => {
    const s = head(n, title, lead), col = K.tone(tone);
    const w = 12.33 / steps.length, y = 2.75;
    A(K.shape(s, pres.shapes.LINE, {x: 0.5 + w / 2, y: y + 0.35, w: 12.33 - w, h: 0, line: {color: col, width: 2, dashType: mark === '!' ? 'dash' : 'solid'}}), 'wipe', 200, 1200, 'l');
    steps.forEach(([h, b], k) => {
      const x = 12.83 - (k + 1) * w, cx = x + w / 2, dl = 300 + k * 220;
      A(K.shape(s, pres.shapes.OVAL, {x: cx - 0.35, y, w: 0.7, h: 0.7, fill: {color: C.panel}, line: {color: col, width: 2.5}}), 'zoom', dl, 400);
      A(K.text(s, ind(k + 1), {x: cx - 0.35, y, w: 0.7, h: 0.7, align: 'center', fontSize: 18, fontFace: DISP, color: col}), 'zoom', dl, 400);
      A(K.text(s, h, {x: x + 0.06, y: y + 0.9, w: w - 0.12, h: 0.75, align: 'center', fontSize: 14, bold: true, color: C.ink, valign: 'top'}), 'fade', dl + 100, 400);
      A(K.text(s, b, {x: x + 0.06, y: y + 1.65, w: w - 0.12, h: 0.9, align: 'center', fontSize: 11.5, color: C.mute, valign: 'top'}), 'fade', dl + 150, 400);
      A(K.shape(s, pres.shapes.OVAL, {x: cx - 0.17, y: y + 2.65, w: 0.34, h: 0.34, fill: {color: col}}), 'zoom', dl + 200, 300);
      A(K.text(s, mark, {x: cx - 0.17, y: y + 2.65, w: 0.34, h: 0.34, align: 'center', fontSize: 11, bold: true, color: C.onTone}), 'zoom', dl + 200, 300);
    });
    return s;
  };

  // ======================================================== 1. the introduction
  divider(0);
  {
    const s = head(P.context, 'السياق: عمليات تتزايد كل سنة', `من ${num(YEARS[0].ops)} عملية تدخل سنة 2022 إلى ${num(YEARS[3].ops)} سنة 2025، والقاعة تعمل بالأدوات نفسها.`), red = K.tone('red');
    const base = 5.75, top = 2.2, bw = 1.05, gap = 0.5, x0 = 12.6, max = Math.max(...YEARS.map(r => r.ops));
    A(K.shape(s, pres.shapes.LINE, {x: 6.4, y: base, w: 6.43, h: 0, line: {color: C.edge, width: 1}}), 'fade', 200, 400);
    YEARS.forEach((r, k) => {
      const h = (base - top) * r.ops / max, x = x0 - (k + 1) * bw - k * gap, dl = 300 + k * 200;
      A(K.shape(s, pres.shapes.RECTANGLE, {x, y: base - h, w: bw, h, fill: {color: red, transparency: k === 3 ? 0 : 35}}), 'wipe', dl, 600, 'u');
      A(K.text(s, num(r.ops), {x: x - 0.3, y: base - h - 0.42, w: bw + 0.6, h: 0.36, align: 'center', fontSize: 15, fontFace: MONO, bold: true, color: C.ink, rtlMode: false, lang: 'en-US'}), 'fade', dl + 300, 400);
      A(K.text(s, String(r.y), {x, y: base + 0.06, w: bw, h: 0.3, align: 'center', fontSize: 12, fontFace: MONO, color: C.mute, rtlMode: false, lang: 'en-US'}), 'fade', dl, 400);
    });
    K.figure(s, 0.5, 1.95, 5.4, `+${pct(YEARS[3].ops - YEARS[0].ops, YEARS[0].ops)}%`, 'زيادة في عدد العمليات بين 2022 و2025', 900, red, 30);
    K.figure(s, 0.5, 3.0, 5.4, num(OPS), 'عملية تدخل في أربع سنوات', 1050, red, 30);
    K.figure(s, 0.5, 4.05, 5.4, `≈ ${num(OPS / DAYS)}`, 'عملية كل يوم، وأكثر من 600 في بعض أيام 2026', 1200, red, 30);
    A(K.text(s, 'المصدر: أرقام الديوان الوطني للحماية المدنية، 2022 إلى 2025.', {x: 6.4, y: 6.2, w: 6.43, h: 0.3, fontSize: 10, color: C.mute}), 'fade', 1300, 400);
    nav(s, P.context);
  }
  {
    const s = head(P.problem, 'الإشكالية', 'السؤال الذي يجيب عنه المشروع، وأهميته على ثلاثة مستويات.');
    A(K.panel(s, 0.5, 1.8, 12.33, 2.15, {fill: {color: C.root}, line: {color: C.gold, width: 1.75}}), 'fade', 200, 500);
    A(K.text(s, '؟', {x: 11.6, y: 1.8, w: 1.1, h: 2.15, align: 'center', fontSize: 80, fontFace: DISP, color: C.gold}), 'zoom', 300, 500);
    A(K.text(s, PROBLEM, {x: 0.85, y: 1.9, w: 10.7, h: 1.95, fontSize: 16.5, bold: true, color: onRoot, valign: 'middle', lineSpacingMultiple: 1.1}), 'fade', 400, 700);
    STAKES.forEach(([h, b], k) => {
      const w = (12.33 - 0.24 * 2) / 3, x = 12.83 - (k + 1) * w - k * 0.24;
      card(s, x, 4.25, w, 1.75, K.tone(['navy', 'red', 'purple'][k]), h, b, 900 + k * 200, 13);
    });
    nav(s, P.problem);
  }
  {
    const s = head(P.method, 'الأهداف والمنهجية', 'ثلاثة أهداف، يقابل كلا منها منهج وجزء من التقرير.');
    GOALS.forEach((g, k) => {
      const y = 1.85 + k * 1.45, dl = 250 + k * 250, col = K.tone(METHOD[k][2]);
      A(K.panel(s, 6.85, y, 5.98, 1.25), 'fade', dl, 400);
      A(K.text(s, ind(k + 1), {x: 12.0, y, w: 0.7, h: 1.25, align: 'center', fontSize: 34, fontFace: DISP, color: C.gold}), 'zoom', dl, 400);
      A(K.text(s, g, {x: 7.05, y, w: 4.9, h: 1.25, fontSize: 13.5, bold: true, color: C.ink, valign: 'middle'}), 'fade', dl + 80, 400);
      A(K.shape(s, pres.shapes.LEFT_ARROW, {x: 6.2, y: y + 0.45, w: 0.5, h: 0.34, fill: {color: C.gold}}), 'wipe', dl + 150, 300, 'l');
      A(K.panel(s, 0.5, y, 5.55, 1.25, {line: {color: col, width: 1.5}}), 'fade', dl + 200, 400);
      A(K.text(s, METHOD[k][0], {x: 0.75, y: y + 0.12, w: 5.1, h: 0.45, fontSize: 15.5, bold: true, color: col}), 'fade', dl + 220, 400);
      A(K.text(s, METHOD[k][1], {x: 0.75, y: y + 0.58, w: 5.1, h: 0.6, fontSize: 12, color: C.mute, valign: 'top'}), 'fade', dl + 240, 400);
    });
    band(s, 'مسار تكراري من 51 مرحلة، كل مرحلة تنتهي بجزء قابل للتشغيل، ويضبطه نحو 3600 اختبار آلي.');
    nav(s, P.method);
  }

  // ======================================================== 2. the frame
  divider(1);
  {
    const s = head(P.history, 'الديوان الوطني للحماية المدنية', 'أكثر من قرن من البناء المؤسساتي، من التطوع البلدي إلى مؤسسة عمومية وطنية.');
    const y = 3.2, w = 12.33 / HISTORY.length;
    A(K.shape(s, pres.shapes.LINE, {x: 0.5 + w / 2, y, w: 12.33 - w, h: 0, line: {color: C.gold, width: 2.5}}), 'wipe', 200, 1200, 'l');
    HISTORY.forEach(([yr, t], k) => {
      const x = 0.5 + (K.LTR ? HISTORY.length - 1 - k : k) * w, cx = x + w / 2, dl = 300 + k * 220;
      A(K.shape(s, pres.shapes.OVAL, {x: cx - 0.2, y: y - 0.2, w: 0.4, h: 0.4, fill: {color: C.gold}, line: {color: C.bg, width: 3}}), 'zoom', dl, 400);
      A(K.text(s, yr, {x: x + 0.1, y: y - 1.05, w: w - 0.2, h: 0.7, align: 'center', fontSize: 30, fontFace: MONO, bold: true, color: C.ink, rtlMode: false, lang: 'en-US'}), 'fade', dl + 80, 400);
      A(K.text(s, t, {x: x + 0.1, y: y + 0.4, w: w - 0.2, h: 1.0, align: 'center', fontSize: 12.5, color: C.mute, valign: 'top'}), 'fade', dl + 120, 400);
    });
    [['24', 'إدارة جهوية'], ['9', 'إدارات مركزية'], ['7', 'إدارات معنية بالمنظومة']].forEach(([v, l], k) =>
      K.figure(s, 12.83 - (k + 1) * 3.9 - k * 0.3, 4.95, 3.9, v, l, 1500 + k * 150, C.gold, 30));
    nav(s, P.history);
  }
  {
    const s = head(P.theory, 'المعلومة في إدارة الأزمات', 'دورة الأزمة بأربع مراحل، والوعي الظرفي المشترك (Endsley، 1995) هدف كل مرحلة.');
    A(K.text(s, 'دورة حياة الأزمة', {x: 6.6, y: 1.8, w: 6.23, h: 0.36, fontSize: 14, bold: true, color: C.gold}), 'fade', 200, 400);
    CYCLE.forEach(([h, b], k) => {
      const c = k % 2, r = Math.floor(k / 2), w = 3.0, x = 12.83 - (c + 1) * w - c * 0.23, y = 2.25 + r * 1.85;
      card(s, x, y, w, 1.65, K.tone(['green', 'navy', 'red', 'purple'][k]), `${ind(k + 1)}  ${h}`, b, 300 + k * 180, 12);
    });
    A(K.text(s, 'تجارب مقارنة ومعايير', {x: 0.5, y: 1.8, w: 5.8, h: 0.36, fontSize: 14, bold: true, color: C.gold}), 'fade', 900, 400);
    PEERS.forEach(([c, n, b], k) => {
      const y = 2.25 + k * 0.92, dl = 1000 + k * 150;
      A(K.panel(s, 0.5, y, 5.8, 0.8), 'fade', dl, 400);
      A(K.text(s, [{text: n, options: {bold: true, color: C.ink}}, {text: '  ·  ' + c, options: {color: C.mute}}], {x: 0.7, y: y + 0.05, w: 5.4, h: 0.36, fontSize: 13.5}), 'fade', dl, 400);
      A(K.text(s, b, {x: 0.7, y: y + 0.4, w: 5.4, h: 0.34, fontSize: 11.5, color: C.mute}), 'fade', dl + 60, 400);
    });
    band(s, 'إطار سنداي 2015–2030: الحد من المخاطر يبدأ بمعلومة تصل في وقتها إلى من يحتاجها.', 1800);
    nav(s, P.theory);
  }

  // ======================================================== 3. the diagnosis
  divider(2);
  { const s = journey(P.today, 'مسار البلاغ اليوم', 'سبع خطوات يحملها العون بجهده وخبرته، والمعطى الدقيق غائب في معظمها.', TODAY, 'red', '!');
    band(s, 'ليست تقصيرا من العون ولا من المنظومة الحالية، بل حدود عمل يقوم على الصوت والتقدير.', 2000); nav(s, P.today); }
  {
    const s = head(P.outings, 'الخروج دون تدخل', 'خروجات تنتهي دون تدخل: جهد أعوان ووسائل يُستنزف، وأكثر من ثلثها ليلا.'), red = K.tone('red');
    A(K.text(s, num(OUT), {x: 6.4, y: 1.75, w: 6.43, h: 1.35, fontSize: 84, fontFace: MONO, bold: true, color: red, rtlMode: false, lang: 'en-US', align: 'right'}), 'zoom', 200, 800);
    A(K.text(s, 'خروج دون تدخل بين 2022 و2025', {x: 6.4, y: 3.1, w: 6.43, h: 0.45, fontSize: 19, fontFace: DISPM, color: C.ink}), 'fade', 600, 600);
    K.figure(s, 10.83, 3.8, 2.0, `${pct(OUT, OPS, 1)}%`, 'من كل العمليات', 800, red, 24);
    K.figure(s, 8.62, 3.8, 2.0, `${pct(NIGHT, OUT)}%`, 'منها ليلا', 900, red, 24);
    K.figure(s, 6.4, 3.8, 2.0, `≈ ${num(OUT / DAYS)}`, 'كل يوم', 1000, red, 24);
    A(K.panel(s, 0.5, 1.85, 5.6, 4.2, {fill: {color: C.root}, line: {color: C.gold, width: 1.5}}), 'fade', 400, 500);
    A(K.text(s, 'ما يعكسه هذا المعدل', {x: 0.8, y: 2.0, w: 5.0, h: 0.4, fontSize: 15, bold: true, color: C.gold}), 'fade', 500, 400);
    A(K.text(s, 'غياب وسائل التحري ونقل الخبر قبل تسخير الوسائل، وخاصة بالليل.', {x: 0.8, y: 2.45, w: 5.0, h: 1.0, fontSize: 17, bold: true, color: onRoot, valign: 'top'}), 'fade', 600, 500);
    A(K.text(s, 'لذلك جعلت المنظومة «التثبت قبل التسخير» مرحلة صريحة: الصورة والبث من المبلّغ، والموقع الدقيق، وتجميع المكرر، ومصداقية المبلّغ، وتسجيل «بدون تدخل» بسببه حتى يُقاس.',
      {x: 0.8, y: 3.6, w: 5.0, h: 2.3, fontSize: 13, color: night ? C.mute : 'DCE3F1', valign: 'top'}), 'fade', 800, 500);
    A(K.text(s, 'المصدر: أرقام الديوان الوطني للحماية المدنية، 2022 إلى 2025.', {x: 6.4, y: 6.2, w: 6.43, h: 0.3, fontSize: 10, color: C.mute}), 'fade', 1300, 400);
    nav(s, P.outings);
  }
  {
    const s = head(P.islands, 'عزلة المعلومة بين الإدارات السبع', 'سلطة واحدة، والحوادث والمباني والموارد نفسها، لكن كل إدارة تحفظ معطياتها في سجلاتها.');
    const w = (12.33 - 0.15 * 6) / 7;
    DIRS.forEach(([n, d, tone], k) => {
      const x = 12.83 - (k + 1) * w - k * 0.15, col = K.tone(tone), dl = 250 + k * 120;
      A(K.panel(s, x, 1.85, w, 1.6, {line: {color: col, width: 1.5}}), 'zoom', dl, 400);
      A(K.text(s, n, {x: x + 0.08, y: 1.95, w: w - 0.16, h: 0.65, align: 'center', fontSize: 13, bold: true, color: col, fit: 'shrink'}), 'fade', dl + 60, 400);
      A(K.text(s, d, {x: x + 0.08, y: 2.6, w: w - 0.16, h: 0.75, align: 'center', fontSize: 10.5, color: C.mute, valign: 'top'}), 'fade', dl + 100, 400);
    });
    A(K.text(s, 'لا تبادل آلي: المعلومة تمر بالهاتف أو بالمراسلات', {x: 0.5, y: 3.55, w: 12.33, h: 0.4, fontSize: 13, bold: true, color: K.tone('red'), align: 'center'}), 'fade', 1200, 400);
    A(K.text(s, 'نتائج العزلة', {x: 0.5, y: 4.05, w: 12.33, h: 0.36, fontSize: 14, bold: true, color: C.gold}), 'fade', 1300, 400);
    ISOLATION.forEach((t, k) => {
      const c = k % 3, r = Math.floor(k / 3), w2 = (12.33 - 0.2 * 2) / 3, x = 12.83 - (c + 1) * w2 - c * 0.2, y = 4.5 + r * 0.8, dl = 1400 + k * 110;
      A(K.panel(s, x, y, w2, 0.66), 'fade', dl, 400);
      A(K.text(s, [{text: ind(k + 1) + '  ', options: {color: K.tone('red'), fontFace: DISP}}, {text: t, options: {}}], {x: x + 0.2, y, w: w2 - 0.4, h: 0.66, fontSize: 13.5, bold: true, color: C.ink}), 'fade', dl, 400);
    });
    nav(s, P.islands);
  }
  {
    const s = head(P.caps, 'من الفجوة إلى القدرات المستهدفة', 'الفجوة ليست غياب تطبيق، بل الفرق بين قدرات المعلومة الحالية وما يتطلبه القرار.');
    const red = K.tone('red'), green = K.tone('green'), top = 1.8, rh = 0.56, wl = 2.9, wm = 3.6, wr = 5.23;
    [['القدرة', 12.83 - wl, wl, C.gold], ['الوضع الحالي', 12.83 - wl - 0.1 - wm, wm, red], ['الوضع المستهدف', 0.5, wr, green]].forEach(([t, x, w, c]) =>
      A(K.text(s, t, {x: x + 0.15, y: top, w: w - 0.3, h: 0.36, fontSize: 13, bold: true, color: c}), 'fade', 200, 400));
    CAPS.forEach(([a, b, c], j) => {
      const y = top + 0.45 + j * rh, dl = 300 + j * 140;
      A(K.panel(s, 0.5, y, 12.33, rh - 0.08), 'fade', dl, 400);
      A(K.text(s, a, {x: 12.83 - wl + 0.15, y, w: wl - 0.3, h: rh - 0.08, fontSize: 12.5, bold: true, color: C.ink}), 'fade', dl, 400);
      A(K.text(s, b, {x: 12.83 - wl - wm + 0.05, y, w: wm - 0.2, h: rh - 0.08, fontSize: 12, color: C.mute}), 'fade', dl + 60, 400);
      A(K.shape(s, pres.shapes.LEFT_ARROW, {x: 0.5 + wr + 0.05, y: y + rh / 2 - 0.15, w: 0.4, h: 0.22, fill: {color: C.gold}}), 'wipe', dl + 100, 300, 'l');
      A(K.text(s, c, {x: 0.65, y, w: wr - 0.3, h: rh - 0.08, fontSize: 12.5, bold: true, color: green}), 'fade', dl + 140, 400);
    });
    nav(s, P.caps);
  }
  {
    const s = head(P.swot, 'تحليل SWOT', 'القوة والضعف داخليان، والفرص والتهديدات خارجية.');
    SWOT.forEach(([t, tone, items], k) => {
      const c = k % 2, r = Math.floor(k / 2), w = 6.05, x = 12.83 - (c + 1) * w - c * 0.23, y = 1.8 + r * 2.2, col = K.tone(tone), dl = 300 + k * 250;
      A(K.panel(s, x, y, w, 2.05, {line: {color: col, width: 1.5}}), 'fade', dl, 400);
      A(K.text(s, t, {x: x + 0.25, y: y + 0.08, w: w - 0.5, h: 0.42, fontSize: 16, fontFace: DISPM, color: col}), 'fade', dl + 60, 400);
      K.list(s, items, x + 0.25, y + 0.55, w - 0.5, 0.36, col, dl + 120, 12);
    });
    band(s, 'القوة الأساسية: الربط بين الإدارات السبع. والضعف الأساسي: نماذج وتوقيع لم يُكيَّفا بعد مع السياق التونسي.', 1600);
    nav(s, P.swot);
  }

  // ======================================================== 4. the solution
  divider(3);
  {
    const s = head(P.layer, 'رافد وسند للمنظومة الحالية', 'ء-حماية لا تعوّض المنظومة الحالية، بل تدعمها بطبقات ذكية تنقل القاعة من التسجيل إلى القرار.');
    const cols = [['المنظومة الحالية', 'تبقى أساس العمل', 'navy', ['تسجيل البلاغات', 'متابعة الأحداث', 'خبرة الأعوان وإجراءات القاعة']],
      ['سجل مشترك وطبقات ذكية', 'تُضاف إليها', 'green', ['الإدارات السبع تتغذّى من سجل واحد', 'الموقع والصورة والبث مع البلاغ', 'ربط الفرق والمؤسسات والمتطوعين', 'ذكاء محلي يقترح ويعلّل']],
      [K.LTR ? K.tr('القرار') : 'أخذ القرار', 'ما يتغيّر', 'purple', ['صورة واحدة محيّنة للحدث', 'مؤشرات حية لكل ولاية وللوطن', 'وسائل بقدر الحاجة', 'ذاكرة للدروس والقرارات']]];
    const w = 3.75, g = 0.54, y = 1.85, h = 3.9;
    cols.forEach(([t, sub, tone, items], k) => {
      const x = 12.83 - (k + 1) * w - k * g, col = K.tone(tone), dl = 300 + k * 450;
      A(K.panel(s, x, y, w, h, {line: {color: col, width: k === 1 ? 2.25 : 1.5}}), 'fade', dl, 500);
      A(K.shape(s, pres.shapes.RECTANGLE, {x, y, w, h: 0.08, fill: {color: col}}), 'wipe', dl, 500, 'l');
      A(K.text(s, t, {x: x + 0.25, y: y + 0.25, w: w - 0.5, h: 0.5, fontSize: 19, fontFace: DISPM, color: col, fit: 'shrink'}), 'fade', dl + 80, 400);
      A(K.text(s, sub, {x: x + 0.25, y: y + 0.75, w: w - 0.5, h: 0.32, fontSize: 12, bold: true, color: C.mute}), 'fade', dl + 120, 400);
      K.list(s, items, x + 0.25, y + 1.3, w - 0.5, 0.6, col, dl + 200, 13.5);
      if (k < cols.length - 1) A(K.shape(s, pres.shapes.LEFT_ARROW, {x: x - g + 0.08, y: y + h / 2 - 0.17, w: g - 0.16, h: 0.34, fill: {color: C.gold}}), 'wipe', dl + 350, 300, 'l');
    });
    band(s, 'تطبيق للمواطن، وتطبيق للتدخل الميداني، ولوحة قيادة، وبوابة للمؤسسات، حول سجل مشترك تحكمه الصلاحيات والنطاق الترابي.', 1900);
    nav(s, P.layer);
  }
  {
    const s = head(P.archi, 'البنية المعمارية', 'خمس طبقات مفتوحة المصدر، قابلة للاستضافة في مركز بيانات تونسي: لا يخرج أي معطى خارج خوادم الديوان.');
    LAYERS.forEach(([t, b, tone], k) => {
      const y = 1.8 + k * 0.86, col = K.tone(tone), dl = 300 + k * 200;
      A(K.panel(s, 3.6, y, 9.23, 0.74, {line: {color: col, width: 1.25}}), 'wipe', dl, 500, 'l');
      A(K.shape(s, pres.shapes.RECTANGLE, {x: 12.83 - 2.3, y, w: 2.3, h: 0.74, fill: {color: col}}), 'wipe', dl, 500, 'l');
      A(K.text(s, t, {x: 12.83 - 2.3, y, w: 2.3, h: 0.74, align: 'center', fontSize: 14, bold: true, color: C.onTone}), 'fade', dl + 80, 400);
      A(K.text(s, b, {x: 3.8, y, w: 6.6, h: 0.74, fontSize: 12, color: C.ink, rtlMode: true}), 'fade', dl + 120, 400);
    });
    [['1151', 'مسارا في الواجهة البرمجية'], ['227', 'جدولا في 35 مخططا'], ['360', 'متطلبا وظيفيا، 98.9٪ منجزة']].forEach(([v, l], k) =>
      K.figure(s, 0.5, 1.8 + k * 1.45, 2.8, v, l, 1400 + k * 150, C.gold, 28));
    nav(s, P.archi);
  }
  { const s = journey(P.flow, 'تدفق المعطيات: من البلاغ إلى القرار', 'سبع خطوات، تُسجَّل كل واحدة منها بتوقيتها في «حياة البلاغ».', FLOW, 'green', '✓');
    band(s, 'كل اقتراح آلي يصادق عليه إنسان، والتدخل المغلق يعود إلى الوقاية.', 2000); nav(s, P.flow); }
  {
    const s = head(P.gains, 'ما أُنجز لكل إدارة', 'الإدارات السبع تتغذّى من سجل واحد: ما تكتبه إدارة تراه الأخرى حسب صلاحياتها.');
    GAINS.forEach(([t, b, tone], k) => {
      const c = k % 4, r = Math.floor(k / 4), w = (12.33 - 0.18 * 3) / 4, x = 12.83 - (c + 1) * w - c * 0.18, y = 1.85 + r * 2.15;
      card(s, x, y, w, 1.95, K.tone(tone), t, b, 300 + k * 130, 12);
    });
    const x = 0.5, w = (12.33 - 0.18 * 3) / 4;
    A(K.panel(s, x, 4.0, w, 1.95, {fill: {color: C.root}, line: {color: C.gold, width: 1.5}}), 'fade', 1300, 500);
    A(K.text(s, 'المؤسسة التي تعاينها الوقاية تظهر للقاعة عند حريق فيها، والتقرير يحيّن شهادتها.', {x: x + 0.22, y: 4.1, w: w - 0.44, h: 1.75, fontSize: 13, bold: true, color: onRoot, valign: 'middle'}), 'fade', 1400, 500);
    nav(s, P.gains);
  }

  // the system in pictures: each screenshot in a frame with its caption, laid right to left at one height
  SHOTS.forEach((d, k) => {
    const n = P.shots[k], s = head(n, d.title, d.lead), top = 1.95, H = 3.75, gap = 0.28;
    const ws = d.items.map(([, r]) => H * r), total = ws.reduce((a, b) => a + b, 0) + gap * (ws.length - 1);
    const scale = Math.min(1, 12.33 / total), h = H * scale;
    let x = 0.5 + 12.33 - (12.33 - total * scale) / 2;
    d.items.forEach(([name, r, cap], i) => {
      const w = h * r, dl = 250 + i * 220, y = top + (H - h) / 2; x -= w;
      A(K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x: x - 0.06, y: y - 0.06, w: w + 0.12, h: h + 0.12, rectRadius: 0.08, fill: {color: C.white}, line: {color: C.edge, width: 1}}), 'fade', dl, 500);
      A(K.image(s, {path: SHOT(name), x, y, w, h, altText: cap}), 'fade', dl, 500);
      A(K.text(s, cap, {x: x - 0.2, y: y + h + 0.14, w: w + 0.4, h: 0.4, fontSize: 11.5, bold: true, color: C.mute, align: 'center', fit: 'shrink'}), 'fade', dl + 100, 500);
      x -= gap * scale;
    });
    band(s, d.band, 250 + d.items.length * 220 + 300); nav(s, n);
  });

  drawGf(K, GF, {crumb: crumbOf(GF.why), back: P.agenda, after: P.values, compact: true});

  {
    const s = head(P.values, 'القيمة المضافة لكل متدخّل', 'لكل متدخّل ما يتغيّر في عمله.');
    VALUES.forEach(([t, b, tone], k) => {
      const c = k % 4, r = Math.floor(k / 4), w = (12.33 - 0.18 * 3) / 4, x = 12.83 - (c + 1) * w - c * 0.18, y = 1.85 + r * 2.15;
      card(s, x, y, w, 1.95, K.tone(tone), t, b, 300 + k * 120, 14);
    });
    band(s, 'من تسجيل روتيني للأحداث إلى منظومة تساعد على أخذ القرار.', 1600);
    nav(s, P.values);
  }
  {
    const s = head(P.trust, 'ذكاء يساعد ولا يقرّر، ومعطى محمي', 'الثقة شرط النجاح: للعون وللمواطن وللسلطة المختصة.');
    TRUST.forEach(([t, b], k) => {
      const c = k % 3, r = Math.floor(k / 3), w = (12.33 - 0.24 * 2) / 3, x = 12.83 - (c + 1) * w - c * 0.24, y = 1.85 + r * 2.2;
      card(s, x, y, w, 2.0, K.tone(['purple', 'teal', 'sky', 'pink', 'navy', 'amber'][k]), t, b, 300 + k * 140, 13);
    });
    nav(s, P.trust);
  }

  // ======================================================== 5. the evaluation
  divider(4);
  {
    const s = head(P.perf, 'ما قيس', 'نتائج بيئة الاختبار، وكلها أفضل من الأهداف المحددة في المتطلبات غير الوظيفية.');
    PERF.forEach(([v, l, n], k) => {
      const c = k % 3, r = Math.floor(k / 3), w = (12.33 - 0.24 * 2) / 3, x = 12.83 - (c + 1) * w - c * 0.24, y = 1.85 + r * 2.2, dl = 300 + k * 150;
      A(K.panel(s, x, y, w, 2.0), 'fade', dl, 400);
      A(K.text(s, v, {x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.85, fontSize: 36, fontFace: MONO, bold: true, color: C.gold, align: 'right', ...(/[؀-ۿ]/.test(v) ? {} : {rtlMode: false, lang: 'en-US'})}), 'zoom', dl + 80, 500);
      A(K.text(s, l, {x: x + 0.25, y: y + 1.05, w: w - 0.5, h: 0.4, fontSize: 15, bold: true, color: C.ink}), 'fade', dl + 120, 400);
      A(K.text(s, n, {x: x + 0.25, y: y + 1.45, w: w - 0.5, h: 0.4, fontSize: 12, color: C.mute}), 'fade', dl + 160, 400);
    });
    band(s, 'نحو 3600 اختبار آلي و27 فحصا على كل تعديل: لا يُدمج تغيير يكسر اختبارا أو قاعدة أمن.', 1500);
    nav(s, P.perf);
  }
  {
    const s = head(P.hyps, 'الفرضيات السبع', 'المشروع أثبت الإمكان التقني لكل الفرضيات، والإثبات الفعلي يمر بالتجربة الميدانية.');
    HYPS.forEach(([id, t, st], k) => {
      const y = 1.8 + k * 0.62, dl = 300 + k * 150, [lab, tone] = STATUS[st], col = K.tone(tone);
      A(K.panel(s, 0.5, y, 12.33, 0.52), 'fade', dl, 400);
      A(K.text(s, id, {x: 12.0, y, w: 0.7, h: 0.52, align: 'center', fontSize: 15, fontFace: DISP, color: C.gold}), 'fade', dl, 400);
      A(K.text(s, t, {x: 4.3, y, w: 7.6, h: 0.52, fontSize: 13.5, bold: true, color: C.ink}), 'fade', dl + 60, 400);
      A(K.shape(s, pres.shapes.ROUNDED_RECTANGLE, {x: 0.7, y: y + 0.09, w: 3.4, h: 0.34, rectRadius: 0.17, fill: {color: col, transparency: 82}, line: {color: col, width: 1}}), 'fade', dl + 100, 400);
      A(K.text(s, lab, {x: 0.7, y: y + 0.09, w: 3.4, h: 0.34, align: 'center', fontSize: 11, bold: true, color: col}), 'fade', dl + 100, 400);
    });
    band(s, 'وهذا ما يسمح به منهج علم التصميم: بناء الأداة ثم تقييمها في سياقها.', 1700);
    nav(s, P.hyps);
  }
  {
    const s = head(P.rollout, 'خطة التعميم الوطني', 'أربع مراحل تبدأ بالتراخيص والتدقيق، ثم التجربة في ولاية واحدة قبل التعميم.');
    const w = (12.33 - 0.24 * 3) / 4;
    A(K.shape(s, pres.shapes.LINE, {x: 0.5 + w / 2, y: 2.05, w: 12.33 - w, h: 0, line: {color: C.gold, width: 2}}), 'wipe', 200, 1200, 'l');
    ROLLOUT.forEach(([h, d, b], k) => {
      const x = 12.83 - (k + 1) * w - k * 0.24, dl = 300 + k * 300, col = K.tone(['navy', 'orange', 'purple', 'green'][k]);
      A(K.shape(s, pres.shapes.OVAL, {x: x + w / 2 - 0.2, y: 1.85, w: 0.4, h: 0.4, fill: {color: C.gold}, line: {color: C.bg, width: 3}}), 'zoom', dl, 400);
      A(K.panel(s, x, 2.45, w, 2.6, {line: {color: col, width: 1.5}}), 'fade', dl + 100, 400);
      A(K.text(s, `${ind(k + 1)}  ${h}`, {x: x + 0.25, y: 2.55, w: w - 0.5, h: 0.5, fontSize: 19, fontFace: DISPM, color: col}), 'fade', dl + 150, 400);
      A(K.text(s, d, {x: x + 0.25, y: 3.05, w: w - 0.5, h: 0.34, fontSize: 12.5, bold: true, color: C.gold}), 'fade', dl + 180, 400);
      A(K.text(s, b, {x: x + 0.25, y: 3.45, w: w - 0.5, h: 1.5, fontSize: 12, color: C.ink, valign: 'top'}), 'fade', dl + 220, 400);
    });
    A(K.panel(s, 0.5, 5.3, 12.33, 0.85, {fill: {color: C.root}, line: {color: C.gold, width: 1.5}}), 'fade', 1600, 500);
    A(K.text(s, '13 مقترحا، أولها قبل التجربة: تدقيق الوكالة الوطنية للأمن السيبراني واختبار اختراق مستقل، وترخيص هيئة حماية المعطيات الشخصية.',
      {x: 0.8, y: 5.3, w: 11.73, h: 0.85, fontSize: 14, bold: true, align: 'center', color: onRoot}), 'fade', 1700, 500);
    nav(s, P.rollout);
  }
  {
    const s = head(P.limits, 'حدود العمل', 'التقييم الأمين يبدأ بما لم يُثبت بعد.');
    LIMITS.forEach((t, k) => {
      const c = k % 2, r = Math.floor(k / 2), w = 6.05, x = 12.83 - (c + 1) * w - c * 0.23, y = 1.85 + r * 1.2, dl = 300 + k * 150;
      A(K.panel(s, x, y, w, 1.0), 'fade', dl, 400);
      A(K.text(s, ind(k + 1), {x: x + w - 0.75, y, w: 0.6, h: 1.0, align: 'center', fontSize: 28, fontFace: DISP, color: K.tone('amber')}), 'zoom', dl, 400);
      A(K.text(s, t, {x: x + 0.25, y, w: w - 1.1, h: 1.0, fontSize: 14, bold: true, color: C.ink}), 'fade', dl + 80, 400);
    });
    band(s, 'المنظومة وفّرت أدوات قياس أثرها، ويبقى تأكيده رهين التجربة الميدانية.', 1400);
    nav(s, P.limits);
  }
  {
    const s = head(P.end, 'من التبليغ إلى أخذ القرار', 'مخرجات المشروع، وآفاقه.');
    A(K.text(s, 'المخرجات', {x: 6.7, y: 1.8, w: 6.13, h: 0.4, fontSize: 15, bold: true, color: C.gold}), 'fade', 200, 400);
    K.list(s, OUTPUTS, 6.7, 2.3, 6.13, 0.62, C.gold, 300, 14);
    A(K.text(s, 'الآفاق', {x: 0.5, y: 1.8, w: 5.9, h: 0.4, fontSize: 15, bold: true, color: C.gold}), 'fade', 900, 400);
    HORIZONS.forEach(([h, items], k) => {
      const w = (5.9 - 0.2 * 2) / 3, x = 6.4 - (k + 1) * w - k * 0.2, col = K.tone(['navy', 'purple', 'green'][k]), dl = 1000 + k * 200;
      A(K.panel(s, x, 2.3, w, 3.05, {line: {color: col, width: 1.25}}), 'fade', dl, 400);
      A(K.text(s, h, {x: x + 0.15, y: 2.4, w: w - 0.3, h: 0.45, fontSize: 16, fontFace: DISPM, color: col}), 'fade', dl + 60, 400);
      items.forEach((t, j) => A(K.text(s, t, {x: x + 0.15, y: 2.95 + j * 0.78, w: w - 0.3, h: 0.72, fontSize: 11.5, color: C.ink, valign: 'top'}), 'fade', dl + 120 + j * 80, 400));
    });
    A(K.panel(s, 0.5, 5.75, 12.33, 0.85, {fill: {color: C.root}, line: {color: C.gold, width: 1.5}}), 'fade', 1700, 500);
    A(K.text(s, 'ء-حماية: رافد وسند للمنظومة الحالية، من تسجيل روتيني للأحداث إلى منظومة تساعد على أخذ القرار.', {x: 0.8, y: 5.75, w: 11.73, h: 0.85, fontSize: 15, bold: true, align: 'center', color: onRoot}), 'fade', 1800, 500);
    K.button(s, 'الفهرس', 0.5, 0.6, 1.0, P.agenda, true); K.button(s, 'الغلاف', 1.62, 0.6, 1.0, P.cover);
    K.counter(s, P.end); K.foot(s);
  }
  {
    const s = K.newSlide(P.thanks, BG('ring', mode));
    A(K.text(s, 'شكرا على حسن متابعتكم', {x: 0.5, y: 4.0, w: 12.33, h: 1.3, fontSize: 60, fontFace: DISP, bold: true, color: C.gold, align: 'center'}), 'zoom', 200, 900);
    A(K.shape(s, pres.shapes.LINE, {x: 4.67, y: 5.4, w: 4.0, h: 0, line: {color: C.gold, width: 2}}), 'wipe', 700, 600, 'l');
    A(K.text(s, 'ء-حماية · من التبليغ إلى أخذ القرار', {x: 0.5, y: 5.55, w: 12.33, h: 0.5, fontSize: 18, bold: true, color: C.ink, align: 'center'}), 'fade', 900, 600);
    A(K.text(s, 'الجمهورية التونسية · وزارة الداخلية · الديوان الوطني للحماية المدنية', {x: 0.5, y: 6.05, w: 12.33, h: 0.4, fontSize: 14, color: C.mute, align: 'center'}), 'fade', 1000, 600);
    K.button(s, 'الغلاف', 0.5, 0.6, 1.0, P.cover, true);
    K.counter(s, P.thanks);
  }
}

const T = '<p:fade/>';
await K.write(out, {cover: T, agenda: T, act: '<p:push dir="l"/>', big: T, problem: T, method: T, history: T, theory: T, journey: T, islands: T, caps: T, swot: T,
  layer: T, archi: T, gains: T, shots: T, gfwhy: T, gfshot: T, airisk: T, values: T, trust: T, perf: T, hyps: T, rollout: T, limits: T, end: T, thanks: T});
