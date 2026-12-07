/* e-Himaya web client: sign-in with the access code, the home screen of icons, the store, the generic list and form
   views of every system (like Odoo's), the mother panel and the accounts. No framework, no build step. */
(function () {
  'use strict';
  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const root = $('#root');
  let S = { session: null, apps: [], lang: document.documentElement.lang || 'ar' };

  // ------------------------------------------------------------------ words of the interface (ar / fr / en)
  const W = {
    ar: { welcome: 'مرحبا بك في منظومة ء-حماية', office: 'الديوان الوطني للحماية المدنية', signin: 'الدخول', email: 'البريد الإلكتروني', password: 'كلمة المرور',
      next: 'متابعة', code: 'رمز النفاذ', codeSent: 'أرسلنا رمزا من 6 أرقام إلى', confirm: 'تأكيد النفاذ', back: 'رجوع', store: 'متجر الأنظمة', home: 'الرئيسية',
      theme: 'الوضع الليلي أو النهاري', logout: 'خروج', install: 'تثبيت', remove: 'إزالة', update: 'تحديث', approve: 'موافقة المدير', rollback: 'الرجوع',
      installed: 'مثبت', fixed: 'جزء من المنصة', available: 'متاح', all: 'الكل', fullSuite: 'تثبيت المنظومة الشاملة', newRec: 'جديد', save: 'حفظ', discard: 'إلغاء',
      del: 'حذف', search: 'بحث…', none: 'لا توجد سجلات بعد', overview: 'نظرة عامة', records: 'سجل', cancel: 'إلغاء', yes: 'نعم، تابع', depends: 'يعتمد على',
      bridge: 'جسر', setup: 'إنشاء مدير النظام', setupSub: 'أول دخول: يُنشأ حساب مدير النظام، ثم تُثبَّت النواة واللوحتان الأم.', name: 'الاسم واللقب', phone: 'الهاتف',
      channel: 'تأكيد النفاذ عبر', byEmail: 'البريد الإلكتروني', byPhone: 'الهاتف (رسالة قصيرة)', create: 'إنشاء', notRevealed: 'المنصة قيد الإعداد',
      notRevealedSub: 'يكشف مدير النظام اللوحة الأم بعد تثبيت الأنظمة المختارة.', reveal: 'كشف اللوحة الأم', revealedOk: 'اللوحة الأم مكشوفة للمستعملين',
      adminBanner: 'اللوحة الأم لم تُكشف بعد: المستعملون لا يرون شيئا حتى تكشفها.', users: 'الحسابات', addUser: 'حساب جديد', apps: 'الأنظمة المسموحة',
      admin: 'مدير', history: 'السجل', version: 'الإصدار', saved: 'حُفظ', loading: 'جارٍ التحميل…', plan: 'سيُثبَّت بهذا الترتيب:', planBridges: 'وتلحق بها الجسور المناسبة تلقائيا.',
      removeQ: 'تُؤرشف جداول هذا النظام ولا تُحذف. هل تتابع؟', approveQ: 'تسجيل موافقتك على التحديث باسمك. لا يُجلب شيء قبلها.', rollbackQ: 'إرجاع الإصدار السابق. البيانات تبقى كما هي.', versions: 'الإصدارات', keptHere: 'محفوظة هنا للرجوع', inStore: 'في المتجر', current: 'المثبت', rollbackTo: 'الرجوع إلى الإصدار', forceL: 'أعرف أن ترحيلات البيانات عُبرت، وأتحمل الرجوع دون استرجاع نسخة القاعدة', purge: 'حذف النسخ القديمة', purgeQ: 'تُحذف النسخ القديمة المحفوظة للرجوع (يبقى أحدثها) ونسخ القاعدة الأقدم من 30 يوما. الإصدار المثبت لا يُمس.', none: 'لا شيء', removed: 'حُذف', dataQ: 'ماذا تفعل ببيانات هذا النظام؟', keepD: 'الإبقاء على البيانات والمحافظة عليها', keepDs: 'كل السجلات تبقى كما هي، وتُضاف الحقول الجديدة فقط.', delD: 'حذف البيانات والبدء من جديد', delDs: 'تُحذف كل سجلات النظام وتعود بياناته الأولية. تُؤخذ نسخة من القاعدة قبل الحذف، فيمكن استرجاعها.', records: 'سجل', linkedD: 'وسجلات أنظمة أخرى مرتبطة بها:', confirmDel: 'أؤكد حذف بيانات هذا النظام', mustConfirm: 'أكّد الحذف بالخانة أولا', 
      updated: 'تم التحديث، ونُسخت القاعدة قبله', listV: 'قائمة', mapV: 'خريطة وتحليل', country: 'كل الجمهورية', lv_governorate: 'الولاية', lv_delegation: 'المعتمدية', lv_sector: 'العمادة', total: 'المجموع', credit: 'Map data © OpenStreetMap contributors · Map Tunisia by Alaa Taieb (ODbL)', notes: 'ما الجديد', empty: '—' },
    fr: { welcome: 'Bienvenue sur e-Himaya', office: "Office national de la protection civile", signin: 'Connexion', email: 'E-mail', password: 'Mot de passe',
      next: 'Continuer', code: "Code d'accès", codeSent: 'Un code à 6 chiffres a été envoyé à', confirm: "Confirmer l'accès", back: 'Retour', store: 'Magasin des systèmes', home: 'Accueil',
      theme: 'Mode nuit ou jour', logout: 'Déconnexion', install: 'Installer', remove: 'Retirer', update: 'Mettre à jour', approve: "Accord de l'administrateur", rollback: 'Revenir',
      installed: 'Installé', fixed: 'Fait partie de la plateforme', available: 'Disponible', all: 'Tous', fullSuite: 'Installer la suite complète', newRec: 'Nouveau', save: 'Enregistrer', discard: 'Annuler',
      del: 'Supprimer', search: 'Rechercher…', none: 'Aucun enregistrement', overview: "Vue d'ensemble", records: 'enr.', cancel: 'Annuler', yes: 'Oui, continuer', depends: 'Dépend de',
      bridge: 'Pont', setup: "Créer l'administrateur", setupSub: "Premier accès : le compte de l'administrateur est créé, puis le noyau et les deux tableaux mères.", name: 'Nom et prénom', phone: 'Téléphone',
      channel: "Confirmer l'accès par", byEmail: 'E-mail', byPhone: 'Téléphone (SMS)', create: 'Créer', notRevealed: 'Plateforme en préparation',
      notRevealedSub: "L'administrateur révèle le tableau mère une fois les systèmes installés.", reveal: 'Révéler le tableau mère', revealedOk: 'Tableau mère révélé aux utilisateurs',
      adminBanner: "Le tableau mère n'est pas encore révélé : les utilisateurs ne voient rien.", users: 'Comptes', addUser: 'Nouveau compte', apps: 'Systèmes accordés',
      admin: 'Admin', history: 'Historique', version: 'Version', saved: 'Enregistré', loading: 'Chargement…', plan: 'Installation dans cet ordre :', planBridges: 'Les ponts utiles suivent automatiquement.',
      removeQ: 'Les tables de ce système sont archivées, jamais supprimées. Continuer ?', approveQ: 'Votre accord est enregistré à votre nom. Rien n’est téléchargé avant.', rollbackQ: 'Retour à la version précédente. Les données restent.', versions: 'Versions', keptHere: 'Gardées ici pour revenir', inStore: 'Dans la boutique', current: 'Installée', rollbackTo: 'Revenir à la version', forceL: 'Je sais que des migrations de données ont été franchies et je reviens sans restaurer la copie de la base', purge: 'Supprimer les anciennes copies', purgeQ: 'Les anciennes copies gardées pour revenir sont supprimées (la plus récente reste), ainsi que les copies de la base de plus de 30 jours. La version installée n’est pas touchée.', none: 'Aucune', removed: 'Supprimé', dataQ: 'Que faire des données de ce système ?', keepD: 'Garder et préserver les données', keepDs: 'Tous les enregistrements restent ; seuls les nouveaux champs sont ajoutés.', delD: 'Supprimer les données et repartir à zéro', delDs: 'Tous les enregistrements du système sont supprimés et ses données initiales reviennent. Une copie de la base est prise avant, restaurable.', records: 'enregistrements', linkedD: 'Et des enregistrements liés d’autres systèmes :', confirmDel: 'Je confirme la suppression des données de ce système', mustConfirm: 'Confirmez d’abord la suppression', 
      updated: 'Mis à jour, base copiée avant', listV: 'Liste', mapV: 'Carte et analyse', country: 'Tout le pays', lv_governorate: 'Gouvernorat', lv_delegation: 'Délégation', lv_sector: 'Secteur (imada)', total: 'Total', credit: 'Map data © OpenStreetMap contributors · Map Tunisia by Alaa Taieb (ODbL)', notes: 'Nouveautés', empty: '—' },
    en: { welcome: 'Welcome to e-Himaya', office: 'National Office of Civil Protection', signin: 'Sign in', email: 'E-mail', password: 'Password',
      next: 'Continue', code: 'Access code', codeSent: 'A 6-digit code was sent to', confirm: 'Confirm access', back: 'Back', store: 'Systems store', home: 'Home',
      theme: 'Night or day mode', logout: 'Sign out', install: 'Install', remove: 'Remove', update: 'Update', approve: 'Administrator approval', rollback: 'Roll back',
      installed: 'Installed', fixed: 'Part of the platform', available: 'Available', all: 'All', fullSuite: 'Install the full suite', newRec: 'New', save: 'Save', discard: 'Discard',
      del: 'Delete', search: 'Search…', none: 'No records yet', overview: 'Overview', records: 'records', cancel: 'Cancel', yes: 'Yes, continue', depends: 'Depends on',
      bridge: 'Bridge', setup: 'Create the administrator', setupSub: "First visit: the administrator's account is created, then the core and the two mother panels.", name: 'Full name', phone: 'Phone',
      channel: 'Confirm access by', byEmail: 'E-mail', byPhone: 'Phone (SMS)', create: 'Create', notRevealed: 'The platform is being prepared',
      notRevealedSub: 'The administrator reveals the mother panel once the chosen systems are installed.', reveal: 'Reveal the mother panel', revealedOk: 'Mother panel revealed to users',
      adminBanner: 'The mother panel is not revealed yet: users see nothing until you reveal it.', users: 'Accounts', addUser: 'New account', apps: 'Granted systems',
      admin: 'Admin', history: 'History', version: 'Version', saved: 'Saved', loading: 'Loading…', plan: 'Will be installed in this order:', planBridges: 'The matching bridges follow automatically.',
      removeQ: "This system's tables are archived, never dropped. Continue?", approveQ: 'Your approval is recorded with your name. Nothing is fetched before.', rollbackQ: 'Back to the previous version. The data stays.', versions: 'Versions', keptHere: 'Kept here for rollback', inStore: 'In the store', current: 'Installed', rollbackTo: 'Roll back to version', forceL: 'I know data migrations were crossed and roll back without restoring the database copy', purge: 'Delete old copies', purgeQ: 'Old copies kept for rollback are deleted (the newest stays), and database copies older than 30 days. The installed version is not touched.', none: 'None', removed: 'Removed', dataQ: 'What to do with the data of this system?', keepD: 'Keep and preserve the data', keepDs: 'Every record stays; only the new fields are added.', delD: 'Delete the data and start again', delDs: 'Every record of the system is deleted and its initial data comes back. A copy of the database is taken first, restorable.', records: 'records', linkedD: 'And linked records of other systems:', confirmDel: 'I confirm deleting the data of this system', mustConfirm: 'Confirm the deletion first', 
      updated: 'Updated, database copied first', listV: 'List', mapV: 'Map and analysis', country: 'Whole country', lv_governorate: 'Governorate', lv_delegation: 'Delegation', lv_sector: 'Sector (imada)', total: 'Total', credit: 'Map data © OpenStreetMap contributors · Map Tunisia by Alaa Taieb (ODbL)', notes: "What's new", empty: '—' },
  };
  Object.assign(W.ar, { board: 'لوحة', timeline: 'الخط الزمني', files: 'المرفقات', addNote: 'اكتب ملاحظة على السجل', send: 'إرسال', upload: 'إرفاق ملف',
    quarantined: 'محجوز: لم تؤكد بايتاته نوعه، لا يُفتح', note: 'ملاحظة (اختيارية)', room: 'غرفة العمليات', central: 'الغرفة المركزية', encrypted: 'مشفّر في القاعدة',
    outcome: 'نتيجة بطاقة النداء', means: 'الوسائل المقترحة', flags: 'علامات', instr: 'تعليمات تُقرأ على المتصل', yesA: 'نعم', noA: 'لا', unknownA: 'لا يعرف',
    created: 'أُنشئ السجل', late: 'متأخر', moveTo: 'نقل إلى', noCard: 'لا بطاقة معتمدة لهذا الصنف', listV2: 'قائمة', level: 'المستوى', settingsT: 'إعدادات النظام', jobs: 'المهام الدورية', runNow: 'تشغيل الآن', lastRun: 'آخر تشغيل' });
  Object.assign(W.fr, { board: 'Tableau', timeline: 'Historique', files: 'Pièces jointes', addNote: 'Écrire une note', send: 'Envoyer', upload: 'Joindre un fichier',
    quarantined: 'En quarantaine : type non confirmé', note: 'Note (facultative)', room: 'Salle des opérations', central: 'Salle centrale', encrypted: 'Chiffré en base',
    outcome: "Résultat de la fiche d'appel", means: 'Moyens suggérés', flags: 'Signaux', instr: "Consignes lues à l'appelant", yesA: 'Oui', noA: 'Non', unknownA: 'Ne sait pas',
    created: 'Créé', late: 'En retard', moveTo: 'Passer à', noCard: 'Aucune fiche approuvée', level: 'Niveau', settingsT: 'Paramètres du système', jobs: 'Tâches périodiques', runNow: 'Lancer', lastRun: 'Dernière exécution' });
  Object.assign(W.en, { board: 'Board', timeline: 'Timeline', files: 'Attachments', addNote: 'Write a note', send: 'Send', upload: 'Attach a file',
    quarantined: 'Quarantined: type not confirmed', note: 'Note (optional)', room: 'Operations room', central: 'Central room', encrypted: 'Encrypted at rest',
    outcome: 'Call card outcome', means: 'Suggested means', flags: 'Flags', instr: 'Instructions read to the caller', yesA: 'Yes', noA: 'No', unknownA: "Doesn't know",
    created: 'Created', late: 'Late', moveTo: 'Move to', noCard: 'No approved card', level: 'Level', settingsT: 'System settings', jobs: 'Periodic jobs', runNow: 'Run now', lastRun: 'Last run' });
  Object.assign(W.ar, { appCode: 'أدخل الرمز الظاهر الآن في تطبيق المصادقة على هاتفك', useRecovery: 'استعمال رمز احتياطي', recoveryCode: 'الرمز الاحتياطي (مثل ABCD-EF23)',
    sso: 'الدخول عبر', or: 'أو', enrollT: 'تفعيل تطبيق المصادقة', enrollSub: 'حسابك يتطلب رمزا من تطبيق على الهاتف (Google Authenticator أو Microsoft Authenticator أو FreeOTP). امسح الرمز بالتطبيق، ثم أدخل الرقم الذي يظهر فيه.',
    secretKey: 'أو اكتب هذا المفتاح في التطبيق', recoveryT: 'الرموز الاحتياطية', recoverySub: 'احفظها في مكان آمن خارج الهاتف: كل رمز يُستعمل مرة واحدة إن ضاع الهاتف. لن تظهر مرة أخرى.',
    savedThem: 'حفظتها، متابعة', security: 'الأمان والدخول', policy: 'سياسة الدخول', totpReq: 'تطبيق المصادقة إلزامي لـ', m_staff: 'المدير وحسابات الغرف', m_all: 'كل الحسابات',
    m_admins: 'المدير وحده', m_off: 'لا أحد', maxFail: 'المحاولات الخاطئة قبل الإيقاف', lockMin: 'مدة الإيقاف (دقيقة)', idp: 'مزوّد الهوية الخارجي (OIDC)', idpOn: 'تفعيل الدخول عبر مزوّد الهوية',
    idpIssuer: 'عنوان المزوّد (issuer)', idpClient: 'معرّف المنظومة لدى المزوّد', idpLabel: 'اسمه على شاشة الدخول', idpSecret: 'السر على الخادم (EH_OIDC_CLIENT_SECRET)', idpRedirect: 'عنوان العودة',
    idpNote: 'عند التفعيل يدخل كل الحسابات عبر المزوّد، ويبقى للمدير الدخول بكلمة المرور والتطبيق إن تعطل المزوّد.', present: 'موجود', absent: 'غير موجود',
    sf: 'المصادقة', sf_app: 'التطبيق', sf_none: 'لم يُفعَّل', sf_pending: 'قيد التفعيل', required: 'إلزامي', locked: 'موقوف', unlock: 'فتح', reset2: 'إعادة تهيئة التطبيق', recLeft: 'رموز احتياطية',
    sf_key: 'مفتاح أمان', keys: 'مفاتيح الأمان', keysSub: 'مفتاح مادي (USB أو NFC) أو بصمة الجهاز: لا يقبل إلا عنوان المنظومة الحقيقي، فلا تخدعه صفحة مزيفة، ولا يُنسخ رمزه. سجّل مفتاحين: واحد للاستعمال وواحد احتياطي في مكان آمن.',
    useKey: 'استعمل مفتاح الأمان', keyPrompt: 'أدخل مفتاح الأمان في الجهاز أو قرّبه، ثم المسه حين يومض', keyAdd: 'تسجيل مفتاح', keyName: 'اسم المفتاح (مثل: مفتاح المكتب)', keyRemoveQ: 'لن يفتح هذا المفتاح الحساب بعد الآن.',
    keyOther: 'أو أدخل رمز التطبيق أو رمزا احتياطيا', keyInstead: 'أو سجّل مفتاح أمان بدل التطبيق', noKeySupport: 'هذا المتصفح لا يدعم مفاتيح الأمان', keyCancelled: 'أُلغي طلب المفتاح أو انتهت مهلته', lastUsed: 'آخر استعمال', keyWhen: 'تاريخ التسجيل',
    mobT: 'تطبيق الهاتف', mobSub: 'المنصة نفسها على شاشة الهاتف الرئيسية: الحساب والرمز ومفتاح الأمان والأنظمة والنطاق نفسها، وكل تحديث يصله فورا. لا تطبيق ثانيا ينشر ولا نسخة ثانية.', mobScan: 'امسح الرمز بكاميرا الهاتف أو افتح العنوان', mobAndroid: 'أندرويد (Chrome أو Edge): القائمة ⋮ ثم «تثبيت التطبيق»', mobIos: 'آيفون (Safari): زر المشاركة ثم «إضافة إلى الشاشة الرئيسية»', mobSign: 'ثم الدخول كالعادة: كلمة المرور ثم الرمز أو مفتاح الأمان', mobKeptT: 'ما يحفظه الهاتف دون شبكة', mobKept: 'آخر نسخة قُرئت من هذه السجلات فقط، للقراءة، مدة {h} ساعة على الأكثر؛ تُمسح عند الخروج وعند كل دخول. لا تغيير دون شبكة.', mobHttp: 'العنوان ليس https: الهاتف لا يثبّت التطبيق ولا يقبل مفاتيح الأمان إلا عبر https (ضع EH_PUBLIC_URL)', mobInstall: 'تثبيت على هذا الجهاز', mobVer: 'الإصدار', offline: 'دون شبكة: نسخة محفوظة من', noNet: 'لا شبكة: يحتاج هذا التغيير إلى الاتصال بالمنصة',
    evT: 'طابور الأحداث', evSub: 'كل حدث يُكتب مع التغيير نفسه، ويُسلَّم بعده بثوان إلى الأنظمة المشتركة فيه. المشترك الذي يتعطل لا يمسّ التغيير ولا غيره: يُعاد بعد 30 ثانية ثم دقيقة ثم 2 و4 و8، ثم يُعزل هنا لتعيد إرساله.',
    evSubs: 'الاشتراكات', evTopic: 'الموضوع', evFn: 'الدالة', evFailing: 'تسليمات متعثرة', evLatest: 'آخر الأحداث', evRetry: 'إعادة الإرسال', evNow: 'تسليم الآن', evAttempts: 'المحاولات', evError: 'الخطأ',
    ev_pending: 'في الانتظار', ev_done: 'سُلّم', ev_failed: 'متعثر', evRecord: 'السجل', evSys: 'النظام', brT: 'الجسر مع المنظومة المندمجة', brSub: 'الربط الآلي OS20-1 من جهة الجهة: رسائل موقّعة HMAC-SHA256 عبر TLS المتبادل، بمفتاح يُضبط في بيئة الخادم وحدها. ما ترسله الجهة ينتظر مع التغيير ويُعاد عند انقطاع الشبكة، وما ترفضه المنظومة المندمجة يبقى هنا بسببه.', brOn: 'مفعّل', brOff: 'معطّل: اضبط EH_BRIDGE_URL وEH_BRIDGE_KEY_ID وEH_BRIDGE_SECRET', brUrl: 'العنوان', brKey: 'معرّف المفتاح', brCert: 'شهادة العميل', brHandlers: 'من يجيب كل حدث', brDir_in: 'وارد', brDir_out: 'صادر', brEvent: 'الحدث', br_pending: 'ينتظر', br_sent: 'أُرسل', br_received: 'استُقبل', br_refused: 'رُفض', br_failed: 'متعثر', brDir: 'الاتجاه', yesW: 'نعم', noW: 'لا', band_critical: 'حرج', band_high: 'عالٍ', band_normal: 'عادي', band_low: 'منخفض',
    reset2Q: 'يعود الحساب إلى الرمز بالبريد أو الرسائل، ثم يُفعّل تطبيقا جديدا إن كان إلزاميا. تُحذف مفاتيح أمانه وتُغلق جلساته.', logins: 'سجل الدخول', step: 'المرحلة', result: 'النتيجة', ip: 'العنوان', method: 'الطريقة' });
  Object.assign(W.fr, { appCode: "Saisissez le code affiché par l'application d'authentification", useRecovery: 'Utiliser un code de secours', recoveryCode: 'Code de secours (ex. ABCD-EF23)',
    sso: 'Se connecter via', or: 'ou', enrollT: "Activer l'application d'authentification", enrollSub: "Votre compte exige un code d'une application sur le téléphone (Google Authenticator, Microsoft Authenticator, FreeOTP). Scannez le code, puis saisissez le nombre affiché.",
    secretKey: "Ou saisissez cette clé dans l'application", recoveryT: 'Codes de secours', recoverySub: "Gardez-les en lieu sûr, hors du téléphone : chacun sert une fois si le téléphone est perdu. Ils ne s'afficheront plus.",
    savedThem: "C'est noté, continuer", security: 'Sécurité et connexion', policy: 'Politique de connexion', totpReq: "Application d'authentification obligatoire pour", m_staff: 'Administrateurs et salles', m_all: 'Tous les comptes',
    m_admins: 'Administrateurs seulement', m_off: 'Personne', maxFail: 'Essais erronés avant blocage', lockMin: 'Durée du blocage (min)', idp: "Fournisseur d'identité (OIDC)", idpOn: 'Activer la connexion via le fournisseur',
    idpIssuer: 'Adresse (issuer)', idpClient: 'Identifiant client', idpLabel: "Nom sur l'écran de connexion", idpSecret: 'Secret sur le serveur (EH_OIDC_CLIENT_SECRET)', idpRedirect: 'Adresse de retour',
    idpNote: "Une fois activé, tous les comptes passent par le fournisseur ; l'administrateur garde son mot de passe et l'application en cas de panne.", present: 'présent', absent: 'absent',
    sf: 'Authentification', sf_app: 'Application', sf_none: 'Non activée', sf_pending: 'En cours', required: 'Obligatoire', locked: 'Bloqué', unlock: 'Débloquer', reset2: "Réinitialiser l'application", recLeft: 'Codes de secours',
    sf_key: 'Clé de sécurité', keys: 'Clés de sécurité', keysSub: "Clé physique (USB ou NFC) ou empreinte de l'appareil : elle ne répond qu'à la vraie adresse de la plateforme, aucune fausse page ne la trompe et son code ne se copie pas. Enregistrez-en deux : une en usage, une de secours en lieu sûr.",
    useKey: 'Utiliser la clé de sécurité', keyPrompt: "Insérez ou approchez la clé de sécurité, puis touchez-la quand elle clignote", keyAdd: 'Enregistrer une clé', keyName: 'Nom de la clé (ex. clé du bureau)', keyRemoveQ: "Cette clé n'ouvrira plus le compte.",
    keyOther: "Ou saisir le code de l'application ou un code de secours", keyInstead: "Ou enregistrer une clé de sécurité à la place de l'application", noKeySupport: 'Ce navigateur ne prend pas en charge les clés de sécurité', keyCancelled: 'Demande de clé annulée ou expirée', lastUsed: 'Dernière utilisation', keyWhen: 'Enregistrée le',
    mobT: 'Application mobile', mobSub: "La plateforme elle-même sur l'écran d'accueil du téléphone : le même compte, le même code ou la même clé de sécurité, les mêmes systèmes et la même portée ; chaque mise à jour l'atteint aussitôt. Aucune seconde application à publier, aucune seconde copie.", mobScan: "Scannez le code avec l'appareil photo ou ouvrez l'adresse", mobAndroid: "Android (Chrome ou Edge) : menu ⋮ puis « Installer l'application »", mobIos: "iPhone (Safari) : bouton Partager puis « Sur l'écran d'accueil »", mobSign: 'Puis connexion habituelle : mot de passe puis code ou clé de sécurité', mobKeptT: 'Ce que le téléphone garde sans réseau', mobKept: 'Seulement la dernière copie lue de ces enregistrements, en lecture, {h} heures au plus ; effacée à la déconnexion et à chaque connexion. Aucune modification sans réseau.', mobHttp: "L'adresse n'est pas en https : le téléphone n'installe l'application et n'accepte les clés de sécurité qu'en https (réglez EH_PUBLIC_URL)", mobInstall: 'Installer sur cet appareil', mobVer: 'Version', offline: 'Hors réseau : copie gardée du', noNet: 'Pas de réseau : cette modification a besoin de la plateforme',
    evT: "File d'événements", evSub: "Chaque événement s'écrit avec le changement même et se livre quelques secondes après aux systèmes abonnés. Un abonné en panne ne touche ni le changement ni les autres : il est réessayé après 30 s, puis 1, 2, 4 et 8 min, puis mis de côté ici pour que vous le renvoyiez.",
    evSubs: 'Abonnements', evTopic: 'Sujet', evFn: 'Fonction', evFailing: 'Livraisons en échec', evLatest: 'Derniers événements', evRetry: 'Renvoyer', evNow: 'Livrer maintenant', evAttempts: 'Essais', evError: 'Erreur',
    ev_pending: 'En attente', ev_done: 'Livré', ev_failed: 'En échec', evRecord: 'Fiche', evSys: 'Système', brT: 'Pont avec la plateforme intégrée', brSub: 'La liaison automatique OS20-1 côté organisme : messages signés HMAC-SHA256 sur TLS mutuel, avec une clé fixée dans l’environnement du serveur seulement. Ce que l’organisme envoie attend avec le changement et est renvoyé si le réseau coupe ; ce que la plateforme intégrée refuse reste ici avec son motif.', brOn: 'Actif', brOff: 'Inactif : réglez EH_BRIDGE_URL, EH_BRIDGE_KEY_ID et EH_BRIDGE_SECRET', brUrl: 'Adresse', brKey: 'Identifiant de clé', brCert: 'Certificat client', brHandlers: 'Qui répond à chaque événement', brDir_in: 'Entrant', brDir_out: 'Sortant', brEvent: 'Événement', br_pending: 'En attente', br_sent: 'Envoyé', br_received: 'Reçu', br_refused: 'Refusé', br_failed: 'En échec', brDir: 'Sens', yesW: 'Oui', noW: 'Non', band_critical: 'Critique', band_high: 'Élevé', band_normal: 'Normal', band_low: 'Faible',
    reset2Q: "Le compte revient au code par e-mail ou SMS, puis active une nouvelle application si elle est obligatoire. Ses clés de sécurité sont supprimées et ses sessions fermées.", logins: 'Journal des connexions', step: 'Étape', result: 'Résultat', ip: 'Adresse', method: 'Méthode' });
  Object.assign(W.en, { appCode: 'Enter the code shown now in your authenticator app', useRecovery: 'Use a recovery code', recoveryCode: 'Recovery code (e.g. ABCD-EF23)',
    sso: 'Sign in with', or: 'or', enrollT: 'Set up the authenticator app', enrollSub: 'Your account needs a code from an app on your phone (Google Authenticator, Microsoft Authenticator, FreeOTP). Scan the code with the app, then enter the number it shows.',
    secretKey: 'Or type this key in the app', recoveryT: 'Recovery codes', recoverySub: 'Keep them somewhere safe, away from the phone: each works once if the phone is lost. They will not be shown again.',
    savedThem: 'Saved them, continue', security: 'Security and sign-in', policy: 'Sign-in policy', totpReq: 'Authenticator app required for', m_staff: 'Administrators and rooms', m_all: 'Every account',
    m_admins: 'Administrators only', m_off: 'Nobody', maxFail: 'Wrong attempts before locking', lockMin: 'Lock length (minutes)', idp: 'External identity provider (OIDC)', idpOn: 'Sign in through the provider',
    idpIssuer: 'Issuer address', idpClient: 'Client id at the provider', idpLabel: 'Name on the sign-in screen', idpSecret: 'Secret on the server (EH_OIDC_CLIENT_SECRET)', idpRedirect: 'Return address',
    idpNote: 'Once on, every account signs in through the provider; the administrator keeps the password and the app for when the provider is down.', present: 'present', absent: 'missing',
    sf: 'Second factor', sf_app: 'App', sf_none: 'Not set', sf_pending: 'Pending', required: 'Required', locked: 'Locked', unlock: 'Unlock', reset2: 'Reset the app', recLeft: 'Recovery codes',
    sf_key: 'Security key', keys: 'Security keys', keysSub: "A physical key (USB or NFC) or the device's fingerprint: it answers only the platform's real address, so no fake page fools it, and its code cannot be copied. Register two: one in use, one spare kept somewhere safe.",
    useKey: 'Use the security key', keyPrompt: 'Insert or tap the security key, then touch it when it blinks', keyAdd: 'Register a key', keyName: 'Key name (e.g. office key)', keyRemoveQ: 'This key will no longer open the account.',
    keyOther: 'Or enter the app code or a recovery code', keyInstead: 'Or register a security key instead of the app', noKeySupport: 'This browser does not support security keys', keyCancelled: 'The key request was cancelled or timed out', lastUsed: 'Last used', keyWhen: 'Registered',
    mobT: 'Phone app', mobSub: "The platform itself on the phone's home screen: the same account, code or security key, the same systems and scope; every update reaches it at once. No second app to publish, no second copy.", mobScan: "Scan the code with the phone's camera or open the address", mobAndroid: 'Android (Chrome or Edge): menu ⋮ then «Install app»', mobIos: 'iPhone (Safari): Share button then «Add to Home Screen»', mobSign: 'Then sign in as usual: password, then code or security key', mobKeptT: 'What the phone keeps without the network', mobKept: 'Only the last copy read of these records, read-only, for {h} hours at most; wiped at sign-out and at every sign-in. No change without the network.', mobHttp: 'The address is not https: the phone installs the app and accepts security keys over https only (set EH_PUBLIC_URL)', mobInstall: 'Install on this device', mobVer: 'Version', offline: 'Offline: copy kept from', noNet: 'No network: this change needs the platform',
    evT: 'Event queue', evSub: 'Each event is written with the change itself and delivered a few seconds later to the systems that subscribe. A failing subscriber touches neither the change nor the others: it is retried after 30 s, then 1, 2, 4 and 8 minutes, then set aside here for you to send again.',
    evSubs: 'Subscriptions', evTopic: 'Topic', evFn: 'Function', evFailing: 'Failing deliveries', evLatest: 'Latest events', evRetry: 'Send again', evNow: 'Deliver now', evAttempts: 'Attempts', evError: 'Error',
    ev_pending: 'Pending', ev_done: 'Delivered', ev_failed: 'Failed', evRecord: 'Record', evSys: 'System', brT: 'Bridge with the integrated platform', brSub: 'The OS20-1 automatic link on the body’s side: messages signed HMAC-SHA256 over mutual TLS, with a key set in the server’s environment only. What the body sends waits with the change and is sent again when the network drops; what the integrated platform refuses stays here with its reason.', brOn: 'On', brOff: 'Off: set EH_BRIDGE_URL, EH_BRIDGE_KEY_ID and EH_BRIDGE_SECRET', brUrl: 'Address', brKey: 'Key id', brCert: 'Client certificate', brHandlers: 'Who answers each event', brDir_in: 'Incoming', brDir_out: 'Outgoing', brEvent: 'Event', br_pending: 'Pending', br_sent: 'Sent', br_received: 'Received', br_refused: 'Refused', br_failed: 'Failed', brDir: 'Direction', yesW: 'Yes', noW: 'No', band_critical: 'Critical', band_high: 'High', band_normal: 'Normal', band_low: 'Low',
    reset2Q: 'The account goes back to the code by e-mail or SMS, then sets up a new app if it must. Its security keys are removed and its sessions closed.', logins: 'Sign-in log', step: 'Step', result: 'Result', ip: 'Address', method: 'Method' });
  Object.assign(W.ar, { audit: 'سجل التدقيق', auditSub: 'كل إنشاء وتعديل وحذف في كل نظام: من، متى، من أين، والقيمة قبل وبعد. الحقول المشفرة تظهر «•••» فقط.',
    verify: 'التحقق من السلسلة', chainOk: 'السلسلة سليمة', grants: 'الدخول الاستثنائي المؤقت', grantsSub: 'أنظمة (وغرفة) لحساب لبضع ساعات، بسبب مكتوب: تُفتح فورا وتنتهي وحدها، وكل خطوة في سجل التدقيق', grantWho: 'الحساب', grantApps: 'الأنظمة', grantRoom: 'الغرفة', grantHours: 'المدة (ساعات، حتى 72)', grantReason: 'السبب', grantGive: 'منح', revoke: 'سحب', revokeQ: 'يُغلق هذا الدخول فورا.', g_active: 'جارٍ', g_ended: 'انتهى', g_revoked: 'سُحب', grantUntil: 'حتى', grantBy: 'منحه', grantBanner: 'دخول استثنائي مؤقت', noRoom: 'غرفته', linkedRO: 'نسخة من المنصة المندمجة: تتغير هناك وتصل هنا بالتزامن. الملاحظات والمرفقات محلية', chainBad: 'السلسلة مكسورة عند السطر', lines: 'سطر', head: 'رأس السلسلة', allSystems: 'كل الأنظمة',
    allOps: 'كل العمليات', op_create: 'إنشاء', op_write: 'تعديل', op_delete: 'حذف', op_wipe: 'حذف بيانات نظام', op_account: 'حساب وأمان', op_store: 'المتجر', since: 'من', until: 'إلى',
    filter: 'تصفية', more: 'المزيد', record: 'السجل', changes: 'التغييرات', who: 'من', downloadCsv: 'تنزيل CSV', none: 'لا شيء', sysL: 'النظام', opL: 'العملية' });
  Object.assign(W.fr, { audit: "Journal d'audit", auditSub: 'Chaque création, modification et suppression, dans chaque système : qui, quand, d\'où, la valeur avant et après. Les champs chiffrés n\'apparaissent que comme «•••».',
    verify: 'Vérifier la chaîne', chainOk: 'Chaîne intacte', grants: 'Accès exceptionnel temporaire', grantsSub: 'Des systèmes (et une salle) pour quelques heures, avec un motif écrit : ouverts aussitôt, fermés d\'eux-mêmes, chaque étape au journal d\'audit', grantWho: 'Compte', grantApps: 'Systèmes', grantRoom: 'Salle', grantHours: 'Durée (heures, 72 max)', grantReason: 'Motif', grantGive: 'Accorder', revoke: 'Retirer', revokeQ: 'Cet accès est fermé aussitôt.', g_active: 'En cours', g_ended: 'Terminé', g_revoked: 'Retiré', grantUntil: 'jusqu\'au', grantBy: 'Accordé par', grantBanner: 'Accès exceptionnel temporaire', noRoom: 'La sienne', linkedRO: 'Copie de la plateforme intégrée : elle change là-bas et arrive ici par la synchronisation. Notes et pièces jointes locales', chainBad: 'Chaîne rompue à la ligne', lines: 'lignes', head: 'Tête de la chaîne', allSystems: 'Tous les systèmes',
    allOps: 'Toutes les opérations', op_create: 'Création', op_write: 'Modification', op_delete: 'Suppression', op_wipe: "Données d'un système effacées", op_account: 'Compte et sécurité', op_store: 'Magasin', since: 'Du', until: 'Au',
    filter: 'Filtrer', more: 'Plus', record: 'Enregistrement', changes: 'Modifications', who: 'Qui', downloadCsv: 'Télécharger CSV', none: 'Rien', sysL: 'Système', opL: 'Opération' });
  Object.assign(W.en, { audit: 'Audit log', auditSub: 'Every creation, change and deletion in every system: who, when, from where, and the value before and after. Encrypted fields show only as «•••».',
    verify: 'Verify the chain', chainOk: 'Chain intact', grants: 'Temporary exceptional access', grantsSub: 'Systems (and a room) for a few hours, with a written reason: opened at once, closed by itself, every step in the audit log', grantWho: 'Account', grantApps: 'Systems', grantRoom: 'Room', grantHours: 'Duration (hours, up to 72)', grantReason: 'Reason', grantGive: 'Grant', revoke: 'Revoke', revokeQ: 'This access is closed at once.', g_active: 'Running', g_ended: 'Ended', g_revoked: 'Revoked', grantUntil: 'until', grantBy: 'Granted by', grantBanner: 'Temporary exceptional access', noRoom: 'Their own', linkedRO: 'A copy of the integrated platform: it changes there and arrives here by sync. Notes and attachments are local', chainBad: 'Chain broken at line', lines: 'lines', head: 'Head of the chain', allSystems: 'All systems',
    allOps: 'All operations', op_create: 'Created', op_write: 'Changed', op_delete: 'Deleted', op_wipe: "A system's data wiped", op_account: 'Account and security', op_store: 'Store', since: 'From', until: 'To',
    filter: 'Filter', more: 'More', record: 'Record', changes: 'Changes', who: 'Who', downloadCsv: 'Download CSV', none: 'Nothing', sysL: 'System', opL: 'Operation' });
  const t = (k) => (W[S.lang] || W.ar)[k] || W.ar[k] || k;
  const nm = (o) => (o && (o[S.lang] || o.ar)) || '';

  // ------------------------------------------------------------------ icons (Material Symbols paths, Apache 2.0)
  const I = {
    key: 'M280-400q-33 0-56.5-23.5T200-480q0-33 23.5-56.5T280-560q33 0 56.5 23.5T360-480q0 33-23.5 56.5T280-400Zm0 160q-100 0-170-70T40-480q0-100 70-170t170-70q67 0 121.5 33t86.5 87h352l120 120-180 180-80-60-80 60-85-60h-47q-32 54-86.5 87T280-240Zm0-80q56 0 98.5-34t56.5-86h125l58 41 82-61 71 55 75-75-40-40H435q-14-52-56.5-86T280-640q-66 0-113 47t-47 113q0 66 47 113t113 47Z',
    store: 'M200-80q-33 0-56.5-23.5T120-160v-451q-18-11-29-28.5T80-680v-120q0-33 23.5-56.5T160-880h640q33 0 56.5 23.5T880-800v120q0 23-11 40.5T840-611v451q0 33-23.5 56.5T760-80H200Zm-40-600h640v-120H160v120Zm240 280h160v-80H400v80Z',
    home: 'M240-200h120v-240h240v240h120v-360L480-740 240-560v360Zm-80 80v-480l320-240 320 240v480H520v-240h-80v240H160Z',
    moon: 'M480-120q-150 0-255-105T120-480q0-150 105-255t255-105q14 0 27.5 1t26.5 3q-41 29-65.5 75.5T444-660q0 90 63 153t153 63q55 0 101-24.5t75-65.5q2 13 3 26.5t1 27.5q0 150-105 255T480-120Z',
    sun: 'M480-280q-83 0-141.5-58.5T280-480q0-83 58.5-141.5T480-680q83 0 141.5 58.5T680-480q0 83-58.5 141.5T480-280ZM200-440H40v-80h160v80Zm720 0H760v-80h160v80ZM440-760v-160h80v160h-80Zm0 720v-160h80v160h-80Z',
    logout: 'M200-120q-33 0-56.5-23.5T120-200v-560q0-33 23.5-56.5T200-840h280v80H200v560h280v80H200Zm440-160-55-58 102-102H360v-80h327L585-622l55-58 200 200-200 200Z',
  };
  const svg = (p) => `<svg viewBox="0 -960 960 960" aria-hidden="true"><path d="${p}"/></svg>`;

  // ------------------------------------------------------------------ server
  async function api(path, opts = {}) {
    let r;
    try {
      r = await fetch(path, { method: opts.method || 'GET', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-EH': '1', 'X-Lang': S.lang }, body: opts.body ? JSON.stringify(opts.body) : undefined });
    } catch (e) { throw new Error(navigator.onLine === false || opts.method ? t('noNet') : e.message); }
    offlineBanner(r.headers.get('x-eh-offline'));
    const data = r.headers.get('content-type')?.includes('json') ? await r.json() : null;
    if (r.status === 401 && !opts.quiet) { location.hash = '#/login'; throw new Error('401'); }
    if (!r.ok) throw new Error((data && (data.error || data.detail)) || r.statusText);
    return data;
  }
  // ------------------------------------------------------------------ the phone app (platform 1.15.0)
  const p2 = (n) => String(n).padStart(2, '0');
  function offlineBanner(at) {
    let el = $('#offl');
    if (!at) { if (el && navigator.onLine !== false) el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.id = 'offl'; el.className = 'offl'; document.body.prepend(el); }
    el.innerHTML = `⚠ ${esc(t('offline'))} <bdi dir="ltr">${esc(((d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}`)(new Date(at)))}</bdi>`;
  }
  function wipeKept() { try { navigator.serviceWorker?.controller?.postMessage('clear'); } catch (e) { /* no worker */ } }
  let installPrompt = null;
  addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); installPrompt = e; $('#mobInst')?.removeAttribute('hidden'); });
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) {
    addEventListener('load', () => navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {}));
  }

  function toast(msg, bad) {
    const el = document.createElement('div'); el.textContent = msg; if (bad) el.className = 'bad';
    $('#toast').replaceChildren(el); setTimeout(() => el.remove(), 3800);
  }
  function ask(title, body, okLabel = t('yes'), danger = false) {
    return new Promise((res) => {
      const m = $('#modal');
      m.innerHTML = `<div class="card" role="dialog" aria-modal="true" aria-labelledby="mt"><h2 id="mt">${esc(title)}</h2><div>${body}</div>
        <div class="row"><button class="btn" data-a="0">${t('cancel')}</button><button class="btn ${danger ? 'danger' : 'primary'}" data-a="1">${esc(okLabel)}</button></div></div>`;
      m.hidden = false; $('[data-a="1"]', m).focus();
      m.onclick = (e) => { const a = e.target.closest('[data-a]'); if (a || e.target === m) { m.hidden = true; res(a?.dataset.a === '1'); } };
    });
  }
  const arw = () => (S.lang === 'ar' ? '←' : '→');  // from › to, in the direction of the language
  const busy = async (btn, fn) => { btn.disabled = true; try { await fn(); } catch (e) { toast(e.message, true); } finally { btn.disabled = false; } };
  // security keys (WebAuthn): the server sends the binary fields in base64url, the browser wants bytes, and back
  const unb64u = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
  const b64u = (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const hasKeys = () => !!(window.PublicKeyCredential && navigator.credentials);
  async function keyAsk(fn) {
    if (!hasKeys()) throw new Error(t('noKeySupport'));
    try { return await fn(); } catch (e) { throw new Error(e.name === 'NotAllowedError' || e.name === 'AbortError' ? t('keyCancelled') : e.message); }
  }
  async function keyCreate(o) {
    const c = await keyAsk(() => navigator.credentials.create({ publicKey: { ...o, challenge: unb64u(o.challenge), user: { ...o.user, id: unb64u(o.user.id) },
      excludeCredentials: (o.excludeCredentials || []).map((x) => ({ ...x, id: unb64u(x.id) })) } }));
    return { id: c.id, rawId: b64u(c.rawId), type: c.type, response: { clientDataJSON: b64u(c.response.clientDataJSON), attestationObject: b64u(c.response.attestationObject) } };
  }
  async function keyGet(o) {
    const c = await keyAsk(() => navigator.credentials.get({ publicKey: { ...o, challenge: unb64u(o.challenge), allowCredentials: (o.allowCredentials || []).map((x) => ({ ...x, id: unb64u(x.id) })) } }));
    return { id: c.id, rawId: b64u(c.rawId), type: c.type, response: { clientDataJSON: b64u(c.response.clientDataJSON), authenticatorData: b64u(c.response.authenticatorData), signature: b64u(c.response.signature) } };
  }
  async function keyRegister(name) {
    const st = await api('/api/auth/key/register/start', { method: 'POST', quiet: true });
    return api('/api/auth/key/register/finish', { method: 'POST', body: { token: st.token, credential: await keyCreate(st.options), name }, quiet: true });
  }
  const recoveryHtml = (codes) => `<h1>${t('recoveryT')}</h1><p class="sub">${t('recoverySub')}</p>
    <ol dir="ltr" style="columns:2;font-family:monospace;font-size:1.05rem">${codes.map((c) => `<li>${esc(c)}</li>`).join('')}</ol>`;

  // ------------------------------------------------------------------ frame: top bar
  function topbar(opts = {}) {
    const u = S.session.user;
    const app = opts.app;
    return `<header class="top">
      <a class="brand" href="#/home" title="${t('home')}"><img src="/web/logo.png" alt=""><span>${app ? '' : 'ء-حماية'}</span></a>
      ${app ? `<img class="app-ico" src="/api/addons/${app.key}/icon.svg" alt=""><b>${esc(nm(app.name))}</b>` : ''}
      <nav>${(opts.menus || []).map((m) => `<a href="${m.href}" class="${m.on ? 'on' : ''}">${esc(m.label)}</a>`).join('')}</nav>
      <div class="tools">
        ${u.is_admin ? `<a class="ib gold" href="#/store" title="${t('store')}" aria-label="${t('store')}">${svg(I.store)}</a>` : ''}
        <button class="ib" id="themeB" title="${t('theme')}" aria-label="${t('theme')}">${svg(document.documentElement.classList.contains('light') ? I.moon : I.sun)}</button>
        <button class="ib lang" id="langB" title="ar / fr / en">${{ ar: 'FR', fr: 'EN', en: 'ع' }[S.lang]}</button>
        <a class="ib" href="#/keys" title="${t('keys')}" aria-label="${t('keys')}">${svg(I.key)}</a>
        <span class="who">${esc(u.name)}</span>
        <button class="ib" id="outB" title="${t('logout')}" aria-label="${t('logout')}">${svg(I.logout)}</button>
      </div></header>`;
  }
  function wireTop() {
    $('#themeB')?.addEventListener('click', () => { const l = document.documentElement.classList.toggle('light'); try { localStorage.setItem('eh.theme', l ? 'light' : 'dark'); } catch (e) {} route(); });
    $('#langB')?.addEventListener('click', () => setLang({ ar: 'fr', fr: 'en', en: 'ar' }[S.lang]));
    $('#outB')?.addEventListener('click', async () => { wipeKept(); await api('/api/auth/logout', { method: 'POST' }); history.replaceState(null, '', '#/login'); await boot(); });
  }
  function setLang(l) {
    S.lang = l; document.documentElement.lang = l; document.documentElement.dir = l === 'ar' ? 'rtl' : 'ltr';
    try { localStorage.setItem('eh.lang', l); } catch (e) {} route();
  }

  // ------------------------------------------------------------------ setup and sign-in
  function brandPanel() {
    return `<div class="brandP"><img src="/web/logo.png" alt="ء-حماية"><h2>${t('welcome')}</h2><p>${t('office')}</p></div>`;
  }
  function viewSetup() {
    root.innerHTML = `<div class="auth"><div class="box card">${brandPanel()}<form id="f" autocomplete="on">
      <h1>${t('setup')}</h1><p class="sub">${t('setupSub')}</p>
      <label class="f">${t('name')}<input name="name" required></label>
      <label class="f">${t('email')}<input name="login" type="email" required autocomplete="username"></label>
      <label class="f">${t('phone')}<input name="phone" type="tel" placeholder="+216 …" dir="ltr"></label>
      <label class="f">${t('room')}<select name="room"><option value="central">${t('central')}</option>${S.govs.map((g) => `<option value="${esc(g.code)}" ${u.room === g.code ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}</select></label>
      <label class="f">${t('channel')}<select name="channel"><option value="email">${t('byEmail')}</option><option value="phone">${t('byPhone')}</option></select></label>
      <label class="f">${t('password')}<input name="password" type="password" required minlength="10" autocomplete="new-password"><small>10+ · a-z · 0-9</small></label>
      <p class="err" id="e"></p><button class="btn primary">${t('create')}</button></form></div></div>`;
    $('#f').onsubmit = async (ev) => {
      ev.preventDefault(); const b = ev.submitter;
      await busy(b, async () => { await api('/api/setup', { method: 'POST', body: Object.fromEntries(new FormData(ev.target)) }); location.hash = '#/login'; await boot(); })
        .catch((e) => { $('#e').textContent = e.message; });
    };
  }
  function viewLogin() {
    root.innerHTML = `<div class="auth"><div class="box card">${brandPanel()}<form id="f" autocomplete="on">
      <div class="steps"><span class="on"></span><span></span></div><h1>${t('signin')}</h1>
      <label class="f">${t('email')}<input name="login" type="email" required autocomplete="username" dir="ltr"></label>
      <label class="f">${t('password')}<input name="password" type="password" required autocomplete="current-password"></label>
      <p class="err" id="e" role="alert"></p><button class="btn primary">${t('next')}</button>
      ${S.session.sso ? `<a class="btn" href="/api/auth/oidc/start">${t('sso')} ${esc(S.session.sso)}</a>` : ''}
      <div style="display:flex;gap:8px;justify-content:center"><button type="button" class="btn" id="langB">${{ ar: 'Français', fr: 'English', en: 'العربية' }[S.lang]}</button>
      <button type="button" class="btn" id="themeB" aria-label="${t('theme')}">${svg(document.documentElement.classList.contains('light') ? I.moon : I.sun).replace('<svg', '<svg width="18" height="18" fill="currentColor"')}</button></div></form></div></div>`;
    $('#langB').onclick = () => setLang({ ar: 'fr', fr: 'en', en: 'ar' }[S.lang]);
    $('#themeB').onclick = () => { const l = document.documentElement.classList.toggle('light'); try { localStorage.setItem('eh.theme', l ? 'light' : 'dark'); } catch (e) {} viewLogin(); };
    const q = new URLSearchParams(location.hash.split('?')[1] || '');
    if (q.get('sso')) $('#e').textContent = q.get('sso');
    if (q.get('challenge')) { history.replaceState(null, '', '#/login'); return viewCode({ challenge: q.get('challenge'), channel: q.get('channel'), to: q.get('to'), dev_code: q.get('dev_code') }); }
    $('#f').onsubmit = async (ev) => {
      ev.preventDefault();
      try { wipeKept(); const r = await api('/api/auth/login', { method: 'POST', body: Object.fromEntries(new FormData(ev.target)), quiet: true }); viewCode(r); }
      catch (e) { $('#e').textContent = e.message; }
    };
  }
  function viewCode(ch) {
    if (ch.channel === 'key') return viewKeyStep(ch);
    const f = $('#f');
    const app = ch.channel === 'totp';
    f.innerHTML = `<div class="steps"><span class="on"></span><span class="on"></span></div><h1>${t('confirm')}</h1>
      <p class="sub">${app ? t('appCode') : `${t('codeSent')} <bdi dir="ltr"><b>${esc(ch.to)}</b></bdi>`}</p>
      ${ch.dev_code ? `<p><span class="sim">[SIM]</span> ${t('code')}: <bdi dir="ltr"><b>${esc(ch.dev_code)}</b></bdi></p>` : ''}
      <div class="otp">${Array.from({ length: 6 }, (_, i) => `<input inputmode="numeric" maxlength="1" aria-label="${t('code')} ${i + 1}" ${i ? '' : 'autocomplete="one-time-code"'}>`).join('')}</div>
      ${app ? `<p><a href="#" id="recL">${t('useRecovery')}</a></p><label class="f" id="recF" hidden>${t('recoveryCode')}<input id="rec" dir="ltr" autocomplete="off"></label>` : ''}
      <p class="err" id="e" role="alert"></p><button class="btn primary">${t('confirm')}</button><button type="button" class="btn" id="bk">${t('back')}</button>`;
    const boxes = [...f.querySelectorAll('.otp input')];
    $('#recL')?.addEventListener('click', (e) => { e.preventDefault(); $('#recF').hidden = false; f.querySelector('.otp').hidden = true; $('#rec').focus(); });
    boxes.forEach((b, i) => {
      b.oninput = () => { const v = b.value.replace(/\D/g, ''); if (v.length > 1) { v.split('').slice(0, 6).forEach((d, j) => boxes[j] && (boxes[j].value = d)); boxes[5].focus(); } else { b.value = v; if (v && boxes[i + 1]) boxes[i + 1].focus(); } };
      b.onkeydown = (e) => { if (e.key === 'Backspace' && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
    });
    boxes[0].focus();
    $('#bk').onclick = viewLogin;
    f.onsubmit = async (ev) => {
      ev.preventDefault();
      const rec = $('#rec')?.value.trim();
      try {
        const r = await api('/api/auth/verify', { method: 'POST', body: { challenge: ch.challenge, code: rec || boxes.map((b) => b.value).join('') }, quiet: true });
        if (r.enroll) return viewEnroll();
        await boot(); location.hash = '#/home';
      } catch (e) { $('#e').textContent = e.message; }
    };
  }
  // the second step with a security key: the key signs the challenge for this site; a lost key takes a recovery code
  // (or the app's code when the account also has the app)
  function viewKeyStep(ch) {
    const f = $('#f');
    f.innerHTML = `<div class="steps"><span class="on"></span><span class="on"></span></div><h1>${t('confirm')}</h1>
      <p class="sub">${t('keyPrompt')}</p><div style="text-align:center;margin:10px 0">${svg(I.key).replace('<svg', '<svg width="64" height="64" fill="currentColor"')}</div>
      <p class="err" id="e" role="alert"></p><button type="button" class="btn primary" id="kB">${t('useKey')}</button>
      <p><a href="#" id="recL">${t('keyOther')}</a></p><label class="f" id="recF" style="display:none">${ch.totp ? `${t('appCode')} · ` : ''}${t('recoveryCode')}<input id="rec" dir="ltr" autocomplete="one-time-code"></label>
      <button class="btn" id="recB" style="display:none">${t('confirm')}</button><button type="button" class="btn" id="bk">${t('back')}</button>`;
    const go = async () => {
      $('#e').textContent = '';
      try {
        const o = await api('/api/auth/key/options', { method: 'POST', body: { challenge: ch.challenge }, quiet: true });
        await api('/api/auth/key/verify', { method: 'POST', body: { challenge: ch.challenge, credential: await keyGet(o) }, quiet: true });
        await boot(); location.hash = '#/home';
      } catch (e) { $('#e').textContent = e.message; }
    };
    $('#kB').onclick = () => busy($('#kB'), go);
    $('#recL').onclick = (e) => { e.preventDefault(); $('#recF').style.display = ''; $('#recB').style.display = ''; $('#rec').focus(); };
    $('#bk').onclick = viewLogin;
    f.onsubmit = async (ev) => {
      ev.preventDefault();
      try { await api('/api/auth/verify', { method: 'POST', body: { challenge: ch.challenge, code: $('#rec').value.trim() }, quiet: true }); await boot(); location.hash = '#/home'; }
      catch (e) { $('#e').textContent = e.message; }
    };
    if (hasKeys()) go();
  }
  // the enrollment of the authenticator app: a session that opens nothing else until it is done
  async function viewEnroll() {
    const st = await api('/api/auth/totp/start', { method: 'POST', quiet: true });
    root.innerHTML = `<div class="auth"><div class="box card">${brandPanel()}<form id="f">
      <h1>${t('enrollT')}</h1><p class="sub">${t('enrollSub')}</p>
      <div class="qr" style="background:#fff;border-radius:12px;padding:8px;width:max-content;margin:0 auto">${st.svg}</div>
      <p class="sub" style="text-align:center">${t('secretKey')}<br><bdi dir="ltr"><code>${esc(st.secret)}</code></bdi></p>
      <div class="otp">${Array.from({ length: 6 }, (_, i) => `<input inputmode="numeric" maxlength="1" aria-label="${t('code')} ${i + 1}">`).join('')}</div>
      <p class="err" id="e" role="alert"></p><button class="btn primary">${t('confirm')}</button>
      ${hasKeys() ? `<p style="text-align:center"><a href="#" id="kL">${svg(I.key).replace('<svg', '<svg width="18" height="18" fill="currentColor" style="vertical-align:middle"')} ${t('keyInstead')}</a></p>` : ''}</form></div></div>`;
    $('#kL')?.addEventListener('click', async (e) => {
      e.preventDefault();
      try {
        const r = await keyRegister(t('sf_key'));
        $('#f').innerHTML = recoveryHtml(r.recovery) + `<button class="btn primary" id="done" type="button">${t('savedThem')}</button>`;
        $('#done').onclick = async () => { await boot(); location.hash = '#/home'; };
      } catch (er) { $('#e').textContent = er.message; }
    });
    const boxes = [...root.querySelectorAll('.otp input')];
    boxes.forEach((b, i) => { b.oninput = () => { b.value = b.value.replace(/\D/g, '').slice(0, 1); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); }; });
    boxes[0].focus();
    $('#f').onsubmit = async (ev) => {
      ev.preventDefault();
      try {
        const r = await api('/api/auth/totp/confirm', { method: 'POST', body: { code: boxes.map((b) => b.value).join('') }, quiet: true });
        $('#f').innerHTML = recoveryHtml(r.recovery) + `<button class="btn primary" id="done" type="button">${t('savedThem')}</button>`;
        $('#done').onclick = async () => { await boot(); location.hash = '#/home'; };
      } catch (e) { $('#e').textContent = e.message; }
    };
  }

  // ------------------------------------------------------------------ home: the icons
  async function viewHome() {
    S.apps = await api('/api/apps');
    const u = S.session.user, rev = S.session.revealed;
    if (!u.is_admin && !rev) {
      root.innerHTML = topbar() + `<main><div class="hello"><img src="/web/logo.png" alt="" width="120"><h1>${t('notRevealed')}</h1><p class="sub">${t('notRevealedSub')}</p></div></main>`;
      return wireTop();
    }
    root.innerHTML = topbar() + `<main>
      <div class="hello"><h1>${t('welcome')}</h1><p class="sub">${esc(u.name)} · ${t('office')}</p></div>
      ${(u.grants || []).map((g) => `<div class="banner"><span>⏳ ${t('grantBanner')}: ${esc(g.apps.map((k) => nm((S.apps.find((x) => x.key === k) || { name: k }).name)).join('، '))}${g.room ? ` · ${t('grantRoom')} ${esc(g.room)}` : ''} · ${t('grantUntil')} <bdi dir="ltr">${esc(String(g.until).replace('T', ' ').slice(0, 16))} UTC</bdi></span></div>`).join('')}
      ${u.is_admin && !rev ? `<div class="banner"><span>${t('adminBanner')}</span><a class="btn gold" href="#/app/admin">${t('reveal')}</a></div>` : ''}
      <div class="grid">${S.apps.map((a) => `<a class="tile" href="#/app/${a.key}"><img src="/api/addons/${a.key}/icon.svg" alt="">${esc(nm(a.name))}</a>`).join('')}
      ${u.is_admin ? `<a class="tile" href="#/store"><img src="data:image/svg+xml,${encodeURIComponent(storeIcon())}" alt="">${t('store')}</a>` : ''}</div></main>`;
    wireTop();
  }
  function storeIcon() {
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#E7CF94"/><stop offset="1" stop-color="#A8822C"/></linearGradient></defs><rect x="4" y="4" width="92" height="92" rx="22" fill="url(#g)"/><g transform="translate(22 78) scale(0.0583)" fill="#2B1F05"><path d="${I.store}"/></g></svg>`;
  }

  // ------------------------------------------------------------------ the store
  let storeFilter = 'all';
  async function viewStore() {
    if (!S.session.user.is_admin) { location.hash = '#/home'; return; }
    root.innerHTML = topbar({ menus: [{ href: '#/store', label: t('store'), on: true }] }) + `<main><p>${t('loading')}</p></main>`; wireTop();
    let data;
    try { data = await api('/api/store'); } catch (e) { $('main').innerHTML = `<div class="card pad err">${esc(e.message)}</div>`; return; }
    const cats = [...new Set(data.systems.map((s) => s.category))];
    const shown = data.systems.filter((s) => storeFilter === 'all' || s.category === storeFilter || (storeFilter === '_inst' && s.installed) || (storeFilter === '_up' && s.update));
    const ups = data.systems.filter((s) => s.update).length;
    $('main').innerHTML = `<div class="store-head"><div><h1>${t('store')}</h1><p class="sub">${data.systems.filter((s) => s.installed).length} ${t('installed')} · ${data.systems.length}</p></div>
      <div class="row"><button class="btn" id="purge">${t('purge')}</button>${data.systems.some((s) => !s.installed) ? `<button class="btn gold" id="full">${t('fullSuite')}</button>` : ''}</div></div>
      <div class="chips" style="margin-bottom:14px">${[['all', t('all')], ['_inst', t('installed')], ['_up', `${t('update')} (${ups})`], ...cats.map((c) => [c, c])]
        .map(([k, l]) => `<button class="chip ${storeFilter === k ? 'on' : ''}" data-f="${esc(k)}">${esc(l)}</button>`).join('')}</div>
      <div class="apps">${shown.map(card).join('')}</div>`;
    $('main').querySelectorAll('[data-f]').forEach((b) => (b.onclick = () => { storeFilter = b.dataset.f; viewStore(); }));
    if ($('#full')) $('#full').onclick = (e) => busy(e.currentTarget, async () => {
      if (!(await ask(t('fullSuite'), `<p>${t('plan')}</p><p>${data.systems.filter((s) => !s.installed).map((s) => esc(nm(s.name))).join('، ')}</p>`))) return;
      const r = await api('/api/store/install', { method: 'POST', body: { full_suite: true } }); toast(`${t('installed')}: ${r.installed.length}`); viewStore();
    });
    $('#purge').onclick = (e) => busy(e.currentTarget, async () => {
      if (!(await ask(t('purge'), `<p>${t('purgeQ')}</p>`, t('purge'), true))) return;
      const r = await api('/api/store/purge', { method: 'POST', body: { keep: 1, backups_days: 30 } });
      toast(`${t('removed')}: ${r.removed_versions.length + r.removed_backups.length}`);
    });
    $('main').querySelectorAll('[data-act]').forEach((b) => (b.onclick = () => busy(b, () => act(b.dataset.act, data.systems.find((s) => s.key === b.dataset.key)))));
  }
  const vcmp = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; };
  async function versionsOf(s) {
    const v = await api(`/api/store/versions/${s.key}`);
    const older = [...new Set([...v.kept, ...v.store])].filter((x) => vcmp(x, v.installed) < 0).sort(vcmp).reverse();
    const li = (xs) => (xs.length ? xs.map((x) => `<bdi dir="ltr">${esc(x)}</bdi>`).join('، ') : t('none'));
    const body = `<dl class="kv"><dt>${t('current')}</dt><dd><bdi dir="ltr">${esc(v.installed)}</bdi></dd><dt>${t('keptHere')}</dt><dd>${li(v.kept)}</dd><dt>${t('inStore')}</dt><dd>${li(v.store)}</dd></dl>
      ${older.length ? `<label class="fld">${t('rollbackTo')}<select id="rbTo">${older.map((x) => `<option value="${esc(x)}">${esc(x)}${v.kept.includes(x) ? ' ✓' : ''}</option>`).join('')}</select></label>
      <label class="check"><input type="checkbox" id="rbForce"> ${t('forceL')}</label><p class="sub">${t('rollbackQ')}</p>` : ''}`;
    if (!(await ask(`${t('versions')} · ${nm(s.name)}`, body, older.length ? t('rollback') : t('yes'))) || !older.length) return false;
    const m = $('#modal');
    await api('/api/store/rollback', { method: 'POST', body: { key: s.key, to: $('#rbTo', m).value, force: $('#rbForce', m).checked } });
    toast(t('saved')); return true;
  }
  function card(s) {
    const tag = s.fixed ? `<span class="pill fix">${t('fixed')}</span>` : s.installed ? `<span class="pill ok">${t('installed')}</span>` : `<span class="pill">${t('available')}</span>`;
    const acts = [];
    if (!s.installed) acts.push(`<button class="btn primary" data-act="install" data-key="${s.key}">${t('install')}</button>`);
    if (s.update && !s.approved_by) acts.push(`<button class="btn gold" data-act="approve" data-key="${s.key}">${t('approve')} ${esc(s.version)}</button>`);
    if (s.update && s.approved_by) acts.push(`<button class="btn primary" data-act="update" data-key="${s.key}">${t('update')} ${esc(s.installed)} ${arw()} ${esc(s.version)}</button>`);
    if (s.installed && s.rollback_to) acts.push(`<button class="btn" data-act="rollback" data-key="${s.key}">${t('rollback')} ${esc(s.rollback_to)}</button>`);
    if (s.installed) acts.push(`<button class="btn" data-act="versions" data-key="${s.key}">${t('versions')}</button>`);
    if (s.installed && !s.fixed) acts.push(`<button class="btn danger" data-act="remove" data-key="${s.key}">${t('remove')}</button>`);
    return `<article class="card app"><img src="/api/addons/${s.key}/icon.svg" alt=""><div><h3>${esc(nm(s.name))}</h3><p>${esc(nm(s.summary))}</p>
      <div class="meta">${tag}${s.update ? `<span class="pill up">${t('update')} ${esc(s.version)}</span>` : ''}${s.bridge ? `<span class="pill">${t('bridge')}</span>` : ''}
      <span>${t('version')} ${esc(s.installed || s.version)}</span>${(s.depends || []).filter((d) => d !== 'base').length ? `<span>· ${t('depends')}: ${esc(s.depends.filter((d) => d !== 'base').join(', '))}</span>` : ''}</div></div>
      ${s.update && nm(s.notes) ? `<div class="notes"><b>${t('notes')} ${esc(s.version)}:</b> ${esc(nm(s.notes))}${s.approved_by ? ` · ✓ ${esc(s.approved_by)}` : ''}</div>` : ''}
      ${acts.length ? `<div class="acts">${acts.join('')}</div>` : ''}</article>`;
  }
  async function act(kind, s) {
    if (kind === 'install') {
      const { order } = await api('/api/store/plan', { method: 'POST', body: { keys: [s.key] } });
      if (order.length > 1 && !(await ask(nm(s.name), `<p>${t('plan')}</p><ol class="list-plain">${order.map((k) => `<li>${esc(k)}</li>`).join('')}</ol><p class="sub">${t('planBridges')}</p>`))) return;
      const r = await api('/api/store/install', { method: 'POST', body: { keys: [s.key] } }); toast(`${t('installed')}: ${r.installed.join('، ')}`);
    } else if (kind === 'remove') {
      if (!(await ask(`${t('remove')}: ${nm(s.name)}`, `<p>${t('removeQ')}</p>`, t('remove'), true))) return;
      const r = await api('/api/store/uninstall', { method: 'POST', body: { key: s.key } }); toast(`${t('remove')}: ${r.archived.length}`);
    } else if (kind === 'approve') {
      if (!(await ask(`${t('approve')} · ${nm(s.name)} ${s.version}`, `<p>${t('approveQ')}</p>${nm(s.notes) ? `<p class="notes">${esc(nm(s.notes))}</p>` : ''}`))) return;
      await api('/api/store/approve', { method: 'POST', body: { key: s.key, version: s.version } }); toast(t('saved'));
    } else if (kind === 'update') {
      const imp = await api(`/api/store/impact/${s.key}`);
      const total = Object.values(imp.records).reduce((x, y) => x + y, 0);
      const linked = Object.entries(imp.linked).map(([k, v]) => `<li><bdi dir="ltr">${esc(k)}</bdi>: ${v.records} (${esc(v.rule)})</li>`).join('');
      const body = `<p>${t('dataQ')}</p>
        <label class="choice"><input type="radio" name="dmode" value="keep" checked><span><b>${t('keepD')}</b><br><small>${t('keepDs')}</small></span></label>
        ${s.fixed ? '' : `<label class="choice danger"><input type="radio" name="dmode" value="delete"><span><b>${t('delD')}</b> · ${total} ${t('records')}<br><small>${t('delDs')}</small>
          ${linked ? `<br><small>${t('linkedD')}</small><ul class="list-plain">${linked}</ul>` : ''}</span></label>
        <label class="check"><input type="checkbox" id="delOk"> ${t('confirmDel')}</label>`}`;
      if (!(await ask(`${t('update')} · ${nm(s.name)} ${s.installed} ${arw()} ${s.version}`, body, t('update')))) return;
      const m = $('#modal'); const mode = $('input[name=dmode]:checked', m).value;
      if (mode === 'delete' && !$('#delOk', m).checked) { toast(t('mustConfirm'), true); return; }
      const r = await api('/api/store/update', { method: 'POST', body: { key: s.key, data: mode } });
      toast(`${t('updated')} (${r.added.length})${mode === 'delete' ? ` · ${t('removed')}: ${Object.values(r.deleted).reduce((x, y) => x + y, 0)}` : ''}`);
    } else if (kind === 'versions') {
      if (!(await versionsOf(s))) return;
    } else if (kind === 'rollback') {
      if (!(await ask(`${t('rollback')} · ${nm(s.name)}`, `<p>${t('rollbackQ')}</p>`))) return;
      await api('/api/store/rollback', { method: 'POST', body: { key: s.key } }); toast(t('saved'));
    }
    S.session = await api('/api/session'); viewStore();
  }

  // ------------------------------------------------------------------ a system: overview, list, form
  const fieldsCache = {};
  async function fieldsOf(model) { const k = `${S.lang}:${model}`; return (fieldsCache[k] ||= await api(`/api/m/${model}/fields`)); }  // the labels follow the language
  function appMenus(app, cur) {
    const m = [{ href: `#/app/${app.key}`, label: t('overview'), on: !cur }];
    app.menus.forEach((x) => m.push({ href: `#/app/${app.key}/${x.model}`, label: nm(x.name), on: cur === x.model }));
    if (app.key === 'settings') m.push({ href: '#/users', label: t('users'), on: cur === '_users' });
    if (app.key === 'settings') m.push({ href: '#/security', label: t('security'), on: cur === '_security' });
    if (app.key === 'settings') m.push({ href: '#/audit', label: t('audit'), on: cur === '_audit' });
    if (app.key === 'settings' && S.session.user.is_admin) m.push({ href: '#/events', label: t('evT'), on: cur === '_events' });
    if (app.key === 'settings' && S.session.user.is_admin) m.push({ href: '#/bridge', label: t('brT'), on: cur === '_bridge' });
    if (app.key === 'settings' && S.session.user.is_admin) m.push({ href: '#/mobile', label: t('mobT'), on: cur === '_mobile' });
    return m;
  }
  async function viewApp(key, model, rid) {
    S.apps = S.apps.length ? S.apps : await api('/api/apps');
    const app = S.apps.find((a) => a.key === key);
    if (!app) { location.hash = '#/home'; return; }
    root.innerHTML = topbar({ app, menus: appMenus(app, model) }) + '<main></main>'; wireTop();
    const main = $('main');
    if (!model && key === 'admin') return viewMother(main, app);
    if (!model) {
      const ov = await api(`/api/apps/${key}/overview`);
      main.innerHTML = `<h1>${esc(nm(app.name))}</h1><p class="sub">${esc(nm(app.summary))} · ${t('version')} ${esc(app.version)}</p>
        <div class="kpis">${ov.map((o) => `<a class="card pad kpi" href="#/app/${key}/${o.model}"><img src="/api/addons/${key}/icon.svg" alt=""><span><b>${o.count}</b>${esc(o.string)}</span></a>`).join('')}</div>`;
      return;
    }
    const meta = await fieldsOf(model);
    if (rid) return viewForm(main, app, meta, rid);
    let q = '';
    const draw = async () => {
      const res = await api(`/api/m/${model}?q=${encodeURIComponent(q)}&limit=80`);
      const cols = meta.fields.filter((f) => f.list);
      $('#lst').innerHTML = res.records.length ? `<div class="card scroll"><table class="tbl"><thead><tr>${cols.map((f) => `<th>${esc(f.string)}</th>`).join('')}</tr></thead>
        <tbody>${res.records.map((r) => `<tr data-id="${r.id}">${cols.map((f) => `<td>${cell(f, r[f.name])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
        : `<div class="card empty">${t('none')}</div>`;
      $('#pg').textContent = `${res.records.length} / ${res.total}`;
      $('#lst').querySelectorAll('tr[data-id]').forEach((tr) => (tr.onclick = () => (location.hash = `#/app/${key}/${model}/${tr.dataset.id}`)));
    };
    const hasMap = ['lat', 'lon', 'sector_id'].every((n) => meta.fields.some((f) => f.name === n));
    if (hasMap && S.view === 'map') return viewMap(main, app, meta);
    const view = meta.kanban && S.view !== 'list' ? 'board' : 'list';
    main.innerHTML = `<div class="cp"><div class="crumbs">${esc(meta.string)}</div><div class="search">
      ${hasMap || meta.kanban ? `<div class="seg">${meta.kanban ? `<button data-v="board" class="${view === 'board' ? 'on' : ''}">${t('board')}</button>` : ''}<button data-v="list" class="${view === 'list' ? 'on' : ''}">${t('listV')}</button>${hasMap ? `<button data-v="map">${t('mapV')}</button>` : ''}</div>` : ''}
      <a class="btn primary" href="#/app/${key}/${model}/new">${t('newRec')}</a><input type="search" id="q" placeholder="${t('search')}" aria-label="${t('search')}"><span class="pager" id="pg"></span></div></div><div id="lst"></div>`;
    main.querySelectorAll('[data-v]').forEach((b) => (b.onclick = () => { S.view = b.dataset.v; route(); }));
    const paint = view === 'board' ? () => drawBoard($('#lst'), app, meta, q, $('#pg')) : draw;
    let tm; $('#q').oninput = (e) => { clearTimeout(tm); tm = setTimeout(() => { q = e.target.value; paint(); }, 250); };
    paint();
  }
  function cell(f, v) {
    if (v == null || v === '') return `<span class="sub">${t('empty')}</span>`;
    if (f.kind === 'many2one') return esc(v[1]);
    if (f.kind === 'selection') { const o = f.options.find((x) => x[0] === v); return `<span class="pill">${esc(o ? o[1] : v)}</span>`; }
    if (f.kind === 'boolean') return v ? '✓' : '—';
    if (f.kind === 'datetime') return esc(String(v).replace('T', ' ').slice(0, 16));
    return esc(v);
  }
  async function drawBoard(el, app, meta, q, pg) {
    const res = await api(`/api/kanban/${meta.model}?q=${encodeURIComponent(q)}`);
    const byf = meta.fields.find((f) => f.name === res.by);
    const show = meta.fields.filter((f) => f.list && f.name !== res.by && f.name !== meta.rec_name).slice(0, 4);
    pg.textContent = res.columns.reduce((a, c) => a + c.count, 0);
    el.innerHTML = `<div class="board">${res.columns.map((c) => `<section class="col"><h3>${esc(c.label)} <span class="pill">${c.count}</span></h3>
      ${c.records.map((r) => `<a class="card kcard" href="#/app/${app.key}/${meta.model}/${r.id}"><b>${esc(Array.isArray(r[meta.rec_name]) ? r[meta.rec_name][1] : r[meta.rec_name] ?? '#' + r.id)}</b>
        ${show.map((f) => (r[f.name] == null || r[f.name] === '' ? '' : `<span class="kf ${f.name === 'sla_band' ? 'band-' + r[f.name] : ''} ${f.name === 'escalation_state' && r[f.name] !== 'none' ? 'warn' : ''}">${cell(f, r[f.name])}</span>`)).join('')}</a>`).join('')}
      ${c.count > c.records.length ? `<p class="sub">+${c.count - c.records.length}</p>` : ''}</section>`).join('')}</div>`;
    void byf;
  }
  const xhr = async (path, body, headers) => {
    const r = await fetch(path, { method: 'POST', credentials: 'same-origin', headers: { 'X-EH': '1', 'X-Lang': S.lang, ...headers }, body });
    const data = await r.json().catch(() => null);
    if (!r.ok) throw new Error((data && (data.error || data.detail)) || r.statusText);
    return data;
  };
  async function paramsForm(p, rec) {
    if (p.kind === 'text') return `<label class="f">${esc(p.string)}<textarea name="${p.name}" ${p.required ? 'required' : ''}></textarea></label>`;
    if (p.kind === 'selection') return `<label class="f">${esc(p.string)}<select name="${p.name}" ${p.required ? 'required' : ''}><option value=""></option>${(p.options || []).map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join('')}</select></label>`;
    if (p.kind === 'many2one') {
      const opts = await api(`/api/m/${p.comodel}/names`);
      return `<label class="f">${esc(p.string)}<select name="${p.name}"><option value=""></option>${opts.map(([id, l]) => `<option value="${id}">${esc(l)}</option>`).join('')}</select></label>`;
    }
    if (p.kind === 'card') {
      const r = await api(`/api/m/${p.model}?f_${p.match}=${encodeURIComponent(rec[p.match])}&f_status=approved&limit=1`);
      const card = r.records[0];
      if (!card) return `<p class="err">${t('noCard')}</p>`;
      const qs = card.content.questions;
      return `<div class="callcard" data-card='${esc(JSON.stringify(qs.map((x) => ({ id: x.id, when: x.when }))))}'><p class="sub">${esc(card.title)} · ${t('version')} ${card.version}${card.sim ? ' <span class="sim">[SIM]</span>' : ''}</p>
        ${qs.map((x) => `<fieldset class="qq" data-q="${esc(x.id)}" ${x.when ? 'hidden' : ''}><legend>${esc(x.text)}${x.key ? ' <b class="req"></b>' : ''}</legend>
          ${['yes', 'no', 'unknown'].map((a) => `<label><input type="radio" name="q_${esc(x.id)}" value="${a}"> ${t(a + 'A')}</label>`).join('')}</fieldset>`).join('')}</div>`;
    }
    const type = p.kind === 'date' ? 'date' : p.kind === 'int' ? 'number' : 'text';
    return `<label class="f">${esc(p.string)}<input type="${type}" name="${p.name}" ${p.required ? 'required' : ''}></label>`;
  }
  function wireCard(m) {
    const box = $('.callcard', m); if (!box) return;
    const qs = JSON.parse(box.dataset.card);
    const sync = () => {
      const ans = {}; box.querySelectorAll('input:checked').forEach((i) => (ans[i.name.slice(2)] = i.value));
      qs.forEach((x) => { if (x.when) $(`[data-q="${x.id}"]`, box).hidden = ans[x.when.question] !== x.when.answer; });
    };
    box.onchange = sync;
  }
  function readParams(m, params) {
    const out = {};
    for (const p of params) {
      if (p.kind === 'card') { const a = {}; m.querySelectorAll('.qq:not([hidden]) input:checked').forEach((i) => (a[i.name.slice(2)] = i.value)); out[p.name] = a; }
      else { const el = $(`[name="${p.name}"]`, m); out[p.name] = el ? el.value : null; }
    }
    return out;
  }
  function showOutcome(o) {
    const m = $('#modal');
    m.innerHTML = `<div class="card" role="dialog" aria-modal="true"><h2>${t('outcome')}: <span class="kf band-${esc(o.band)}">${esc(W[S.lang]['band_' + o.band] ? t('band_' + o.band) : o.band)}</span></h2>
      ${o.flags.length ? `<p><b>${t('flags')}:</b> ${o.flags.map((x) => `<span class="pill warnp">${esc(x)}</span>`).join(' ')}</p>` : ''}
      ${o.means.length ? `<p><b>${t('means')}:</b> ${o.means.map(esc).join('، ')}</p>` : ''}
      <ul class="list-plain sub">${o.reasons.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>
      ${Object.values(o.instructions || {}).map((ins) => `<div class="notes"><b>${t('instr')}: ${esc(ins.title)}</b><ol>${ins.steps.map((x) => `<li>${esc(x)}</li>`).join('')}</ol></div>`).join('')}
      <div class="row"><button class="btn primary" data-a="1">${t('yes')}</button></div></div>`;
    m.hidden = false; m.onclick = (e) => { if (e.target.closest('[data-a]') || e.target === m) m.hidden = true; };
  }
  function lineOf(x) {
    const d = x.data || {};
    if (x.kind === 'state') return `<b>${esc(d.from_label || '—')} ${arw()} ${esc(d.to_label)}</b>${x.body ? `<br>${esc(x.body)}` : ''}`;
    if (x.kind === 'action') return `<b>${esc(d.string)}</b>${Object.entries(d).filter(([k]) => !['action', 'string', 'answers'].includes(k)).map(([, v]) => `<br>${esc(typeof v === 'object' ? JSON.stringify(v) : v)}`).join('')}`;
    if (x.kind === 'file') return `📎 ${esc(d.name)} ${d.status === 'ok' ? '' : `<span class="pill warnp">${t('quarantined')}</span>`}`;
    if (x.kind === 'create') return `<b>${t('created')}</b>`;
    if (x.kind === 'late') return `<b class="warn">⏱ ${esc(x.body)}</b>`;
    return esc(x.body);
  }
  async function side(el, meta, rid) {
    const [tl, files] = await Promise.all([api(`/api/m/${meta.model}/${rid}/timeline`), meta.attachments ? api(`/api/m/${meta.model}/${rid}/attachments`) : []]);
    el.innerHTML = `${meta.attachments ? `<section class="card pad"><h3>${t('files')} (${files.length})</h3><ul class="files">${files.map((f) => `<li>${f.status === 'ok'
        ? `<a href="/api/attachments/${f.id}">📎 ${esc(f.name)}</a>` : `<span>⚠ ${esc(f.name)}</span> <span class="pill warnp">${t('quarantined')}</span>`} <small class="sub">${Math.ceil(f.size / 1024)} KB · ${esc(f.author)}</small></li>`).join('')}</ul>
      <label class="btn" style="margin-top:8px">${t('upload')}<input type="file" id="up" hidden></label></section>` : ''}
      <section class="card pad"><h3>${t('timeline')}</h3><form id="nt" class="nt"><textarea name="body" placeholder="${t('addNote')}" required></textarea><button class="btn">${t('send')}</button></form>
      <ol class="tl">${tl.map((x) => `<li class="k-${esc(x.kind)}"><div>${lineOf(x)}</div><small class="sub">${esc(x.author || '')} · ${esc(String(x.at).replace('T', ' ').slice(0, 16))}</small></li>`).join('')}</ol></section>`;
    $('#nt', el).onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => { await api(`/api/m/${meta.model}/${rid}/timeline`, { method: 'POST', body: { body: e.target.body.value } }); side(el, meta, rid); }); };
    const up = $('#up', el);
    if (up) up.onchange = () => busy(up.parentElement, async () => {
      const f = up.files[0]; if (!f) return;
      const r = await xhr(`/api/m/${meta.model}/${rid}/attachments`, f, { 'Content-Type': f.type || 'application/octet-stream', 'X-Filename': encodeURIComponent(f.name) });
      toast(r.status === 'ok' ? t('saved') : t('quarantined'), r.status !== 'ok'); side(el, meta, rid);
    });
  }
  async function viewForm(main, app, meta, rid) {
    const isNew = rid === 'new';
    const rec = isNew ? {} : await api(`/api/m/${meta.model}/${rid}`);
    const opts = {};
    for (const f of meta.fields.filter((f) => f.kind === 'many2one' && !f.readonly)) opts[f.name] = await api(`/api/m/${f.comodel}/names`).catch(() => []);
    const wf = meta.workflow && meta.fields.find((f) => f.name === meta.workflow);
    const st = rec[meta.workflow];
    const linked = !isNew && rec._link;  // a copy of the integrated platform's record: read-only here
    const frozen = !isNew && meta.frozen;  // filled at creation; afterwards it changes by its buttons only
    const input = (f) => {
      const v = rec[f.name], req = f.required ? 'required' : '';
      if (f.readonly || linked || frozen) return `<div class="ro">${f.kind === 'json' ? `<pre>${esc(JSON.stringify(v, null, 1))}</pre>` : cell(f, v)}</div>`;
      if (f.kind === 'json') return `<textarea name="${f.name}" data-json class="mono" ${req}>${esc(v == null ? '' : JSON.stringify(v, null, 1))}</textarea>`;
      if (f.kind === 'text') return `<textarea name="${f.name}" ${req}>${esc(v)}</textarea>`;
      if (f.kind === 'boolean') return `<select name="${f.name}"><option value="false">—</option><option value="true" ${v ? 'selected' : ''}>✓</option></select>`;
      if (f.kind === 'selection') return `<select name="${f.name}" ${req}><option value=""></option>${f.options.map(([k, l]) => `<option value="${esc(k)}" ${v === k ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
      if (f.kind === 'many2one') return `<select name="${f.name}" ${req}><option value=""></option>${(opts[f.name] || []).map(([id, l]) => `<option value="${id}" ${v && v[0] === id ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
      const type = { integer: 'number', float: 'number', date: 'date', datetime: 'datetime-local' }[f.kind] || 'text';
      const val = f.kind === 'datetime' && v ? String(v).slice(0, 16) : v;
      return `<input name="${f.name}" type="${type}" ${f.kind === 'float' ? 'step="any"' : ''} value="${esc(val)}" ${req}>`;
    };
    const shown = meta.fields.filter((f) => !(isNew && f.readonly) && f.name !== meta.workflow);
    shown.sort((a, b) => (a.readonly ? 1 : 0) - (b.readonly ? 1 : 0));  // what the user fills first, then what the system keeps
    const nexts = wf && !isNew && !linked ? (wf.transitions[st] || []) : [];
    const applies = (w) => Object.entries(w || {}).every(([k, v]) => { const x = Array.isArray(rec[k]) ? rec[k][0] : rec[k]; const empty = x == null || x === '';
      return v === 'set' ? !empty : v === 'unset' ? empty : v.includes(x); });
    const acts = isNew || linked ? [] : (meta.actions || []).filter((a) => (!a.states || a.states.includes(st)) && (!a.admin || S.session.user.is_admin) && applies(a.when));
    main.innerHTML = `<div class="cp"><div class="crumbs"><a href="#/app/${app.key}/${meta.model}">${esc(meta.string)}</a> / ${isNew ? t('newRec') : esc(cell({ kind: 'char' }, Array.isArray(rec[meta.rec_name]) ? rec[meta.rec_name][1] : rec[meta.rec_name]))}</div></div>
      ${wf && !isNew ? `<div class="card pad wfbar"><div class="acts">${nexts.map((k) => `<button class="btn ${k === 'rejected' ? 'danger' : 'primary'}" data-move="${esc(k)}">${esc((wf.options.find((o) => o[0] === k) || [k, k])[1])}</button>`).join('')}
          ${acts.map((a) => `<button class="btn ${a.danger ? 'danger' : ''}" data-act="${esc(a.name)}">${esc(a.string)}</button>`).join('')}</div>
        <ol class="statusbar">${wf.options.filter(([k]) => k === st || !['rejected'].includes(k)).map(([k, l]) => `<li class="${k === st ? 'on' : ''}">${esc(l)}</li>`).join('')}</ol></div>` : ''}
      ${!wf && acts.length ? `<div class="card pad wfbar"><div class="acts">${acts.map((a) => `<button class="btn ${a.danger ? 'danger' : ''}" data-act="${esc(a.name)}">${esc(a.string)}</button>`).join('')}</div></div>` : ''}
      ${linked ? `<div class="banner"><span>🔗 ${t('linkedRO')}</span></div>` : ''}
      <div class="formgrid"><form class="card pad sheet" id="frm"><div class="fields">${shown.map((f) => `<label class="f ${['text', 'json'].includes(f.kind) ? 'wide' : ''}"><span class="${f.required ? 'req' : ''}">${esc(f.string)}${f.encrypted ? ` <span class="lock" title="${t('encrypted')}">🔒</span>` : ''}</span>${input(f)}</label>`).join('')}</div>
      ${linked || frozen ? '' : `<div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap"><button class="btn primary">${t('save')}</button><a class="btn" href="#/app/${app.key}/${meta.model}">${t('discard')}</a>
      ${isNew || meta.delete === 'nobody' || (meta.delete === 'admin' && !S.session.user.is_admin) ? '' : `<button type="button" class="btn danger" id="del" style="margin-inline-start:auto">${t('del')}</button>`}</div>`}</form>
      ${isNew ? '' : '<aside id="side" class="side"></aside>'}</div>`;
    if (!isNew) side($('#side'), meta, rid);
    $('#frm').onsubmit = (ev) => {
      ev.preventDefault();
      busy(ev.submitter, async () => {
        const body = Object.fromEntries(new FormData(ev.target));
        ev.target.querySelectorAll('[data-json]').forEach((el) => { try { body[el.name] = el.value.trim() ? JSON.parse(el.value) : null; } catch (e) { throw new Error(`JSON: ${e.message}`); } });
        if (isNew) { const r = await api(`/api/m/${meta.model}`, { method: 'POST', body }); location.hash = `#/app/${app.key}/${meta.model}/${r.id}`; }
        else { await api(`/api/m/${meta.model}/${rid}`, { method: 'PUT', body }); route(); }
        toast(t('saved'));
      });
    };
    main.querySelectorAll('[data-move]').forEach((b) => (b.onclick = () => busy(b, async () => {
      const label = b.textContent;
      if (!(await ask(`${t('moveTo')}: ${label}`, `<label class="f">${t('note')}<textarea id="mvn"></textarea></label>`, label, b.classList.contains('danger')))) return;
      await api(`/api/m/${meta.model}/${rid}/state`, { method: 'POST', body: { state: b.dataset.move, note: $('#mvn', $('#modal')).value } });
      toast(t('saved')); route();
    })));
    main.querySelectorAll('[data-act]').forEach((b) => (b.onclick = () => busy(b, async () => {
      const a = meta.actions.find((x) => x.name === b.dataset.act);
      const body = (await Promise.all(a.params.map((p) => paramsForm(p, rec)))).join('');
      const p = ask(a.string, body || `<p>${esc(a.confirm || '')}</p>`, a.string, a.danger);
      wireCard($('#modal'));
      if (!(await p)) return;
      const r = await api(`/api/m/${meta.model}/${rid}/do/${a.name}`, { method: 'POST', body: readParams($('#modal'), a.params) });
      if (r.result && r.result.band) showOutcome(r.result); else toast(t('saved'));
      if (r.result && r.result.id) { location.hash = `#/app/${app.key}/${meta.model}/${r.result.id}`; return; }
      viewForm(main, app, meta, rid);
    })));
    $('#del')?.addEventListener('click', async (e) => {
      if (!(await ask(t('del'), '', t('del'), true))) return;
      busy(e.currentTarget, async () => { await api(`/api/m/${meta.model}/${rid}`, { method: 'DELETE' }); location.hash = `#/app/${app.key}/${meta.model}`; });
    });
  }

  // ------------------------------------------------------------------ map and pivot: governorate › delegation › sector
  const NEXT = { governorate: 'delegation', delegation: 'sector' };
  async function viewMap(main, app, meta) {
    if (S.mapModel !== meta.model) { S.mapPath = []; S.mapModel = meta.model; }  // [{level, code, name}] of the areas opened
    const cur = S.mapPath[S.mapPath.length - 1];
    const level = cur ? NEXT[cur.level] : 'governorate', parent = cur?.code || '';
    const measures = [{ model: meta.model, via: '', col: 'kind', name: { ar: meta.string, fr: meta.string, en: meta.string } }, ...(app.measures || [])];
    const mi = Math.min(S.measure || 0, measures.length - 1), ms = measures[mi];
    const qs = (o) => new URLSearchParams(Object.fromEntries(Object.entries(o).filter(([, v]) => v))).toString();
    const [shp, mp, pv] = await Promise.all([api(`/api/geo/shapes?${qs({ level, parent })}`), api(`/api/map/${meta.model}?${qs({ level, parent })}`),
      api(`/api/pivot/${ms.model}?${qs({ level, parent, via: ms.via, col: ms.col })}`)]);
    const counts = Object.fromEntries(pv.rows.map((r) => [r.code, r.total]));
    const max = Math.max(1, ...Object.values(counts));
    // projection: equirectangular at 34°N, fitted to the box
    const k = Math.cos((34 * Math.PI) / 180);
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    shp.forEach((s) => s.rings.forEach((r) => r.forEach(([x, y]) => { x0 = Math.min(x0, x * k); x1 = Math.max(x1, x * k); y0 = Math.min(y0, -y); y1 = Math.max(y1, -y); })));
    const W = 600, H = Math.max(300, Math.min(760, (W * (y1 - y0)) / Math.max(1e-6, x1 - x0))), sc = Math.min(W / (x1 - x0), H / (y1 - y0)) * 0.96;
    const px = (x, y) => [((x * k - x0) * sc + (W - (x1 - x0) * sc) / 2).toFixed(1), ((-y - y0) * sc + (H - (y1 - y0) * sc) / 2).toFixed(1)];
    const fill = (n) => (n ? `color-mix(in srgb, var(--red) ${Math.round(18 + 72 * (n / max))}%, var(--card))` : 'var(--tint)');
    const paths = shp.map((s) => `<path class="area" data-code="${esc(s.code)}" data-name="${esc(s.name)}" d="${s.rings.map((r) => 'M' + r.map(([x, y]) => px(x, y).join(',')).join('L') + 'Z').join('')}"
      fill="${fill(counts[s.code])}"><title>${esc(s.name)}: ${counts[s.code] || 0}</title></path>`).join('');
    const dots = mp.points.map((p) => { const [x, y] = px(p.lon, p.lat); return `<a href="#/app/${app.key}/${meta.model}/${p.id}"><circle cx="${x}" cy="${y}" r="4.5" class="dot"><title>${esc(p.label)}</title></circle></a>`; }).join('');
    const crumbs = [`<a href="#" data-up="0">${t('country')}</a>`, ...S.mapPath.map((p, i) => i === S.mapPath.length - 1 ? `<b>${esc(p.name)}</b>` : `<a href="#" data-up="${i + 1}">${esc(p.name)}</a>`)].join(' › ');
    const cols = pv.cols.filter(([kk]) => pv.rows.some((r) => r.cells[kk]));
    const colTot = (kk) => pv.rows.reduce((a, r) => a + (r.cells[kk] || 0), 0);
    main.innerHTML = `<div class="cp"><div class="crumbs">${esc(meta.string)}</div><div class="search">
        <div class="seg"><button id="toList">${t('listV')}</button><button class="on">${t('mapV')}</button></div>
        ${measures.length > 1 ? `<div class="seg">${measures.map((m, i) => `<button data-m="${i}" class="${i === mi ? 'on' : ''}">${esc(nm(m.name))}</button>`).join('')}</div>` : ''}</div></div>
      <p class="sub" style="margin:0 0 10px">${crumbs} · ${t('lv_' + level)}</p>
      <div class="mapgrid"><div class="card pad"><svg class="tnmap" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(meta.string)}">${paths}${dots}</svg>
        <p class="credit">${t('credit')}</p></div>
      <div class="card scroll"><table class="tbl pivot"><thead><tr><th>${t('lv_' + level)}</th>${cols.map(([, l]) => `<th>${esc(l)}</th>`).join('')}<th>${t('total')}</th></tr></thead>
        <tbody>${pv.rows.map((r) => `<tr data-code="${esc(r.code)}" data-name="${esc(r.name)}"><td>${esc(r.name)}</td>${cols.map(([kk]) => `<td>${r.cells[kk] || ''}</td>`).join('')}<td><b>${r.total}</b></td></tr>`).join('') || `<tr><td colspan="9" class="empty">${t('none')}</td></tr>`}</tbody>
        <tfoot><tr><th>${t('total')}</th>${cols.map(([kk]) => `<th>${colTot(kk)}</th>`).join('')}<th>${pv.total}</th></tr></tfoot></table></div></div>`;
    const open = (code, name) => { if (NEXT[level]) { S.mapPath.push({ level, code, name }); route(); } };
    main.querySelectorAll('.area').forEach((a) => (a.onclick = () => open(a.dataset.code, a.dataset.name)));
    main.querySelectorAll('.pivot tbody tr[data-code]').forEach((r) => (r.onclick = () => open(r.dataset.code, r.dataset.name)));
    main.querySelectorAll('[data-up]').forEach((a) => (a.onclick = (e) => { e.preventDefault(); S.mapPath = S.mapPath.slice(0, +a.dataset.up); route(); }));
    main.querySelectorAll('[data-m]').forEach((b) => (b.onclick = () => { S.measure = +b.dataset.m; route(); }));
    $('#toList').onclick = () => { S.view = 'list'; route(); };
  }

  // ------------------------------------------------------------------ the mother panel
  async function viewMother(main, app) {
    const st = await api('/api/admin/state');
    const names = Object.fromEntries(Object.entries(st.names).map(([k, n]) => [k, nm(n)]));
    main.innerHTML = `<h1>${esc(nm(app.name))}</h1><p class="sub">${esc(nm(app.summary))}</p>
      <div class="card pad" style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:14px">
        <div><b>${st.revealed ? t('revealedOk') : t('notRevealed')}</b><div class="sub" style="margin:0">${Object.keys(st.installed).length} ${t('installed')}</div></div>
        ${st.revealed ? '<span class="pill ok">✓</span>' : `<button class="btn gold" id="rev">${t('reveal')}</button>`}</div>
      <div class="kpis" style="margin-bottom:14px">${Object.entries(st.installed).filter(([k]) => k !== 'base').map(([k, v]) => `<div class="card pad kpi"><img src="/api/addons/${k}/icon.svg" alt=""><span>${esc(names[k] || k)}<br><span class="sub">${t('version')} ${esc(v)}</span></span></div>`).join('')}</div>
      <h2>${t('history')}</h2><div class="card scroll"><table class="tbl"><thead><tr><th>⌚</th><th></th><th></th><th>${t('version')}</th><th>👤</th></tr></thead><tbody>
      ${st.history.map((h) => `<tr><td dir="ltr">${esc(String(h.at).replace('T', ' ').slice(0, 16))}</td><td><span class="pill">${esc(h.action)}</span></td><td>${esc(h.addon)}</td><td dir="ltr">${esc(h.from_version || '')}${h.from_version && h.to_version ? ' → ' : ''}${esc(h.to_version || '')}</td><td>${esc(h.by || '')}</td></tr>`).join('')}</tbody></table></div>`;
    $('#rev')?.addEventListener('click', (e) => busy(e.currentTarget, async () => {
      if (!(await ask(t('reveal'), `<p>${Object.keys(st.installed).map((k) => esc(names[k] || k)).join('، ')}</p>`))) return;
      const r = await api('/api/admin/reveal', { method: 'POST', body: {} }); if (!r.ok) throw new Error(r.errors.join(' ')); S.session.revealed = true; toast(t('revealedOk')); viewApp('admin');
    }));
  }

  // ------------------------------------------------------------------ accounts (settings)
  async function viewUsers() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_users') }) + '<main></main>'; wireTop();
    const users = await api('/api/users');
    S.govs = S.govs || (await api('/api/m/base.governorate?limit=40').catch(() => ({ records: [] }))).records;
    const grantable = S.apps.filter((a) => !['admin', 'settings'].includes(a.key));
    const main = $('main');
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('users')}</div><button class="btn primary" id="add">${t('addUser')}</button></div>
      <div class="card scroll"><table class="tbl"><thead><tr><th>${t('name')}</th><th>${t('email')}</th><th>${t('room')}</th><th>${t('channel')}</th><th>${t('apps')}</th></tr></thead><tbody>
      ${users.map((u) => `<tr data-id="${u.id}"><td>${esc(u.name)} ${u.is_admin ? `<span class="pill fix">${t('admin')}</span>` : ''}</td><td dir="ltr">${esc(u.login)}</td><td>${u.room === 'central' ? t('central') : esc((S.govs.find((g) => g.code === u.room) || {}).name || u.room)}</td><td>${u.channel === 'phone' ? t('byPhone') : t('byEmail')}</td>
      <td>${u.is_admin ? t('all') : u.apps.map((k) => `<img src="/api/addons/${k}/icon.svg" alt="${esc(k)}" title="${esc(k)}" width="24" height="24">`).join(' ') || '—'}</td></tr>`).join('')}</tbody></table></div>`;
    const form = (u = {}) => `<label class="f">${t('name')}<input name="name" value="${esc(u.name)}" required></label>
      ${u.id ? '' : `<label class="f">${t('email')}<input name="login" type="email" required dir="ltr"></label><label class="f">${t('password')}<input name="password" type="password" minlength="10" required></label>`}
      <label class="f">${t('phone')}<input name="phone" value="${esc(u.phone)}" dir="ltr"></label>
      <label class="f">${t('channel')}<select name="channel"><option value="email">${t('byEmail')}</option><option value="phone" ${u.channel === 'phone' ? 'selected' : ''}>${t('byPhone')}</option></select></label>
      <p><b>${t('apps')}</b></p><div class="checks">${grantable.map((a) => `<label><input type="checkbox" name="apps" value="${a.key}" ${(u.apps || []).includes(a.key) ? 'checked' : ''}><img src="/api/addons/${a.key}/icon.svg" alt="" width="22">${esc(nm(a.name))}</label>`).join('')}</div>`;
    const edit = async (u) => {
      const m = $('#modal');
      m.innerHTML = `<form class="card" style="max-height:90vh;overflow:auto;width:min(720px,100%)"><h2>${u ? esc(u.name) : t('addUser')}</h2>${form(u || {})}<p class="err" id="ue"></p>
        <div class="row"><button type="button" class="btn" data-x>${t('cancel')}</button><button class="btn primary">${t('save')}</button></div></form>`;
      m.hidden = false; m.onclick = (e) => { if (e.target === m || e.target.closest('[data-x]')) m.hidden = true; };
      $('form', m).onsubmit = async (ev) => {
        ev.preventDefault(); const fd = new FormData(ev.target); const body = Object.fromEntries(fd); body.apps = fd.getAll('apps');
        try { if (u) await api(`/api/users/${u.id}`, { method: 'PUT', body }); else await api('/api/users', { method: 'POST', body }); m.hidden = true; toast(t('saved')); viewUsers(); }
        catch (e) { $('#ue').textContent = e.message; }
      };
    };
    $('#add').onclick = () => edit(null);
    main.querySelectorAll('tr[data-id]').forEach((tr) => (tr.onclick = () => { const u = users.find((x) => x.id === +tr.dataset.id); if (!u.is_admin) edit(u); }));
  }

  // ------------------------------------------------------------------ security and sign-in (settings)
  async function viewSecurity() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_security') }) + '<main></main>'; wireTop();
    const [st, log, gr, govs] = await Promise.all([api('/api/security'), api('/api/security/logins?limit=200'), api('/api/security/grants'),
      api('/api/m/base.governorate?limit=50').then((r) => r.records).catch(() => [])]);
    const sysName = (k) => nm((S.apps.find((x) => x.key === k) || { name: k }).name);
    const p = st.policy, main = $('main');
    const sf = (a) => (a.second_factor === 'key' ? `<span class="pill ok">${t('sf_key')} · ${a.keys}</span>` : a.second_factor === 'app' ? `<span class="pill ok">${t('sf_app')}</span>` : `<span class="pill${a.required ? ' warn' : ''}">${t('sf_' + a.second_factor)}${a.required ? ' · ' + t('required') : ''}</span>`);
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('security')}</div></div>
      <form class="card pad" id="pol" style="margin-bottom:14px"><h2>${t('policy')}</h2>
        <label class="f">${t('totpReq')}<select name="totp_required">${['staff', 'all', 'admins', 'off'].map((m) => `<option value="${m}" ${p.totp_required === m ? 'selected' : ''}>${t('m_' + m)}</option>`).join('')}</select></label>
        <label class="f">${t('maxFail')}<input name="max_failures" type="number" min="3" max="20" value="${esc(p.max_failures)}"></label>
        <label class="f">${t('lockMin')}<input name="lock_minutes" type="number" min="1" max="1440" value="${esc(p.lock_minutes)}"></label>
        <h2>${t('idp')}</h2><p class="sub">${t('idpNote')}</p>
        <label class="f">${t('idpIssuer')}<input name="oidc_issuer" dir="ltr" value="${esc(p.oidc_issuer)}" placeholder="https://…/realms/…"></label>
        <label class="f">${t('idpClient')}<input name="oidc_client_id" dir="ltr" value="${esc(p.oidc_client_id)}"></label>
        <label class="f">${t('idpLabel')}<input name="oidc_label" value="${esc(p.oidc_label)}"></label>
        <p class="sub">${t('idpSecret')}: <b>${st.oidc_secret ? t('present') : t('absent')}</b> · ${t('idpRedirect')}: <bdi dir="ltr"><code>${esc(st.redirect_uri)}</code></bdi></p>
        <label><input type="checkbox" name="oidc_enabled" ${p.oidc_enabled ? 'checked' : ''}> ${t('idpOn')}</label>
        <p class="err" id="pe"></p><div class="row"><button class="btn primary">${t('save')}</button></div></form>
      <h2>${t('users')}</h2><div class="card scroll" style="margin-bottom:14px"><table class="tbl"><thead><tr><th>${t('name')}</th><th>${t('email')}</th><th>${t('sf')}</th><th>${t('recLeft')}</th><th></th></tr></thead><tbody>
      ${st.accounts.map((a) => `<tr><td>${esc(a.name)} ${a.is_admin ? `<span class="pill fix">${t('admin')}</span>` : ''}</td><td dir="ltr">${esc(a.login)}</td><td>${sf(a)} ${a.locked ? `<span class="pill bad">${t('locked')} · ${a.locked}′</span>` : ''}</td>
        <td>${a.second_factor === 'app' || a.second_factor === 'key' ? a.recovery_left : '—'}</td><td style="white-space:nowrap">${a.locked ? `<button class="btn" data-unlock="${a.id}">${t('unlock')}</button>` : ''}
        ${a.second_factor !== 'none' && a.id !== S.session.user.id ? `<button class="btn danger" data-reset="${a.id}">${t('reset2')}</button>` : ''}</td></tr>`).join('')}</tbody></table></div>
      <h2>${t('grants')}</h2><p class="sub">${t('grantsSub')}</p>
      <form class="card pad" id="gf" style="margin-bottom:10px;display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));align-items:end">
        <label class="f">${t('grantWho')}<select name="user_id" required><option value=""></option>${st.accounts.filter((a) => !a.is_admin).map((a) => `<option value="${a.id}">${esc(a.name)} · ${esc(a.login)}</option>`).join('')}</select></label>
        <label class="f">${t('grantRoom')}<select name="room"><option value="">${t('noRoom')}</option><option value="central">central</option>${govs.map((g) => `<option value="${esc(g.code)}">${esc(g.code)} · ${esc(g.name)}</option>`).join('')}</select></label>
        <label class="f">${t('grantHours')}<input name="hours" type="number" min="0.25" max="72" step="0.25" value="8" required></label>
        <fieldset class="f" style="grid-column:1/-1;border:0;padding:0;margin:0"><span>${t('grantApps')}</span><div style="display:flex;flex-wrap:wrap;gap:6px 16px">${S.apps.filter((a) => !['settings', 'admin'].includes(a.key)).map((a) => `<label style="display:inline-flex;gap:6px;align-items:center"><input type="checkbox" name="apps" value="${esc(a.key)}" style="width:auto;min-height:0;margin:0"> ${esc(nm(a.name))}</label>`).join('')}</div></fieldset>
        <label class="f" style="grid-column:1/-1">${t('grantReason')}<textarea name="reason" required minlength="10"></textarea></label>
        <p class="err" id="ge" style="grid-column:1/-1"></p><div class="row" style="grid-column:1/-1"><button class="btn primary">${t('grantGive')}</button></div></form>
      <div class="card scroll" style="margin-bottom:14px"><table class="tbl"><thead><tr><th>${t('grantWho')}</th><th>${t('grantApps')}</th><th>${t('grantRoom')}</th><th>${t('grantUntil')}</th><th>${t('grantReason')}</th><th>${t('grantBy')}</th><th></th></tr></thead><tbody>
      ${gr.map((g) => `<tr><td>${esc(g.name)}<br><small dir="ltr">${esc(g.login)}</small></td><td>${esc(g.apps.map(sysName).join('، ')) || '—'}</td><td>${esc(g.room || '—')}</td>
        <td dir="ltr">${esc(String(g.until).replace('T', ' ').slice(0, 16))}</td><td>${esc(g.reason)}</td><td dir="ltr">${esc(g.by_login)}${g.revoked_by ? `<br><small>✕ ${esc(g.revoked_by)}</small>` : ''}</td>
        <td style="white-space:nowrap"><span class="pill ${g.state === 'active' ? 'warn' : g.state === 'revoked' ? 'bad' : ''}">${t('g_' + g.state)}</span> ${g.state === 'active' ? `<button class="btn danger" data-revoke="${g.id}">${t('revoke')}</button>` : ''}</td></tr>`).join('') || `<tr><td colspan="7" class="sub">—</td></tr>`}</tbody></table></div>
      <h2>${t('logins')}</h2><div class="card scroll"><table class="tbl"><thead><tr><th>⌚</th><th>${t('email')}</th><th>${t('method')}</th><th>${t('step')}</th><th>${t('result')}</th><th>${t('ip')}</th></tr></thead><tbody>
      ${log.map((r) => `<tr><td dir="ltr">${esc(String(r.at).replace('T', ' ').slice(0, 19))}</td><td dir="ltr">${esc(r.login)}</td><td>${esc(r.method)}</td><td>${esc(r.step)}</td>
        <td><span class="pill ${r.result === 'ok' ? 'ok' : r.result === 'locked' || r.result === 'refused' ? 'bad' : 'warn'}">${esc(r.result)}</span></td><td dir="ltr" title="${esc(r.agent || '')}">${esc(r.ip || '')}</td></tr>`).join('')}</tbody></table></div>`;
    $('#pol').onsubmit = async (ev) => {
      ev.preventDefault(); const fd = new FormData(ev.target); const body = Object.fromEntries(fd);
      body.oidc_enabled = fd.has('oidc_enabled'); body.max_failures = +body.max_failures; body.lock_minutes = +body.lock_minutes;
      try { await api('/api/security', { method: 'PUT', body }); toast(t('saved')); viewSecurity(); } catch (e) { $('#pe').textContent = e.message; }
    };
    $('#gf').onsubmit = async (ev) => {
      ev.preventDefault(); const fd = new FormData(ev.target);
      const body = { user_id: +fd.get('user_id'), room: fd.get('room') || null, hours: +fd.get('hours'), reason: fd.get('reason'), apps: fd.getAll('apps') };
      try { await api('/api/security/grants', { method: 'POST', body }); toast(t('saved')); viewSecurity(); } catch (e) { $('#ge').textContent = e.message; }
    };
    main.querySelectorAll('[data-revoke]').forEach((b) => (b.onclick = () => busy(b, async () => {
      if (!(await ask(t('revoke'), `<p>${t('revokeQ')}</p>`, t('revoke'), true))) return;
      await api(`/api/security/grants/${b.dataset.revoke}/revoke`, { method: 'POST' }); toast(t('saved')); viewSecurity();
    })));
    main.querySelectorAll('[data-unlock]').forEach((b) => (b.onclick = () => busy(b, async () => { await api(`/api/security/accounts/${b.dataset.unlock}/unlock`, { method: 'POST' }); toast(t('saved')); viewSecurity(); })));
    main.querySelectorAll('[data-reset]').forEach((b) => (b.onclick = () => busy(b, async () => {
      if (!(await ask(t('reset2'), `<p>${t('reset2Q')}</p>`, t('reset2'), true))) return;
      await api(`/api/security/accounts/${b.dataset.reset}/reset`, { method: 'POST' }); toast(t('saved')); viewSecurity();
    })));
  }

  // ------------------------------------------------------------------ my security keys (every account)
  async function viewKeys() {
    root.innerHTML = topbar() + '<main></main>'; wireTop();
    const keys = await api('/api/auth/keys'), main = $('main');
    const when = (v) => (v ? `<bdi dir="ltr">${esc(String(v).replace('T', ' ').slice(0, 16))}</bdi>` : '—');
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('keys')}</div></div><p class="sub">${t('keysSub')}</p>
      <form class="card pad" id="kf" style="margin-bottom:14px;display:flex;gap:10px;align-items:end;flex-wrap:wrap">
        <label class="f" style="flex:1;min-width:220px">${t('keyName')}<input name="name" maxlength="64" required></label>
        <button class="btn primary">${svg(I.key).replace('<svg', '<svg width="18" height="18" fill="currentColor" style="vertical-align:middle"')} ${t('keyAdd')}</button>
        <p class="err" id="ke" style="flex-basis:100%"></p></form><div id="rc"></div>
      <div class="card scroll"><table class="tbl"><thead><tr><th>${t('name')}</th><th>${t('keyWhen')}</th><th>${t('lastUsed')}</th><th></th></tr></thead><tbody>
      ${keys.map((k) => `<tr><td>${esc(k.name)}</td><td>${when(k.created)}</td><td>${when(k.last_used)}</td>
        <td><button class="btn danger" data-del="${k.id}">${t('remove')}</button></td></tr>`).join('') || `<tr><td colspan="4" class="sub">—</td></tr>`}</tbody></table></div>`;
    $('#kf').onsubmit = (ev) => { ev.preventDefault(); const b = ev.target.querySelector('button'); busy(b, async () => {
      try {
        const r = await keyRegister(new FormData(ev.target).get('name'));
        toast(t('saved')); await viewKeys();
        if (r.recovery.length) $('#rc').innerHTML = `<div class="card pad" style="margin-bottom:14px">${recoveryHtml(r.recovery)}</div>`;
      } catch (e) { $('#ke').textContent = e.message; }
    }); };
    main.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => busy(b, async () => {
      if (!(await ask(t('remove'), `<p>${t('keyRemoveQ')}</p>`, t('remove'), true))) return;
      await api(`/api/auth/keys/${b.dataset.del}`, { method: 'DELETE' }); toast(t('saved')); viewKeys();
    })));
  }

  // ------------------------------------------------------------------ the queue of events between the systems (administrator)
  async function viewBridge() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_bridge') }) + '<main></main>'; wireTop();
    const st = await api('/api/bridge?limit=100'), main = $('main');
    const when = (v) => `<bdi dir="ltr">${esc(String(v || '').replace('T', ' ').slice(0, 19))}</bdi>`;
    const pill = (s) => `<span class="pill ${['sent', 'received'].includes(s) ? 'ok' : ['failed', 'refused'].includes(s) ? 'bad' : 'warn'}">${t('br_' + s)}</span>`;
    const n = (k) => st.counts[k] || 0;
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('brT')}</div><div class="row"><button class="btn" id="brNow">${t('evNow')}</button></div></div>
      <p class="sub">${t('brSub')}</p>
      <div class="banner ${st.enabled ? '' : 'warn'}"><span>${st.enabled ? '● ' + t('brOn') : '○ ' + t('brOff')}</span></div>
      <div class="kpis" style="margin:14px 0">${[['in:received', 'brDir_in', 'br_received'], ['in:refused', 'brDir_in', 'br_refused'], ['out:pending', 'brDir_out', 'br_pending'], ['out:sent', 'brDir_out', 'br_sent'], ['out:failed', 'brDir_out', 'br_failed']]
        .map(([k, d, s]) => `<div class="card pad"><div class="sub">${t(d)} · ${t(s)}</div><b style="font-size:1.6rem">${n(k)}</b></div>`).join('')}</div>
      <div class="card pad" style="margin-bottom:14px"><table class="tbl"><tbody>
        <tr><th>${t('brUrl')}</th><td dir="ltr" style="text-align:right"><code>${esc(st.url || '—')}</code></td></tr>
        <tr><th>${t('brKey')}</th><td dir="ltr" style="text-align:right"><code>${esc(st.key_id || '—')}</code></td></tr>
        <tr><th>${t('brCert')}</th><td>${st.client_certificate ? t('yesW') : t('noW')}</td></tr></tbody></table></div>
      <h2>${t('brHandlers')}</h2><div class="card scroll" style="margin-bottom:14px"><table class="tbl"><thead><tr><th>${t('brEvent')}</th><th>${t('evFn')}</th></tr></thead><tbody>
      ${Object.entries(st.handlers).map(([e, f]) => `<tr><td dir="ltr" style="text-align:right"><code>${esc(e)}</code></td><td dir="ltr" style="text-align:right"><code>${esc(f)}</code></td></tr>`).join('') || '<tr><td colspan="2" class="sub">—</td></tr>'}</tbody></table></div>
      <h2>${t('evLatest')}</h2><div class="card scroll"><table class="tbl"><thead><tr><th>⌚</th><th>${t('brDir')}</th><th>${t('brEvent')}</th><th>${t('evAttempts')}</th><th>${t('evError')}</th><th></th></tr></thead><tbody>
      ${st.latest.map((x) => `<tr><td>${when(x.at)}</td><td>${t('brDir_' + x.direction)}</td><td dir="ltr" style="text-align:right"><code>${esc(x.event || '—')}</code></td><td>${pill(x.state)} ${x.attempts ?? ''}</td>
        <td dir="ltr" style="max-width:380px;text-align:right"><small>${esc(x.error || '')}</small></td><td>${x.direction === 'out' && x.state === 'failed' ? `<button class="btn" data-retry="${x.id}">${t('evRetry')}</button>` : ''}</td></tr>`).join('') || '<tr><td colspan="6" class="sub">—</td></tr>'}</tbody></table></div>`;
    $('#brNow').onclick = () => busy($('#brNow'), async () => { await api('/api/bridge/deliver', { method: 'POST' }); toast(t('saved')); viewBridge(); });
    main.querySelectorAll('[data-retry]').forEach((b) => (b.onclick = () => busy(b, async () => { await api(`/api/bridge/${b.dataset.retry}/retry`, { method: 'POST' }); toast(t('saved')); viewBridge(); })));
  }

  async function viewMobile() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_mobile') }) + '<main></main>'; wireTop();
    const st = await api('/api/mobile'), main = $('main');
    const names = Object.fromEntries((await Promise.all(st.offline.map((m) => api(`/api/m/${m}/fields`).catch(() => null)))).filter(Boolean).map((f) => [f.model, f.string]));
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('mobT')}</div><div class="row"><button class="btn primary" id="mobInst" ${installPrompt ? '' : 'hidden'}>${t('mobInstall')}</button></div></div>
      <p class="sub">${t('mobSub')}</p>
      ${st.secure ? '' : `<div class="banner warn"><span>⚠ ${t('mobHttp')}</span></div>`}
      <div class="mob">
        <div class="card pad mob-qr"><div class="qr">${st.qr}</div><div class="sub">${t('mobScan')}</div><code dir="ltr">${esc(st.url)}</code></div>
        <div class="card pad"><ol class="howto"><li>${t('mobAndroid')}</li><li>${t('mobIos')}</li><li>${t('mobSign')}</li></ol>
          <h2>${t('mobKeptT')}</h2><ul class="list-plain">${st.offline.map((m) => `<li>${esc(names[m] || m)}</li>`).join('') || '<li>—</li>'}</ul>
          <p class="sub">${t('mobKept').replace('{h}', st.keep_hours)}</p>
          <p class="sub">${t('mobVer')} <bdi dir="ltr">${esc(st.version)}</bdi></p></div>
      </div>`;
    $('#mobInst').onclick = async () => { if (!installPrompt) return; installPrompt.prompt(); await installPrompt.userChoice.catch(() => null); installPrompt = null; $('#mobInst').hidden = true; };
  }

  async function viewEvents() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_events') }) + '<main></main>'; wireTop();
    const st = await api('/api/events?limit=100'), main = $('main');
    const sys = (k) => esc(nm((S.apps.find((x) => x.key === k) || { name: k }).name));
    const when = (v) => `<bdi dir="ltr">${esc(String(v || '').replace('T', ' ').slice(0, 19))}</bdi>`;
    const pill = (s) => `<span class="pill ${s === 'done' ? 'ok' : s === 'failed' ? 'bad' : 'warn'}">${t('ev_' + s)}</span>`;
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('evT')}</div><div class="row"><button class="btn" id="evNow">${t('evNow')}</button></div></div>
      <p class="sub">${t('evSub')}</p>
      <div class="kpis" style="margin-bottom:14px">${['pending', 'done', 'failed'].map((k) => `<div class="card pad"><div class="sub">${t('ev_' + k)}</div><b style="font-size:1.6rem">${st.counts[k] || 0}</b></div>`).join('')}</div>
      <h2>${t('evSubs')}</h2><div class="card scroll" style="margin-bottom:14px"><table class="tbl"><thead><tr><th>${t('evSys')}</th><th>${t('evTopic')}</th><th>${t('evFn')}</th></tr></thead><tbody>
      ${st.subscriptions.map((x) => `<tr><td>${sys(x.addon)}</td><td dir="ltr" style="text-align:right"><code>${esc(x.topic)}</code></td><td dir="ltr" style="text-align:right"><code>${esc(x.function)}</code></td></tr>`).join('') || '<tr><td colspan="3" class="sub">—</td></tr>'}</tbody></table></div>
      <h2>${t('evFailing')}</h2><div class="card scroll" style="margin-bottom:14px"><table class="tbl"><thead><tr><th>⌚</th><th>${t('evTopic')}</th><th>${t('evSys')}</th><th>${t('evAttempts')}</th><th>${t('evError')}</th><th></th></tr></thead><tbody>
      ${st.failing.map((x) => `<tr><td>${when(x.event_at)}</td><td dir="ltr" style="text-align:right"><code>${esc(x.topic)}</code> #${esc(x.res_id ?? '')}</td><td>${sys(x.addon)}</td><td>${pill(x.state)} ${x.attempts}</td>
        <td dir="ltr" style="max-width:420px;text-align:right"><small>${esc(x.error || '')}</small></td><td>${x.state === 'failed' ? `<button class="btn" data-retry="${x.id}">${t('evRetry')}</button>` : ''}</td></tr>`).join('') || '<tr><td colspan="6" class="sub">—</td></tr>'}</tbody></table></div>
      <h2>${t('evLatest')}</h2><div class="card scroll"><table class="tbl"><thead><tr><th>⌚</th><th>${t('evTopic')}</th><th>${t('evRecord')}</th><th>${t('evSys')}</th></tr></thead><tbody>
      ${st.latest.map((e) => `<tr><td>${when(e.at)}</td><td dir="ltr" style="text-align:right"><code>${esc(e.topic)}</code></td><td dir="ltr" style="text-align:right">${e.res_id ? `<a href="#/app/${esc(e.topic.split('.')[0])}/${esc(e.model)}/${e.res_id}">#${e.res_id}</a>` : '—'}</td>
        <td>${e.deliveries.map((d) => `${sys(d.addon)} ${pill(d.state)}`).join(' ')}</td></tr>`).join('') || '<tr><td colspan="4" class="sub">—</td></tr>'}</tbody></table></div>`;
    $('#evNow').onclick = () => busy($('#evNow'), async () => { await api('/api/events/dispatch', { method: 'POST' }); toast(t('saved')); viewEvents(); });
    main.querySelectorAll('[data-retry]').forEach((b) => (b.onclick = () => busy(b, async () => { await api(`/api/events/deliveries/${b.dataset.retry}/retry`, { method: 'POST' }); toast(t('saved')); viewEvents(); })));
  }

  // ------------------------------------------------------------------ the audit log of the changes (administrator)
  async function viewAudit() {
    S.apps = await api('/api/apps');
    const app = S.apps.find((a) => a.key === 'settings');
    root.innerHTML = topbar({ app, menus: appMenus(app, '_audit') }) + '<main></main>'; wireTop();
    const q = new URLSearchParams(location.hash.split('?')[1] || '');
    const main = $('main');
    const ops = ['create', 'write', 'delete', 'wipe', 'account', 'store'];
    const arrow = document.documentElement.dir === 'rtl' ? '←' : '→';  // from the value before to the value after
    const fmt = (v) => (v === null || v === undefined ? '∅' : typeof v === 'object' ? JSON.stringify(v) : String(v));
    main.innerHTML = `<div class="cp"><div class="crumbs">${t('audit')}</div></div><p class="sub">${t('auditSub')}</p>
      <form class="card pad" id="af" style="margin-bottom:14px;display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));align-items:end">
        <label class="f">${t('sysL')}<select name="addon"><option value="">${t('allSystems')}</option>${S.apps.map((a) => `<option value="${esc(a.key)}" ${q.get('addon') === a.key ? 'selected' : ''}>${esc(nm(a.name))}</option>`).join('')}</select></label>
        <label class="f">${t('opL')}<select name="op"><option value="">${t('allOps')}</option>${ops.map((o) => `<option value="${o}" ${q.get('op') === o ? 'selected' : ''}>${t('op_' + o)}</option>`).join('')}</select></label>
        <label class="f">${t('email')}<input name="login" dir="ltr" value="${esc(q.get('login') || '')}"></label>
        <label class="f">${t('since')}<input name="since" type="date" value="${esc(q.get('since') || '')}"></label>
        <label class="f">${t('until')}<input name="until" type="date" value="${esc(q.get('until') || '')}"></label>
        <input type="hidden" name="model" value="${esc(q.get('model') || '')}"><input type="hidden" name="res_id" value="${esc(q.get('res_id') || '')}">
        <div class="row" style="gap:8px;grid-column:1/-1;flex-wrap:wrap;align-items:center"><button class="btn primary">${t('filter')}</button><a class="btn" id="csv">${t('downloadCsv')}</a>
        <button class="btn" type="button" id="vf">${t('verify')}</button><span id="vr"></span></div></form>
      <div class="card scroll"><table class="tbl"><thead><tr><th>#</th><th>⌚</th><th>${t('who')}</th><th>${t('ip')}</th><th>${t('record')}</th><th></th><th>${t('changes')}</th></tr></thead><tbody id="ab"></tbody></table></div>
      <div class="row" style="margin-top:10px"><span class="sub" id="an"></span><button class="btn" id="am" hidden>${t('more')}</button></div>`;
    const params = () => { const fd = new FormData($('#af')); const o = {}; fd.forEach((v, k) => { if (v) o[k] = v; }); return new URLSearchParams(o); };
    let offset = 0;
    const load = async (more) => {
      offset = more ? offset + 200 : 0;
      const p = params(); p.set('limit', 200); p.set('offset', offset);
      const r = await api('/api/audit?' + p);
      const rows = r.lines.map((l) => `<tr><td>${l.id}</td><td dir="ltr">${esc(String(l.at).replace('T', ' ').slice(0, 19))}</td><td dir="ltr">${esc(l.login || '')}</td><td dir="ltr">${esc(l.ip || '')}</td>
        <td dir="ltr">${esc(l.model || l.addon || '')}${l.res_id ? ' #' + l.res_id : ''}</td><td><span class="pill ${l.op === 'delete' || l.op === 'wipe' ? 'bad' : l.op === 'account' ? 'warn' : l.op === 'create' ? 'ok' : ''}">${t('op_' + l.op)}</span></td>
        <td>${Object.entries(l.changes || {}).map(([k, [a, b]]) => `<div><b dir="ltr">${esc(k)}</b>: <bdi dir="auto">${esc(fmt(a))}</bdi> ${arrow} <bdi dir="auto">${esc(fmt(b))}</bdi></div>`).join('') || '—'}</td></tr>`).join('');
      if (more) $('#ab').insertAdjacentHTML('beforeend', rows); else $('#ab').innerHTML = rows || `<tr><td colspan="7">${t('none')}</td></tr>`;
      $('#an').textContent = `${Math.min(offset + r.lines.length, r.total)} / ${r.total}`;
      $('#am').style.display = offset + r.lines.length >= r.total ? 'none' : '';
      const c = params(); $('#csv').href = '/api/audit/export.csv?' + c;
    };
    $('#af').onsubmit = (ev) => { ev.preventDefault(); load(false); };
    $('#am').onclick = () => load(true);
    $('#vf').onclick = () => busy($('#vf'), async () => {
      const v = await api('/api/audit/verify');
      $('#vr').innerHTML = v.ok ? `<span class="pill ok">${t('chainOk')} · ${v.lines} ${t('lines')}</span> <span class="sub" dir="ltr" title="${t('head')}">#${v.head_id ?? 0} ${esc((v.head_hash || '').slice(0, 16))}…</span>`
        : `<span class="pill bad">${t('chainBad')} #${v.broken_at}</span>`;
    });
    await load(false);
  }

  // ------------------------------------------------------------------ routing
  async function route() {
    const h = location.hash.replace(/^#\/?/, '').split('?')[0].split('/');
    if (!S.session) return;
    if (S.session.setup) return viewSetup();
    if (S.session.enroll) return viewEnroll();
    if (!S.session.user || h[0] === 'login') { if (S.session.user && h[0] === 'login') { location.hash = '#/home'; return; } return viewLogin(); }
    try {
      if (h[0] === 'store') return await viewStore();
      if (h[0] === 'users') return await viewUsers();
      if (h[0] === 'security') return await viewSecurity();
      if (h[0] === 'keys') return await viewKeys();
      if (h[0] === 'events') return await viewEvents();
      if (h[0] === 'bridge') return await viewBridge();
      if (h[0] === 'mobile') return await viewMobile();
      if (h[0] === 'audit') return await viewAudit();
      if (h[0] === 'app') return await viewApp(h[1], h[2], h[3]);
      return await viewHome();
    } catch (e) { if (e.message !== '401') toast(e.message, true); }
  }
  async function boot() { S.session = await api('/api/session'); if (S.session.user) S.lang = document.documentElement.lang || 'ar'; route(); }
  addEventListener('hashchange', route);
  if (window.TNBG) TNBG.mount($('#tnbg'), { cx: () => (document.documentElement.dir === 'rtl' ? 0.14 : 0.86), h: 0.92 });
  boot();
})();
