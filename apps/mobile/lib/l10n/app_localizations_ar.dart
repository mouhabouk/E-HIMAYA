// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appTitle => 'ء-حماية';

  @override
  String get actionContinue => 'مواصلة';

  @override
  String get actionCancel => 'إلغاء';

  @override
  String get actionSave => 'حفظ';

  @override
  String get actionLater => 'لاحقا';

  @override
  String get actionRetry => 'إعادة المحاولة';

  @override
  String get copied => 'تم نسخ رمز المتابعة.';

  @override
  String get copyTrackingCode => 'نسخ رمز المتابعة';

  @override
  String callNumber(String number) {
    return 'الاتصال بـ $number';
  }

  @override
  String get charterTitle => 'شروط الاستخدام';

  @override
  String charterVersionLabel(String version) {
    return 'الإصدار $version';
  }

  @override
  String get charterIntro =>
      'ء-حماية هي المنصة الوطنية للتبليغ عن حالات الطوارئ لدى الحماية المدنية. قبل استعمالها، يُرجى الاطلاع على كيفية معالجة معطياتك وعلى التزاماتك.';

  @override
  String get charterCheckbox =>
      'اطّلعت على شروط الاستخدام وأوافق عليها، وأدرك أن البلاغ الكاذب عن قصد يُرتّب مسؤوليتي القانونية.';

  @override
  String charterAcceptedOn(String date) {
    return 'تمت الموافقة بتاريخ $date';
  }

  @override
  String get roleTitle => 'من أنت؟';

  @override
  String get roleCitizen => 'مواطن';

  @override
  String get roleCitizenDesc =>
      'التبليغ عن حالة طارئة وإرسال نداء استغاثة ومتابعة بلاغاتك.';

  @override
  String get roleInstitution => 'مؤسسة';

  @override
  String get roleInstitutionDesc => 'مؤسسة عمومية أو خاصة لها حساب مسجّل.';

  @override
  String get institutionTitle => 'المؤسسات';

  @override
  String get institutionBody =>
      'سجّل مؤسستك من الهاتف: رقم هاتفك ورمز SMS، ثم بريدك المهني ورمز يصلك عليه، ثم بطاقة المؤسسة بمعرّفها الجبائي أو رقم السجل الوطني. يبقى الحساب «في انتظار المراجعة» حتى تؤكده الإدارة.';

  @override
  String get institutionLogin => 'لمؤسستي حساب: الدخول';

  @override
  String get citizenModeTitle => 'كيف تريد التبليغ؟';

  @override
  String get citizenAnonymous => 'المواصلة دون حساب';

  @override
  String get citizenAnonymousDesc => 'الأسرع. لا تُطلب أي معطيات شخصية.';

  @override
  String get citizenRegister => 'إنشاء حساب';

  @override
  String get citizenRegisterDesc =>
      'تابع بلاغاتك من أي جهاز، وتحظى بلاغاتك بمصداقية أكبر.';

  @override
  String get citizenLogin => 'لديّ حساب';

  @override
  String get citizenLoginDesc => 'ادخل بحسابك في ء-حماية.';

  @override
  String get changeRole => 'تغيير الصفة';

  @override
  String get loginCancelled => 'تم إلغاء الدخول.';

  @override
  String get loginFailed => 'تعذّر الدخول. تثبّت من الاتصال وأعد المحاولة.';

  @override
  String get profileTitle => 'استكمال ملفك الشخصي';

  @override
  String get profileIntro =>
      'ستُستعمل هذه المعطيات للتثبت من بلاغاتك. يمكنك استكمالها لاحقا من الإعدادات.';

  @override
  String get profileFirstName => 'الاسم';

  @override
  String get profileLastName => 'اللقب';

  @override
  String get profileCin => 'رقم بطاقة التعريف الوطنية';

  @override
  String get profileCinHint => '8 أرقام';

  @override
  String profileCinStored(String last4) {
    return 'رقم البطاقة المسجّل ينتهي بـ $last4؛ أعد إدخاله لحفظ التغييرات.';
  }

  @override
  String get profilePhone => 'رقم الهاتف';

  @override
  String get profileGouvernorat => 'الولاية';

  @override
  String get profileDelegation => 'المعتمدية';

  @override
  String get profileAddress => 'العنوان (اختياري)';

  @override
  String get profileSaved => 'تم حفظ الملف الشخصي.';

  @override
  String get validationRequired => 'حقل وجوبي.';

  @override
  String get validationCin => 'يتكوّن رقم بطاقة التعريف من 8 أرقام بالضبط.';

  @override
  String get validationPhone => 'أدخل الأرقام الثمانية بعد ‎+216.';

  @override
  String get geoLoadFailed => 'تعذّر تحميل القائمة.';

  @override
  String get navHome => 'الرئيسية';

  @override
  String get navReports => 'بلاغاتي';

  @override
  String get navSettings => 'الإعدادات';

  @override
  String get homeTagline => 'في حالات الطوارئ، كل ثانية مهمة.';

  @override
  String get homeNewReport => 'بلاغ جديد';

  @override
  String get homeNewReportDesc =>
      'حريق، فيضان، حادث... مع صور أو فيديو أو رسالة صوتية.';

  @override
  String get homeEmergencyDesc =>
      'اتصل مباشرة بالرقم 198 أو 190 أو 197 أو 193، حتى دون إنترنت.';

  @override
  String get homeTrackDesc => 'تابع بلاغا برمز المتابعة.';

  @override
  String pendingSyncBanner(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count بلاغا في انتظار الإرسال',
      few: '$count بلاغات في انتظار الإرسال',
      two: 'بلاغان في انتظار الإرسال',
      one: 'بلاغ واحد في انتظار الإرسال',
    );
    return '$_temp0';
  }

  @override
  String get sosButtonLabel => 'نجدة';

  @override
  String get sosHint => 'انقر مرتين أو اضغط مطوّلا لإرسال موقعك.';

  @override
  String get sosArmed => 'انقر مرة أخرى لإرسال نداء الاستغاثة.';

  @override
  String get sosSending => 'جارٍ إرسال نداء الاستغاثة...';

  @override
  String get sosConfirmTitle => 'إرسال نداء استغاثة؟';

  @override
  String get sosConfirmBody => 'سيُرسل موقعك الحالي إلى الحماية المدنية.';

  @override
  String get sosConfirmAction => 'إرسال نداء الاستغاثة';

  @override
  String get sosNoLocation =>
      'موقعك غير متوفر. فعّل خدمة تحديد الموقع أو اتصل بالحماية المدنية.';

  @override
  String get sosQueuedTitle => 'تم تسجيل نداء الاستغاثة';

  @override
  String get anonBlockedBody =>
      'التبليغ دون حساب معلّق على هذا الجهاز. أنشئ حسابا لمواصلة التبليغ.';

  @override
  String get emergencyTitle => 'أرقام الطوارئ';

  @override
  String get emergencyIntro =>
      'تمرّ المكالمات مباشرة عبر شريحة هاتفك، حتى دون إنترنت.';

  @override
  String get emergencyCivilProtection => 'الحماية المدنية';

  @override
  String get emergencySamu => 'الإسعاف الطبي الاستعجالي';

  @override
  String get emergencyPolice => 'شرطة النجدة';

  @override
  String get emergencyNationalGuard => 'الحرس الوطني';

  @override
  String emergencyCallSemantics(String name, String number) {
    return 'الاتصال بـ$name، $number';
  }

  @override
  String get dialFailed => 'لا يمكن لهذا الجهاز إجراء مكالمات.';

  @override
  String get categorySos => 'نداء استغاثة';

  @override
  String get categoryFire => 'حريق';

  @override
  String get categoryFlood => 'فيضان';

  @override
  String get categoryTrafficAccident => 'حادث مرور';

  @override
  String get categoryDrowning => 'غرق';

  @override
  String get categoryLandslide => 'انزلاق أرضي';

  @override
  String get categoryEarthquake => 'زلزال';

  @override
  String get categoryChemicalLeak => 'تسرّب مواد كيميائية';

  @override
  String get categoryMedical => 'حالة صحية طارئة';

  @override
  String get categoryOther => 'أخرى';

  @override
  String get statusReceived => 'مستلم';

  @override
  String get statusInProgress => 'قيد المعالجة';

  @override
  String get statusIntervened => 'تم التدخل';

  @override
  String get statusOngoing => 'التدخل متواصل';

  @override
  String get statusClosed => 'أُغلق التدخل';

  @override
  String get statusRejected => 'مرفوض';

  @override
  String get statusUnknown => 'حالة غير معروفة';

  @override
  String get newReportTitle => 'بلاغ جديد';

  @override
  String get chooseCategory => 'ماذا يحدث؟';

  @override
  String get reportLocation => 'الموقع';

  @override
  String get locationLocating => 'جارٍ تحديد الموقع...';

  @override
  String locationAccuracy(int meters) {
    return 'تم تحديد الموقع، الدقة ±$meters م';
  }

  @override
  String get locationManual => 'موقع محدّد على الخريطة';

  @override
  String get locationAdjustHint =>
      'حرّك الخريطة لوضع الدبوس على مكان الحادثة بدقة.';

  @override
  String get locationUnavailable =>
      'لا يتوفر موقع GPS بعد. ضع الدبوس على الخريطة أو أعد المحاولة.';

  @override
  String get locationPermissionDenied =>
      'خدمة الموقع معطّلة أو غير مسموح بها. ضع الدبوس على الخريطة.';

  @override
  String get locationOutsideTunisia => 'يجب أن يكون الموقع داخل تونس.';

  @override
  String get locationRefresh => 'استعمال موقعي';

  @override
  String get mapPinSemantics => 'دبوس موقع البلاغ';

  @override
  String get reportDescription => 'الوصف (اختياري)';

  @override
  String get reportDescriptionHint => 'ماذا ترى؟ هل هناك مصابون؟';

  @override
  String get reportAttachments => 'صور وفيديو ورسالة صوتية';

  @override
  String get attachTakePhoto => 'التقاط صورة';

  @override
  String get attachPickPhoto => 'معرض الصور';

  @override
  String get attachRecordVideo => 'تصوير فيديو';

  @override
  String get attachPickVideo => 'اختيار فيديو';

  @override
  String attachmentPhoto(int n) {
    return 'صورة $n';
  }

  @override
  String attachmentVideo(int n) {
    return 'فيديو $n';
  }

  @override
  String attachmentTooLarge(int maxMb) {
    return 'هذا الملف كبير جدا (الحد الأقصى $maxMb م.ب).';
  }

  @override
  String get attachmentUnsupported => 'صيغة هذا الملف غير مقبولة.';

  @override
  String attachmentLimit(int max) {
    return 'لا يتجاوز عدد الملفات $max في البلاغ الواحد.';
  }

  @override
  String get removeAttachment => 'حذف المرفق';

  @override
  String get pickerFailed => 'تعذّر فتح الكاميرا أو معرض الصور.';

  @override
  String get audioTitle => 'رسالة صوتية';

  @override
  String get audioMaxDuration => '5 دقائق كحد أقصى';

  @override
  String get audioRecord => 'تسجيل';

  @override
  String get audioStop => 'إيقاف';

  @override
  String get audioPlay => 'الاستماع إلى التسجيل';

  @override
  String get audioPause => 'إيقاف مؤقت';

  @override
  String get audioReRecord => 'إعادة التسجيل';

  @override
  String get audioDelete => 'حذف التسجيل';

  @override
  String audioRecording(String duration) {
    return 'جارٍ التسجيل... $duration';
  }

  @override
  String get audioPermissionDenied => 'تم رفض النفاذ إلى الميكروفون.';

  @override
  String get audioFailed => 'تعذّر بدء التسجيل.';

  @override
  String get reportSubmit => 'إرسال البلاغ';

  @override
  String get reportNeedsLocation =>
      'انتظر تحديد موقعك أو ضع الدبوس على الخريطة.';

  @override
  String get reportOfflineNote =>
      'في غياب الشبكة، يُحفظ البلاغ مشفّرا على الهاتف ويُرسل آليا لاحقا.';

  @override
  String get reportSaveFailed => 'تعذّر حفظ البلاغ. أعد المحاولة.';

  @override
  String get reportQueuedTitle => 'تم تسجيل البلاغ';

  @override
  String get reportTempCodeLabel => 'رمز مؤقت';

  @override
  String get reportQueuedBody =>
      'احتفظ بهذا الرمز. سيُعوّض برمز المتابعة النهائي حال تلقي الحماية المدنية لبلاغك.';

  @override
  String get reportReceivedBody =>
      'تلقّت الحماية المدنية بلاغك. استعمل هذا الرمز لمتابعته.';

  @override
  String get reportBackHome => 'العودة إلى الرئيسية';

  @override
  String get temporaryCodeNote => 'رمز مؤقت، في انتظار الإرسال';

  @override
  String get myReportsTitle => 'بلاغاتي';

  @override
  String get myReportsEmpty => 'لا توجد بلاغات بعد.';

  @override
  String get myReportsOffline => 'تعذّر التحديث من الخادم.';

  @override
  String get reportPendingSync => 'في انتظار الإرسال';

  @override
  String get reportConflict => 'تم اعتماد نسخة الخادم';

  @override
  String get reportFailed => 'غير مقبول';

  @override
  String get reportBlocked => 'يتطلب حسابا';

  @override
  String reportUploadingMedia(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count مرفقا قيد الإرسال',
      few: '$count مرفقات قيد الإرسال',
      two: 'مرفقان قيد الإرسال',
      one: 'مرفق واحد قيد الإرسال',
    );
    return '$_temp0';
  }

  @override
  String reportMediaRejected(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count مرفقا مرفوضا',
      few: '$count مرفقات مرفوضة',
      two: 'مرفقان مرفوضان',
      one: 'مرفق واحد مرفوض',
    );
    return '$_temp0';
  }

  @override
  String get trackTitle => 'متابعة بلاغ';

  @override
  String get trackingCodeLabel => 'رمز المتابعة';

  @override
  String get trackHint => 'EH-26-61-0004821';

  @override
  String get trackAction => 'متابعة';

  @override
  String get trackInvalid => 'أدخل رمزا مثل EH-26-61-0004821.';

  @override
  String get trackHistory => 'السجل';

  @override
  String receivedAt(String date) {
    return 'استُلم بتاريخ $date';
  }

  @override
  String get settingsTitle => 'الإعدادات';

  @override
  String get settingsLanguage => 'اللغة';

  @override
  String get languageArabic => 'العربية';

  @override
  String get languageFrench => 'Français';

  @override
  String get languageEnglish => 'English';

  @override
  String get settingsTheme => 'المظهر';

  @override
  String get themeSystem => 'حسب إعدادات الهاتف';

  @override
  String get themeLight => 'فاتح';

  @override
  String get themeDark => 'داكن';

  @override
  String get settingsIdentity => 'الهوية';

  @override
  String get identityAnonymous => 'دون حساب (هذا الجهاز)';

  @override
  String get identityRegistered => 'متصل بحسابك';

  @override
  String identityRegisteredAs(String name) {
    return 'متصل باسم $name';
  }

  @override
  String get identityNone => 'غير متصل';

  @override
  String get settingsRegister => 'إنشاء حساب';

  @override
  String get settingsProfile => 'ملفي الشخصي';

  @override
  String get settingsLogout => 'الخروج';

  @override
  String get logoutConfirmTitle => 'الخروج من الحساب؟';

  @override
  String get logoutConfirmBody =>
      'تبقى البلاغات غير المرسلة على هذا الهاتف وتُرسل بعد الدخول مجددا أو عند اختيار المواصلة دون حساب.';

  @override
  String get settingsCharter => 'شروط الاستخدام';

  @override
  String get errorAuthenticationRequired =>
      'انتهت صلاحية جلستك. يُرجى الدخول مجددا.';

  @override
  String get errorInvalidDeviceKey =>
      'تعذّر التعرف على هذا الجهاز. أعد تشغيل التطبيق.';

  @override
  String get errorAnonBlocked =>
      'التبليغ دون حساب معلّق على هذا الجهاز. يُرجى إنشاء حساب.';

  @override
  String get errorAccountSuspended => 'حسابك معلّق.';

  @override
  String get errorConsentRequired =>
      'يرجى الموافقة على شروط الاستخدام قبل التبليغ.';

  @override
  String get errorRateLimited => 'طلبات كثيرة جدا. يُرجى الانتظار قليلا.';

  @override
  String get errorUnknownCharterVersion =>
      'تغيّرت شروط الاستخدام. يرجى قراءتها من جديد.';

  @override
  String get errorClientUuidConflict =>
      'هذا البلاغ يتعارض مع بلاغ آخر على الخادم.';

  @override
  String get errorNotFound => 'غير موجود. تثبّت من الرمز.';

  @override
  String get errorValidation => 'بعض المعطيات غير صحيحة.';

  @override
  String get errorNetwork => 'لا يوجد اتصال بالخادم. ستُعاد المحاولة آليا.';

  @override
  String get errorServer => 'الخدمة غير متوفرة مؤقتا.';

  @override
  String get errorUnknown => 'حدث خطأ.';

  @override
  String get errorMediaRefused => 'تم رفض المرفق.';

  @override
  String get errorMediaTooLarge => 'المرفق كبير جدا.';

  @override
  String get errorUnsupportedMediaType => 'صيغة المرفق غير مقبولة.';

  @override
  String get errorTooManyMedia => 'بلغ هذا البلاغ العدد الأقصى من المرفقات.';

  @override
  String get errorUploadWindowClosed =>
      'لا يمكن إضافة المرفقات إلا خلال 24 ساعة من البلاغ.';

  @override
  String get errorMediaRejected => 'تلف المرفق أثناء الإرسال فتم رفضه.';

  @override
  String get errorOrgNotFound => 'المؤسسة غير موجودة أو لم تعد عضوا فيها.';

  @override
  String get errorOrgNotActive =>
      'هذه المؤسسة غير نشطة (قيد المراجعة أو مرفوضة أو معلّقة): لا يمكنها التبليغ.';

  @override
  String get errorOrgRoleRequired =>
      'دورك في هذه المؤسسة لا يسمح بهذا الإجراء.';

  @override
  String get reportAsTitle => 'التبليغ بصفة';

  @override
  String get reportAsSelf => 'بصفتي الشخصية';

  @override
  String get reportAsInstitutionUnnamed => 'مؤسسة';

  @override
  String get reportOrgRefused => 'مرفوض باسم المؤسسة';

  @override
  String get reportOrgNotFoundBody =>
      'تعذّر إرسال هذا البلاغ باسم المؤسسة: المؤسسة غير موجودة أو لم تعد عضوا فيها. البلاغ محفوظ في هذا الهاتف ويمكنك إرساله بصفتك الشخصية.';

  @override
  String get reportOrgNotActiveBody =>
      'تعذّر إرسال هذا البلاغ باسم المؤسسة لأنها غير نشطة. البلاغ محفوظ في هذا الهاتف ويمكنك إرساله بصفتك الشخصية.';

  @override
  String get reportResendAsSelf => 'الإرسال بصفتي الشخصية';

  @override
  String get reportResentAsSelf => 'سيُرسل البلاغ بصفتك الشخصية.';

  @override
  String get settingsSosReportAs => 'نداء النجدة';

  @override
  String get settingsSosReportAsHint => 'زر النجدة يرسل النداء بصفة:';

  @override
  String get myInstitutionTitle => 'مؤسستي';

  @override
  String get myInstitutionsTitle => 'مؤسساتي';

  @override
  String get myInstitutionsEmpty => 'لست عضوا في أي مؤسسة.';

  @override
  String get homeInstitutionDesc => 'بطاقة السلامة والفريق وبلاغات مؤسستك';

  @override
  String get orgKindIndustrial => 'صناعية';

  @override
  String get orgKindOther => 'أخرى';

  @override
  String get orgStatusPendingReview => 'قيد المراجعة';

  @override
  String get orgStatusActive => 'نشطة';

  @override
  String get orgStatusRejected => 'مرفوضة';

  @override
  String get orgStatusSuspended => 'معلّقة';

  @override
  String get orgFamilyHighRise => 'بناية شاهقة';

  @override
  String get orgFamilyIndustrial => 'منشأة صناعية';

  @override
  String get orgFamilyErp => 'مؤسسة مفتوحة للعموم';

  @override
  String get orgFamilyWorkplace => 'مكان عمل';

  @override
  String orgErpCategory(int category) {
    return 'الصنف $category';
  }

  @override
  String get orgTeamRepresentative => 'الممثل';

  @override
  String get orgTeamMember => 'عضو';

  @override
  String get trainingValid => 'سارٍ';

  @override
  String get trainingExpiring => 'ينتهي قريبا';

  @override
  String get trainingExpired => 'منتهٍ';

  @override
  String get trainingUnknown => 'غير معروف';

  @override
  String orgTraining(String status) {
    return 'التكوين: $status';
  }

  @override
  String get orgCapacity => 'الطاقة الاستيعابية (أقصى عدد من الأشخاص)';

  @override
  String get orgAddress => 'العنوان';

  @override
  String get orgClassification => 'التصنيف';

  @override
  String get orgClassificationProvisional =>
      'تصنيف مؤقت: محسوب بعتبات لم تصادق عليها الحماية المدنية بعد.';

  @override
  String get orgAlerts => 'التنبيهات';

  @override
  String orgAlertsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count تنبيها',
      few: '$count تنبيهات',
      two: 'تنبيهان',
      one: 'تنبيه واحد',
    );
    return '$_temp0';
  }

  @override
  String get orgNoAlerts => 'لا توجد تنبيهات';

  @override
  String get orgSafetyTeam => 'فريق السلامة';

  @override
  String get orgTeamEmpty => 'لم يُسجَّل فريق سلامة.';

  @override
  String orgCallMember(String name) {
    return 'الاتصال بـ$name';
  }

  @override
  String orgHazmatTitle(int count) {
    return 'المواد الخطرة ($count)';
  }

  @override
  String get orgHazmatEmpty => 'لا توجد مواد خطرة مسجّلة.';

  @override
  String orgUnNumber(String number) {
    return 'UN $number';
  }

  @override
  String orgOfflineCopy(String date) {
    return 'دون اتصال: نسخة محفوظة بتاريخ $date.';
  }

  @override
  String get orgPortalNote =>
      'التعديل المفصّل لبيانات المؤسسة (البطاقة، الفريق، المواد الخطرة، الوثائق، الشهادة) يتم عبر بوابة المؤسسات.';

  @override
  String get orgOpenPortal => 'فتح البوابة';

  @override
  String get orgPortalUnavailable => 'تعذّر فتح البوابة على هذا الهاتف.';

  @override
  String get orgRecentReports => 'آخر بلاغات المؤسسة';

  @override
  String get orgReportsEmpty => 'لا توجد بلاغات بعد.';

  @override
  String orgReportBy(String name) {
    return 'من $name';
  }

  @override
  String get notificationsTitle => 'الإشعارات';

  @override
  String get activeAlertsTitle => 'التنبيهات السارية';

  @override
  String get activeAlertsNone => 'لا يوجد تنبيه سارٍ في منطقتك.';

  @override
  String get inboxTitle => 'الرسائل';

  @override
  String get inboxEmpty => 'لا توجد رسائل بعد.';

  @override
  String get inboxNoIdentity => 'اختر طريقة استعمال التطبيق لتلقي الرسائل.';

  @override
  String get inboxLoadMore => 'عرض الرسائل الأقدم';

  @override
  String get inboxAlertActive => 'تنبيه سارٍ';

  @override
  String get inboxAlertEnded => 'تنبيه منتهٍ';

  @override
  String get alertTitle => 'تنبيه';

  @override
  String get alertOpen => 'فتح التنبيه';

  @override
  String alertUntil(String time) {
    return 'إلى غاية $time';
  }

  @override
  String alertPublishedAt(String time) {
    return 'صدر في $time';
  }

  @override
  String get alertNotActive => 'انتهى هذا التنبيه أو تم رفعه.';

  @override
  String get alertAreaNational => 'كامل البلاد';

  @override
  String get alertAreaZone => 'منطقة محددة على الخريطة';

  @override
  String alertAreaGouvernorats(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ولاية',
      few: '$count ولايات',
      two: 'ولايتان',
      one: 'ولاية واحدة',
    );
    return '$_temp0';
  }

  @override
  String get severityHigh => 'إنذار أحمر';

  @override
  String get severityMedium => 'إنذار برتقالي';

  @override
  String get severityLow => 'إنذار أصفر';

  @override
  String get severityExtreme => 'إنذار أقصى';

  @override
  String get hazardHeavyRain => 'أمطار غزيرة';

  @override
  String get hazardFlood => 'فيضان';

  @override
  String get hazardStorm => 'عاصفة';

  @override
  String get hazardWind => 'رياح قوية';

  @override
  String get hazardHeatWave => 'موجة حر';

  @override
  String get hazardColdWave => 'موجة برد';

  @override
  String get hazardSea => 'اضطراب البحر';

  @override
  String get hazardForestFire => 'حريق غابات';

  @override
  String get hazardChemical => 'خطر كيميائي';

  @override
  String get hazardOther => 'خطر آخر';

  @override
  String get topicActivity => 'نشاط';

  @override
  String get topicAwareness => 'توعية';

  @override
  String get topicTraining => 'تكوين';

  @override
  String get topicWorldDay => 'يوم عالمي';

  @override
  String get topicOther => 'معلومة';

  @override
  String get settingsAlerts => 'التنبيهات والإشعارات';

  @override
  String get settingsLocationAlerts => 'تنبيهات حيث أكون';

  @override
  String get settingsLocationAlertsHelp =>
      'يستعمل الموقع التقريبي للهاتف (حوالي 1 كم) لإرسال تنبيهات المنطقة التي توجد فيها.';

  @override
  String get channelAlerts => 'التنبيهات العاجلة';

  @override
  String get channelAlertsDesc => 'تنبيهات الحماية المدنية واستنفار المتطوعين.';

  @override
  String get channelGeneral => 'المعلومات';

  @override
  String get channelGeneralDesc => 'متابعة بلاغاتك والرسائل الإعلامية.';

  @override
  String get pushSimulationBadge => 'وضع المحاكاة';

  @override
  String get pushSimulationHelp =>
      'الإشعارات صادرة عن المحاكي المحلي وليس عن Firebase. لا يُسلَّم أي إشعار عبر خدمة دفع حقيقية.';

  @override
  String get tipsTitle => 'نصائح السلامة';

  @override
  String get tipsIntro => 'ما يجب فعله وما يجب تجنبه. متاحة دون اتصال.';

  @override
  String get tipsDo => 'ما يجب فعله';

  @override
  String get tipsDont => 'ما يجب تجنبه';

  @override
  String get tipEarthquake => 'زلزال';

  @override
  String get homeTipsDesc => 'التصرفات الصحيحة عند الطوارئ، حتى دون اتصال.';

  @override
  String get volunteerTitle => 'التطوع';

  @override
  String get homeVolunteerDesc =>
      'انضم إلى المتطوعين واستجب للاستنفار القريب منك.';

  @override
  String get volunteerIntro =>
      'يساعد المتطوعون فرق الحماية المدنية في حالات الطوارئ حسب اختصاصاتهم. تتم دراسة طلبك قبل أي استنفار.';

  @override
  String get volunteerApply => 'التسجيل كمتطوع';

  @override
  String get volunteerApplication => 'طلبي';

  @override
  String get volunteerStatusPending => 'قيد الدراسة';

  @override
  String get volunteerStatusApproved => 'مقبول';

  @override
  String get volunteerStatusRejected => 'مرفوض';

  @override
  String get volunteerStatusSuspended => 'موقوف';

  @override
  String get volunteerStatusWithdrawn => 'منسحب';

  @override
  String get volunteerPendingHelp =>
      'ستدرس الحماية المدنية طلبك وستتلقى القرار عبر البريد الإلكتروني.';

  @override
  String get volunteerApprovedHelp =>
      'يمكنك التصريح بجاهزيتك وتلقي الاستنفار القريب منك.';

  @override
  String get volunteerRejectedHelp =>
      'لم يُقبل طلبك. يمكنك تعديله وإعادة تقديمه.';

  @override
  String get volunteerSuspendedHelp => 'تطوعك موقوف: لن تتلقى أي استنفار.';

  @override
  String get volunteerWithdrawnHelp =>
      'لقد انسحبت. يمكنك التسجيل من جديد في أي وقت.';

  @override
  String volunteerReason(String reason) {
    return 'السبب: $reason';
  }

  @override
  String volunteerPeriodFrom(String from) {
    return 'ابتداءً من $from';
  }

  @override
  String volunteerPeriodRange(String from, String to) {
    return 'من $from إلى $to';
  }

  @override
  String get availabilityContinuous => 'مباشر';

  @override
  String get availabilityIntermittent => 'منقطع';

  @override
  String get volunteerEdit => 'تعديل طلبي';

  @override
  String get volunteerResubmit => 'إعادة التقديم';

  @override
  String get volunteerWithdraw => 'الانسحاب';

  @override
  String get volunteerWithdrawConfirm =>
      'لن تتلقى أي استنفار ولن تتم مشاركة موقعك بعد الآن.';

  @override
  String get volunteerReady => 'جاهز للتدخل';

  @override
  String get volunteerReadyHelp =>
      'طوال فترة جاهزيتك، ترى الحماية المدنية موقعك لاستنفارك.';

  @override
  String volunteerReadyUntil(String time) {
    return 'جاهز إلى غاية $time';
  }

  @override
  String get volunteerReadyFor => 'لمدة';

  @override
  String hoursShort(int hours) {
    return '$hours س';
  }

  @override
  String get volunteerLocationPrivacy =>
      'لا تتم مشاركة موقعك إلا خلال فترة الجاهزية، ويُحذف عند انتهائها ولا يُؤرشف أبدا.';

  @override
  String get locationConsentTitle =>
      'هل توافق على مشاركة موقعك خلال فترة الجاهزية؟';

  @override
  String get locationConsentBody =>
      'خلال فترة جاهزيتك، يُرسل موقعك إلى الحماية المدنية في ولايتك لتستنفر المتطوعين الأقرب إلى الحادث.\n\n• من يراه: أعوان الحماية المدنية، على خريطة مقرّبة إلى حوالي 100 متر، والمسافات مقرّبة أيضا.\n• إلى متى: خلال فترة الجاهزية فقط. يُحفظ في الذاكرة ويُحذف عند انتهائها ولا يُؤرشف أبدا.\n• يمكنك سحب هذه الموافقة في أي وقت من هذه الشاشة، وتنتهي الجاهزية فورا.';

  @override
  String get locationConsentAccept => 'أوافق';

  @override
  String get locationConsentSwitch => 'مشاركة موقعي خلال الجاهزية';

  @override
  String get locationConsentSwitchOn =>
      'الموافقة مسجّلة. سحبها يُنهي الجاهزية ويحذف موقعك.';

  @override
  String get locationConsentSwitchOff => 'ضرورية للتصريح بالجاهزية.';

  @override
  String get locationConsentWithdrawn => 'سُحبت الموافقة وحُذف موقعك.';

  @override
  String get volunteerNoFix => 'تعذر تحديد موقعك. أعد المحاولة في مكان مفتوح.';

  @override
  String get volunteerSkills => 'الاختصاصات';

  @override
  String get volunteerSkillsRequired => 'اختر اختصاصا واحدا على الأقل.';

  @override
  String get volunteerOtherSkill => 'اختصاص آخر';

  @override
  String get volunteerAvailability => 'نوع التوفر';

  @override
  String get volunteerPeriod => 'فترة التطوع';

  @override
  String get volunteerFrom => 'البداية';

  @override
  String get volunteerTo => 'النهاية';

  @override
  String get volunteerNoEnd => 'دون تاريخ نهاية';

  @override
  String get volunteerNotes => 'ملاحظات (اختياري)';

  @override
  String get volunteerProfileNote =>
      'يتم أخذ اسمك وهاتفك وولايتك من ملفك الشخصي.';

  @override
  String get volunteerSubmit => 'إرسال طلبي';

  @override
  String get volunteerSubmitted => 'تم إرسال الطلب.';

  @override
  String get fieldRequired => 'إجباري';

  @override
  String get skillFirstAid => 'الإسعافات الأولية';

  @override
  String get skillDiving => 'الغوص';

  @override
  String get skillHeavyVehicles => 'قيادة العربات الثقيلة';

  @override
  String get skillFirefighting => 'إطفاء الحرائق';

  @override
  String get skillSearchRescue => 'البحث والإنقاذ';

  @override
  String get skillLogistics => 'الإمداد والتموين';

  @override
  String get skillMedical => 'طبي';

  @override
  String get skillOther => 'أخرى';

  @override
  String get calloutsTitle => 'الاستنفار';

  @override
  String get calloutsDesc => 'طلبات المساعدة القريبة منك.';

  @override
  String get calloutsEmpty => 'لا يوجد استنفار حاليا.';

  @override
  String get calloutAccept => 'سأتوجه';

  @override
  String get calloutDecline => 'غير متاح';

  @override
  String get calloutArrived => 'وصلت إلى المكان';

  @override
  String get calloutEtaLabel => 'الوصول خلال (دقائق)';

  @override
  String calloutEta(int minutes) {
    return 'الوصول خلال $minutes د';
  }

  @override
  String calloutSkill(String skill) {
    return 'الاختصاص: $skill';
  }

  @override
  String calloutDistance(String distance) {
    return 'على بعد $distance';
  }

  @override
  String get calloutAnswerSent => 'في انتظار ردك';

  @override
  String get calloutAnswerAccepted => 'في الطريق';

  @override
  String get calloutAnswerDeclined => 'معتذر';

  @override
  String get calloutAnswerExpired => 'منتهي';

  @override
  String get calloutAnswerArrived => 'في المكان';

  @override
  String distanceMeters(int meters) {
    return '$meters م';
  }

  @override
  String distanceKm(String km) {
    return '$km كم';
  }

  @override
  String get errorRegistrationRequired => 'يلزمك حساب للتطوع.';

  @override
  String get errorNotVolunteer => 'لم تسجل كمتطوع.';

  @override
  String get errorProfileIncomplete =>
      'أكمل ملفك الشخصي أولا (الهاتف والولاية).';

  @override
  String get errorInvalidPeriod =>
      'الفترة غير صالحة (النهاية قبل البداية أو بعد أكثر من سنتين).';

  @override
  String get errorVolunteerNotApproved => 'طلب تطوعك غير مقبول.';

  @override
  String get errorOutsidePeriod => 'اليوم خارج فترة تطوعك.';

  @override
  String get errorNotReady => 'لم تعد في وضع الجاهزية.';

  @override
  String get errorLocationRequired => 'موقعك ضروري للتصريح بالجاهزية.';

  @override
  String get errorLocationConsentRequired =>
      'وافق على مشاركة موقعك قبل التصريح بالجاهزية.';

  @override
  String get errorCalloutClosed => 'تم إغلاق هذا الاستنفار.';

  @override
  String get errorEtaRequired => 'أدخل مدة بين 1 و600 دقيقة.';

  @override
  String get errorInvalidTransition => 'لم يعد هذا الإجراء ممكنا.';

  @override
  String get errorVersionConflict =>
      'تغيرت بياناتك في الأثناء. أعد التحميل وحاول مجددا.';

  @override
  String get locationServiceDisabled => 'خدمة الموقع معطلة على هذا الهاتف.';

  @override
  String get volunteerLocationDenied =>
      'اسمح بالوصول إلى الموقع للتصريح بجاهزيتك.';

  @override
  String get actionNotNow => 'ليس الآن';

  @override
  String get channelCritical => 'التنبيهات الرسمية الحرجة';

  @override
  String get channelCriticalDesc =>
      'أخطر تنبيهات الحماية المدنية، تُسمع حتى في وضع «عدم الإزعاج» (فقط إن سمحت بذلك).';

  @override
  String get alertCheckTitle => 'التحقق من وصول التنبيهات';

  @override
  String get alertCheckSubtitle => 'ما قد يمنع التنبيهات من الوصول إليك';

  @override
  String get alertCheckIntro =>
      'للتنبيهات الرسمية صوتها واهتزازها وقناتها الخاصة، منفصلة عن التطبيقات الأخرى. لكن بعض إعدادات الهاتف قد تُسكتها: تحقق منها هنا.';

  @override
  String get alertCheckAllGood =>
      'لا شيء يمنع التنبيهات الرسمية على هذا الهاتف.';

  @override
  String get alertCheckFix => 'إصلاح';

  @override
  String get alertChannelSettings => 'إعدادات صوت التنبيهات واهتزازها';

  @override
  String get issueNotificationsOff => 'الإشعارات معطلة';

  @override
  String get issueNotificationsOffHelp =>
      'دون إشعارات لن تصلك التنبيهات ولا نداءات التدخل.';

  @override
  String get issueChannelMuted => 'التنبيهات الرسمية مكتومة';

  @override
  String get issueChannelMutedHelp =>
      'تم تخفيض فئة «التنبيهات الرسمية» في إعدادات الهاتف: لم تعد ترنّ ولا تظهر أعلى الشاشة.';

  @override
  String get issueDnd => 'وضع «عدم الإزعاج» مفعّل';

  @override
  String get issueDndHelp =>
      'قد تصل التنبيهات دون صوت. يمكنك السماح بمرور أخطر التنبيهات الرسمية.';

  @override
  String get issueFullScreen => 'التنبيهات بملء الشاشة غير مسموح بها';

  @override
  String get issueFullScreenHelp =>
      'يجب أن تظهر أخطر التنبيهات فوق شاشة القفل. اسمح بـ«الإشعارات بملء الشاشة» لتطبيق ء-حماية.';

  @override
  String get issueBatteryOptimized => 'قد يؤخر تحسين البطارية نداءات التدخل';

  @override
  String get issueBatteryOptimizedHelp =>
      'أنت في حالة جاهزية: قد يُنيم الهاتف التطبيق ويؤخر نداءات التدخل. استثنِ ء-حماية من تحسين البطارية طوال تطوعك.';

  @override
  String get issuePushUnavailable => 'إشعارات الدفع غير متوفرة';

  @override
  String get issuePushUnavailableHelp =>
      'لا يستطيع هذا الهاتف استقبال إشعارات الدفع (مثلا دون خدمات Google): لا يتم التحقق من التنبيهات إلا والتطبيق مفتوح.';

  @override
  String get testAlertButton => 'إرسال تنبيه تجريبي';

  @override
  String get testAlertTitle => 'تجربة — تنبيه رسمي';

  @override
  String get testAlertBody =>
      'هكذا يبدو تنبيه الحماية المدنية ويُسمع. لا حاجة لأي إجراء.';

  @override
  String get testAlertSent => 'تم إرسال التنبيه التجريبي.';

  @override
  String get criticalAlertsTitle => 'التنبيهات الحرجة في وضع «عدم الإزعاج»';

  @override
  String get criticalAlertsIntro =>
      'يمكنك السماح لأخطر التنبيهات الرسمية (خطر على الأرواح: فيضان، حريق، إخلاء) بأن ترنّ حتى في وضع «عدم الإزعاج».';

  @override
  String get criticalAlertsHow =>
      'لا تستعمل هذا إلا التنبيهات ذات الخطورة القصوى. سيطلب منك الهاتف منح ء-حماية «صلاحية الوصول إلى عدم الإزعاج»؛ ويمكنك إيقاف ذلك من هنا في أي وقت.';

  @override
  String get criticalAlertsEnable => 'السماح بالتنبيهات الحرجة';

  @override
  String get criticalAlertsEnabled =>
      'يمكن للتنبيهات الحرجة أن ترنّ في وضع «عدم الإزعاج».';

  @override
  String get criticalAlertsDisable => 'إيقاف';

  @override
  String get batteryExemptTitle => 'استقبال نداءات التدخل في وقتها';

  @override
  String get batteryExemptBody =>
      'أنت في حالة جاهزية. لتوفير البطارية قد يُنيم الهاتف ء-حماية فتصلك نداءات التدخل متأخرة. استثناء التطبيق من تحسين البطارية يجنّب ذلك؛ ولا يستعمل ء-حماية الموقع إلا وهو مفتوح وأنت جاهز.';

  @override
  String get batteryExemptAllow => 'استثناء التطبيق';

  @override
  String get batterySaverTitle => 'توفير البطارية';

  @override
  String get batterySaverHelp =>
      'يقلّل من تواتر التحقق من التحديثات ومن مشاركة موقعك كمتطوع، ويؤجل الفيديوهات الكبيرة إلى شبكة Wi-Fi. لا تتأخر التنبيهات ونداءات الاستغاثة أبدا.';

  @override
  String get batterySaverAuto => 'تلقائي (عند ضعف البطارية)';

  @override
  String get batterySaverOn => 'مفعّل دائما';

  @override
  String get batterySaverOff => 'معطّل';

  @override
  String get batterySaverActive => 'نشط';

  @override
  String get batterySaverInactive => 'غير نشط';

  @override
  String batteryLevel(int percent) {
    return 'البطارية $percent%';
  }

  @override
  String get pushCalloutTitle => 'نداء تدخل';

  @override
  String get pushOpenToSee => 'افتح التطبيق للاطلاع على التفاصيل.';

  @override
  String pushReportTitle(String code) {
    return 'البلاغ $code';
  }

  @override
  String get myDataTitle => 'بياناتي';

  @override
  String get myDataSubtitle => 'تنزيل نسخة أو حذف حسابك';

  @override
  String get myDataIntro =>
      'يمكنك الحصول على نسخة من كل البيانات الشخصية التي يحتفظ بها ء-حماية عنك (الملف الشخصي، الموافقات، البلاغات، ملف التطوع، الأجهزة)، 3 مرات في اليوم على الأكثر. احتفظ بالملف لنفسك: فهو يحتوي على بيانات شخصية.';

  @override
  String get myDataDownload => 'تنزيل بياناتي';

  @override
  String get myDataCopy => 'نسخ';

  @override
  String get myDataCopied => 'تم النسخ إلى الحافظة.';

  @override
  String get myDataSave => 'حفظ كملف';

  @override
  String myDataSaved(String path) {
    return 'تم الحفظ: $path';
  }

  @override
  String get myDataSaveFailed => 'تعذّر حفظ الملف.';

  @override
  String get deleteAccountTitle => 'حذف حسابي';

  @override
  String get deleteAccountSubtitle =>
      'تُمحى بياناتك الشخصية؛ ولا يمكن التراجع عن ذلك.';

  @override
  String get deleteAccountExplain =>
      'يُمحى ملفك الشخصي وموافقاتك وأجهزتك وملف تطوعك ويُغلق حسابك. تُحفظ البلاغات التي أرسلتها دون اسمك كما يقتضي القانون. ويُمسح كل ما هو مخزّن على هذا الهاتف ويعود التطبيق إلى البداية.';

  @override
  String get deleteAccountExplainAnonymous =>
      'تُحذف الهوية المجهولة لهذا الهاتف من الخادم. تُحفظ البلاغات التي أرسلتها دون أي صلة بهذا الهاتف كما يقتضي القانون. ويُمسح كل ما هو مخزّن على هذا الهاتف ويعود التطبيق إلى البداية.';

  @override
  String get deleteAccountWord => 'حذف';

  @override
  String deleteAccountTypeWord(String word) {
    return 'اكتب «$word» للتأكيد';
  }

  @override
  String get deleteAccountConfirm => 'حذف نهائي';

  @override
  String get deleteAccountDone => 'تم حذف حسابك.';

  @override
  String get deleteAccountLastAdmin =>
      'أنت آخر مسؤول عن إحدى المؤسسات. انقل صلاحية الإدارة إلى عضو آخر أولا، ثم احذف حسابك.';

  @override
  String get lockedAlertOpenApp => 'افتح قفل الهاتف لفتح التطبيق';

  @override
  String get liveBadge => 'مباشر';

  @override
  String get homeLive => 'بث مباشر';

  @override
  String get homeLiveDesc => 'صوّر الحادثة مباشرة لأعوان الحماية المدنية.';

  @override
  String get liveTitle => 'بث مباشر';

  @override
  String get liveIntro =>
      'تُبث صورة الكاميرا وصوت الميكروفون مباشرة إلى قاعة العمليات بالحماية المدنية، وتُسجَّل وتُربط ببلاغك. يُرسل موقعك طوال مدة البث.';

  @override
  String get livePermissionRationale =>
      'يحتاج البث إلى الكاميرا والميكروفون وإلى موقعك. سيطلب الهاتف إذنك عند البدء، ولا تُستعمل إلا أثناء البث.';

  @override
  String get liveCategoryLabel => 'نوع الحادثة';

  @override
  String get liveStart => 'ابدأ البث';

  @override
  String get liveStop => 'إيقاف البث';

  @override
  String get liveMute => 'كتم الميكروفون';

  @override
  String get liveUnmute => 'تشغيل الميكروفون';

  @override
  String get liveSwitchCamera => 'تبديل الكاميرا';

  @override
  String get livePreparing => 'جارٍ تحضير البث…';

  @override
  String get liveConnecting => 'جارٍ الاتصال بخادم البث…';

  @override
  String liveReconnecting(int attempt, int max) {
    return 'انقطع الاتصال. محاولة $attempt من $max…';
  }

  @override
  String get liveWeakNetwork =>
      'الشبكة ضعيفة جدا للبث. يمكنك تسجيل مقطع قصير وإرساله بدلا من ذلك.';

  @override
  String get liveLocationOff => 'الموقع غير مفعّل: لن يُرسل موقعك أثناء البث.';

  @override
  String get liveLocationOn => 'يُرسل موقعك أثناء البث';

  @override
  String liveEndsIn(String time) {
    return 'ينتهي البث آليا خلال $time';
  }

  @override
  String liveReportCode(String code) {
    return 'البلاغ $code';
  }

  @override
  String liveSemanticsOnAir(String duration) {
    return 'البث جارٍ منذ $duration';
  }

  @override
  String get liveEndedTitle => 'انتهى البث';

  @override
  String get liveEndedByUser => 'أوقفت البث. التسجيل محفوظ مع بلاغك.';

  @override
  String get liveEndedByOperator =>
      'أنهى عون قاعة العمليات البث. شكرا، الصور وصلت.';

  @override
  String liveEndedMaxDuration(int minutes) {
    return 'بلغ البث مدته القصوى ($minutes دقيقة).';
  }

  @override
  String get liveEndedByServer => 'أنهت المنصة البث.';

  @override
  String get liveEndedLocked => 'توقف البث لأن الهاتف عاد إلى شاشة القفل.';

  @override
  String liveDuration(String duration) {
    return 'المدة: $duration';
  }

  @override
  String get liveFailedTitle => 'تعذّر البث المباشر';

  @override
  String get liveFailNoLocation =>
      'تعذّر تحديد موقعك، فلا يمكن إنشاء البلاغ. اتصل بالرقم 198.';

  @override
  String get liveFailReportNotSent =>
      'بلاغك محفوظ على الهاتف وسيُرسل عند عودة الشبكة. يمكنك تسجيل مقطع يُرفق به.';

  @override
  String get liveFailPermission =>
      'رُفض الوصول إلى الكاميرا أو الميكروفون. فعّله من إعدادات الهاتف لاستعمال البث.';

  @override
  String get liveFailCamera => 'الكاميرا غير متاحة (قد يستعملها تطبيق آخر).';

  @override
  String get liveFailConnection => 'تعذّر الاتصال بخادم البث رغم عدة محاولات.';

  @override
  String get liveFailLocked =>
      'البث غير متاح من شاشة التنبيه فوق القفل. افتح قفل الهاتف أولا.';

  @override
  String get liveFallbackTitle => 'إرسال مقطع فيديو بدلا من البث';

  @override
  String get liveFallbackBody =>
      'سجّل مقطعا لا يتجاوز 60 ثانية، يُرفع آليا مع بلاغك ولو كانت الشبكة ضعيفة.';

  @override
  String get liveRecordClip => 'تسجيل مقطع (60 ثانية)';

  @override
  String get liveClipQueued => 'المقطع محفوظ وسيُرسل مع بلاغك.';

  @override
  String get liveClipFailed => 'تعذّر حفظ المقطع.';

  @override
  String get liveRetry => 'إعادة المحاولة';

  @override
  String get liveOpenSettings => 'فتح الإعدادات';

  @override
  String get liveDone => 'تم';

  @override
  String get liveLeaveTitle => 'إيقاف البث؟';

  @override
  String get liveLeaveBody => 'البث جارٍ. الخروج يوقف إرسال الصورة والموقع.';

  @override
  String get liveSimulationBadge => 'وضع المحاكاة';

  @override
  String get liveSimulationHelp =>
      'هذا البث يمر بمنظومة المحاكاة ولا يصل إلى قاعة عمليات حقيقية.';

  @override
  String get reportGoLive => 'بث مباشر لهذا البلاغ';

  @override
  String get errorStreamAlreadyActive => 'بث مباشر جارٍ بالفعل لهذا البلاغ.';

  @override
  String get errorStreamNotActive => 'انتهى هذا البث.';

  @override
  String get errorReportClosed => 'هذا البلاغ مغلق: لا يمكن فتح بث مباشر له.';

  @override
  String get weatherTitle => 'الطقس قربك';

  @override
  String get weatherLoading => 'جارٍ تحميل حالة الطقس…';

  @override
  String get weatherNoLocation =>
      'اسمح بالوصول إلى الموقع لعرض حالة الطقس حيث أنت.';

  @override
  String get weatherUseLocation => 'استعمال موقعي';

  @override
  String get weatherOutsideCoverage => 'تغطي توقعات الطقس التراب التونسي فقط.';

  @override
  String get weatherOffline =>
      'لا يوجد اتصال بالإنترنت: ستُعرض حالة الطقس عند عودة الاتصال.';

  @override
  String get weatherUnavailable => 'تعذّر تحميل حالة الطقس.';

  @override
  String get weatherRetry => 'إعادة المحاولة';

  @override
  String get weatherNotRefreshed =>
      'لم يتم التحديث: تُعرض آخر المعطيات المستلمة.';

  @override
  String weatherUpdated(String time) {
    return 'آخر تحديث $time';
  }

  @override
  String weatherCachedAt(String time) {
    return 'نسخة محفوظة من $time';
  }

  @override
  String get weatherNow => 'الآن';

  @override
  String get weatherNextHours => 'الساعات القادمة';

  @override
  String weatherTemperature(String value) {
    return '$value درجة مئوية';
  }

  @override
  String weatherWind(String speed) {
    return 'الرياح $speed كم/س';
  }

  @override
  String weatherGusts(String speed) {
    return 'هبّات $speed كم/س';
  }

  @override
  String weatherHumidity(String value) {
    return 'الرطوبة $value%';
  }

  @override
  String weatherRain(String value) {
    return 'الأمطار $value مم/س';
  }

  @override
  String weatherRain24h(String value) {
    return '$value مم خلال 24 ساعة';
  }

  @override
  String weatherFireDanger(String level) {
    return 'خطر الحرائق: $level';
  }

  @override
  String get weatherFireLow => 'ضعيف';

  @override
  String get weatherFireModerate => 'معتدل';

  @override
  String get weatherFireHigh => 'مرتفع';

  @override
  String get weatherFireVeryHigh => 'مرتفع جدا';

  @override
  String get weatherFireExtreme => 'قصوى';

  @override
  String weatherHeavyRain(String level) {
    return 'أمطار غزيرة: $level';
  }

  @override
  String get weatherRainWatch => 'يقظة';

  @override
  String get weatherRainWarning => 'إنذار';

  @override
  String get weatherCondClear => 'سماء صافية';

  @override
  String get weatherCondCloudy => 'غائم';

  @override
  String get weatherCondFog => 'ضباب';

  @override
  String get weatherCondRain => 'أمطار';

  @override
  String get weatherCondSnow => 'ثلوج';

  @override
  String get weatherCondStorm => 'عاصفة رعدية';

  @override
  String get weatherAlertsTitle => 'تنبيهات جوية سارية';

  @override
  String weatherSource(String source) {
    return 'المعطيات: $source';
  }

  @override
  String get weatherSimulationBadge => 'وضع المحاكاة';

  @override
  String get weatherSimulationHelp =>
      'قيم الطقس هذه محاكاة وليست قياسات حقيقية.';

  @override
  String get offlineFallbackTitle => 'لا يوجد اتصال بالإنترنت';

  @override
  String get offlineFallbackBody =>
      'بلاغك محفوظ في الهاتف وسيُرسل آليا عند عودة الإنترنت. لإعلام الحماية المدنية الآن:';

  @override
  String get offlineSendSms => 'الإرسال عبر رسالة قصيرة';

  @override
  String get offlineSmsHelp =>
      'يفتح تطبيق الرسائل برسالة قصيرة (نوع البلاغ وموقعه). أنت من يضغط على «إرسال».';

  @override
  String get offlineSmsFee => 'قد يحتسب مشغّل الهاتف ثمن رسالة قصيرة عادية.';

  @override
  String get offlineSmsFailed => 'تعذّر فتح تطبيق الرسائل. اتصل بالرقم 198.';

  @override
  String get rewardsTitle => 'مكافآتي';

  @override
  String get homeRewardsDesc =>
      'النقاط والشارات والشهادات المكتسبة بفضل البلاغات المفيدة.';

  @override
  String get rewardsBalanceLabel => 'رصيد النقاط';

  @override
  String get rewardsNoBadge => 'لا شارة بعد';

  @override
  String rewardsCurrentBadge(String badge) {
    return 'الشارة الحالية: $badge';
  }

  @override
  String rewardsNextBadge(String badge, int points) {
    return 'الشارة التالية، $badge: بقيت $points نقطة';
  }

  @override
  String get rewardsTopBadge => 'لديك أعلى شارة. شكرا على يقظتك.';

  @override
  String get rewardsConfirmNote =>
      'تظهر الشارات الفضية والذهبية وشارة السفير بعد أن يؤكدها عون من الحماية المدنية.';

  @override
  String get badgeBronze => 'برونزية';

  @override
  String get badgeSilver => 'فضية';

  @override
  String get badgeGold => 'ذهبية';

  @override
  String get badgeAmbassador => 'سفير';

  @override
  String get rewardsPausedTitle => 'النقاط موقوفة مؤقتا';

  @override
  String get rewardsPausedBody =>
      'مستوى الكارثة سارٍ حاليا. تُحفظ النقاط الجديدة وتُضاف عند انخفاض المستوى.';

  @override
  String rewardsPendingPoints(int points) {
    return 'نقاط في الانتظار: $points';
  }

  @override
  String get rewardsHistoryTitle => 'السجل';

  @override
  String get rewardsHistoryEmpty =>
      'لا نقاط بعد. تُضاف النقاط عندما يتم التحقق من بلاغ أرسلته ثم غلقه.';

  @override
  String get rewardsShowMore => 'عرض المزيد';

  @override
  String get pointsReasonReportVerified => 'بلاغ تم التحقق منه';

  @override
  String get pointsReasonHelpedRescue => 'بلاغ ساعد في إنقاذ';

  @override
  String get pointsReasonAccurateCategory => 'اختيار الصنف الصحيح';

  @override
  String get pointsReasonVolunteerMission => 'مهمة تطوعية منجزة';

  @override
  String get pointsReasonManual => 'تعديل من الحماية المدنية';

  @override
  String get pointsReasonRevocation => 'نقاط مسحوبة';

  @override
  String get pointsReasonOther => 'أخرى';

  @override
  String get rewardsCapped => 'تم بلوغ الحد اليومي';

  @override
  String rewardsDailyCap(int points) {
    return 'الحد الأقصى للنقاط في اليوم الواحد: $points.';
  }

  @override
  String get rewardsCertificatesTitle => 'الشهادات';

  @override
  String get rewardsCertificatesEmpty => 'لا شهادة بعد.';

  @override
  String rewardsCertificateYear(String year) {
    return 'سنة $year';
  }

  @override
  String get distinctionVigilantCitizen => 'المواطن اليقظ';

  @override
  String get distinctionBraveVolunteer => 'المتطوع الشجاع';

  @override
  String get distinctionLeadingInstitution => 'المؤسسة الرائدة';

  @override
  String distinctionBadge(String badge) {
    return 'شارة $badge';
  }

  @override
  String get distinctionOther => 'تميّز';

  @override
  String get rewardsOpenPdf => 'فتح الشهادة بصيغة PDF';

  @override
  String get rewardsPdfNoViewer =>
      'لا يوجد تطبيق على هذا الهاتف يمكنه فتح ملف PDF.';

  @override
  String get rewardsAnonymousTitle => 'البلاغات المجهولة لا تمنح نقاطا';

  @override
  String get rewardsAnonymousBody =>
      'البلاغ المرسل دون حساب لا يمكن ربطه بأي شخص، لذلك لا يمنح نقاطا ولا شارات ولا شهادات. أنشئ حسابا للمشاركة؛ وتبقى البلاغات المرسلة سابقا دون هوية مجهولة.';

  @override
  String get rewardsSafetyNotice =>
      'لا تعرّض نفسك أبدا للخطر من أجل التبليغ. سلامتك أولا: في حالة الطوارئ اتصل بالرقم 198.';

  @override
  String get rewardsPrizesNotice =>
      'النقاط والشارات والشهادات اعتراف علني وليست مالا. وتخضع أي جائزة سنوية لقرار من السلطة المختصة.';

  @override
  String rewardsOfflineCopy(String date) {
    return 'دون اتصال: نسخة محفوظة بتاريخ $date.';
  }

  @override
  String get rewardsHowTitle => 'كيف تكسب النقاط';

  @override
  String get rewardsHowBody =>
      'تُضاف النقاط عندما يتم التحقق من بلاغ أرسلته ثم غلقه، وتكون أكثر إذا ساعد في إنقاذ أو إذا اخترت الصنف الصحيح، وعن كل مهمة تطوعية منجزة. لا نقاط للبلاغات الكاذبة أو المرفوضة.';

  @override
  String trackPointsEarned(int points) {
    return 'النقاط المكتسبة بفضل هذا البلاغ: $points';
  }

  @override
  String get trackPointsOpenRewards => 'عرض مكافآتي';

  @override
  String get anonQuotaCardTitle => 'البلاغات دون حساب';

  @override
  String anonQuotaRemaining(int remaining, int limit) {
    return 'تبقّى $remaining من $limit';
  }

  @override
  String anonQuotaRemainingShort(int remaining) {
    return 'تبقّى $remaining';
  }

  @override
  String get anonQuotaExhaustedHint =>
      'تمّ بلوغ الحدّ: أنشئ حسابا لمواصلة التبليغ. زرّ النجدة والرقم 198 متاحان دائما.';

  @override
  String get anonQuotaTitle => 'التبليغ دون حساب';

  @override
  String get anonQuotaExplanation =>
      'لتفادي الاستعمال المسيء، يمكن لكل تثبيت للتطبيق إرسال عدد محدود من البلاغات دون حساب. بحساب مجاني تواصل التبليغ وتتابع بلاغاتك من أي جهاز ويكون لبلاغاتك وزن أكبر.';

  @override
  String get anonQuotaEmergencyNote =>
      'في حالة الطوارئ، يعمل زرّ النجدة والاتصال بالرقم 198 دائما، بحساب أو دونه.';

  @override
  String anonQuotaDraftKept(String code) {
    return 'بلاغك $code محفوظ على هذا الهاتف. سيُرسل فور إنشاء حساب أو تسجيل الدخول.';
  }

  @override
  String get anonQuotaReportKeptBody =>
      'تمّ بلوغ حدّ البلاغات دون حساب. هذا البلاغ محفوظ على هذا الهاتف وسيُرسل فور إنشاء حساب أو تسجيل الدخول.';

  @override
  String get anonQuotaOpen => 'لماذا هذا الحدّ؟';

  @override
  String get errorAnonQuotaExhausted =>
      'تمّ بلوغ حدّ البلاغات دون حساب على هذا الجهاز. يُرجى إنشاء حساب.';

  @override
  String get intro1Title => 'مرحبا بكم في ء-حماية';

  @override
  String get intro1Body =>
      'تطبيق ء-حماية يحدّد موقعك من هاتفك، وعند الطارئ يرسله مع بلاغك مباشرة إلى قاعة العمليات المختصة بالحماية المدنية، لتصلك النجدة أسرع وبالوسائل المناسبة.';

  @override
  String get intro2Title => 'بإشراف الديوان الوطني للحماية المدنية';

  @override
  String get intro2Body =>
      'يقدّم هذا التطبيقَ الديوانُ الوطني للحماية المدنية، المؤسسة العمومية المكلفة بالنجدة والإنقاذ ومجابهة الحرائق والكوارث على كامل التراب التونسي، والمستقبِلة لنداءات الرقم 198.';

  @override
  String get intro3Title => 'متى أستعمله؟';

  @override
  String get intro3Body =>
      'عند حريق، أو حادث مرور، أو شخص في خطر أو مصاب، أو غرق، أو انهيار، أو تسرب غاز، أو فيضان، أو أي وضع يهدّد الأرواح والممتلكات ويستوجب تدخل الحماية المدنية.';

  @override
  String get intro4Title => 'كيف يعمل؟';

  @override
  String get intro4Body =>
      'اختر نوع الحادث، والتقط صورة أو فيديو أو رسالة صوتية إن أمكن دون أن تعرّض نفسك للخطر، ثم أرسل. يصل بلاغك وموقعك فورا إلى المشغّل، وتتابع مآله خطوة بخطوة، وقد يتصل بك المشغّل لاستكمال المعطيات. وإن انقطع الإنترنت يُرسل البلاغ برسالة قصيرة، ويبقى الاتصال بالرقم 198 متاحا في كل لحظة.';

  @override
  String get intro5Title => 'أين يعمل؟';

  @override
  String get intro5Body =>
      'على كامل تراب الجمهورية التونسية، في الولايات الأربع والعشرين، ويُوجَّه بلاغك آليا إلى الإدارة الجهوية المختصة بمكان الحادث. خارج تونس اتصل برقم الطوارئ المحلي (112 في أغلب الدول).';

  @override
  String get terms1Title => '1. التعريف';

  @override
  String get terms1Body =>
      'ء-حماية منصة رقمية للديوان الوطني للحماية المدنية (يُشار إليه بـ «الديوان») للتبليغ عن حالات الطوارئ ومتابعتها. تضبط هذه الشروط العلاقة بين الديوان ومستعملي تطبيق الهاتف وبوابة المؤسسات.';

  @override
  String get terms2Title => '2. غايتنا';

  @override
  String get terms2Body =>
      'الغاية السامية لهذه المنصة حماية الأرواح والممتلكات، وإعادة بناء جسور الثقة بين المواطن والحماية المدنية عبر تواصل مباشر وشفاف. وصفُ الحادث بدقة ونقلُ المشهد كما هو يقلّصان زمن الاستجابة ويرفعان نجاعة التدخل.';

  @override
  String get terms3Title => '3. طبيعة الخدمة وحدودها';

  @override
  String get terms3Body =>
      '3.1 التطبيق وسيلة مكمّلة للرقم 198 ولا يعوّضه. في الخطر الداهم اتصل بالرقم 198 مباشرة.\n3.2 لا يقدّم التطبيق استشارة طبية، والإرشادات المعروضة فيه للتوعية العامة ولا تعوّض تعليمات أعوان الحماية المدنية.\n3.3 يتوقف عمل التطبيق على عوامل خارجة عن سيطرة الديوان: تغطية شبكة الهاتف والإنترنت، وإشارة تحديد الموقع، وشحن البطارية، وسلامة الهاتف. يعمل الديوان على أعلى درجات التوفر وإصلاح الأعطال في أقرب الآجال.';

  @override
  String get terms4Title => '4. التزامات المستعمل';

  @override
  String get terms4Body =>
      '4.1 استعمال التطبيق بحسن نية وللطوارئ الحقيقية فقط، وتقديم معطيات صحيحة ومحيّنة، خاصة رقم الهاتف.\n4.2 إبقاء خدمة تحديد الموقع مفعّلة واستعمال آخر إصدار من التطبيق.\n4.3 عدم تعريض النفس للخطر من أجل التصوير، واحترام تعليمات أعوان التدخل.\n4.4 عدم المساس بسلامة التطبيق أو تعطيله أو محاولة تجاوز وسائل حمايته أو إعادة هندسته.';

  @override
  String get terms5Title => '5. البلاغات الكاذبة وسوء الاستعمال';

  @override
  String get terms5Body =>
      'كل بلاغ يُسخّر فرق نجدة قد تحتاجها أرواح أخرى في اللحظة نفسها. إن تقديم بلاغ كاذب أو إنذار زائف عن قصد، أو أي استعمال تعسفي للتطبيق، يعرّض صاحبه للمساءلة والتتبعات طبقا للتشريع التونسي الجاري به العمل، ويمكن أن يؤدي إلى تعليق الحساب أو التبليغ من الجهاز المعني مؤقتا أو نهائيا.';

  @override
  String get terms6Title => '6. التزامات المؤسسات';

  @override
  String get terms6Body =>
      'تلتزم المؤسسة المسجلة بتقديم معطيات صحيحة ومحيّنة عن هويتها ونشاطها ومبانيها والمسؤولين عنها، وتتحمّل مسؤولية صحتها. إيداع مخطط الإخلاء ومخططات المبنى وتحيينها يسهّل التدخل ويختصر زمن البحث والإنقاذ. لا يُفعَّل حساب المؤسسة إلا بعد مصادقة الديوان.';

  @override
  String get terms7Title => '7. المتطوعون';

  @override
  String get terms7Body =>
      'لا تُمنح صفة المتطوع إلا بعد مصادقة الديوان. يلتزم المتطوع بتعليمات قاعة العمليات ولا يتدخل إلا في حدود المهمة المسندة إليه.';

  @override
  String get terms8Title => '8. حماية المعطيات الشخصية';

  @override
  String get terms8Body =>
      '8.1 تُعالَج المعطيات الشخصية طبقا للقانون الأساسي عدد 63 لسنة 2004 المؤرخ في 27 جويلية 2004 المتعلق بحماية المعطيات الشخصية، وتحت رقابة الهيئة الوطنية لحماية المعطيات الشخصية، وللغاية الوحيدة المتمثلة في معالجة حالات الطوارئ وإعلامك بمآل بلاغاتك.\n8.2 عند إرسال بلاغ تُنقل إلى الديوان: موقعك، ونوع الحادث، والوصف والوسائط المرفقة، ومعطيات حسابك إن وُجد.\n8.3 جهات اتصال الطوارئ ونص رسالة النجدة تُحفظ مشفّرة على هاتفك فقط ولا تُرسل إلى الديوان.\n8.4 يمكن التبليغ دون حساب باسم مستعار، دون تسجيل عنوان IP.\n8.5 لا يطّلع على المعطيات إلا الأعوان المرخّص لهم، وتُحفظ للمدة اللازمة لمعالجة الحالة والوفاء بالالتزامات القانونية. ولك حق النفاذ إليها وتصحيحها والاعتراض على معالجتها.';

  @override
  String get terms9Title => '9. تحديث التطبيق والشروط';

  @override
  String get terms9Body =>
      'يمكن للديوان تطوير التطبيق أو تعديل هذه الشروط. يُعلَم المستعمل بكل إصدار جديد وبما يتضمنه، ويُطلب منه الموافقة من جديد عند تغيير الشروط.';

  @override
  String get terms10Title => '10. القانون المنطبق';

  @override
  String get terms10Body =>
      'تخضع هذه الشروط للقانون التونسي، وتختص المحاكم التونسية بالنظر في كل نزاع يتعلق بها.';

  @override
  String get languageTitle => 'اختر لغتك';

  @override
  String get languageSubtitle =>
      'يمكنك تغييرها في أي وقت من شريط اللغة أعلى كل شاشة.';

  @override
  String get languageMenuTooltip => 'اللغة';

  @override
  String get introSkip => 'تخطٍّ';

  @override
  String introPage(int current, int total) {
    return 'الصفحة $current من $total';
  }

  @override
  String get call198 => 'اتصل بالرقم 198';

  @override
  String get termsScrollHint => 'مرّر حتى نهاية الشروط لتتمكن من الموافقة.';

  @override
  String get termsAccept => 'أوافق';

  @override
  String get termsDecline => 'لا أوافق';

  @override
  String get termsDeclinedTitle => 'لم تتم الموافقة على الشروط';

  @override
  String get termsDeclinedBody =>
      'لا يمكنك استعمال التطبيق دون الموافقة على الشروط، لكن الاتصال بالرقم 198 متاح دائما.';

  @override
  String get termsReadAgain => 'قراءة الشروط';

  @override
  String get permissionsTitle => 'الأذونات';

  @override
  String get permissionsIntro =>
      'لا يطلب ء-حماية إلا ما يحتاجه لمساعدتك. يمكنك تغيير هذه الاختيارات لاحقا من إعدادات الهاتف.';

  @override
  String get permLocationTitle => 'الموقع';

  @override
  String get permLocationBody =>
      'يُرسل مع بلاغك لتصل إليك النجدة. بدونه يجب أن تصف المكان وقد يتأخر الوصول إليك.';

  @override
  String get permNotificationsTitle => 'الإشعارات';

  @override
  String get permNotificationsBody =>
      'متابعة بلاغاتك والتنبيهات العامة قربك. بدونها لن تُنبَّه إلى خطر في منطقتك.';

  @override
  String get permSmsTitle => 'الرسائل القصيرة';

  @override
  String get permSmsBody =>
      'دون إنترنت يُرسل بلاغك برسالة قصيرة. لا حاجة لأي إذن: يفتح التطبيق رسالة جاهزة ترسلها بنفسك.';

  @override
  String get permContactsTitle => 'جهات الاتصال';

  @override
  String get permContactsBody =>
      'يُطلب فقط عندما تختار جهة اتصال للطوارئ، لاحقا.';

  @override
  String get permAllow => 'السماح';

  @override
  String get permAllowed => 'مسموح';

  @override
  String get permRefused => 'مرفوض: يمكنك السماح به من إعدادات الهاتف';

  @override
  String get permNoneNeeded => 'لا حاجة لإذن';

  @override
  String get permLater => 'لاحقا';

  @override
  String get signInTitle => 'الدخول';

  @override
  String get signInIntro =>
      'ادخل برقم هاتفك الجوال: نرسل لك رمزا برسالة قصيرة. دون كلمة سر.';

  @override
  String get signInPhoneLabel => 'رقم الهاتف الجوال';

  @override
  String get signInPhoneHint => '8 أرقام';

  @override
  String get signInPhoneInvalid =>
      'أدخل رقما جوالا تونسيا: 8 أرقام تبدأ بـ 2 أو 3 أو 4 أو 5 أو 9.';

  @override
  String get signInSendCode => 'أرسل الرمز';

  @override
  String get signInCodeLabel => 'الرمز الوارد في الرسالة';

  @override
  String signInCodeSentTo(String phone) {
    return 'أُرسل رمز من 6 أرقام إلى $phone.';
  }

  @override
  String get signInVerify => 'دخول';

  @override
  String signInResendIn(int seconds) {
    return 'إعادة إرسال الرمز بعد $seconds ث';
  }

  @override
  String get signInResend => 'أعد إرسال الرمز';

  @override
  String get signInChangeNumber => 'تغيير الرقم';

  @override
  String signInWrongCode(int tries) {
    return 'رمز خاطئ. المحاولات المتبقية: $tries.';
  }

  @override
  String get signInCodeExpired =>
      'انتهت صلاحية الرمز أو استُنفدت محاولاته. اطلب رمزا جديدا.';

  @override
  String get signInTooSoon => 'انتظر دقيقة قبل طلب رمز جديد.';

  @override
  String get signInLimit => 'طلبات كثيرة لهذا الرقم. أعد المحاولة بعد ساعة.';

  @override
  String get signInSmsUnavailable =>
      'تعذّر إرسال الرسالة. أعد المحاولة أو واصل كزائر.';

  @override
  String get signInNetworkError =>
      'لا يوجد اتصال. تحقّق من الإنترنت وأعد المحاولة.';

  @override
  String get signInGuest => 'المواصلة كزائر';

  @override
  String get signInGuestDesc => 'التبليغ دون حساب (عدد محدود من البلاغات).';

  @override
  String get signInInstitution => 'حساب مؤسسة';

  @override
  String get signInInstitutionDesc => 'للشركات والمدارس والنزل والإدارات.';

  @override
  String get signInEmail => 'الدخول بالبريد الإلكتروني وكلمة السر';

  @override
  String get signInPrivacyNote => 'يُستعمل رقمك فقط للاتصال بك بخصوص بلاغاتك.';

  @override
  String get simBanner =>
      '[SIM] محاكاة: تذهب الرسالة إلى بوابة الاختبار (notify-sim) لا إلى هاتف حقيقي.';

  @override
  String get homeSubtitle => 'الحماية المدنية التونسية';

  @override
  String get homeReportCardTitle => 'أبلغ عن حادث';

  @override
  String get homeReportCardDesc => 'صورة أو صوت أو نص، مع موقعك آليا';

  @override
  String get homeNumbersOffline => 'تعمل دون إنترنت';

  @override
  String get homeShortcuts => 'اختصارات';

  @override
  String get homeMyReports => 'بلاغاتي';

  @override
  String get homeSosMessage => 'رسالة النجدة';

  @override
  String get homeCall198 => 'مكالمة النجدة 198';

  @override
  String get locationOn => 'الموقع مفعّل';

  @override
  String get locationOff => 'الموقع غير مفعّل: قد يتأخر وصول النجدة إليك.';

  @override
  String get locationTurnOn => 'تفعيل';

  @override
  String get locationChecking => 'جارٍ التحقق من الموقع…';

  @override
  String get themeToggleTooltip => 'فاتح أو داكن';

  @override
  String get settingsColors => 'الألوان';

  @override
  String get colorOffice => 'الحماية المدنية (الشعار)';

  @override
  String get colorRed => 'أحمر ملكي';

  @override
  String get colorBlue => 'أزرق ملكي';

  @override
  String get colorGreen => 'أخضر';

  @override
  String get updateTitle => 'إصدار جديد متاح';

  @override
  String get updateMandatoryTitle => 'التحديث ضروري';

  @override
  String get updateMandatoryBody =>
      'هذا الإصدار لم يعد مدعوما. حدّث التطبيق لمواصلة استعمال ء-حماية. تبقى أرقام الطوارئ متاحة.';

  @override
  String updateWhatsNew(String version) {
    return 'الجديد في الإصدار $version';
  }

  @override
  String get updateDataKept => 'تُحفظ بلاغاتك وإعداداتك.';

  @override
  String get updateNow => 'تحديث';

  @override
  String get updateLater => 'لاحقا';

  @override
  String get updateOpenFailed => 'تعذّر فتح صفحة التنزيل.';

  @override
  String get requiredNote => 'الحقول المعلّمة بـ * إجبارية.';

  @override
  String get requiredSemantics => 'إجباري';

  @override
  String get errorOffensiveText =>
      'يحتوي النص على ألفاظ غير مسموح بها. يرجى إعادة صياغته.';

  @override
  String get guideTitle => 'دليل الطوارئ';

  @override
  String get guideHubHint =>
      'الحرائق، الكسور، الإسعافات الأولية، مشاكل التنفس… متوفر دون اتصال.';

  @override
  String get guideIntro =>
      'اختر المحور ثم الحالة. في انتظار وصول النجدة، اتبع الخطوات بالترتيب.';

  @override
  String guideItemsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count عنصرا',
      few: '$count عناصر',
      two: 'عنصران',
      one: 'عنصر واحد',
      zero: 'لا عناصر',
    );
    return '$_temp0';
  }

  @override
  String get guideEmpty => 'لا يوجد محتوى منشور هنا حاليا.';

  @override
  String get guideCallNow => 'اتصل فورا بالرقم 198 إذا';

  @override
  String get guideSteps => 'ماذا تفعل';

  @override
  String get guideDont => 'لا تفعل';

  @override
  String get guideCall198 => 'اتصل بالحماية المدنية، 198';

  @override
  String get guideSimBanner =>
      '[SIM] محتوى في انتظار المصادقة من الإطار الطبي للحماية المدنية. اتصل أولا بالرقم 198.';

  @override
  String get guideSimTag => '[SIM] في انتظار المصادقة الطبية';

  @override
  String get nearestTitle => 'الأقرب إليّ';

  @override
  String get nearestHint =>
      'مراكز الحماية المدنية، المستشفيات، الصيدليات… وإحداثياتك. يعمل دون اتصال بعد التنزيل.';

  @override
  String get nearestMyPosition => 'موقعي';

  @override
  String get nearestNoLocation =>
      'تحديد الموقع متوقف أو غير مسموح. فعّله لترى الأماكن الأقرب.';

  @override
  String get nearestCopy => 'نسخ';

  @override
  String get nearestCopied =>
      'نُسخت الإحداثيات. يمكنك قراءتها على عون الاستقبال.';

  @override
  String get nearestOffline =>
      'لا يوجد اتصال: تُعرض النسخة المحفوظة على هذا الهاتف.';

  @override
  String get nearestEmpty =>
      'لا شيء محفوظ على هذا الهاتف بعد. اتصل بالإنترنت مرة واحدة لتنزيل الأماكن.';

  @override
  String get nearestLoading => 'جارٍ تنزيل الأماكن للاستعمال دون اتصال…';

  @override
  String nearestUpdated(String date) {
    return 'حُدّثت الأماكن في $date';
  }

  @override
  String get nearestToVerify => 'للتثبت';

  @override
  String get nearestSimBanner =>
      '[SIM] بعض هذه الأماكن وهمية تقريبية للتجربة وليست أماكن حقيقية. في الطوارئ اتصل بـ 198.';

  @override
  String get nearestSimChip => '[SIM] تجربة';

  @override
  String get nearestNeedPosition => 'في انتظار تحديد موقعك.';

  @override
  String get nearestNone => 'لا يوجد مكان من هذا النوع مسجل بعد.';

  @override
  String nearestSource(String source) {
    return 'المصدر: $source';
  }

  @override
  String nearestCall(String phone) {
    return 'اتصل بالرقم $phone';
  }

  @override
  String get nearestRoute => 'المسار';

  @override
  String get contactTitle => 'اتصل بنا';

  @override
  String get contactMineTitle => 'طلباتي';

  @override
  String get contactEmergencyBanner =>
      'ليست للطوارئ. في حالة الطوارئ، اتصل بالرقم 198.';

  @override
  String get contactIntro =>
      'اطرح سؤالا، اطلب معلومة لدى الحماية المدنية، أبلغ عن خطر غير عاجل، اقترح فكرة أو أبلغ عن مشكلة في التطبيق. ستحصل على رقم لمتابعة طلبك.';

  @override
  String get contactKind => 'نوع الطلب';

  @override
  String get contactKindAccessInfo => 'النفاذ إلى المعلومة (القانون 2016-22)';

  @override
  String get contactKindHazard => 'خطر غير عاجل';

  @override
  String get contactKindQuestion => 'سؤال';

  @override
  String get contactKindSuggestion => 'مقترح';

  @override
  String get contactKindAppProblem => 'مشكلة في التطبيق';

  @override
  String get contactKindPartnership => 'شراكة';

  @override
  String get contactAccessInfoHint =>
      'يشترط القانون ذكر اسمك. يرد الديوان في الأجل القانوني (20 يوما).';

  @override
  String get contactNoGouvernorat => 'غير مرتبط بولاية';

  @override
  String get contactSubject => 'الموضوع';

  @override
  String get contactMessage => 'رسالتك';

  @override
  String get contactDetailsHint =>
      'معطيات الاتصال اختيارية: بدونها يظهر الرد هنا فقط في «طلباتي».';

  @override
  String get contactName => 'الاسم واللقب';

  @override
  String get contactEmail => 'البريد الإلكتروني';

  @override
  String get contactEmailInvalid => 'أدخل بريدا إلكترونيا صحيحا.';

  @override
  String contactLength(int min, int max) {
    return 'بين $min و$max حرفا.';
  }

  @override
  String get contactSend => 'إرسال';

  @override
  String get contactSentTitle => 'تمّ إرسال الطلب';

  @override
  String get contactSentBody => 'احتفظ بهذا الرقم لمتابعة طلبك:';

  @override
  String get contactSeeMine => 'عرض طلباتي';

  @override
  String get contactMineEmpty => 'لم ترسل أي طلب بعد.';

  @override
  String get contactStatusReceived => 'وارد';

  @override
  String get contactStatusInProgress => 'قيد المعالجة';

  @override
  String get contactStatusAnswered => 'تمّ الرد';

  @override
  String get contactStatusClosed => 'مغلق';

  @override
  String get contactStatusRejected => 'مرفوض';

  @override
  String contactDue(String date) {
    return 'الرد متوقع قبل $date';
  }

  @override
  String get contactAnswer => 'رد الديوان';

  @override
  String get contactRejectReason => 'السبب المبلّغ من الديوان';

  @override
  String get errorFeatureOff => 'هذه الخدمة غير متاحة بعد.';

  @override
  String get errorAlreadyLinked => 'أنت مرتبط بهذا الشخص مسبقًا.';

  @override
  String get errorOwnInvitation => 'هذا رمزك أنت: أعطه للشخص الآخر.';

  @override
  String get errorTooManyLinks => 'بلغت العدد الأقصى للأشخاص المرتبطين.';

  @override
  String get errorTooManyInvitations =>
      'دعوات مفتوحة كثيرة. استعمل إحداها أو انتظر انتهاء صلاحيتها.';

  @override
  String get errorNoLinkedContact => 'لا يوجد شخص مرتبط لتنبيهه داخل التطبيق.';

  @override
  String get errorCheckActive => 'يوجد فحص سلامة جارٍ بالفعل.';

  @override
  String get errorHistoryOff => 'سجل المواقع مُطفأ.';

  @override
  String get errorDurationTooLong => 'هذه المدة أطول من المسموح به.';

  @override
  String get safetyTitle => 'السلامة الشخصية';

  @override
  String get safetySettingsHint =>
      'جهات الاتصال للطوارئ، رسالة الاستغاثة، الملف الطبي';

  @override
  String get safetyIntro =>
      'حضّر من تُنبّه وماذا تُرسل إذا حدث لك مكروه. جهات اتصالك ورسالتك وملفك الطبي تبقى على هذا الهاتف.';

  @override
  String get safetySendSos => 'أرسل رسالة الاستغاثة';

  @override
  String get safetySomeone => 'أحد معارفك';

  @override
  String get safetyDelete => 'حذف';

  @override
  String get safetyEdit => 'تعديل';

  @override
  String get safetyCopy => 'نسخ';

  @override
  String get safetyCopied => 'تم النسخ.';

  @override
  String get safetyDone => 'تم';

  @override
  String get safetySaved => 'تم الحفظ.';

  @override
  String get safetyBySms => 'رسالة نصية';

  @override
  String safetyAccuracy(int meters) {
    return '± $meters م';
  }

  @override
  String safetyMinutes(int minutes) {
    return '$minutes دق';
  }

  @override
  String safetyHours(int hours) {
    return '$hours س';
  }

  @override
  String safetyHoursMinutes(int hours, int minutes) {
    return '$hours س $minutes دق';
  }

  @override
  String get safetyContactsTitle => 'جهات الاتصال للطوارئ';

  @override
  String safetyContactsCount(int count) {
    return 'عدد جهات الاتصال: $count';
  }

  @override
  String get safetyContactsIntro =>
      'حتى 10 أشخاص يتلقّون رسالة الاستغاثة عبر الرسائل النصية أو واتساب.';

  @override
  String get safetyContactsPrivacy =>
      'تُحفظ على هذا الهاتف فقط. لا يقرأ التطبيق دفتر عناوينك ولا يرسله أبدًا: أنت تختار كل رقم.';

  @override
  String safetyContactsFull(int max) {
    return 'بلغت $max جهات اتصال.';
  }

  @override
  String get safetyContactsEmpty => 'لا توجد جهة اتصال للطوارئ بعد.';

  @override
  String get safetyContactAdd => 'إضافة جهة اتصال';

  @override
  String get safetyContactPick => 'اختيار من جهات اتصالي';

  @override
  String get safetyContactPickHint =>
      'لا يصل إلى التطبيق إلا الرقم الذي تختاره.';

  @override
  String get safetyContactType => 'كتابة رقم';

  @override
  String get safetyContactTitle => 'جهة اتصال للطوارئ';

  @override
  String get safetyContactName => 'الاسم';

  @override
  String get safetyContactNameRequired => 'أدخل اسمًا.';

  @override
  String get safetyContactPhone => 'رقم الهاتف';

  @override
  String get safetyContactExists => 'هذا الرقم موجود في قائمتك.';

  @override
  String get safetyContactLinked => 'مرتبط: يتلقى التنبيه داخل التطبيق';

  @override
  String get safetyContactGroups => 'المجموعات';

  @override
  String safetyContactDeleteTitle(String name) {
    return 'حذف $name؟';
  }

  @override
  String get safetyGroupsTitle => 'المجموعات';

  @override
  String get safetyGroupsEmpty =>
      'تسمح المجموعات بتنبيه بعض الأشخاص فقط (العائلة، الجيران…).';

  @override
  String get safetyGroupAdd => 'مجموعة جديدة';

  @override
  String get safetyGroupName => 'اسم المجموعة';

  @override
  String get safetyGroupNameHint => 'العائلة، الجيران، العمل…';

  @override
  String safetyGroupDeleteTitle(String name) {
    return 'حذف مجموعة $name؟';
  }

  @override
  String get safetyGroupDeleteBody => 'تبقى جهات الاتصال في قائمتك.';

  @override
  String get safetyMessageTitle => 'رسالة الاستغاثة';

  @override
  String get safetyMessageHint => 'نصّك، ومهلة 5 ثوانٍ للإلغاء';

  @override
  String get safetyMessageText => 'رسالتك';

  @override
  String get safetyMessageAdded =>
      'يضيف التطبيق رابط موقعك ودقّته والوقت ومستوى البطارية.';

  @override
  String get safetyCancelWindow => '5 ثوانٍ للإلغاء';

  @override
  String get safetyCancelWindowHint =>
      'يتجنّب الإرسال عن طريق الخطأ. أطفئه للإرسال فورًا.';

  @override
  String get safetyPreview => 'معاينة';

  @override
  String get sosDefaultTemplate => 'أحتاج إلى مساعدة. هذا موقعي.';

  @override
  String get sosLabelPosition => 'الموقع';

  @override
  String get sosLabelAccuracy => 'الدقة';

  @override
  String get sosLabelTime => 'الساعة';

  @override
  String get sosLabelBattery => 'البطارية';

  @override
  String get sosLabelNoPosition => 'الموقع غير متوفر.';

  @override
  String get safetySendIntro =>
      'يتلقى معارفك رسالتك مع موقعك. يُنبَّه المرتبطون داخل التطبيق، ويُفتح تطبيق الرسائل بكل الأرقام وتضغط أنت على إرسال.';

  @override
  String get safetyNoContacts => 'أضف أولًا جهة اتصال واحدة على الأقل.';

  @override
  String get safetySendTo => 'إرسال إلى';

  @override
  String safetySendToAll(int count) {
    return 'الجميع ($count)';
  }

  @override
  String safetySendChannels(int count) {
    return 'الأشخاص المرتبطون الذين يُنبَّهون داخل التطبيق: $count. ثم الرسائل النصية، ثم واتساب.';
  }

  @override
  String get safetySendSmsOnly =>
      'دون حساب، تُرسل الرسالة عبر الرسائل النصية وواتساب فقط.';

  @override
  String get safetySendNow => 'أرسل الآن';

  @override
  String safetySendingIn(int seconds) {
    return 'الإرسال بعد $seconds ث…';
  }

  @override
  String get safetySending => 'جارٍ تحديد موقعك والإرسال…';

  @override
  String safetySentApp(int count) {
    return 'وصل التنبيه داخل التطبيق إلى $count من المرتبطين.';
  }

  @override
  String get safetySentAppFailed =>
      'تعذّر إرسال التنبيه داخل التطبيق (لا توجد شبكة؟). فُتحت الرسالة النصية مع ذلك.';

  @override
  String safetySentSms(int count) {
    return 'الرسالة النصية جاهزة لـ $count رقم: اضغط إرسال في تطبيق الرسائل.';
  }

  @override
  String get safetyWhatsApp => 'عبر واتساب أيضًا';

  @override
  String get safetyWhatsAppChoose => 'اختر محادثة أو مجموعة واتساب';

  @override
  String get safetyLinkedTitle => 'الأشخاص المرتبطون';

  @override
  String safetyLinkedCount(int count) {
    return 'المرتبطون: $count';
  }

  @override
  String get safetyLinkedIntro =>
      'يمكن ربط قريب يستعمل ء-حماية أيضًا بك. عندها يرنّ تنبيه استغاثتك على هاتفه حتى في الوضع الصامت.';

  @override
  String get safetyLinkedNeedsAccount =>
      'يتطلب الربط حسابًا في ء-حماية على الهاتفين.';

  @override
  String get safetyLinkedEmpty => 'لا يوجد أي شخص مرتبط بعد.';

  @override
  String get safetyLinkedPrivacy =>
      'يرى الشخص المرتبط اسمك ورقمك وتنبيهاتك. يمكن لأيّ منكما إلغاء الربط في أي وقت.';

  @override
  String get safetyLinkedDone => 'تم الربط.';

  @override
  String safetyLinkedPush(String name) {
    return 'أنت الآن مرتبط بـ $name.';
  }

  @override
  String get safetyInvite => 'دعوة';

  @override
  String get safetyInviteTitle => 'رمز دعوتك';

  @override
  String get safetyInviteBody =>
      'أعطِ هذا الرمز للشخص. يُدخله في ء-حماية، السلامة الشخصية، الأشخاص المرتبطون.';

  @override
  String safetyInviteExpires(String time) {
    return 'صالح حتى $time، لمرة واحدة.';
  }

  @override
  String safetyInviteText(String code) {
    return 'ارتبط بي في ء-حماية لننبّه بعضنا في حالات الطوارئ. رمزي: $code';
  }

  @override
  String get safetyEnterCode => 'إدخال رمز';

  @override
  String get safetyCodeInvalid => 'هذا الرمز خاطئ أو مستعمل أو منتهي الصلاحية.';

  @override
  String get safetyLinkConfirmTitle => 'الارتباط بهذا الشخص؟';

  @override
  String safetyLinkConfirmBody(String who) {
    return 'سيتلقى $who تنبيهاتك وستتلقى تنبيهاته.';
  }

  @override
  String get safetyLinkAccept => 'ربط';

  @override
  String get safetyUnlink => 'إلغاء الربط';

  @override
  String safetyUnlinkTitle(String name) {
    return 'إلغاء الربط مع $name؟';
  }

  @override
  String get safetyUnlinkBody => 'لن يتلقى أيّ منكما تنبيهات الآخر.';

  @override
  String get safetyAlertTitle => 'تنبيه استغاثة';

  @override
  String safetyAlertFrom(String name) {
    return '$name يحتاج إلى مساعدة';
  }

  @override
  String safetyAlertCheckFrom(String name) {
    return 'لم يؤكّد $name أنه بخير';
  }

  @override
  String get safetyAlertMine => 'تنبيهك';

  @override
  String safetyAlertAt(String time) {
    return 'أُرسل على الساعة $time';
  }

  @override
  String safetyAlertBattery(int level) {
    return 'البطارية $level%';
  }

  @override
  String safetyAlertSeenBy(int seen, int total) {
    return 'فتحه $seen من $total';
  }

  @override
  String get safetyAlertNoPosition => 'لم يُرسل أي موقع.';

  @override
  String safetyAlertLive(String time) {
    return 'موقع مباشر، حُدّث على الساعة $time';
  }

  @override
  String safetyAlertPositionAt(String time) {
    return 'الموقع على الساعة $time';
  }

  @override
  String safetyAlertCall(String name) {
    return 'اتصل بـ $name';
  }

  @override
  String get safetyAlertRoute => 'المسار';

  @override
  String get safetyAlertReportHint =>
      'إذا كان في خطر، اتصل بالحماية المدنية وأعطهم الموقع المبيّن أعلاه.';

  @override
  String get safetyAlertCall198 => 'اتصل بـ 198 نيابة عنه';

  @override
  String get safetyAlertReport => 'بلّغ عنه في التطبيق';

  @override
  String get safetyLiveTitle => 'الموقع المباشر';

  @override
  String get safetyLiveHint => 'رابط يُظهر مكانك لمدة محدودة';

  @override
  String get safetyLiveRunning => 'موقعك قيد المشاركة';

  @override
  String get safetyLiveIntro =>
      'أنشئ رابطًا يُظهر موقعك أثناء تنقلك. يتوقف وحده في نهاية المدة أو عند ضغطك على إيقاف. من لديه الرابط يرى النقطة على الخريطة دون اسمك.';

  @override
  String get safetyLiveNeedsAccount =>
      'يتطلب الموقع المباشر حسابًا في ء-حماية.';

  @override
  String get safetyLiveFor => 'المشاركة لمدة';

  @override
  String get safetyLiveStart => 'ابدأ المشاركة';

  @override
  String get safetyLiveStop => 'أوقف المشاركة';

  @override
  String get safetyLivePrivacy =>
      'تُحذف المواقع بعد 24 ساعة من انتهاء المشاركة. يبقى إشعار ظاهرًا طوال المشاركة.';

  @override
  String safetyLiveLeft(String duration) {
    return 'المتبقي $duration';
  }

  @override
  String safetyLiveLastSent(String time) {
    return 'آخر إرسال على الساعة $time';
  }

  @override
  String safetyLiveShareText(String link) {
    return 'تابع موقعي مباشرة: $link';
  }

  @override
  String get safetyLiveSmsContacts => 'رسالة نصية لجهات اتصالي';

  @override
  String get safetyLiveNoticeTitle => 'ء-حماية: الموقع قيد المشاركة';

  @override
  String get safetyLiveNoticeText =>
      'يُرسل موقعك طوال المشاركة أو فحص السلامة.';

  @override
  String get safetyCheckTitle => 'فحص السلامة';

  @override
  String get safetyCheckHint => 'يُنبَّه المرتبطون إن لم تؤكّد في الوقت';

  @override
  String get safetyCheckRunning => 'فحص سلامة جارٍ';

  @override
  String get safetyCheckIntro =>
      'خروج بمفردك، مشي ليلًا، سفر؟ حدّد وقتًا. إن لم تضغط «أنا بخير» قبل انتهائه، يتلقى المرتبطون بك تنبيهًا بآخر موقع لك حتى لو كان هاتفك مطفأ. لا تُنبَّه الحماية المدنية.';

  @override
  String get safetyCheckNeedsAccount =>
      'يتطلب فحص السلامة حسابًا في ء-حماية وأشخاصًا مرتبطين.';

  @override
  String get safetyCheckNoLinks =>
      'اربط شخصًا واحدًا على الأقل أولًا: يذهب التنبيه إلى المرتبطين.';

  @override
  String get safetyCheckIn => 'التأكيد بعد';

  @override
  String get safetyCheckMessage => 'رسالة لمعارفك';

  @override
  String get safetyCheckMessageHint => 'لم أؤكّد أنني وصلت بسلام.';

  @override
  String get safetyCheckStart => 'ابدأ الفحص';

  @override
  String get safetyCheckPrivacy =>
      'تذكير قبل 10 دقائق وقبل دقيقة. يُحذف الفحص وموقعه بعد 7 أيام من انتهائه.';

  @override
  String safetyCheckDue(String time) {
    return 'أكّد قبل الساعة $time';
  }

  @override
  String safetyCheckContacts(int count) {
    return 'المرتبطون: $count';
  }

  @override
  String get safetyCheckOk => 'أنا بخير';

  @override
  String safetyCheckExtend(int minutes) {
    return 'أضف $minutes دقيقة';
  }

  @override
  String get safetyCheckFired => 'تم تنبيه معارفك';

  @override
  String get safetyCheckFiredHint =>
      'لم تؤكّد في الوقت. إن كنت بخير فأخبرهم، وإلا فأرسل رسالة الاستغاثة.';

  @override
  String get safetyCheckReminder10 =>
      'ينتهي فحص السلامة بعد 10 دقائق. افتح ء-حماية للتأكيد.';

  @override
  String get safetyCheckReminder1 =>
      'بقيت دقيقة: أكّد الآن وإلا سيُنبَّه معارفك.';

  @override
  String get safetyTestTitle => 'الفحص الذاتي';

  @override
  String get safetyTestHint => 'تحقّق أن كل شيء يعمل دون إرسال أي شيء';

  @override
  String get safetyTestIntro =>
      'يفحص هذا الهاتف: صوت الإنذار، الموقع، الشبكة، الإشعارات والبطارية.';

  @override
  String get safetyTestAlarm => 'شغّل الإنذار';

  @override
  String get safetyTestAlarmTitle => 'تجربة: تنبيه استغاثة';

  @override
  String get safetyTestAlarmBody =>
      'هكذا يرنّ تنبيه من شخص مرتبط. لم يُرسل أي شيء.';

  @override
  String get safetyTestAlarmSent => 'عُرض إنذار التجربة.';

  @override
  String get safetyTestRunning => 'جارٍ الفحص…';

  @override
  String get safetyTestNotificationsOn => 'الإشعارات مسموح بها';

  @override
  String get safetyTestNotificationsOff =>
      'الإشعارات محظورة: لا تصلك التنبيهات';

  @override
  String get safetyTestCriticalOn => 'التنبيهات ترنّ حتى في الوضع الصامت';

  @override
  String get safetyTestCriticalOff => 'التنبيهات لا ترنّ في الوضع الصامت';

  @override
  String get safetyTestCriticalFix => 'تفعيل';

  @override
  String get safetyTestDnd => 'وضع عدم الإزعاج مفعّل الآن';

  @override
  String get safetyTestOnline => 'الشبكة متوفرة';

  @override
  String get safetyTestOffline =>
      'لا توجد شبكة: تعمل الرسائل النصية والمكالمات فقط';

  @override
  String get safetyTestPosition => 'تم تحديد الموقع';

  @override
  String get safetyTestNoPosition => 'لا يوجد موقع: فعّل تحديد الموقع';

  @override
  String safetyTestBattery(int level) {
    return 'البطارية $level%';
  }

  @override
  String get safetyTestBatteryUnknown => 'مستوى البطارية غير معروف';

  @override
  String get safetyTestPowerSave => 'موفّر البطارية مفعّل: قد تتأخر التنبيهات';

  @override
  String safetyTestContacts(int contacts, int links) {
    return 'جهات الطوارئ: $contacts · المرتبطون: $links';
  }

  @override
  String get safetyTestAgain => 'أعد الفحص';

  @override
  String get safetyTestNothingSent =>
      'لا يُرسل أي شيء لأي أحد أثناء الفحص الذاتي.';

  @override
  String get safetyRecentTitle => 'التنبيهات الأخيرة';

  @override
  String get safetyRecentReceived => 'الواردة (آخر 24 ساعة)';

  @override
  String get safetyRecentSentTitle => 'المُرسلة من هذا الهاتف';

  @override
  String get safetyRecentClear => 'مسح';

  @override
  String get safetyRecentEmpty => 'لا شيء بعد.';

  @override
  String get safetyRecentSos => 'رسالة الاستغاثة';

  @override
  String get safetyRecentSent => 'أُرسل';

  @override
  String get safetyRecentCancelled => 'أُلغي';

  @override
  String get safetyRecentOk => 'تم';

  @override
  String get safetyRecentFailed => 'لم يُرسل';

  @override
  String safetyRecentRecipients(int count) {
    return '$count مستلم';
  }

  @override
  String get safetyChannelApp => 'تنبيه داخل التطبيق';

  @override
  String get safetyRecentPrivacy => 'تبقى هذه القائمة على هذا الهاتف.';

  @override
  String get safetyMedicalTitle => 'الملف الطبي';

  @override
  String get safetyMedicalHint => 'معلومات مفيدة للمسعفين، على هذا الهاتف فقط';

  @override
  String get safetyMedicalSaved => 'محفوظ على هذا الهاتف';

  @override
  String get medicalConsentTitle => 'قبل البدء';

  @override
  String get medicalConsentBody =>
      'ملفك الطبي بيانات صحية. يبقى مشفّرًا على هذا الهاتف. لا يُرسل إلى الحماية المدنية إلا مع بلاغ تختار فيه «إرفاق ملفي الطبي»، ثم يُحذف بعد 30 يومًا من غلق البلاغ. يمكنك تعديله أو حذفه في أي وقت. كل الحقول اختيارية.';

  @override
  String get medicalConsentCheck =>
      'أوافق على حفظ ملفي الطبي على هذا الهاتف وفق هذه الشروط';

  @override
  String get medicalCreate => 'أنشئ ملفي الطبي';

  @override
  String get medicalIntro => 'املأ ما تريد فقط. يُحفظ مشفّرًا على هذا الهاتف.';

  @override
  String get medicalSex => 'الجنس';

  @override
  String get medicalSexFemale => 'أنثى';

  @override
  String get medicalSexMale => 'ذكر';

  @override
  String get medicalNotSaid => 'غير محدد';

  @override
  String get medicalBirthDate => 'تاريخ الولادة';

  @override
  String get medicalBloodGroup => 'فصيلة الدم';

  @override
  String get medicalAllergies => 'الحساسية';

  @override
  String get medicalConditions => 'الأمراض المزمنة';

  @override
  String get medicalMedications => 'الأدوية المعتادة';

  @override
  String get medicalOther => 'أخرى (حمل، جهاز طبي، إعاقة…)';

  @override
  String get medicalTreatmentCard => 'رقم بطاقة العلاج';

  @override
  String get medicalContactName => 'الشخص الذي يُتصل به';

  @override
  String get medicalContactPhone => 'رقم هاتفه';

  @override
  String get medicalContact => 'جهة الاتصال';

  @override
  String get medicalLock => 'طلب قفل الهاتف';

  @override
  String get medicalLockHint => 'رمزك أو نمطك أو بصمتك قبل فتح الملف.';

  @override
  String get medicalLocked => 'ملفك الطبي مقفل.';

  @override
  String get medicalUnlock => 'فتح القفل';

  @override
  String get medicalUnlockHint => 'أكّد هويتك لفتح الملف الطبي.';

  @override
  String get medicalNoPhoneLock =>
      'لا يوجد قفل شاشة على هذا الهاتف، لذلك لا يمكن قفل الملف.';

  @override
  String get medicalForRescuer => 'اعرضه على المسعف';

  @override
  String get medicalCopy => 'نسخه كنص';

  @override
  String get medicalEmpty => 'الملف الطبي فارغ.';

  @override
  String get medicalAttachHint =>
      'في البلاغ، اختر «إرفاق ملفي الطبي» لإرساله مع ذلك البلاغ فقط.';

  @override
  String get medicalDelete => 'احذف ملفي الطبي';

  @override
  String get medicalDeleteTitle => 'حذف الملف الطبي؟';

  @override
  String get medicalDeleteBody =>
      'يُمحى من هذا الهاتف. النسخ المرفقة سابقًا ببلاغات تُحذف بعد 30 يومًا من غلقها.';

  @override
  String get medicalDeleted => 'تم حذف الملف الطبي.';

  @override
  String get reportAttachMedical => 'إرفاق ملفي الطبي بهذا البلاغ';

  @override
  String get reportAttachMedicalHint =>
      'تقرأ قاعة العمليات بطاقة الطوارئ فقط. بقية ملفك تُقفل على هاتفك لأطباء الحماية المدنية في الجهة وللّجنة الطبية، وكل فتح يُسجَّل وتراه في تطبيقك.';

  @override
  String get safetyHistoryTitle => 'سجل المواقع (72 ساعة)';

  @override
  String get safetyHistoryOn => 'مفعّل';

  @override
  String get safetyHistoryOff => 'مُطفأ';

  @override
  String get safetyHistoryNotice =>
      'إذا فُقدت، يمكن للحماية المدنية معرفة أين كان هاتفك خلال آخر 72 ساعة. لا تطّلع عليه إلا لبلاغ تعالجه، مع ذكر السبب، ويتم إعلامك. يُحذف كل موقع بعد 72 ساعة، وكلها دفعة واحدة عند الإطفاء.';

  @override
  String get safetyHistoryUnavailable => 'غير متاح بعد.';

  @override
  String get safetyHistoryConsent =>
      'أوافق على حفظ مواقعي لمدة 72 ساعة وفق هذه الشروط';

  @override
  String get safetyHistoryTurnOn => 'تفعيل';

  @override
  String get safetyHistoryTurnOff => 'إطفاء وحذف';

  @override
  String safetyHistoryUntil(String time) {
    return 'حتى $time';
  }

  @override
  String get safetyHistoryViewedTitle => 'تم الاطلاع على سجل مواقعك';

  @override
  String get safetyHistoryViewedBody =>
      'اطّلعت عليه الحماية المدنية في إطار بلاغ. افتح ء-حماية للتفاصيل.';

  @override
  String get doctorTitle => 'فضاء الأطباء';

  @override
  String get doctorIntro =>
      'هل أنت طبيب؟ سجّل صفتك لتستقبل الملفات الطبية المرفقة بالبلاغات، مقفلة ولا يفتحها إلا الأطباء الموثَّقون. تتحقق الحماية المدنية من رقم تسجيلك قبل أن يصلك أي ملف.';

  @override
  String get doctorChoose => 'اختر صفتك';

  @override
  String get doctorKindVolunteer => 'طبيب متطوع';

  @override
  String get doctorKindVolunteerHelp =>
      'طبيب مختص يقبل استقبال ملفات طبية لإبداء رأيه، عندما يحيلها إليه زميل.';

  @override
  String get doctorKindCivilProtection => 'طبيب الحماية المدنية';

  @override
  String get doctorKindCivilProtectionHelp =>
      'طبيب تابع للحماية المدنية، يستلم الملفات الطبية لبلاغات ولايته ويحيلها إلى المختصين.';

  @override
  String get doctorApply => 'التسجيل كطبيب';

  @override
  String get doctorKind => 'الصفة';

  @override
  String get doctorSpecialties => 'الاختصاص (من 1 إلى 4)';

  @override
  String get doctorSpecialtiesRequired =>
      'اختر اختصاصاً واحداً على الأقل وأربعة على الأكثر.';

  @override
  String get doctorLicence => 'رقم التسجيل بعمادة الأطباء';

  @override
  String get doctorNumberInvalid =>
      'من 3 إلى 30 خانة: أرقام وحروف لاتينية و- و/.';

  @override
  String get doctorWorkplace => 'مكان العمل (المؤسسة)';

  @override
  String get doctorGouvernorat => 'ولاية مكان العمل';

  @override
  String get doctorGouvernoratHelp => 'تحدّد مجموعة الأطباء التي تنتمي إليها.';

  @override
  String get doctorCpUnit => 'الوحدة أو الإدارة الجهوية';

  @override
  String get doctorCpStaffNo => 'المعرّف المهني';

  @override
  String get doctorTermsTitle => 'شروط صفة الطبيب';

  @override
  String get doctorTermsBody =>
      'الملفات الطبية سرّية: لا تُفتح إلا لغرض إسعاف صاحبها، ولا تُنسخ ولا تُشارك خارج المنظومة، وكل فتح يُسجَّل. الرأي الذي تبديه عن بعد استشاري ولا يعوّض الفحص المباشر. يمكن للحماية المدنية تعليق صفتك عند الإخلال بهذه الشروط.';

  @override
  String get doctorTermsAccept => 'قرأت الشروط وأقبلها';

  @override
  String get doctorTermsRequired => 'يجب قبول الشروط.';

  @override
  String get doctorRecheckNote =>
      'تغيير الصفة أو الاختصاص أو الأرقام أو الولاية يعيد طلبك إلى التحقق.';

  @override
  String get doctorSubmit => 'إرسال للتوثيق';

  @override
  String get doctorSubmitted =>
      'أُرسل طلبك. ستتحقق الحماية المدنية من رقم تسجيلك.';

  @override
  String get doctorHelpPending =>
      'طلبك قيد التحقق. لن يصلك أي ملف طبي قبل التوثيق.';

  @override
  String get doctorHelpApproved => 'صفتك موثّقة، وأنت ضمن مجموعة أطباء ولايتك.';

  @override
  String get doctorHelpRejected => 'لم يُقبل طلبك. يمكنك تصحيحه وإعادة إرساله.';

  @override
  String get doctorHelpSuspended => 'صفتك معلّقة، فلن تصلك ملفات طبية.';

  @override
  String get doctorHelpWithdrawn => 'تخلّيت عن صفة الطبيب وحُذفت أرقامك.';

  @override
  String get doctorAvailable => 'متاح لاستقبال الطلبات';

  @override
  String doctorAvailableUntil(String time) {
    return 'متاح حتى $time';
  }

  @override
  String doctorCommitteeMember(String date) {
    return 'عضو اللجنة الطبية إلى غاية $date';
  }

  @override
  String get doctorCommitteeHelp =>
      'عيّنك مدير النظام. من هذا الحساب ستطّلع على الملفات الطبية وآراء الأطباء المختصين في كل الولايات. كل فتح يتطلب سبباً ويُسجَّل، ويرى المواطن «اللجنة الطبية» دون اسمك.';

  @override
  String get doctorAvailableHelp =>
      'يظهر المتاحون أولاً في قائمة الإحالة. تنتهي الإتاحة تلقائياً بعد 8 ساعات.';

  @override
  String get doctorAvailableBadge => 'متاح';

  @override
  String get medicalCardTitle => 'بطاقة الطوارئ';

  @override
  String get medicalCardHint =>
      'ما تختاره هنا يبقى مقروءًا لقاعة العمليات وأعوان الإنقاذ. بقية الحقول تُقفل للأطباء فقط.';

  @override
  String get errorDoctorKeyMissing => 'أنشئ مفتاحك الشخصي أولًا.';

  @override
  String get errorNotCommitteeMember => 'لم تعد عضوًا في اللجنة الطبية.';

  @override
  String get errorReasonRequired => 'اذكر سببًا.';

  @override
  String get doctorKeyTitle => 'مفتاحي الشخصي';

  @override
  String get doctorKeyCreateHelp =>
      'تُقفل الملفات الطبية لك بمفتاح يحميه رمز تختاره أنت. لا نعرف رمزك ولا نستطيع استرجاعه.';

  @override
  String get doctorKeyReady => 'مفتاحك جاهز على هذا الهاتف.';

  @override
  String get doctorKeyRestoreHelp =>
      'مفتاحك غير موجود على هذا الهاتف. أدخل رمزك لاستعادته.';

  @override
  String get doctorKeyCreate => 'إنشاء مفتاحي';

  @override
  String get doctorKeyRestore => 'استعادة مفتاحي';

  @override
  String get doctorKeyForgot => 'نسيت رمزي';

  @override
  String get doctorKeyResetWarning =>
      'سيُنشأ مفتاح جديد. الملفات التي وصلتك بالمفتاح القديم لن تُفتح بعد الآن، إلا إذا أحالها إليك زميل.';

  @override
  String get doctorKeyNew => 'مفتاح جديد';

  @override
  String get doctorKeyChooseCode => 'اختر رمزك';

  @override
  String get doctorKeyEnterCode => 'أدخل رمزك';

  @override
  String get doctorKeyCodeHint =>
      'من 6 إلى 12 رقمًا. احفظه جيدًا: لا يمكن استرجاعه.';

  @override
  String get doctorKeyCode => 'الرمز';

  @override
  String get doctorKeyCodeAgain => 'أعد كتابة الرمز';

  @override
  String get doctorKeyCodeInvalid => 'الرمز من 6 إلى 12 رقمًا.';

  @override
  String get doctorKeyCodeMismatch => 'الرمزان مختلفان.';

  @override
  String get doctorKeyWrongCode => 'الرمز غير صحيح.';

  @override
  String get doctorFiles => 'الملفات الطبية';

  @override
  String get doctorFilesEmpty => 'لا ملفات طبية حاليًا.';

  @override
  String get doctorFileViaGouvernorat => 'ولايتك';

  @override
  String get doctorFileViaCommittee => 'اللجنة الطبية';

  @override
  String get doctorFileViaReferral => 'إحالة';

  @override
  String get doctorFileReasonTitle => 'سبب الفتح';

  @override
  String get doctorFileReasonHint =>
      'يُسجَّل السبب. يرى المواطن «اللجنة الطبية» دون اسمك.';

  @override
  String get doctorFileOpen => 'فتح';

  @override
  String get doctorFileConfidential =>
      'ملف سرّي: لا تنسخه ولا تشاركه. فُتح على هذا الهاتف فقط وسُجّل الفتح.';

  @override
  String get doctorFileCannotOpen => 'تعذّر فتح الملف بمفتاحك.';

  @override
  String get doctorDirectory => 'دليل الأطباء';

  @override
  String get doctorSpecialty => 'الاختصاص';

  @override
  String get doctorRegion => 'الجهة';

  @override
  String get doctorAllSpecialties => 'كل الاختصاصات';

  @override
  String get doctorAllGouvernorats => 'كل الولايات';

  @override
  String get doctorDirectoryEmpty => 'لا يوجد طبيب موثَّق بهذه المعايير.';

  @override
  String get doctorEdit => 'تعديل بياناتي';

  @override
  String get doctorWithdraw => 'التخلّي عن صفة الطبيب';

  @override
  String get doctorWithdrawConfirm =>
      'سيُحذف رقم تسجيلك ولن تصلك ملفات طبية. يمكنك التسجيل من جديد لاحقاً.';

  @override
  String get doctorJoinTitle => 'هل أنت طبيب؟';

  @override
  String get doctorJoinBody => 'سجّل كطبيب متطوع أو طبيب الحماية المدنية.';

  @override
  String get errorNotDoctor => 'لم تسجّل كطبيب.';

  @override
  String get errorDoctorNotApproved => 'صفتك كطبيب غير موثّقة بعد.';

  @override
  String get errorCpDetailsRequired =>
      'أدخل الوحدة والمعرّف المهني لطبيب الحماية المدنية.';

  @override
  String get errorUnknownTermsVersion =>
      'تغيّرت الشروط. حدّث التطبيق ثم أعد المحاولة.';

  @override
  String get specialtyGeneralPractice => 'طب عام';

  @override
  String get specialtyEmergencyMedicine => 'طب الاستعجالي';

  @override
  String get specialtyAnesthesiaIcu => 'تخدير وإنعاش';

  @override
  String get specialtyCardiology => 'أمراض القلب';

  @override
  String get specialtyPulmonology => 'أمراض الرئة';

  @override
  String get specialtyNeurology => 'أمراض الأعصاب';

  @override
  String get specialtyPediatrics => 'طب الأطفال';

  @override
  String get specialtyObstetricsGynecology => 'أمراض النساء والتوليد';

  @override
  String get specialtyInternalMedicine => 'الطب الباطني';

  @override
  String get specialtyEndocrinology => 'الغدد والسكري';

  @override
  String get specialtyNephrology => 'أمراض الكلى';

  @override
  String get specialtyGastroenterology => 'أمراض الجهاز الهضمي';

  @override
  String get specialtyAllergyImmunology => 'الحساسية والمناعة';

  @override
  String get specialtyInfectiousDiseases => 'الأمراض الجرثومية';

  @override
  String get specialtyDermatologyBurns => 'الجلدية والحروق';

  @override
  String get specialtyOrthopedics => 'جراحة العظام';

  @override
  String get specialtyGeneralSurgery => 'الجراحة العامة';

  @override
  String get specialtyPsychiatry => 'الطب النفسي';

  @override
  String get specialtyToxicology => 'علم السموم';

  @override
  String get specialtyOphthalmology => 'طب العيون';

  @override
  String get specialtyEnt => 'أمراض الأنف والأذن والحنجرة';

  @override
  String get doctorRefer => 'إحالة إلى مختص';

  @override
  String get doctorReferTitle => 'إحالة الملف';

  @override
  String get doctorReferHint =>
      'يُقفل مفتاح الملف على هاتفك لكل طبيب تختاره، ولا يراه الخادم. خمس إحالات على الأكثر للملف الواحد.';

  @override
  String get doctorReferPickSpecialty => 'اختر الاختصاص أولاً.';

  @override
  String get doctorReferNoKey => 'لم يُنشئ مفتاحه بعد';

  @override
  String get doctorReferReason => 'سبب الإحالة';

  @override
  String get doctorReferSend => 'إحالة';

  @override
  String get doctorReferDone => 'أُحيل الملف. يصل الطبيب إشعار دون أي محتوى.';

  @override
  String get doctorReferrals => 'الإحالات';

  @override
  String get doctorReferralsMine => 'أحلتَه أنت';

  @override
  String get doctorOpinions => 'الآراء الطبية';

  @override
  String get doctorOpinionsEmpty => 'لا آراء بعد.';

  @override
  String get doctorOpinionWrite => 'كتابة رأي';

  @override
  String get doctorOpinionHint =>
      'رأي استشاري يُقفل على هاتفك لأطباء الولاية واللجنة الذين يملكون الملف، ولمن أحاله إليك.';

  @override
  String get doctorOpinionSend => 'إرسال الرأي';

  @override
  String get doctorOpinionSent => 'أُرسل الرأي مقفلاً.';

  @override
  String get doctorOpinionMine => 'رأيك';

  @override
  String get doctorOpinionCannotOpen => 'تعذّر فتح هذا الرأي بمفتاحك.';

  @override
  String get doctorPendingTitle => 'ملفات تنتظر القفل لعضو جديد';

  @override
  String get doctorPendingShare => 'قفل له';

  @override
  String get doctorPendingReasonHint =>
      'يفتح هاتفك كل ملف ليقفل مفتاحه للعضو الجديد. يُسجَّل كل فتح مع السبب.';

  @override
  String get doctorPendingDone => 'أصبحت الملفات متاحة للعضو الجديد.';

  @override
  String get medicalOpeningsTitle => 'من اطّلع على ملفي الطبي';

  @override
  String get medicalOpeningsEmpty => 'لم يطّلع أحد على الجزء المقفل من ملفك.';

  @override
  String get medicalOpeningsNote => 'تظهر الصفة فقط، دون أسماء الأطباء.';

  @override
  String get medicalOpeningCommittee => 'اللجنة الطبية';

  @override
  String get medicalOpeningOpened => 'اطّلع على الملف';

  @override
  String get pushMedicalReferralTitle => 'ملف طبي أُحيل إليك';

  @override
  String get pushMedicalReferralBody => 'افتحه في فضاء الطبيب.';

  @override
  String get pushMedicalOpinionTitle => 'رأي طبي جديد';

  @override
  String get pushMedicalOpinionBody =>
      'رأي مختص على ملف تتابعه. افتحه في فضاء الطبيب.';

  @override
  String get errorTooManyReferrals => 'بلغ الملف الحد الأقصى للإحالات (5).';

  @override
  String get errorAlreadyHoldsFile =>
      'أحد الأطباء المختارين يملك الملف بالفعل.';

  @override
  String get errorReferralNotAllowed => 'لا يمكن للمختص إحالة الملف مرة أخرى.';

  @override
  String get errorRecipientsChanged =>
      'تغيّرت قائمة من يُقفل لهم الرأي. أعد المحاولة.';

  @override
  String get errorInvalidRecipient => 'لا يمكن قفل الملف لهذا الطبيب.';

  @override
  String doctorPendingBody(int count, String name) {
    return '$count عنصر لـ $name';
  }

  @override
  String doctorOpinionBy(String specialty) {
    return 'طبيب مختص: $specialty';
  }

  @override
  String medicalOpeningCp(String gouvernorat) {
    return 'طبيب الحماية المدنية، ولاية $gouvernorat';
  }

  @override
  String medicalOpeningSpecialist(String specialty, String workplace) {
    return 'طبيب مختص: $specialty، $workplace';
  }

  @override
  String medicalOpeningReferral(String specialty) {
    return 'أُحيل ملفك إلى طبيب مختص في $specialty';
  }

  @override
  String medicalOpeningsCount(int count) {
    return 'من اطّلع على ملفي الطبي ($count)';
  }

  @override
  String get envBannerDevelopment => '[SIM] بيئة تطوير: كل البيانات تجريبية';

  @override
  String get envBannerPilot => '[SIM] بيئة التجربة الميدانية: البيانات تجريبية';

  @override
  String get envBannerTraining =>
      '[SIM] تمرين: البيانات تجريبية وليست بلاغات حقيقية';

  @override
  String get orgReadiness => 'الجاهزية';

  @override
  String orgReadinessMissing(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count متطلبا ناقصا',
      few: '$count متطلبات ناقصة',
      two: 'متطلبان ناقصان',
      one: 'متطلب واحد ناقص',
    );
    return '$_temp0';
  }

  @override
  String get orgReadinessDone => 'كل المتطلبات مستوفاة';

  @override
  String get orgMissingTitle => 'المتطلبات الناقصة';

  @override
  String get orgSectionsTitle => 'الأقسام';

  @override
  String get orgSectionCard => 'البطاقة';

  @override
  String get orgSectionEquipment => 'المعدات والصيانة';

  @override
  String get orgSectionHazmat => 'المواد الخطرة';

  @override
  String get orgSectionEvacuation => 'الإخلاء';

  @override
  String get orgSectionReports => 'البلاغات';

  @override
  String get orgSectionCertificates => 'الشهادات';

  @override
  String get orgSectionMembers => 'الأعضاء والأدوار';

  @override
  String get orgSectionPortal => 'البوابة';

  @override
  String get orgReportAs => 'أبلّغ باسم المؤسسة';

  @override
  String get orgPendingNote =>
      'قيد المراجعة: يصبح التبليغ باسم المؤسسة ممكنا بعد مصادقة الديوان.';

  @override
  String get orgRegister => 'تسجيل مؤسسة';

  @override
  String orgRegisterStep(int current, int total) {
    return 'الخطوة $current من $total';
  }

  @override
  String get orgRegisterKindTitle => 'ما صبغة مؤسستك؟';

  @override
  String get orgRegisterIdentityTitle => 'المعرّف والاتصال';

  @override
  String get orgRegisterLocationTitle => 'الموقع والمبنى';

  @override
  String get orgRegisterReviewTitle => 'المراجعة';

  @override
  String get orgName => 'اسم المؤسسة';

  @override
  String get orgIdentifierType => 'نوع المعرّف';

  @override
  String get orgIdentifierMf => 'المعرّف الجبائي';

  @override
  String get orgIdentifierRne => 'السجل الوطني للمؤسسات';

  @override
  String get orgIdentifier => 'المعرّف';

  @override
  String get orgManagerName => 'المسؤول: الاسم الكامل';

  @override
  String get orgManagerPhone => 'المسؤول: الهاتف';

  @override
  String get orgContactEmail => 'البريد الإلكتروني للمؤسسة';

  @override
  String get orgUseMyLocation => 'استعمال موقعي الحالي';

  @override
  String orgLocationSet(String lat, String lon) {
    return 'الموقع: $lat، $lon';
  }

  @override
  String get orgLocationUnavailable =>
      'تعذّر تحديد الموقع. فعّل تحديد الموقع ثم أعد المحاولة.';

  @override
  String get orgLocationRequired => 'حدّد موقع المؤسسة.';

  @override
  String get orgReceivesPublic => 'تستقبل العموم';

  @override
  String get orgFloors => 'عدد الطوابق';

  @override
  String get orgHeight => 'الارتفاع (م)';

  @override
  String get orgNext => 'التالي';

  @override
  String get orgBack => 'رجوع';

  @override
  String get orgSubmit => 'إرسال التسجيل';

  @override
  String get orgRegisteredTitle => 'أُرسل التسجيل';

  @override
  String get orgRegisteredBody =>
      'تبقى المؤسسة «قيد المراجعة» إلى أن يصادق عليها مراقب المؤسسات بالديوان.';

  @override
  String get orgOpenInstitution => 'فتح «مؤسستي»';

  @override
  String get orgInvalidIdentifier => 'معرّف غير صالح: 7 أرقام وحرف.';

  @override
  String get orgInvalidPhone =>
      'رقم الهاتف: 8 أرقام، أو +216 متبوعا بـ8 أرقام.';

  @override
  String get orgInvalidNumber => 'أدخل عددا صحيحا في الحدود المسموحة.';

  @override
  String get orgInvalidEmail => 'بريد إلكتروني غير صالح.';

  @override
  String get orgEmailNotVerified => 'أكّد بريدك الإلكتروني قبل تسجيل مؤسسة.';

  @override
  String get orgIdentifierTaken => 'هذا المعرّف مسجّل لمؤسسة أخرى.';

  @override
  String get orgKindFieldsTitle => 'خاص بالصبغة';

  @override
  String get orgKindFieldsSim => 'قائمة عمل [SIM] في انتظار مصادقة الديوان';

  @override
  String get orgKindFieldsEmpty => 'لا خانات خاصة بهذه الصبغة.';

  @override
  String get orgCardTabIdentity => 'الهوية';

  @override
  String get orgCardTabBuilding => 'المبنى';

  @override
  String get orgEdit => 'تعديل';

  @override
  String get orgSave => 'حفظ';

  @override
  String get orgCancel => 'إلغاء';

  @override
  String get orgSaved => 'تم الحفظ.';

  @override
  String get orgVersionConflict =>
      'قام شخص آخر بتعديل البطاقة في الأثناء. أعد التحميل ثم أعد المحاولة.';

  @override
  String get orgYes => 'نعم';

  @override
  String get orgNo => 'لا';

  @override
  String get orgNotSet => 'غير محدّد';

  @override
  String get orgEquipmentEmpty => 'لا توجد معدات مسجّلة.';

  @override
  String orgEquipmentCount(int count) {
    return 'العدد: $count';
  }

  @override
  String get orgMaintenanceOk => 'الصيانة سليمة';

  @override
  String get orgMaintenanceDueSoon => 'صيانة مستحقة قريبا';

  @override
  String get orgMaintenanceOverdue => 'صيانة متأخرة';

  @override
  String get orgMaintenanceUnknown => 'لا تاريخ صيانة';

  @override
  String orgMaintenanceNext(String date) {
    return 'الصيانة القادمة: $date';
  }

  @override
  String get orgLogMaintenance => 'سجّل صيانة';

  @override
  String get orgMaintenanceLogged => 'سُجّلت الصيانة.';

  @override
  String get orgEvacuationEmpty =>
      'لا توجد نقاط على الخريطة. تُضاف النقاط من البوابة.';

  @override
  String get orgCertificatesEmpty => 'لا توجد شهادات بعد.';

  @override
  String orgCertificateValidUntil(String date) {
    return 'صالحة إلى $date';
  }

  @override
  String get orgMembersEmpty => 'لا أعضاء.';

  @override
  String get orgInvite => 'دعوة عضو';

  @override
  String get orgInviteEmail => 'البريد الإلكتروني';

  @override
  String get orgInviteRole => 'الدور';

  @override
  String get orgInviteSend => 'إرسال الدعوة';

  @override
  String orgInviteSent(String email) {
    return 'أُرسلت الدعوة إلى $email.';
  }

  @override
  String get orgAdminOnly => 'للمدير فقط.';

  @override
  String get orgKindHealth => 'صحية';

  @override
  String get orgKindEnergy => 'طاقة ومحروقات';

  @override
  String get orgKindTourism => 'سياحية';

  @override
  String get orgKindEducation => 'تربوية';

  @override
  String get orgKindSocialCare => 'رعاية اجتماعية';

  @override
  String get orgKindPublicAdmin => 'عمومية وإدارية';

  @override
  String get orgKindCultureSport => 'ثقافية ورياضية';

  @override
  String get orgKindCommercial => 'تجارية';

  @override
  String get orgKindTransport => 'نقل';

  @override
  String get orgKindReligious => 'دينية';

  @override
  String get kindFieldReceptionPhone => 'رقم الاستقبال';

  @override
  String get kindFieldBeds => 'عدد الأسرّة';

  @override
  String get kindFieldIcu => 'قسم إنعاش';

  @override
  String get kindFieldOxygenHours => 'مخزون الأكسجين (ساعات)';

  @override
  String get kindFieldGenerator => 'مولّد كهربائي';

  @override
  String get kindFieldHelipad => 'مهبط مروحية';

  @override
  String get kindFieldNonAmbulatory => 'غير القادرين على التنقل';

  @override
  String get kindFieldWorkersPerShift => 'العمال في الحصة';

  @override
  String get kindFieldSelfFireFighting => 'وسائل إطفاء ذاتية';

  @override
  String get kindFieldTanks => 'عدد الخزانات';

  @override
  String get kindFieldFuelTypes => 'أنواع الوقود';

  @override
  String get kindFieldStorageM3 => 'سعة التخزين (م³)';

  @override
  String get kindFieldShutoffValves => 'صمامات القطع';

  @override
  String get kindFieldRooms => 'عدد الغرف';

  @override
  String get kindFieldGuestLanguages => 'لغات النزلاء';

  @override
  String get kindFieldPoolOrBeach => 'مسبح أو شاطئ';

  @override
  String get kindFieldOccupancyPct => 'نسبة الإشغال (%)';

  @override
  String get kindFieldStudents => 'عدد التلاميذ';

  @override
  String get kindFieldAgeRange => 'الأعمار';

  @override
  String get kindFieldBoarding => 'مبيت';

  @override
  String get kindFieldStudentsSpecialNeeds => 'تلاميذ من ذوي الهمم';

  @override
  String get kindFieldResidents => 'عدد المقيمين';

  @override
  String get kindFieldNightWatch => 'حراسة ليلية';

  @override
  String get kindFieldStaff => 'عدد الأعوان';

  @override
  String get kindFieldArchive => 'أرشيف';

  @override
  String get kindFieldSeatedCapacity => 'عدد المقاعد';

  @override
  String get kindFieldStands => 'مدارج';

  @override
  String get kindFieldShops => 'عدد المحلات';

  @override
  String get kindFieldUndergroundParking => 'مأوى سيارات تحت الأرض';

  @override
  String get kindFieldDailyPassengers => 'المسافرون يوميا';

  @override
  String get kindFieldEmergencyExits => 'مخارج الطوارئ';

  @override
  String get kindFieldPeakTimes => 'أوقات الذروة';

  @override
  String get orgVisibilityPublic => 'للعموم';

  @override
  String get orgVisibilityOrgOffice => 'المؤسسة والديوان';

  @override
  String get orgVisibilityIncident => 'عند بلاغ قريب';

  @override
  String get orgReqSafetyFile => 'ملف السلامة (محفوظ)';

  @override
  String get orgReqSafetyPlan => 'مخطط السلامة (محفوظ)';

  @override
  String get orgReqSafetyTeam => 'فريق السلامة: ممثل وعضو واحد على الأقل';

  @override
  String get orgReqTraining =>
      'لكل عضو في الفريق تاريخ تكوين، ولا تكوين منتهي الصلاحية';

  @override
  String get orgReqHazmatSds => 'بطاقة بيانات سلامة لكل مادة خطرة';

  @override
  String get orgReqEquipment => 'تجهيز واحد على الأقل، دون تأخير في الصيانة';

  @override
  String get orgReqEvacuationPoints => 'نقطة إخلاء واحدة على الأقل على الخريطة';

  @override
  String get orgEquipExtinguisher => 'طفاية حريق';

  @override
  String get orgEquipFireHoseReel => 'بكرة خرطوم الحريق';

  @override
  String get orgEquipSprinkler => 'مرشّة آلية';

  @override
  String get orgEquipSmokeDetector => 'كاشف دخان';

  @override
  String get orgEquipAlarmPanel => 'لوحة إنذار';

  @override
  String get orgEquipEmergencyLighting => 'إنارة النجدة';

  @override
  String get orgEquipFireDoor => 'باب مقاوم للحريق';

  @override
  String get orgEquipOther => 'أخرى';

  @override
  String get orgFeatureEvacuationPoint => 'نقطة إخلاء وتجمّع';

  @override
  String get orgFeatureWaterPoint => 'مأخذ مياه';

  @override
  String get orgFeatureAlarm => 'جهاز إنذار';

  @override
  String get orgRoleAdmin => 'مشرف';

  @override
  String get orgRoleEditor => 'محرّر';

  @override
  String get orgRoleMember => 'عضو';

  @override
  String get orgCertDraft => 'مسودة';

  @override
  String get orgCertSubmitted => 'مقدّمة';

  @override
  String get orgCertApproved => 'مصادق عليها';

  @override
  String get orgCertRejected => 'مرفوضة';

  @override
  String get orgCertRevoked => 'ملغاة';

  @override
  String get orgAlertTrainingExpired => 'تكوين منتهي الصلاحية في فريق السلامة';

  @override
  String get orgAlertTrainingExpiring =>
      'تكوين ستنتهي صلاحيته قريبا في فريق السلامة';

  @override
  String get orgAlertMaintenanceOverdue => 'صيانة تجهيز متأخرة';

  @override
  String get orgAlertMaintenanceDueSoon => 'صيانة تجهيز مستحقة قريبا';

  @override
  String get orgKindLabelTitle => 'الصبغة';

  @override
  String get orgSectionMessages => 'رسائل المكتب';

  @override
  String get orgSectionActivities => 'التمارين والتظاهرات';

  @override
  String get orgSectionAwareness => 'التوعية';

  @override
  String orgMessagesPending(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count رسالة من المكتب بانتظار إقرار الاطّلاع',
      few: '$count رسائل من المكتب بانتظار إقرار الاطّلاع',
      two: 'رسالتان من المكتب بانتظار إقرار الاطّلاع',
      one: 'رسالة واحدة من المكتب بانتظار إقرار الاطّلاع',
    );
    return '$_temp0';
  }

  @override
  String get orgMessagesPendingHint => 'افتحها وأكّد أنّك اطّلعت عليها.';

  @override
  String get orgMessagesEmpty => 'لا توجد رسائل من المكتب بعد.';

  @override
  String get orgMessageAck => 'اطّلعتُ';

  @override
  String get orgMessageWaiting => 'مطلوب إقرار الاطّلاع';

  @override
  String orgMessageAcked(String date) {
    return 'تمّ الإقرار بالاطّلاع في $date';
  }

  @override
  String get orgMessageAckDone => 'أُعلِم المكتب باطّلاعكم.';

  @override
  String get orgMessageAckEditors =>
      'يؤكّد الاطّلاعَ محرّرٌ أو مسؤولٌ في المؤسسة.';

  @override
  String get orgAwarenessEmpty => 'لا توجد نصائح توعوية لصنف مؤسستكم بعد.';

  @override
  String get orgAwarenessIntro => 'نصائح أعدّها المكتب لمؤسسات من صنفكم.';

  @override
  String get orgActivitiesEmpty => 'لم يُسجَّل أيّ تمرين أو تظاهرة بعد.';

  @override
  String get orgActivityDrill => 'تمرين';

  @override
  String get orgActivityEvent => 'تظاهرة عامة';

  @override
  String get orgActivityAdd => 'أضف تمرينًا أو تظاهرة';

  @override
  String get orgActivityHint =>
      'يُسجَّل التمرين بعد إجرائه، وتُعلَن التظاهرة العامة مسبقًا ليستعدّ المكتب.';

  @override
  String get orgActivityTitle => 'العنوان';

  @override
  String get orgActivityTitleRequired => 'أدخل عنوانًا.';

  @override
  String get orgActivityStarts => 'التاريخ';

  @override
  String get orgActivityEnds => 'تاريخ النهاية (اختياري)';

  @override
  String get orgActivityParticipants => 'عدد المشاركين (اختياري)';

  @override
  String orgActivityParticipantsCount(int count) {
    return '$count مشارك';
  }

  @override
  String get orgActivityNotes => 'ملاحظات (اختياري)';

  @override
  String get orgActivityDelete => 'حذف';

  @override
  String orgActivityDeleteConfirm(String title) {
    return 'حذف «$title»؟';
  }

  @override
  String get orgActivityDeleted => 'حُذف.';

  @override
  String get orgMaintenanceSheetTitle => 'تسجيل صيانة';

  @override
  String get orgMaintenanceDate => 'تاريخ الإنجاز';

  @override
  String get orgMaintenanceNote => 'ملاحظة (اختياري)';

  @override
  String get orgMaintenancePhoto => 'التقط صورة';

  @override
  String get orgMaintenancePhotoRetake => 'أعد الالتقاط';

  @override
  String get orgMaintenancePhotoReady => 'الصورة مرفقة';

  @override
  String get orgMaintenancePhotoUnsupported => 'تُقبل صور JPEG أو PNG فقط.';

  @override
  String get orgMaintenancePhotoTooLarge => 'حجم الصورة يتجاوز 10 ميغابايت.';

  @override
  String get orgMaintenancePhotoFailed =>
      'تعذّر إرسال الصورة، فلم تُسجَّل الصيانة.';

  @override
  String get orgMaintenanceSave => 'سجّل';

  @override
  String get orgMaintenanceHistory => 'سجلّ الصيانة';

  @override
  String get orgMaintenanceHistoryEmpty => 'لا توجد صيانة مسجّلة بعد.';

  @override
  String get orgMaintenancePhotoStored => 'صورة محفوظة';

  @override
  String get orgMaintenancePhotoChecking => 'الصورة قيد التحقّق';

  @override
  String get errorAckNotRequired => 'هذه الرسالة لا تطلب إقرارًا بالاطّلاع.';

  @override
  String get errorDrillInFuture =>
      'يُسجَّل التمرين بعد إجرائه: اختر اليوم أو تاريخًا سابقًا.';

  @override
  String get errorInvalidDates => 'يجب أن يلي تاريخُ النهاية تاريخَ البداية.';

  @override
  String get errorMaintenanceInFuture => 'لا يمكن تأريخ صيانة في المستقبل.';

  @override
  String get errorInvalidDocument => 'الصورة غير صالحة لهذه الصيانة.';

  @override
  String get orgAlertCertificateExpiring =>
      'شهادة السلامة تقترب من نهاية صلاحيتها';

  @override
  String get orgAlertCertificateExpired => 'انتهت صلاحية شهادة السلامة';

  @override
  String get orgAlertCertificateNeedsUpdate => 'شهادة السلامة تحتاج تحديثا';

  @override
  String get orgCertNeedsUpdate => 'تحتاج تحديثا';

  @override
  String orgCertNeedsUpdateBody(String sections) {
    return 'تغيّر منذ المصادقة: $sections. ولّد شهادة جديدة من البوابة.';
  }

  @override
  String get orgCertUpToDate => 'مطابقة لحال المؤسسة';

  @override
  String get orgCertStamped => 'مختومة';

  @override
  String get orgCertSectionIdentity => 'الهوية';

  @override
  String get orgCertSectionBuilding => 'البناية';

  @override
  String get orgCertSectionClassification => 'التصنيف';

  @override
  String get orgCertSectionHazmat => 'المواد الخطرة';

  @override
  String get orgCertSectionDocuments => 'الوثائق';

  @override
  String get orgCertSectionSafetyTeam => 'فريق السلامة';

  @override
  String get orgCertSectionEvacuation => 'الإخلاء';

  @override
  String get orgSectionRecords => 'التقارير والمحاضر';

  @override
  String get orgRecordsHint =>
      'كل ما سجّله الديوان عن المؤسسة: محاضر الزيارات، التحفظات وآجالها، الشهادات، التمارين والتقرير السنوي. تُقدَّم الطلبات والردود عبر البوابة.';

  @override
  String get orgRecordsVisits => 'زيارات الوقاية';

  @override
  String get orgRecordsVisitsEmpty => 'لا توجد زيارة وقاية بعد.';

  @override
  String get orgVisitOriginRequest => 'بطلب من المؤسسة';

  @override
  String get orgVisitOriginOffice => 'برمجها الديوان';

  @override
  String get orgVisitStatusRequested => 'مطلوبة';

  @override
  String get orgVisitStatusScheduled => 'مبرمجة';

  @override
  String get orgVisitStatusInspected => 'تمّت المعاينة، القرار منتظر';

  @override
  String get orgVisitStatusDecided => 'صدر القرار';

  @override
  String get orgVisitStatusCancelled => 'ملغاة';

  @override
  String get orgVisitDecisionApproved => 'رأي إيجابي';

  @override
  String get orgVisitDecisionReservations => 'رأي إيجابي مع تحفظات';

  @override
  String get orgVisitDecisionRefused => 'رأي سلبي';

  @override
  String orgVisitOn(String date) {
    return 'الزيارة يوم $date';
  }

  @override
  String orgVisitInspector(String name) {
    return 'المعاين: $name';
  }

  @override
  String orgVisitComparison(int conform, int nonconform, int notChecked) {
    return 'المقارنة: $conform مطابق · $nonconform غير مطابق · $notChecked لم يُتحقق منه';
  }

  @override
  String orgVisitReason(String reason) {
    return 'السبب: $reason';
  }

  @override
  String get orgVisitReport => 'محضر الزيارة (PDF)';

  @override
  String get orgCertificatePdf => 'الشهادة (PDF)';

  @override
  String get orgPdfUnavailable => 'تعذّر فتح الوثيقة.';

  @override
  String get orgRecordsReservations => 'التحفظات والآجال';

  @override
  String get orgRecordsReservationsEmpty => 'لا توجد تحفظات للمعالجة.';

  @override
  String orgReservationDue(String date) {
    return 'الأجل: $date';
  }

  @override
  String get orgReservationOpen => 'مفتوح';

  @override
  String get orgReservationResponded => 'تمّ الرد، في انتظار الديوان';

  @override
  String get orgReservationOverdue => 'متأخر';

  @override
  String get orgReservationLifted => 'مرفوع';

  @override
  String get orgCertKindSafety => 'شهادة السلامة';

  @override
  String get orgCertKindPrevention => 'شهادة الوقاية';

  @override
  String get orgCertPreventionSim => '[SIM] نموذج في انتظار الديوان';

  @override
  String get orgRecordsDrills => 'تقارير التمارين';

  @override
  String get orgRecordsDrillsEmpty => 'لا يوجد تمرين مسجّل هذه السنة.';

  @override
  String get orgRecordsAnnual => 'التقرير السنوي';

  @override
  String get orgRecordsYear => 'السنة';

  @override
  String orgAnnualDrills(int count, int participants) {
    return '$count تمرين، $participants مشارك';
  }

  @override
  String orgAnnualEvents(int count) {
    return '$count تظاهرة عامة';
  }

  @override
  String orgAnnualMaintenance(int count) {
    return '$count عملية صيانة';
  }

  @override
  String orgAnnualTraining(int valid, int expiring, int expired) {
    return 'التكوين: $valid صالح · $expiring قارب الانتهاء · $expired منتهٍ';
  }

  @override
  String orgAnnualVisits(int count) {
    return '$count زيارة وقاية';
  }

  @override
  String orgAnnualReservations(int opened, int lifted, int overdue) {
    return 'التحفظات: $opened صادرة · $lifted مرفوعة · $overdue متأخرة';
  }

  @override
  String orgAnnualCertificates(int count, int stamps) {
    return '$count شهادة، $stamps ختم';
  }

  @override
  String orgAnnualReports(int count) {
    return '$count بلاغ أرسلته المؤسسة';
  }

  @override
  String get orgRecordsReminders => 'التذكيرات';

  @override
  String get orgRecordsRemindersEmpty => 'لا شيء للقيام به حاليًا.';

  @override
  String get orgAlertVisitScheduled => 'زيارة وقاية مبرمجة';

  @override
  String get orgAlertReservationDueSoon => 'أجل تحفظ يقترب';

  @override
  String get orgAlertReservationOverdue => 'تحفظ تجاوز أجله';

  @override
  String get orgAlertPreventionExpiring => 'شهادة الوقاية تقترب من الانتهاء';

  @override
  String get orgAlertPreventionExpired => 'انتهت صلاحية شهادة الوقاية';

  @override
  String get listenAction => 'استمع';

  @override
  String get listenStop => 'إيقاف القراءة';

  @override
  String get listenNoVoice =>
      'لا يوجد صوت لهذه اللغة في هاتفك. ثبّته من إعدادات الهاتف: النفاذ ثم «تحويل النص إلى كلام».';

  @override
  String get listenFailed => 'تعذّرت القراءة الصوتية.';

  @override
  String get a11yTitle => 'النفاذ';

  @override
  String get a11ySubtitle => 'القراءة الصوتية والوميض لضعاف السمع';

  @override
  String get a11yUrgentSection => 'عند وصول تنبيه عاجل والتطبيق مفتوح';

  @override
  String get a11yScreenFlash => 'وميض الشاشة';

  @override
  String get a11yScreenFlashHelp => 'ثلاث ومضات حمراء، ومضة في الثانية';

  @override
  String get a11yTorchFlash => 'وميض مصباح الكاميرا';

  @override
  String get a11yTorchFlashHelp => 'ثلاث ومضات، ومضة في الثانية';

  @override
  String get a11yTorchUnavailable => 'لا يوجد مصباح في هذا الهاتف';

  @override
  String get a11yReadAlerts => 'قراءة التنبيه بصوت عالٍ';

  @override
  String get a11yReadAlertsHelp => 'العنوان والنص بلغة التطبيق';

  @override
  String get a11yTry => 'جرّب';

  @override
  String get a11yTrySample => 'تنبيه تجريبي من ء-حماية. لا يوجد أي خطر.';

  @override
  String get a11yTryNothing => 'اختر وسيلة واحدة على الأقل.';

  @override
  String get a11yAlwaysNote =>
      'الإشعار العاجل يهتز دائمًا بنمط طويل-قصير-طويل ويضيء ضوء الإشعار. والتطبيق مغلق، فعّل «إشعارات الوميض» من إعدادات النفاذ في هاتفك إن وُجدت.';

  @override
  String get a11yPhoneSection => 'من إعدادات الهاتف';

  @override
  String get a11yPhoneNote =>
      'حجم الخط وقارئ الشاشة (TalkBack أو VoiceOver) يُضبطان في الهاتف، والتطبيق يتبعهما حتى تكبير 200%. في الأدلة والنصائح والتنبيهات زر «استمع» يقرأ النص.';

  @override
  String get a11ySimpleSection => 'الوضع المبسّط';

  @override
  String get a11ySimpleMode => 'الوضع المبسّط';

  @override
  String get a11ySimpleModeHelp =>
      'رئيسية بخمسة أزرار كبيرة وكلمات بسيطة، قريبة من الإبهام.';

  @override
  String get simpleCall198 => 'اتصل بالحماية المدنية 198';

  @override
  String get simpleReport => 'أبلّغ عن خطر';

  @override
  String get simpleSosMessage => 'أرسل رسالة استغاثة لأقاربي';

  @override
  String get simpleWhatToDo => 'ماذا أفعل؟';

  @override
  String get simpleAlerts => 'التنبيهات';

  @override
  String get simpleSosHint => 'للنجدة: اضغط مطوّلا على الزر الأحمر.';

  @override
  String get simpleShowAll => 'عرض كل الخيارات';

  @override
  String get rateTitle => 'قيّم التطبيق';

  @override
  String get rateSubtitle => 'رأيك يحسّن التطبيق';

  @override
  String get rateQuestion => 'ما رأيك في التطبيق؟';

  @override
  String rateStar(int count) {
    return '$count من 5';
  }

  @override
  String get rateRemark => 'ملاحظة (اختيارية)';

  @override
  String get rateSend => 'أرسل';

  @override
  String get rateChooseStars => 'اختر عدد النجوم.';

  @override
  String get rateThanks => 'شكرا، وصل تقييمك.';

  @override
  String get rateContactNote => 'تحتاج ردا؟ استعمل «اتصل بنا».';

  @override
  String get introReplayTitle => 'جولة التعريف';

  @override
  String get introReplaySubtitle => 'البطاقات الخمس من أول تشغيل';

  @override
  String get institutionRegister => 'سجّل مؤسستك';

  @override
  String get emailConfirmTitle => 'البريد المهني';

  @override
  String get emailConfirmBody =>
      'لتسجيل مؤسسة نحتاج بريدا مؤكَّدا. نرسل إليه رمزا من 6 أرقام.';

  @override
  String get emailField => 'البريد الإلكتروني';

  @override
  String get emailSendCode => 'أرسل الرمز';

  @override
  String emailCodeSent(String email) {
    return 'أرسلنا رمزا إلى $email. صالح 10 دقائق.';
  }

  @override
  String get emailCodeField => 'الرمز';

  @override
  String get emailVerify => 'تأكيد';

  @override
  String emailConfirmed(String email) {
    return 'البريد مؤكَّد: $email';
  }

  @override
  String get emailChange => 'تغيير البريد';

  @override
  String get emailCodeInvalid => 'الرمز غير صحيح.';

  @override
  String get emailCodeExpired => 'انتهت صلاحية الرمز. اطلب رمزا جديدا.';

  @override
  String get staffAppTitle => 'ء-حماية التدخل الميداني';

  @override
  String get staffSignInTitle => 'دخول قائد الفريق';

  @override
  String get staffSignInBody =>
      'تدخل من متصفح هذا الهاتف بحسابك المهني والعامل الثاني. لا تكتب أي كلمة سر في هذا التطبيق.';

  @override
  String get staffSignIn => 'دخول';

  @override
  String get staffCodeIntro => 'تأكد أن صفحة الدخول تعرض هذا الرمز:';

  @override
  String staffCodeSemantics(String code) {
    return 'رمز الدخول $code';
  }

  @override
  String get staffOpenSignInPage => 'افتح صفحة الدخول';

  @override
  String get staffWaitingSignIn => 'في انتظار الدخول…';

  @override
  String get staffSignInRefused =>
      'رُفض الدخول. تأكد أن لحسابك دور قائد الفريق.';

  @override
  String get staffSignInExpired => 'انتهت صلاحية الرمز. أعد الدخول.';

  @override
  String get staffWiped =>
      'سُحب هذا الهاتف من هواتف قادة الفرق، ومُسحت بياناته.';

  @override
  String get staffPinWiped =>
      'خمسة رموز خاطئة: مُسحت البيانات على هذا الهاتف. أعد الدخول.';

  @override
  String get staffOffline => 'لا اتصال بقاعة العمليات. ما تراه هو آخر نسخة.';

  @override
  String get staffPinCreate => 'اختر رمزا من 6 أرقام';

  @override
  String get staffPinConfirm => 'اكتب الرمز مرة أخرى';

  @override
  String get staffPinEnter => 'أدخل رمزك';

  @override
  String get staffPinHelp =>
      'يُطلب بعد 5 دقائق خارج التطبيق. خمسة رموز خاطئة تمسح الهاتف.';

  @override
  String get staffPinLabel => 'الرمز';

  @override
  String get staffPinMismatch => 'الرمزان مختلفان. أعد من البداية.';

  @override
  String staffPinWrong(int left) {
    return 'رمز خاطئ. بقيت $left محاولات.';
  }

  @override
  String get staffSignOut => 'خروج ومسح';

  @override
  String get staffShiftTitle => 'بداية المناوبة';

  @override
  String staffHello(String name) {
    return 'مرحبا $name';
  }

  @override
  String get staffChooseVehicle => 'آليتك';

  @override
  String get staffNoVehicles => 'لا توجد آلية في ولايتك. اسأل قاعة العمليات.';

  @override
  String get staffVehicleTaken => 'في مناوبة';

  @override
  String get staffCrewSize => 'عدد الطاقم';

  @override
  String staffCrewCount(int count) {
    return '$count أعوان';
  }

  @override
  String get staffLess => 'أقل';

  @override
  String get staffMore => 'أكثر';

  @override
  String get staffCrewNames => 'أسماء الطاقم';

  @override
  String get staffOptional => 'اختياري';

  @override
  String get staffStartShift => 'ابدأ المناوبة';

  @override
  String get staffEndShift => 'أنهِ المناوبة';

  @override
  String get staffEndShiftConfirm =>
      'لن تصل مهام الآلية إلى هذا الهاتف بعد الآن.';

  @override
  String get staffOnShift => 'في المناوبة';

  @override
  String get staffActiveMissions => 'المهام';

  @override
  String get staffRecentMissions => 'انتهت في الساعات الأخيرة';

  @override
  String get staffNoMission => 'لا مهمة. يرن الهاتف حين تكلف القاعة الآلية.';

  @override
  String get staffNewMission => 'مهمة جديدة';

  @override
  String get staffOrder => 'أمر التكليف';

  @override
  String get staffAcknowledge => 'تم الاستلام';

  @override
  String get staffMissionGone => 'لم تعد هذه المهمة على الآلية.';

  @override
  String get staffStatusOrdered => 'مكلّفة';

  @override
  String get staffStatusEnRoute => 'في الطريق';

  @override
  String get staffStatusOnScene => 'في المكان';

  @override
  String get staffStatusReleased => 'انتهت';

  @override
  String get staffStatusCancelled => 'أُلغيت';

  @override
  String staffNearScene(int meters) {
    return 'أنت على بعد $meters م من الحادث. هل وصلتم؟';
  }

  @override
  String get staffSeverity => 'الخطورة';

  @override
  String get staffSeverity1 => '1 · طفيفة';

  @override
  String get staffSeverity2 => '2 · متوسطة';

  @override
  String get staffSeverity3 => '3 · خطيرة';

  @override
  String get staffSeverity4 => '4 · حرجة';

  @override
  String get staffCrewDanger => 'خطر على الطاقم';

  @override
  String get staffSend => 'أرسل';

  @override
  String get staffDeceased => 'متوفون';

  @override
  String get staffRescued => 'ناجون';

  @override
  String get staffTrapped => 'محاصرون';

  @override
  String get staffAddTransport => 'نقل مصاب';

  @override
  String get staffTriage => 'الفرز';

  @override
  String get staffTriageRed => 'أحمر · فوري';

  @override
  String get staffTriageYellow => 'أصفر · عاجل';

  @override
  String get staffTriageGreen => 'أخضر · طفيف';

  @override
  String get staffTriageBlack => 'أسود · متوفى';

  @override
  String get staffAge => 'العمر';

  @override
  String get staffSex => 'الجنس';

  @override
  String get staffSexFemale => 'أنثى';

  @override
  String get staffSexMale => 'ذكر';

  @override
  String get staffUnknown => 'غير معروف';

  @override
  String get staffHospital => 'المستشفى';

  @override
  String get staffKindFireEngine => 'شاحنة إطفاء';

  @override
  String get staffKindWaterTanker => 'صهريج ماء';

  @override
  String get staffKindAmbulance => 'سيارة إسعاف';

  @override
  String get staffKindRescue => 'آلية إنقاذ';

  @override
  String get staffKindHeavy => 'معدات ثقيلة';

  @override
  String get staffKindDrone => 'طائرة مسيرة';

  @override
  String get staffKindExtinguisher => 'مطفأة كبيرة';

  @override
  String get staffKindBoat => 'زورق';

  @override
  String get staffKindWaterBomber => 'طائرة إطفاء';

  @override
  String get staffKindHelicopter => 'مروحية';

  @override
  String get staffKindCommand => 'سيارة قيادة';

  @override
  String get staffKindOther => 'أخرى';

  @override
  String get staffErrVehicleTaken => 'قائد آخر يمسك هذه الآلية.';

  @override
  String get staffErrShiftOpen => 'لديك مناوبة مفتوحة.';

  @override
  String get staffErrMissionActive => 'مهمة ما زالت جارية: أنهِها أولا.';

  @override
  String get staffErrNotOnScene => 'سجّل الوصول إلى المكان أولا.';

  @override
  String get staffErrNoShift => 'لا مناوبة مفتوحة على هذا الهاتف.';

  @override
  String get staffErrGeneric =>
      'رفضت القاعة هذا الإجراء. أعد المحاولة أو اتصل بالقاعة.';

  @override
  String staffOnline(int seconds) {
    return 'متصل · آخر تحديث منذ $seconds ث';
  }

  @override
  String staffOnlineMinutes(int minutes) {
    return 'متصل · آخر تحديث منذ $minutes د';
  }

  @override
  String get staffMission => 'المهمة';

  @override
  String get staffHighPriority => 'أولوية عالية';

  @override
  String get staffRoomNote => 'ملاحظة القاعة';

  @override
  String staffDistanceKm(String km) {
    return 'على بعد $km كم';
  }

  @override
  String get staffStepReceived => 'استلمت المهمة';

  @override
  String get staffStepLeft => 'انطلقنا';

  @override
  String get staffStepOnTheWay => 'في الطريق';

  @override
  String get staffStepArrived => 'وصلنا';

  @override
  String get staffStepOver => 'انتهى التدخل';

  @override
  String get staffStepLeftScene => 'غادرنا المكان';

  @override
  String get staffStepAtHospital => 'وصلنا للمستشفى';

  @override
  String get staffStepAvailable => 'متاحون في طريق العودة';

  @override
  String get staffStepBackAtUnit => 'رجعنا للوحدة';

  @override
  String get staffBackEndsMission => 'الرجوع للوحدة ينهي المهمة ويحرر الآلية.';

  @override
  String get staffRecordTitle => 'الأعوان والموارد';

  @override
  String get staffRecordCrew => 'عدد الأعوان المشاركين';

  @override
  String get staffRecordUsed => 'الموارد المستعملة';

  @override
  String get staffRecordSend => 'إرسال إلى القاعة';

  @override
  String get staffUsedWater => 'الماء (م³)';

  @override
  String get staffUsedFoam => 'المادة الرغوية (لتر)';

  @override
  String get staffUsedPowder => 'المسحوق (كغ)';

  @override
  String get staffUsedCo2 => 'ثاني أكسيد الكربون (كغ)';

  @override
  String get staffUsedExtinguishers => 'المطافئ المستعملة';

  @override
  String get staffUsedOxygen => 'الأكسجين (لتر)';

  @override
  String get staffUsedFuel => 'الوقود (لتر)';

  @override
  String get staffUsedSandbags => 'أكياس الرمل';

  @override
  String get staffUsedAbsorbent => 'المادة الماصّة (كغ)';

  @override
  String get staffDamagesTitle =>
      'الأضرار: المساحات المحترقة والخسائر الفلاحية';

  @override
  String get staffDamagesHint =>
      'الغابات بالهكتار؛ الحبوب بالهكتار، والقرط والتبن بالحزم.';

  @override
  String get staffDamageForest => 'مساحة غابية محترقة';

  @override
  String get staffDamageAgri => 'خسارة فلاحية';

  @override
  String get staffDamageAddForest => 'إضافة مساحة غابية';

  @override
  String get staffDamageAddAgri => 'إضافة خسارة فلاحية';

  @override
  String get staffDamagePlace => 'المكان';

  @override
  String get staffDamageCrop => 'المحصول أو العلف';

  @override
  String get staffDamageValue => 'الكمية';

  @override
  String get staffDamageRemove => 'حذف هذا السطر';

  @override
  String get staffDamageHectare => 'هكتار';

  @override
  String get staffDamageBale => 'حزمة';

  @override
  String get staffDamageBag => 'كيس';

  @override
  String staffRecordAgents(int count) {
    return '$count أعوان';
  }

  @override
  String staffAwayFrom(int meters) {
    return 'أنت على بعد $meters م من الموقع';
  }

  @override
  String get staffRoute => 'الطريق';

  @override
  String get staffRoom => 'القاعة';

  @override
  String get staffReporter => 'المبلّغ';

  @override
  String get staffAskBackup => 'طلب تعزيز';

  @override
  String get staffAlertSent => 'أُرسل إلى القاعة.';

  @override
  String staffAlertSeen(String time) {
    return 'القاعة اطّلعت $time';
  }

  @override
  String get staffAlertWaiting => 'بانتظار اطّلاع القاعة';

  @override
  String get staffAlertChoose => 'اضغط ما ينطبق ثم أرسل.';

  @override
  String get staffBackupFireEngine => 'إطفاء';

  @override
  String get staffBackupAmbulance => 'إسعاف';

  @override
  String get staffBackupExtrication => 'إنقاذ (قص الحديد)';

  @override
  String get staffBackupLadder => 'سلّم';

  @override
  String get staffBackupWaterTanker => 'صهريج ماء';

  @override
  String get staffBackupHazmat => 'مواد خطرة';

  @override
  String get staffBackupPolice => 'أمن';

  @override
  String get staffBackupHeavy => 'معدات ثقيلة';

  @override
  String get staffBackupBoat => 'زورق إنقاذ';

  @override
  String get staffBackupDivers => 'غطاسون';

  @override
  String get staffBackupWaterBomber => 'طائرة إطفاء';

  @override
  String get staffBackupHelicopter => 'مروحية';

  @override
  String get staffDangerFireSpread => 'انتشار النار';

  @override
  String get staffDangerCollapse => 'انهيار';

  @override
  String get staffDangerGas => 'غاز أو مواد خطرة';

  @override
  String get staffDangerElectricity => 'كهرباء';

  @override
  String get staffDangerViolence => 'اعتداء';

  @override
  String get staffDangerTraffic => 'حركة مرور';

  @override
  String get staffSituation => 'تقرير الوضع';

  @override
  String get staffSituationDue => 'التقرير الأول: أقل من 30 ثانية';

  @override
  String staffSituationLast(String time, String severity) {
    return 'آخر تقرير $time · $severity';
  }

  @override
  String get staffType => 'النوع';

  @override
  String staffConfirmed(String type) {
    return 'مؤكَّد: $type';
  }

  @override
  String get staffDifferent => 'مختلف';

  @override
  String get staffNeedBackup => 'نحتاج تعزيزا؟';

  @override
  String get staffNo => 'لا';

  @override
  String get staffYes => 'نعم';

  @override
  String get staffLiveCounts => 'الحصيلة اللحظية';

  @override
  String get staffInjuredLight => 'مصاب خفيف';

  @override
  String get staffInjuredSerious => 'مصاب خطير';

  @override
  String get staffTransported => 'منقولون';

  @override
  String get staffAttachments => 'المرفقات';

  @override
  String get staffPhoto => 'صورة';

  @override
  String get staffVoice => 'ملاحظة صوتية';

  @override
  String get staffText => 'نص';

  @override
  String get staffSendReport => 'إرسال التقرير';

  @override
  String get staffTransportTitle => 'المصابون المنقولون (دون أسماء)';

  @override
  String staffTransportsCount(int count) {
    return 'المنقولون ($count)';
  }

  @override
  String get staffHospitalOther => 'أخرى';

  @override
  String get staffHospitalName => 'اسم المستشفى';

  @override
  String get staffTimeAuto => 'الوقت يُسجَّل آليا.';

  @override
  String get staffSendNow => 'إرسال الآن';

  @override
  String get staffAgeUnder12 => 'أقل من 12';

  @override
  String get staffAge12 => '12 إلى 17';

  @override
  String get staffAge18 => '18 إلى 29';

  @override
  String get staffAge30 => '30 إلى 44';

  @override
  String get staffAge45 => '45 إلى 59';

  @override
  String get staffAge60 => '60 فما فوق';

  @override
  String get staffDetailedReport => 'التقرير المفصّل';

  @override
  String get staffDetailedDue => 'إجابات بالضغط، من القالب المعتمد';

  @override
  String staffDetailedSent(String time, int version) {
    return 'أُرسل $time · القالب الإصدار $version';
  }

  @override
  String staffTemplateVersion(int version) {
    return 'القالب الإصدار $version';
  }

  @override
  String get staffNote => 'ملاحظة';

  @override
  String get staffNoteHint => '500 حرف على الأكثر';

  @override
  String get staffRequired => 'إلزامي';

  @override
  String get staffRecord => 'سجّل';

  @override
  String get staffRecordStop => 'أوقف';

  @override
  String get staffRecordAgain => 'أعد التسجيل';

  @override
  String get staffVoiceMax => '60 ثانية على الأكثر.';

  @override
  String get staffSent => 'أُرسل.';

  @override
  String get staffErrTooLarge => 'الملف كبير جدا.';

  @override
  String get staffErrTooMany => 'لهذه المهمة 20 مرفقا بالفعل.';

  @override
  String get staffErrBadMedia => 'هذا النوع من الملفات غير مقبول.';

  @override
  String get staffErrTemplateChanged => 'تغيّر القالب: افتح التقرير من جديد.';

  @override
  String get staffSimTemplate => '[SIM] قالب نموذجي إلى أن يصادق عليه الديوان';

  @override
  String get staffSimHospital => '[SIM]';

  @override
  String get staffHospitalBest => 'الأنسب';

  @override
  String get staffErNormal => 'الاستعجالي عادي';

  @override
  String get staffErSaturated => 'الاستعجالي مشبع';

  @override
  String get staffErClosed => 'الاستعجالي مغلق';

  @override
  String get staffErStale => 'لم يُحدَّث';

  @override
  String get staffHospitalCrewDecides =>
      'داخل محور الأزمة: حالة الاستعجالي والأنسب. القرار للطاقم.';

  @override
  String get staffTriageGreenShort => 'أخضر';

  @override
  String get staffTriageYellowShort => 'أصفر';

  @override
  String get staffTriageRedShort => 'أحمر';

  @override
  String get staffTriageBlackShort => 'أسود';

  @override
  String get staffTransportShort => 'المصابون المنقولون';

  @override
  String get staffNoNames => 'دون أسماء';

  @override
  String get prevVisitsTitle => 'زيارات الوقاية';

  @override
  String get prevVisitsEmpty => 'لا زيارات مبرمجة في ولايتك.';

  @override
  String get prevMine => 'لي';

  @override
  String get prevTakenByOther => 'عند مفقّد آخر';

  @override
  String get prevOnPhone => 'على الهاتف';

  @override
  String prevScheduledOn(String date) {
    return 'يوم $date';
  }

  @override
  String get prevNoDate => 'دون تاريخ';

  @override
  String get prevTake => 'آخذها وأنزّلها';

  @override
  String get prevTakeHelp =>
      'تُحفظ الزيارة على هاتفك مشفّرة، فتعمل في الموقع ولو دون اتصال.';

  @override
  String get prevStartGrid => 'ابدأ التفقد';

  @override
  String get prevContinueGrid => 'واصل التفقد';

  @override
  String get prevGridTitle => 'شبكة التفقد';

  @override
  String get prevSignTitle => 'الحاضرون والتوقيع';

  @override
  String get prevDecisionTitle => 'القرار';

  @override
  String prevPending(int count) {
    return '$count في انتظار الإرسال';
  }

  @override
  String get prevSendNow => 'أرسل الآن';

  @override
  String get prevSavedOffline => 'محفوظ على الهاتف، يُرسل عند عودة الاتصال.';

  @override
  String prevDeclared(String value) {
    return 'المصرَّح به: $value';
  }

  @override
  String get prevAllConform => 'الكل مطابق';

  @override
  String get prevObserved => 'المعاين';

  @override
  String get prevResultConform => 'مطابق';

  @override
  String get prevResultNonconform => 'غير مطابق';

  @override
  String get prevResultNotChecked => 'لم يُتفقَّد';

  @override
  String get prevReasonMissing => 'غير موجود';

  @override
  String get prevReasonBroken => 'معطّل';

  @override
  String get prevReasonExpired => 'منتهي الصلاحية';

  @override
  String get prevReasonBlocked => 'مسدود';

  @override
  String get prevReasonInsufficient => 'ناقص';

  @override
  String get prevReasonNotAsPlan => 'غير مطابق للمخطط';

  @override
  String get prevNeedsDetail => 'اختر سببا أو عدّل العدد';

  @override
  String get prevNoteOptional => 'ملاحظة (اختياري)';

  @override
  String get prevPhoto => 'صورة';

  @override
  String prevPhotos(int count) {
    return 'الصور: $count';
  }

  @override
  String get prevPhotoLimit => '20 صورة على الأكثر لكل زيارة.';

  @override
  String get prevGeneral => 'صورة عامة';

  @override
  String prevSummary(int conform, int nonconform, int notChecked) {
    return '$conform مطابق · $nonconform غير مطابق · $notChecked لم يُتفقَّد';
  }

  @override
  String prevSuggested(String decision) {
    return 'القرار المقترح: $decision';
  }

  @override
  String get prevNextSign => 'التالي: التوقيع';

  @override
  String get prevAttendees => 'الحاضرون';

  @override
  String get prevRepresentative => 'ممثل المؤسسة';

  @override
  String get prevRepresentativeName => 'اسم الممثل';

  @override
  String get prevRoleDirector => 'المدير';

  @override
  String get prevRoleSafetyOfficer => 'مسؤول السلامة';

  @override
  String get prevRoleManager => 'المسيّر';

  @override
  String get prevRoleGuard => 'عون الحراسة';

  @override
  String get prevRoleTechnician => 'التقني';

  @override
  String get prevSignInspector => 'توقيع المفقِّد';

  @override
  String get prevSignRepresentative => 'توقيع ممثل المؤسسة';

  @override
  String get prevSignHere => 'وقّع هنا بإصبعك';

  @override
  String get prevClear => 'امسح';

  @override
  String get prevSigned => 'موقَّع';

  @override
  String get prevSignOff => 'أغلق التفقد وأرسله';

  @override
  String get prevSignMissing => 'يلزم التوقيعان واسم الممثل.';

  @override
  String prevDetailMissing(int count) {
    return 'بنود غير مطابقة دون سبب: $count';
  }

  @override
  String get prevInspectionSent => 'أُرسل التفقد وصدر المحضر.';

  @override
  String get prevInspectionQueued => 'التفقد محفوظ، يُرسل عند عودة الاتصال.';

  @override
  String get prevValidFor => 'صالحة لمدة';

  @override
  String prevYears(int years) {
    String _temp0 = intl.Intl.pluralLogic(
      years,
      locale: localeName,
      other: '$years سنة',
      few: '$years سنوات',
      two: 'سنتان',
      one: 'سنة',
    );
    return '$_temp0';
  }

  @override
  String get prevReservations => 'التحفظات';

  @override
  String get prevReservationsHelp =>
      'مقترحة من البنود غير المطابقة؛ أزل ما لا يلزم.';

  @override
  String get prevDueIn => 'الأجل';

  @override
  String prevMonths(int months) {
    String _temp0 = intl.Intl.pluralLogic(
      months,
      locale: localeName,
      other: '$months شهرا',
      few: '$months أشهر',
      two: 'شهران',
      one: 'شهر',
    );
    return '$_temp0';
  }

  @override
  String get prevRefusalReason => 'سبب الرفض';

  @override
  String get prevRefuseDanger => 'خطر جسيم على الأشخاص';

  @override
  String get prevRefuseExits => 'المخارج غير صالحة';

  @override
  String get prevRefuseEquipment => 'تجهيزات الإطفاء غير كافية';

  @override
  String get prevRefuseDocuments => 'وثائق السلامة غائبة';

  @override
  String get prevSendDecision => 'أرسل القرار';

  @override
  String get prevDecisionSent => 'أُرسل القرار.';

  @override
  String get prevDecisionQueued =>
      'القرار محفوظ، يُرسل بعد التفقد عند عودة الاتصال.';

  @override
  String get prevDecisionAfterInspection => 'القرار بعد إغلاق التفقد.';

  @override
  String prevCertificate(String code) {
    return 'الشهادة $code';
  }

  @override
  String get prevErrTaken => 'أخذ مفقّد آخر هذه الزيارة.';

  @override
  String get prevErrTooManyPhotos => 'بلغت هذه الزيارة 20 صورة.';

  @override
  String get prevErrSignature => 'التوقيع غير صالح، أعد التوقيع.';

  @override
  String get prevErrValidUntil => 'مدة الصلاحية غير مقبولة.';

  @override
  String get prevErrState => 'تغيّرت حالة الزيارة في اللوحة.';

  @override
  String get prevSectionEquipment => 'تجهيزات السلامة';

  @override
  String get prevSectionSite => 'المعاينة في الموقع';

  @override
  String get prevSimGrid =>
      '[SIM] بنود المعاينة نموذج في انتظار شبكة الديوان الرسمية';

  @override
  String prevItemHazmat(int n) {
    return 'مادة خطرة $n';
  }

  @override
  String get prevItemCapacity => 'طاقة الاستيعاب';

  @override
  String get prevItemFloors => 'عدد الطوابق';

  @override
  String get prevItemHeight => 'الارتفاع (م)';

  @override
  String get prevItemAddress => 'العنوان';

  @override
  String get prevItemFamily => 'عائلة التصنيف';

  @override
  String get prevItemCategory => 'الصنف';

  @override
  String get prevItemEvacuation => 'نقاط الإخلاء';

  @override
  String get prevItemRepresentative => 'ممثل فريق السلامة';

  @override
  String get prevItemMembers => 'أعضاء فريق السلامة';

  @override
  String get prevItemSafetyFile => 'ملف السلامة';

  @override
  String get prevItemSafetyPlan => 'مخطط السلامة';

  @override
  String get prevItemExits => 'المخارج سالكة';

  @override
  String get prevItemSignage => 'اللافتات';

  @override
  String get prevItemLighting => 'إنارة الطوارئ تعمل';

  @override
  String get prevItemAlarm => 'تجربة الإنذار';

  @override
  String get prevItemExtinguishers => 'المطافئ في متناول اليد';

  @override
  String get prevItemElectrical => 'التجهيزات الكهربائية';

  @override
  String get prevDeclaredNone => 'لا شيء';

  @override
  String get prevYes => 'نعم';

  @override
  String get prevNo => 'لا';

  @override
  String staffPending(int count) {
    return '$count في الانتظار، يُرسل عند عودة الشبكة';
  }

  @override
  String get staffSendSms => 'أرسل برسالة قصيرة';

  @override
  String get staffSmsOpened => 'فُتح تطبيق الرسائل: اضغط «إرسال».';

  @override
  String get staffTrackingTitle => 'ء-حماية: مهمة جارية';

  @override
  String get staffTrackingText =>
      'يُرسل موقع المركبة إلى قاعة العمليات حتى نهاية المهمة.';

  @override
  String get staffMissionChannel => 'المهام';

  @override
  String get staffWaitingBadge => 'في الانتظار';

  @override
  String get teamEnRoute => 'الفريق في الطريق إليك';

  @override
  String get teamOnScene => 'وصل الفريق إلى المكان';

  @override
  String get teamNoticesSetting => 'إعلامي بقدوم الفريق';

  @override
  String get teamNoticesHint => 'إشعار عند انطلاق الفريق ثم عند وصوله.';

  @override
  String get staffKept => 'حُفظ على الهاتف، يُرسل عند عودة الشبكة.';

  @override
  String get beachesTitle => 'الشواطئ اليوم';

  @override
  String get beachesHint => 'لون كل شاطئ وسببه (خطر الغرق)';

  @override
  String get beachesSimBanner =>
      '[SIM] طقس بحري تجريبي: هذه الألوان للتجربة وليست حقيقية. في الطوارئ اتصل بـ 198.';

  @override
  String get beachesWarnToggle => 'نبّهني عند الاقتراب من شاطئ أصفر أو أحمر';

  @override
  String get beachesWarnHint => 'يُحسب على هذا الهاتف؛ لا يُرسل موقعك.';

  @override
  String beachesDanger(String name, String level, String distance) {
    return 'أنت على بعد $distance من $name: $level';
  }

  @override
  String get beachesEmpty => 'لا معطيات عن الشواطئ بعد.';

  @override
  String get beachesNoPosition => 'الموقع غير مفعّل: الشواطئ مرتبة حسب الاسم.';

  @override
  String get beachesMapLabel => 'خريطة الشواطئ ملوّنة حسب خطر الغرق';

  @override
  String get beachLevelRed => 'أحمر: خطر مرتفع';

  @override
  String get beachLevelYellow => 'أصفر: حذر';

  @override
  String get beachLevelGreen => 'أخضر: عادي';

  @override
  String get beachLevelUnknown => 'غير محسوب';

  @override
  String beachScore(int score) {
    return 'الدرجة $score/100';
  }

  @override
  String beachFactorWaves(String value) {
    return 'أمواج $value م';
  }

  @override
  String beachFactorOnshore(String value) {
    return 'رياح من البحر $value كم/س';
  }

  @override
  String beachFactorCurrent(String value) {
    return 'تيار $value كم/س';
  }

  @override
  String get beachFactorSeason => 'موسم السباحة أو حرارة';

  @override
  String get beachFactorCrowd => 'اكتظاظ كبير';

  @override
  String get beachFactorUnguarded => 'دون حراسة';

  @override
  String beachFactorDrownings(String value) {
    return 'حوادث غرق سابقة قريبة ($value)';
  }

  @override
  String get beachDecisionNote =>
      'هذا اللون يساعدك على القرار؛ اتبع دائما تعليمات الحراس والرايات على الشاطئ.';

  @override
  String get beachDays => 'الأيام القادمة';

  @override
  String beachWaves(String value) {
    return 'أمواج $value م';
  }

  @override
  String beachSeaTemp(String value) {
    return 'البحر $value °م';
  }

  @override
  String get beachCardTitle => 'بطاقة الشاطئ';

  @override
  String get beachCardClassification => 'التصنيف';

  @override
  String get beachCardBlueFlag => 'اللواء الأزرق';

  @override
  String get beachCardGuarded => 'الحراسة';

  @override
  String get beachCardGuardHours => 'ساعات الحراسة';

  @override
  String get beachCardSand => 'الرمل';

  @override
  String get beachCardSlope => 'الانحدار';

  @override
  String get beachCardDepth => 'العمق';

  @override
  String get beachCardCurrents => 'التيارات المعروفة';

  @override
  String get beachCardCrowd => 'الاكتظاظ';

  @override
  String get beachCardUsage => 'الاستعمال';

  @override
  String get beachCardPeakSeason => 'ذروة الموسم';

  @override
  String get beachCardWaterQuality => 'جودة المياه';

  @override
  String get beachYes => 'نعم';

  @override
  String get beachNo => 'لا';

  @override
  String beachSource(String source) {
    return 'المصدر: $source';
  }

  @override
  String get beachPresenceToggle => 'احسبني عندما أقول إني في شاطئ';

  @override
  String get beachPresenceHint =>
      'مجهول: رمز عشوائي لليوم، دون حساب ودون موقع. يساعد فرق الإنقاذ على التنظيم.';

  @override
  String get beachPresenceButton => 'أنا في هذا الشاطئ';

  @override
  String get beachPresenceSent => 'شكرا، أنت محسوب لمدة 30 دقيقة.';

  @override
  String nearestByRoad(int minutes) {
    return '$minutes دقيقة على الطريق';
  }

  @override
  String nearestByRoadEstimate(int minutes) {
    return 'حوالي $minutes دقيقة على الطريق (تقدير)';
  }

  @override
  String stepperIncrease(String label) {
    return 'زيادة $label';
  }

  @override
  String stepperDecrease(String label) {
    return 'إنقاص $label';
  }

  @override
  String get availabilityTitle => 'رزنامة توفري';

  @override
  String get availabilityDesc => 'متى يمكن دعوتك ومتى لا';

  @override
  String get availabilityIntro =>
      'تطّلع القاعة على هذه الرزنامة. ما دامت تقول «غير متوفر» فلن تُقترح في الاستنفار.';

  @override
  String get availabilityNowAvailable => 'متوفر الآن حسب رزنامتك';

  @override
  String get availabilityNowUnavailable => 'غير متوفر الآن حسب رزنامتك';

  @override
  String get availabilityNowNone => 'لا شيء مخطط الآن';

  @override
  String get availabilityEmpty => 'لا فترة بعد. أضف متى تكون متوفرا أو غائبا.';

  @override
  String get availabilityAdd => 'إضافة فترة';

  @override
  String get availabilitySave => 'حفظ الرزنامة';

  @override
  String get availabilitySaved => 'حُفظت الرزنامة';

  @override
  String get availabilityKindAvailable => 'متوفر';

  @override
  String get availabilityKindUnavailable => 'غير متوفر';

  @override
  String get availabilityEveryDay => 'كل الأيام';

  @override
  String get availabilityStartsOn => 'من';

  @override
  String get availabilityEndsOn => 'إلى';

  @override
  String get availabilityNoEnd => 'دون تاريخ نهاية';

  @override
  String get availabilityFromTime => 'من الساعة';

  @override
  String get availabilityToTime => 'إلى الساعة';

  @override
  String get availabilityOvernight => 'إلى اليوم الموالي';

  @override
  String get availabilityRemove => 'حذف هذه الفترة';

  @override
  String get availabilityMax => '20 فترة على الأكثر';

  @override
  String get availabilityEmptyHours =>
      'يجب أن تختلف ساعة البداية عن ساعة النهاية';

  @override
  String get availabilityOk => 'إضافة';

  @override
  String availabilityFromDate(String date) {
    return 'ابتداء من $date';
  }

  @override
  String availabilityBetween(String from, String to) {
    return 'من $from إلى $to';
  }

  @override
  String get staffActivationTitle => 'تفعيل الهاتف';

  @override
  String get staffActivationHelp =>
      'اكتب رقمك المهني ورمز التفعيل الذي سلّمه لك رئيس القاعة. يعمل الرمز مرة واحدة.';

  @override
  String get staffActivationMatricule => 'الرقم المهني';

  @override
  String get staffActivationCode => 'رمز التفعيل';

  @override
  String get staffActivationSubmit => 'تفعيل';

  @override
  String get staffActivationRefused => 'الرقم المهني أو الرمز غير صحيح.';

  @override
  String get staffActivationExpired =>
      'انتهت صلاحية الرمز. اطلب رمزا جديدا من رئيس القاعة.';

  @override
  String get staffActivationLater => 'محاولات كثيرة. أعد المحاولة بعد قليل.';

  @override
  String get staffSignInAccount => 'قادة الفرق الذين لهم حساب بالمؤسسة:';

  @override
  String get staffAgentWaitShift =>
      'سيضيفك قائد الفريق إلى نوبته، فتظهر لك مهامها هنا للاطلاع.';

  @override
  String get staffCharterTitle => 'ميثاق العون';

  @override
  String get staffCharterIntro =>
      'قبل استعمال التطبيق، اقرأ هذا الميثاق المنبثق من القانون المنظم للحماية المدنية:';

  @override
  String get staffCharter1 =>
      'أسجّل مراحل المهمة في وقتها الحقيقي ولا أسجّل ما لم يحدث.';

  @override
  String get staffCharter2 =>
      'أحفظ السر المهني: لا أصوّر ولا أنشر معطيات الضحايا خارج التطبيق.';

  @override
  String get staffCharter3 =>
      'الهاتف عهدة: أبلغ القاعة فورا عند ضياعه ليُعطَّل ويُمسح.';

  @override
  String get staffCharter4 =>
      'لا أعطي رقمي السري لأحد، ولا أترك الهاتف مفتوحا.';

  @override
  String get staffCharter5 =>
      'سلامة الفريق أولا: أطلب التعزيز وأبلغ عن الخطر دون تأخير.';

  @override
  String get staffCharterAccept => 'قرأت الميثاق وألتزم به';

  @override
  String get staffCharterSms => 'أوافق على تلقي الرسائل القصيرة المهنية';

  @override
  String get staffCharterLocation => 'أوافق على إرسال موقع الهاتف أثناء المهام';

  @override
  String get staffCharterSubmit => 'موافقة';

  @override
  String get staffCrewAgents => 'أعوان النوبة';

  @override
  String get staffReadOnly =>
      'للاطلاع فقط: هاتف قائد الفريق وحده يسجّل مراحل المهمة.';

  @override
  String get staffFlowLeftUnit => 'انطلقنا من الوحدة';

  @override
  String get staffFlowArrived => 'وصلنا المكان';

  @override
  String get staffFlowLeftScene => 'غادرنا المكان';

  @override
  String get staffFlowAtHospital => 'وصلنا للمستشفى';

  @override
  String get staffFlowAvailable => 'متاحون في طريق العودة';

  @override
  String get staffFlowBackAtUnit => 'رجعنا للوحدة';

  @override
  String get staffFlowHoldHint => 'اضغط مطوّلا للتسجيل';

  @override
  String staffFlowRecorded(String step, String time) {
    return 'سُجّل «$step» على $time';
  }

  @override
  String staffFlowUndo(int seconds) {
    return 'تراجع ($seconds)';
  }

  @override
  String get staffFlowSkip => 'تجاوز المرحلة';

  @override
  String staffFlowSkipWhy(String step) {
    return 'لماذا تتجاوز «$step»؟';
  }

  @override
  String get staffFlowNoIntervention => 'بدون تدخل';

  @override
  String get staffFlowNoInterventionWhy => 'سبب إنهاء المهمة بدون تدخل';

  @override
  String get staffFlowNoInterventionConfirm => 'إنهاء المهمة بدون تدخل؟';

  @override
  String get staffFlowNoInterventionYes => 'نعم، أنهِ المهمة';

  @override
  String get staffReasonOther => 'سبب آخر';

  @override
  String get staffSkipNoTransport => 'لا أحد للنقل';

  @override
  String get staffSkipOtherTransport => 'نقل بوسيلة أخرى';

  @override
  String get staffSkipRefused => 'رفض النقل';

  @override
  String get staffSkipNotNeeded => 'غير لازمة';

  @override
  String get staffNoIntFalseAlarm => 'إنذار كاذب';

  @override
  String get staffNoIntPutOut => 'أُخمد قبل وصولنا';

  @override
  String get staffNoIntOtherAgency => 'تكفّلت به جهة أخرى';

  @override
  String get staffNoIntNotFound => 'لم يُعثر على المكان';

  @override
  String get staffNoIntCancelled => 'أُلغي من القاعة';

  @override
  String get staffNature => 'طبيعة التدخل';

  @override
  String get staffNatureFire => 'حريق';

  @override
  String get staffNatureFlood => 'فيضان';

  @override
  String get staffNatureTraffic => 'حادث مرور';

  @override
  String get staffNatureRescue => 'عملية إنقاذ';

  @override
  String get staffNatureMedical => 'إسعاف';

  @override
  String get staffNatureDrowning => 'غرق';

  @override
  String get staffNatureLandslide => 'انزلاق أرضي';

  @override
  String get staffNatureChemical => 'تسرب مواد خطرة';

  @override
  String get staffNatureAnimal => 'حيوان';

  @override
  String get staffNatureEarthquake => 'زلزال';

  @override
  String get staffNatureOther => 'أخرى';

  @override
  String get staffPointFromRoom => 'نقطة المهمة من القاعة';

  @override
  String get staffPointIncident => 'موقع الحادث';

  @override
  String get staffPointCopy => 'نسخ الإحداثيات';

  @override
  String get staffPointCopied => 'نُسخت الإحداثيات';

  @override
  String get staffToll => 'الحصيلة';

  @override
  String get staffTollDue => 'الضحايا والأضرار المادية ووصف الحادث';

  @override
  String get staffTollDescription => 'وصف الحادث';

  @override
  String get staffDamage => 'الأضرار المادية';

  @override
  String get staffDamageNone => 'لا أضرار';

  @override
  String get staffDamageMinor => 'طفيفة';

  @override
  String get staffDamageModerate => 'متوسطة';

  @override
  String get staffDamageMajor => 'كبيرة';

  @override
  String get staffDamageTotal => 'كلية';

  @override
  String staffSentAt(String time) {
    return 'أُرسل على $time';
  }

  @override
  String get staffInterventionReport => 'محضر التدخل';

  @override
  String get staffInterventionReportDue => 'اكتبه أو أمْلِه بالصوت';

  @override
  String get staffInterventionReportHelp =>
      'أمْلِ المحضر بالصوت ثم صحّح النص، أو اكتبه مباشرة. يُحذف التسجيل الصوتي نهائيا بعد التفريغ.';

  @override
  String get staffVoiceSpeak => 'إملاء بالصوت';

  @override
  String get staffVoiceListening => 'جارٍ التفريغ…';

  @override
  String get staffVoiceDeleted =>
      'يُفرَّغ الصوت ثم يُحذف نهائيا؛ لا يُرسل إلا النص بعد تصحيحه.';

  @override
  String get staffOpenMission => 'فتح مهمة من الميدان';

  @override
  String get staffOpenMissionSub =>
      'حادث صادفه الفريق في طريقه؛ تُعلَم القاعة فورا';

  @override
  String get staffOpenMissionHelp =>
      'اختر الطبيعة وأضف ملاحظة. يُرسل موقع الهاتف الحالي وتُعلَم القاعة فورا.';

  @override
  String get staffOpenMissionNote => 'ملاحظة للقاعة';

  @override
  String get staffOpenMissionSend => 'فتح المهمة وإعلام القاعة';

  @override
  String get staffOpenMissionLocating => 'تحديد الموقع…';

  @override
  String get staffOpenMissionNoFix =>
      'تعذّر تحديد الموقع. اخرج إلى مكان مكشوف وأعد المحاولة.';

  @override
  String get safetyAlertWhatsAppReply =>
      'وصلني تنبيهك عبر ء-حماية. أنا أتابع موقعك وسأتصل بك.';

  @override
  String get safetyAlertShareWhatsApp => 'أرسل الموقع عبر واتساب';

  @override
  String safetyAlertShareText(String name, String link, String coords) {
    return 'تنبيه استغاثة من $name عبر ء-حماية.\nالموقع: $link\nالإحداثيات: $coords';
  }

  @override
  String get safetyAlertCopyCoords => 'نسخ الإحداثيات';

  @override
  String safetyAlertCoordsCopied(String coords) {
    return 'نُسخت الإحداثيات $coords، الصقها في رسالة أو أملِها على 198.';
  }

  @override
  String get prealertPushTitle => 'تنبيه مسبق من كاميرا مؤسستك';

  @override
  String get prealertPushBody =>
      'أكّد أو ألغِ قبل أن يُرفع إلى الحماية المدنية.';

  @override
  String get prealertTitle => 'تنبيه مسبق';

  @override
  String get prealertFire => 'نار';

  @override
  String get prealertSmoke => 'دخان';

  @override
  String prealertCountdown(int seconds) {
    return 'يُرفع إلى قاعة الحماية المدنية بعد $seconds ثانية';
  }

  @override
  String get prealertConfirm => 'تأكيد البلاغ (النجدة)';

  @override
  String get prealertFalseAlarm => 'بلاغ كاذب أو تنبيه غير مؤكد';

  @override
  String get prealertHint =>
      'المنبه يرنّ حتى تُجيب. إن لم يُجب مسؤول السلامة ثم صاحب المؤسسة، تُبلَّغ القاعة آليا. الإلغاء يُسجَّل بسببه.';

  @override
  String get prealertWhyFalse => 'لماذا هو بلاغ كاذب أو غير مؤكد؟';

  @override
  String get prealertReasonTest => 'تجربة أو صيانة';

  @override
  String get prealertReasonCooking => 'طبخ أو شواء';

  @override
  String get prealertReasonDrill => 'تمرين إخلاء';

  @override
  String get prealertReasonCamera => 'خطأ في الكاميرا';

  @override
  String get prealertReasonOther => 'سبب آخر تحقّقت منه في المكان';

  @override
  String get prealertCancelled => 'أُلغي: بلاغ كاذب أو غير مؤكد';

  @override
  String get prealertConfirmed => 'أُكّد وأُبلغت القاعة';

  @override
  String get prealertEscalated => 'لم يُجب أحد في المهلتين: أُبلغت القاعة آليا';

  @override
  String get prealertPending => 'في انتظار ردّك';

  @override
  String get prealertGone => 'هذا التنبيه لم يعد متاحا.';

  @override
  String get prealertRecent => 'التنبيهات المسبقة للكاميرات';

  @override
  String get prealertSimulated => '[SIM] تنبيه تجريبي من كاميرا محاكاة';

  @override
  String get sosEmailSubject => 'ء-حماية: رسالة استغاثة';

  @override
  String safetySentEmail(int count) {
    return 'البريد جاهز لـ $count عنوان: اضغط «إرسال» في تطبيق البريد.';
  }

  @override
  String safetySendBySms(int count) {
    return 'إرسال برسالة قصيرة إلى $count رقم';
  }

  @override
  String safetySendByEmail(int count) {
    return 'إرسال بالبريد إلى $count عنوان';
  }

  @override
  String get safetyChannelsTitle => 'قنوات الرسالة وترتيبها';

  @override
  String get safetyChannelsHint =>
      'التنبيه داخل التطبيق يذهب أولا. ثم تُفتح أول قناة مفعّلة لها مستلمون، وتظهر البقية أزرارا بالترتيب نفسه.';

  @override
  String get safetyChannelAppHint =>
      'لجهات الاتصال المربوطة، يرنّ رغم الوضع الصامت. دائما أولا.';

  @override
  String get safetyChannelSms => 'رسالة قصيرة';

  @override
  String get safetyChannelEmail => 'البريد الإلكتروني';

  @override
  String get actionMoveUp => 'إلى الأعلى';

  @override
  String get actionMoveDown => 'إلى الأسفل';

  @override
  String get safetyContactEmail => 'البريد الإلكتروني (اختياري)';

  @override
  String get safetyContactEmailInvalid => 'عنوان بريد غير صالح';

  @override
  String get nearestMapTitle => 'على الخريطة';

  @override
  String nearestMapHint(int count) {
    return '$count مكانا من النسخة المحفوظة على الهاتف، تعمل دون اتصال';
  }

  @override
  String get staffLive => 'بث مباشر للقاعة';

  @override
  String get staffLiveSub => 'القاعة ترى المكان كما تراه';

  @override
  String get staffLiveHint => 'القاعة ترى البث في جدار الشاشات وصفحة الحادث';

  @override
  String get staffLiveEnded => 'انتهى البث. حُفظ التسجيل في ملف الحادث.';

  @override
  String get staffLiveAgain => 'بث من جديد';

  @override
  String get staffLiveBack => 'رجوع إلى المهمة';

  @override
  String get staffNews => 'بث خبر من الميدان';

  @override
  String get staffNewsSub => 'ما تراه يصل القاعة مباشرة، دون مهمة';

  @override
  String get staffNewsHint => 'القاعة ترى البث في جدار الشاشات كخبر من الميدان';

  @override
  String get staffNewsEnded => 'انتهى البث. حُفظ التسجيل لدى القاعة.';

  @override
  String get staffNewsBack => 'العودة إلى الرئيسية';

  @override
  String get calloutBySms =>
      'لا يوجد اتصال بالإنترنت: جهّزنا ردّك في رسالة قصيرة موقّعة. اضغط «إرسال» في تطبيق الرسائل.';

  @override
  String get channelPrealert => 'تنبيهات الحريق من كاميرات مؤسستك';

  @override
  String get channelPrealertDesc =>
      'ترنّ بصوت المنبه حتى في الوضع الصامت أو «عدم الإزعاج»، وتظهر على كامل الشاشة.';

  @override
  String get prealertReasonUnconfirmed =>
      'تنبيه غير مؤكد: لم أجد نارا ولا دخانا';

  @override
  String get prealertRoom =>
      'جهاز تتابعه الحماية المدنية: أُبلغت القاعة مباشرة';

  @override
  String get prealertMedia => 'الصورة الملتقطة';

  @override
  String get prealertNoMedia => 'لا صورة لهذا التنبيه';

  @override
  String prealertStageOfficer(int seconds) {
    return 'دور مسؤول السلامة: $seconds ثانية، ثم يُنبَّه صاحب المؤسسة';
  }

  @override
  String prealertStageOwner(int seconds) {
    return 'دور صاحب المؤسسة: $seconds ثانية، ثم تُبلَّغ القاعة آليا';
  }

  @override
  String get prealertMute => 'إسكات المنبه';

  @override
  String get staffStageMessage => 'رسالة الوضع الميداني';

  @override
  String get staffStageMessageSub =>
      'قل ما تراه في هذه المرحلة؛ يُفرَّغ ويُصلَّح ثم تراجعه قبل الإرسال';

  @override
  String staffStageNow(String stage) {
    return 'المرحلة الحالية: $stage';
  }

  @override
  String get staffStageSpeak => 'تسجيل رسالة صوتية';

  @override
  String get staffStageHeard => 'ما سُمع حرفيا';

  @override
  String get staffStageByModel =>
      'صُحّح النص آليا (الإملاء، المصطلحات، التنقيط) دون تغيير أي معلومة. راجعه ثم أرسله.';

  @override
  String get staffStageByRules =>
      'نُظّف النص بقواعد بسيطة لأن نموذج التصحيح غير متاح الآن. راجعه ثم أرسله.';

  @override
  String get staffStageText => 'نص الرسالة';

  @override
  String get staffStageSend => 'إرسال للقاعة';

  @override
  String get staffStageSentList => 'الرسائل المرسلة في هذه المهمة';

  @override
  String get staffStageSpoken => 'صوتية مصحّحة';

  @override
  String get staffCallCard => 'بطاقة الاستقبال';

  @override
  String get staffCallCardHelp =>
      'ما أجاب به المتصل في القاعة. أكمل من المكان ما بقي «لا يعرف» أو صحّح ما تبيّن خلافه؛ تصل أجوبتك إلى القاعة فورا، ولا تُنزل المستوى.';

  @override
  String staffCardBand(String band) {
    return 'المستوى: $band';
  }

  @override
  String staffCardFieldBand(String band) {
    return 'بعد أجوبة الفريق: $band';
  }

  @override
  String get staffCardBandCritical => 'حرج';

  @override
  String get staffCardBandHigh => 'عالٍ';

  @override
  String get staffCardBandNormal => 'عادي';

  @override
  String get staffCardBandLow => 'منخفض';

  @override
  String get staffCardYes => 'نعم';

  @override
  String get staffCardNo => 'لا';

  @override
  String get staffCardUnknown => 'لا يعرف';

  @override
  String get staffCardKey => 'حاسم';

  @override
  String staffCardCaller(String answer) {
    return 'المتصل: $answer';
  }

  @override
  String get staffCardCallerNone => 'لم يُطرح على المتصل';

  @override
  String get staffCardRead => 'تعليمات قُرئت على المتصل';

  @override
  String get staffMissionSheet => 'أمر المهمة (PDF)';

  @override
  String get staffMissionSheetHelp =>
      'للطباعة أو للحفظ في الهاتف، ويُفتح دون شبكة';

  @override
  String get staffMissionSheetSaved =>
      'لا شبكة: فُتحت النسخة المحفوظة في الهاتف';

  @override
  String get staffMissionSheetNoViewer =>
      'حُفظ أمر المهمة، لكن لا يوجد في الهاتف تطبيق لفتح ملفات PDF';

  @override
  String get staffMissionSheetFailed =>
      'تعذر تنزيل أمر المهمة ولا نسخة محفوظة بعد';

  @override
  String get awCatGas => 'مخزن غاز';

  @override
  String get awCatChem => 'مواد خطرة';

  @override
  String get awCatFuel => 'خزان وقود';

  @override
  String get awCatBatt => 'بطاريات وكهرباء';

  @override
  String get awCatColl => 'مبنى آيل للسقوط';

  @override
  String get awCatAcc => 'صعوبة الوصول';

  @override
  String get awCatDog => 'حيوان خطر';

  @override
  String get awCatOcc => 'أشخاص كثيرون';

  @override
  String get awCatMob => 'يحتاج مساعدة على الإخلاء';

  @override
  String get awCatOxy => 'جهاز أكسجين منزلي';

  @override
  String get awCatDeaf => 'لا يسمع الإنذار';

  @override
  String get awTitle => 'تحذيرات العنوان';

  @override
  String get awNone => 'لا تحذير على هذا العنوان';

  @override
  String awCardTitle(int n) {
    return 'تحذيرات العنوان: $n';
  }

  @override
  String get lifeTitle => 'حياة البلاغ';

  @override
  String get lifeReadOnly => 'مغلق · للقراءة فقط';

  @override
  String get lifeReceived => 'ورد البلاغ';

  @override
  String get lifeDispatched => 'أُرسلت الوسائل';

  @override
  String get lifeEnRoute => 'في الطريق';

  @override
  String get lifeOnScene => 'على المكان';

  @override
  String get lifeControlled => 'تحت السيطرة';

  @override
  String get lifeClosed => 'أُغلق';

  @override
  String get lifeStateDone => 'منجز';

  @override
  String get lifeStateCurrent => 'بانتظار';

  @override
  String get lifeStateLate => 'متأخر';

  @override
  String get lifeStateSkipped => 'متجاوز';

  @override
  String get lifeStateFailed => 'متعذر';

  @override
  String get lifeStateTodo => 'لم يبدأ';

  @override
  String lifeWaiting(int minutes) {
    return 'منذ $minutes د';
  }

  @override
  String get awAllRead => 'قرأها الفريق';

  @override
  String get awProposeHint =>
      'رأيت خطرا في المكان؟ اقترح علامة وتعتمدها القاعة';

  @override
  String get awAcked => 'سُجّل أنكم قرأتم التحذيرات';

  @override
  String get awFailed => 'تعذّر الاتصال بالخادم، أعد المحاولة';

  @override
  String get awAck => 'قرأت التحذيرات';

  @override
  String get awPropose => 'اقترح علامة';

  @override
  String get awNote =>
      'تظهر العلامة إذا وقع الحادث داخل دائرتها. العلامات الشخصية بموافقة أصحابها ودون أسمائهم.';

  @override
  String awCriticalWith(String kind) {
    return 'حرج مع $kind';
  }

  @override
  String awDistance(int m) {
    return 'على $m م';
  }

  @override
  String get awOffHours => 'خارج أوقات النشاط';

  @override
  String get awConsent => 'بموافقة صاحبه';

  @override
  String awReadAt(String time) {
    return 'قرأتموها $time';
  }

  @override
  String get awProposed => 'أُرسل الاقتراح، وتعتمده القاعة';

  @override
  String get awProposeText => 'ماذا رأيت؟';

  @override
  String get awProposeSend => 'أرسل الاقتراح';

  @override
  String get awConsentTitle => 'تنبيه فرق الإنقاذ عند عنواني';

  @override
  String get awConsentCard => 'إن كان في بيتك من يحتاج مساعدة على الإخلاء';

  @override
  String get awConsentRegistered =>
      'هذه الخدمة للحسابات المسجّلة فقط، حتى تعرف القاعة بمن تتصل عند الحاجة.';

  @override
  String get awConsentSaved => 'حُفظت موافقتك';

  @override
  String get awConsentIntro =>
      'إن وقع حادث قرب بيتك، ترى قاعة العمليات والفريق أن في هذا العنوان من يحتاج مساعدة، دون اسمك. اختر ما ينطبق.';

  @override
  String get awConsentNote => 'ما يفيد الفريق (اختياري)';

  @override
  String get awConsentAddress => 'العنوان كما يجده الفريق';

  @override
  String get awConsentLocate => 'حدّد موقع البيت من موقعي الآن';

  @override
  String get awConsentLocated => 'حُدّد الموقع (اضغط لتحديثه)';

  @override
  String get awConsentPrivacy =>
      'لا يظهر اسمك ولا هاتفك. إن احتاجت القاعة إليهما في حادث، يُسجَّل ذلك مع السبب وتراه هنا. تُجدَّد الموافقة كل سنة، وتسحبها متى شئت.';

  @override
  String get awConsentReveals => 'متى اطّلعت القاعة على اسمك';

  @override
  String get awConsentWithdraw => 'اسحب موافقتي كلها';

  @override
  String get awViewedPushTitle => 'اطّلعت فرق الحماية على اسمك';

  @override
  String get awViewedPushBody =>
      'بسبب بلاغ قريب من عنوانك. افتح ء-حماية لمعرفة السبب.';

  @override
  String get awDispute => 'لا علم لي بأي بلاغ عندي';

  @override
  String get awDisputed => 'أُرسل اعتراضك إلى القاعة المركزية وستراجعه.';

  @override
  String get inspOpen => 'فضاء المتفقّد';

  @override
  String get inspOpenHelp => 'التفقّدات الدورية: الدخول بالرمز الذي وصلك.';

  @override
  String get inspTitle => 'التفقّدات الدورية';

  @override
  String get inspEntryIntro =>
      'اكتب معرّفك والرمز الذي وصلك بإرسالية قصيرة أو بالبريد بعد أن تفعّل المتفقّدية العامة حسابك.';

  @override
  String get inspWiped =>
      'خرج هذا الهاتف من فضاء المتفقّد ومُحيت تقاريره (حساب مغلق أو هاتف مُبلّغ عن ضياعه).';

  @override
  String inspRegistered(String destination) {
    return 'أُرسل الطلب. بعد أن تقبله المتفقّدية العامة يصلك الرمز على $destination.';
  }

  @override
  String get inspMatricule => 'المعرّف';

  @override
  String get inspCode => 'رمز التفعيل';

  @override
  String get inspCodeHelp => 'صالح لمدة محدودة؛ اطلب رمزًا جديدًا إن انتهى.';

  @override
  String get inspActivate => 'تفعيل هذا الهاتف';

  @override
  String get inspNoAccount => 'لا حساب لك؟ اطلب حسابًا';

  @override
  String get inspHaveCode => 'لديّ رمز';

  @override
  String get inspRegisterTitle => 'طلب حساب';

  @override
  String get inspInternal => 'من الحماية المدنية';

  @override
  String get inspExternal => 'خارجي';

  @override
  String get inspName => 'الاسم واللقب';

  @override
  String get inspOrganisation => 'الهيكل';

  @override
  String get inspVia => 'يصلني الرمز عبر';

  @override
  String get inspViaSms => 'إرسالية قصيرة';

  @override
  String get inspViaEmail => 'البريد الإلكتروني';

  @override
  String get inspPhone => 'الهاتف';

  @override
  String get inspEmail => 'البريد الإلكتروني';

  @override
  String get inspRegister => 'إرسال الطلب';

  @override
  String get inspMissionsTitle => 'مهامّي';

  @override
  String get inspSignOut => 'الخروج من فضاء المتفقّد';

  @override
  String inspAccountUntil(String date) {
    return 'الحساب صالح إلى $date';
  }

  @override
  String get inspNoMissions =>
      'سلّة التفقّدات فارغة: لا تفقّد دون أمر مهمة. تفقّداتك السابقة في «تفقّداتي».';

  @override
  String get inspKindPeriodic => 'دوري';

  @override
  String get inspKindSurprise => 'فجئي';

  @override
  String get inspRoomCentral => 'القاعة المركزية';

  @override
  String get inspRoomRegional => 'القاعة الجهوية';

  @override
  String get inspUnitRegionalDirectorate => 'إدارة جهوية';

  @override
  String get inspUnitBrigade => 'فرقة';

  @override
  String get inspUnitCentre => 'مركز';

  @override
  String get inspUnitAdvancedCentre => 'مركز مقدّم';

  @override
  String get inspUnitGuardPost => 'نقطة حراسة';

  @override
  String get inspUnitBeach => 'شاطئ';

  @override
  String get inspUnitOther => 'وحدة أخرى';

  @override
  String get inspStateNew => 'للتفقّد';

  @override
  String inspStateProgress(int answered, int total) {
    return '$answered/$total';
  }

  @override
  String get inspStateQueued => 'ينتظر الإرسال';

  @override
  String get inspStateSent => 'أُرسل';

  @override
  String get inspArrive => 'وصلت';

  @override
  String get inspLeave => 'غادرت';

  @override
  String inspArrivedAt(String time) {
    return 'الوصول $time';
  }

  @override
  String inspLeftAt(String time) {
    return 'المغادرة $time';
  }

  @override
  String get inspMarkedOffline => 'سُجّل دون شبكة';

  @override
  String inspMarksWaiting(int count) {
    return 'وصول ومغادرة تنتظر الإرسال: $count';
  }

  @override
  String get inspHistory => 'تفقّداتي';

  @override
  String get inspHistoryEmpty => 'لم تُنجز أيّ تفقّد بعد.';

  @override
  String get inspHistoryProgress => 'قيد الإنجاز';

  @override
  String inspHistoryLine(String ref, String day) {
    return '$ref · $day';
  }

  @override
  String inspHistoryScore(String verdict, int score, String receipt) {
    return '$verdict · $score٪ · وصل $receipt';
  }

  @override
  String get inspOffline => 'بدون شبكة';

  @override
  String inspWaiting(int count) {
    return 'تقارير تنتظر الإرسال: $count';
  }

  @override
  String get inspRetry => 'أرسل الآن';

  @override
  String inspAnswered(int answered, int total) {
    return 'أُجيب عن $answered من $total بندًا';
  }

  @override
  String get inspAnswerOk => 'مطابق';

  @override
  String get inspAnswerNote => 'ملاحظة';

  @override
  String get inspAnswerKo => 'غير مطابق';

  @override
  String get inspPresenceTitle => 'الحضور';

  @override
  String get inspPresent => 'الحاضرون';

  @override
  String get inspExpected => 'المطلوبون';

  @override
  String get inspExitTitle => 'تمرين الخروج';

  @override
  String get inspExitSeconds => 'الثواني حتى الخروج';

  @override
  String get inspExitStart => 'ابدأ';

  @override
  String inspExitStop(int seconds) {
    return 'أوقف ($seconds ث)';
  }

  @override
  String get inspToSign => 'التوصيات والإمضاءات';

  @override
  String get inspSeeReport => 'عرض التقرير';

  @override
  String inspReceipt(String receipt, String verdict, String score) {
    return 'استُلم: $receipt. التقييم $verdict، $score٪.';
  }

  @override
  String get inspQueuedNote =>
      'مُوقَّع ومختوم في الهاتف؛ يُرسل حال عودة الشبكة.';

  @override
  String get inspSignTitle => 'ختم التقرير';

  @override
  String get inspSummary => 'الخلاصة';

  @override
  String get inspSummaryHint => 'ما خلص إليه التفقّد في أسطر';

  @override
  String get inspRecommendations => 'التوصيات';

  @override
  String get inspRecDetailed => 'على بند';

  @override
  String get inspRecGeneral => 'عامة';

  @override
  String get inspRemove => 'حذف';

  @override
  String get inspAddRec => 'إضافة توصية';

  @override
  String get inspRecItem => 'البند';

  @override
  String get inspRecText => 'التوصية';

  @override
  String get inspRecSave => 'إضافة';

  @override
  String get inspPriorityHigh => 'عالية';

  @override
  String get inspPriorityMedium => 'متوسطة';

  @override
  String get inspPriorityLow => 'ضعيفة';

  @override
  String get inspHeadTitle => 'المسؤول عن المكان';

  @override
  String get inspHeadName => 'اسم المسؤول';

  @override
  String get inspSignInspector => 'إمضاء المتفقّد';

  @override
  String get inspSignHead => 'إمضاء المسؤول';

  @override
  String get inspSignSend => 'إمضاء وإرسال';

  @override
  String get inspSignNeeds =>
      'يلزم اسم المسؤول والإمضاءان وأولوية لكل توصية على بند.';

  @override
  String get inspErrActivationRefused => 'المعرّف أو الرمز غير صحيح.';

  @override
  String get inspErrActivationExpired =>
      'انتهت صلاحية الرمز؛ اطلب رمزًا جديدًا من المتفقّدية العامة.';

  @override
  String get inspErrAlreadyRegistered => 'يوجد طلب سابق بهذا المعرّف.';

  @override
  String get inspErrNotToday => 'هذه المهمة ليست لليوم بعد.';

  @override
  String get inspErrCancelled => 'أُلغيت هذه المهمة.';

  @override
  String get inspErrSealed => 'هذا التقرير مختوم مسبقًا.';

  @override
  String get inspErrDeleted => 'حُذف هذا التقرير من الإدارة.';

  @override
  String get inspErrPriority => 'حدّد أولوية لكل توصية على بند.';

  @override
  String get inspErrRateLimited => 'محاولات كثيرة؛ أعد لاحقًا.';

  @override
  String inspErrGeneric(String code) {
    return 'رفض الخادم ($code).';
  }

  @override
  String get parTitle => 'نداء الحضور في منطقة الخطر';

  @override
  String get parEnterHint =>
      'قبل دخول منطقة الخطر شغّل العدّاد: تراك القاعة وتؤكّد حضور كامل الفريق عند كل تفقّد.';

  @override
  String get parEnterHot => 'دخلنا المنطقة الساخنة';

  @override
  String get parEnterWarm => 'دخلنا المنطقة الدافئة';

  @override
  String get parClosed => 'انتهى نداء الحضور وأُرشف مع التدخّل';

  @override
  String get parPaused => 'نداء الحضور موقوف من القائد أو القاعة';

  @override
  String parLeft(String time) {
    return '$time حتى نداء الحضور القادم';
  }

  @override
  String get parUntilCheck => 'حتى نداء الحضور القادم';

  @override
  String parZoneHot(int min) {
    return 'منطقة ساخنة · كل $min د';
  }

  @override
  String parZoneWarm(int min) {
    return 'منطقة دافئة · كل $min د';
  }

  @override
  String parLastConfirmed(String time) {
    return 'آخر تأكيد $time';
  }

  @override
  String parSetTime(String time) {
    return 'توقيت خاص $time';
  }

  @override
  String parOutAt(String time) {
    return 'خرجنا من المنطقة $time';
  }

  @override
  String parCrew(int n) {
    return 'الطاقم داخل المنطقة ($n)';
  }

  @override
  String get parLeader => 'رئيس الفريق';

  @override
  String get parAway => 'خرج مؤقتا';

  @override
  String get parBack => 'عاد';

  @override
  String parAwayNow(String why) {
    return 'خارج مؤقتا: $why';
  }

  @override
  String parAwayTitle(String name) {
    return 'سبب خروج $name';
  }

  @override
  String get parAwayNote => 'لا يُحسب في نداء الحضور حتى يعود، وتراه القاعة.';

  @override
  String get parAwayAir => 'تزوّد بالهواء';

  @override
  String get parAwayWater => 'تزوّد بالماء أو الوقود';

  @override
  String get parAwayCare => 'إسعاف';

  @override
  String get parAwayRest => 'استراحة';

  @override
  String get parAwayOther => 'مهمة أخرى';

  @override
  String get parAllHere => 'الكل حاضر الآن';

  @override
  String get parSitrep => 'ردّ الخبر';

  @override
  String get parMissing => 'مورد مفقود';

  @override
  String get parWeAreOut => 'خرجنا';

  @override
  String parMissingLine(String resource, String name) {
    return 'مفقود: $resource · كان مع $name';
  }

  @override
  String get parMissingWhat => 'ما المورد المفقود؟';

  @override
  String get parMissingWho => 'مع من كان؟';

  @override
  String get parMissingPlace => 'آخر موقع معروف (اختياري)';

  @override
  String get parAddResource => 'إضافة مورد أو تجهيز';

  @override
  String get parMissingSend => 'إبلاغ عن المورد المفقود';

  @override
  String get parSitrepTitle => 'هل تمت السيطرة؟';

  @override
  String get parSituationControlled => 'تمت السيطرة';

  @override
  String get parSituationProgress => 'في طريق السيطرة';

  @override
  String get parSituationNot => 'لم تتم السيطرة';

  @override
  String get parReinforcement => 'طلب تعزيز';

  @override
  String get parSpeak => 'رسالة صوتية تُحوَّل إلى نص';

  @override
  String get parSitrepText => 'النص (كتابة)';

  @override
  String get parSitrepCorrect => 'النص المسموع: صحّحه قبل الإرسال';

  @override
  String get parSitrepSend => 'إرسال للقائد والقاعة';

  @override
  String parLastWord(String situation) {
    return 'آخر ردّ خبر: $situation';
  }

  @override
  String parExitTitle(int out, int all) {
    return 'العدّ عند الخروج: $out من $all';
  }

  @override
  String get parExitHint =>
      'أشّر على كل عون خرج: لا يتوقّف العدّاد إلا بخروج الجميع.';

  @override
  String get parExitSend => 'خرج الجميع';

  @override
  String get parHeadcountIncomplete => 'ما زال عون في الداخل';

  @override
  String get parNote => 'يُحفظ نداء الحضور مع التدخّل عند انتهائه.';

  @override
  String get parFailed => 'لم يُرسل: تحقّق من الشبكة وأعد المحاولة';

  @override
  String get staffRepositionTitle => 'أمر تمركز';

  @override
  String staffRepositionReinforce(String from, String to) {
    return 'في تعزيز: من $from إلى $to';
  }

  @override
  String staffRepositionReturn(String from, String to) {
    return 'عودة إلى الوحدة: من $from إلى $to';
  }

  @override
  String staffRepositionBy(String name, String time) {
    return 'من $name على الساعة $time';
  }

  @override
  String get staffRepositionSeen => 'اطّلعت';

  @override
  String get staffRepositionDeparted => 'انطلقنا';

  @override
  String get staffRepositionArrived => 'وصلنا';

  @override
  String staffRepositionStepDone(String step, String time) {
    return '$step على الساعة $time';
  }

  @override
  String get staffRepositionClosed => 'أُلغي الأمر';

  @override
  String get staffRepositionLeaderOnly => 'رئيس الفريق يؤكد الخطوات.';

  @override
  String get ewTitle => 'كاميرات الإنذار المبكر';

  @override
  String get ewOpenSub =>
      'كاميرا حرارية تنبّهك ثم الحماية المدنية: التجربة والتفعيل';

  @override
  String get ewIntro =>
      'الكاميرا الحرارية تكشف الدخان والحرارة والنار. تنبّه مسؤول السلامة، ثم صاحب المؤسسة، ثم تُبلَّغ الحماية المدنية آليا إن لم يُجب أحد. أول كاميرا مجانية لفترة تجريبية، وبعدها يلزم طلب كتابي ورمز تفعيل.';

  @override
  String get ewAdd => 'إضافة كاميرا';

  @override
  String get ewSerial => 'الرقم التسلسلي (على لوحة الجهاز)';

  @override
  String get ewLabel => 'اسم الكاميرا (مثلا: المخزن)';

  @override
  String get ewAdded => 'أُضيفت الكاميرا';

  @override
  String get ewBridgeOnce =>
      'هذا ملف إعداد الجسر، يظهر مرة واحدة. أرسله إلى التقني: يكمل عنوان الكاميرا المحلي وكلمة سرها، ثم يضعه في C:\\ProgramData\\ehimaya-bridge\\bridge.json على حاسوب ويندوز (أو /etc/ehimaya-bridge/bridge.json على لينكس). إن كان الجسر يعمل من قبل، يضيف مدخل هذه الكاميرا فقط إلى قائمة cameras ثم يعيد تشغيل الخدمة.';

  @override
  String get ewCopy => 'نسخ';

  @override
  String get ewCopied => 'نُسخ';

  @override
  String get ewRedeem => 'إدخال رمز تفعيل';

  @override
  String get ewCodeField => 'الرمز الوارد على البريد الإلكتروني';

  @override
  String get ewRequest => 'طلب كتابي للتفعيل';

  @override
  String get ewRequestHelp =>
      'أدخل مرجع المكتوب الرسمي وتاريخه، ثم سطرا لكل مجموعة أجهزة: أرقامها التسلسلية ومدة تفعيلها. بعد الموافقة والخلاص يصل رمز لكل سطر إلى بريد المؤسسة.';

  @override
  String get ewReference => 'مرجع المكتوب';

  @override
  String get ewLetterDate => 'تاريخ المكتوب';

  @override
  String get ewLineSerials => 'الأرقام التسلسلية';

  @override
  String get ewLineSerialsHint => 'افصل بينها بفاصلة أو مسافة';

  @override
  String get ewMonths => 'مدة التفعيل (أشهر)';

  @override
  String get ewAddLine => 'سطر آخر بمدة مختلفة';

  @override
  String get ewSend => 'إرسال الطلب';

  @override
  String get ewRequestSent => 'أُرسل الطلب. يصلك إشعار عند القرار.';

  @override
  String get ewWithdraw => 'سحب';

  @override
  String get ewCameras => 'الكاميرات';

  @override
  String get ewNoCamera => 'لا توجد كاميرا بعد.';

  @override
  String get ewLicenses => 'رموز التفعيل';

  @override
  String get ewRequests => 'الطلبات الكتابية';

  @override
  String get ewTrialOver =>
      'انتهت الفترة التجريبية. قدّم طلبا كتابيا لتفعيل الكاميرات.';

  @override
  String get ewStateActive => 'مفعّلة';

  @override
  String get ewStateTrial => 'تجريبية';

  @override
  String get ewStateInactive => 'غير مفعّل';

  @override
  String get ewStateCp => 'جهاز الحماية المدنية';

  @override
  String get ewInactiveNote => 'تحفظ ما تراه ولا تنبّه أحدا';

  @override
  String get ewNeverConnected => 'الجسر لم يتصل بعد';

  @override
  String get ewLicenseActive => 'سارٍ';

  @override
  String get ewLicenseIssued => 'في انتظار الإدخال';

  @override
  String get ewLicenseRevoked => 'مسحوب';

  @override
  String get ewLicenseLapsed => 'انتهت صلاحية الرمز';

  @override
  String get ewLicenseEnded => 'منتهٍ';

  @override
  String get ewRequestPending => 'قيد الدراسة';

  @override
  String get ewRequestApproved => 'مقبول';

  @override
  String get ewRequestRejected => 'مرفوض';

  @override
  String get ewRequestWithdrawn => 'مسحوب';

  @override
  String get errorCameraNotLicensed =>
      'هذه الكاميرا غير مشمولة بتفعيل سارٍ. قدّم طلبا كتابيا أو أدخل رمزا.';

  @override
  String get errorSerialInUse => 'هذا الرقم التسلسلي مسجّل في مؤسسة أخرى.';

  @override
  String get errorCodeNotFound => 'الرمز غير صحيح.';

  @override
  String get errorCodeUsed => 'استُعمل هذا الرمز من قبل.';

  @override
  String get errorDuplicateSerial => 'رقم تسلسلي مكرر في الطلب.';

  @override
  String get errorLetterInFuture => 'تاريخ المكتوب في المستقبل.';

  @override
  String ewTrialAvailable(int months) {
    return 'بعد دفع ثمن الجسر، تعمل أول كاميرا تُضاف مجانا لمدة $months أشهر.';
  }

  @override
  String ewTrialRunning(int days, String date) {
    return 'الفترة التجريبية: بقي $days يوم (إلى $date).';
  }

  @override
  String ewUntil(String date) {
    return 'مفعّلة إلى $date';
  }

  @override
  String ewLastSeen(String date) {
    return 'آخر اتصال $date';
  }

  @override
  String ewCodeUntil(String date) {
    return 'أدخله قبل $date';
  }

  @override
  String ewLine(int devices, int months) {
    return '$devices جهاز لمدة $months شهر';
  }

  @override
  String ewRedeemed(int devices, int months) {
    return 'فُعّل $devices جهاز لمدة $months شهر.';
  }

  @override
  String ewLetter(String reference, String date) {
    return 'المكتوب $reference بتاريخ $date';
  }

  @override
  String get prealertReportedTitle => 'أُبلغت الحماية المدنية';

  @override
  String get prealertReportedBody =>
      'لم يُجب أحد في الأجل: أُبلغت الحماية المدنية آليا بإنذار الكاميرا. تابع النتيجة في التطبيق.';

  @override
  String get ewPushTitle => 'كاميرات الإنذار المبكر';

  @override
  String get ewPushBody =>
      'تحديث حول تفعيل كاميرات مؤسستك. افتح التطبيق للتفاصيل.';

  @override
  String get ewOrder => 'طلب إلكتروني ودفع';

  @override
  String get ewOrderHelp =>
      'اختر عدد الأجهزة ومدة كل سطر. الأرقام التسلسلية اختيارية: الجهاز الذي لا يُذكر يأخذ أي مكان شاغر. بعد الدفع تصل رموز التفعيل إلى بريد المؤسسة.';

  @override
  String get ewPriceList => 'الأسعار';

  @override
  String ewPriceTier(int devices, String price) {
    String _temp0 = intl.Intl.pluralLogic(
      devices,
      locale: localeName,
      other: '$devices أجهزة لسنة: $price',
      two: 'جهازان لسنة: $price',
      one: 'جهاز واحد لسنة: $price',
    );
    return '$_temp0';
  }

  @override
  String ewPriceExtra(String price) {
    return 'كل جهاز إضافي لسنة: $price';
  }

  @override
  String get ewPriceProRata => 'المدة الأقصر من سنة تُدفع بالتناسب.';

  @override
  String get ewTrialOnce =>
      'التجربة المجانية مرة واحدة لكل مؤسسة ولكل جهاز: لا تتجدد بحذف التطبيق ولا بحساب جديد.';

  @override
  String get ewDevices => 'عدد الأجهزة';

  @override
  String get ewSerialsOptional => 'الأرقام التسلسلية (اختياري)';

  @override
  String ewTotal(String amount) {
    return 'المجموع: $amount';
  }

  @override
  String ewPay(String amount) {
    return 'ادفع $amount';
  }

  @override
  String get ewPayOpened =>
      'فُتحت صفحة الدفع. عند عودتك تتحدّث الحالة، وتصل الرموز بالبريد بعد تأكيد الدفع.';

  @override
  String get ewPayCannotOpen => 'تعذّر فتح صفحة الدفع. أعد المحاولة من الطلب.';

  @override
  String ewOnlineRequest(String amount) {
    return 'استمارة إلكترونية · $amount';
  }

  @override
  String get ewRequestAwaitingPayment => 'في انتظار الدفع';

  @override
  String get ewRequestCancelled => 'ملغى';

  @override
  String get ewPaymentFailed => 'لم يتمّ الدفع: أعد المحاولة.';

  @override
  String get ewPayAgain => 'الدفع';

  @override
  String get ewCancel => 'إلغاء الطلب';

  @override
  String get ewTnd => 'د.ت';

  @override
  String get errorCameraTrialUsed =>
      'هذا الجهاز استُعمل في تجربة من قبل. أرسل طلبا أو أدخل رمزا.';

  @override
  String get errorCountBelowSerials =>
      'عدد الأجهزة أقل من الأرقام التسلسلية المذكورة.';

  @override
  String get errorOnlinePaymentOff =>
      'الدفع الإلكتروني غير متاح: أرسل طلبا كتابيا.';

  @override
  String get errorOrgWithoutEmail =>
      'أضف بريدا إلكترونيا للمؤسسة لتصلها الرموز.';

  @override
  String get errorPaymentProviderRefused =>
      'رفضت بوابة الدفع الطلب. أعد المحاولة لاحقا.';

  @override
  String ewTrialNeedsBridge(String price, int months) {
    return 'اقتنِ الجسر أولا ($price، مرة واحدة): بعد دفعه تعمل أول كاميرا حرارية مجانا لمدة $months أشهر.';
  }

  @override
  String ewBridgeLine(String price) {
    return 'الجسر (مرة واحدة، مع أول اقتناء): $price';
  }

  @override
  String ewBridgeFree(int months) {
    return 'بعد دفع ثمن الجسر تعمل أول كاميرا حرارية للمؤسسة مجانا لمدة $months أشهر، ثم تُطبّق قائمة الأسعار.';
  }

  @override
  String ewAcceptTerms(int months) {
    return 'اطّلعت على شروط الاقتناء وأوافق عليها: الجسر يُدفع مرة واحدة مع أول اقتناء، وأول كاميرا حرارية مجانية لمدة $months أشهر بعد دفعه، ثم تُطبّق قائمة الأسعار. وأعلم أن الجسر والكاميرات داخل مؤسستي وتحت مسؤوليتها، وأن انقطاعها يصلني وحدي، وأن الحماية المدنية شريك في الإنذار وليست جهة تأمين.';
  }

  @override
  String get ewRequestBridge => 'يشمل هذا الطلب الجسر (أول اقتناء) ويُدفع معه.';

  @override
  String get ewRemoveLine => 'حذف هذا السطر';

  @override
  String get ewBridgeIncluded => 'يشمل الجسر';

  @override
  String get errorBridgeNotPaid =>
      'لم يُدفع ثمن الجسر بعد: الأشهر المجانية لأول كاميرا تبدأ بعد دفعه.';

  @override
  String get errorTermsNotAccepted => 'وافق أولا على شروط الاقتناء.';

  @override
  String get errorLinesRequired => 'أضف سطرا واحدا على الأقل.';

  @override
  String get ewBridgeSilent =>
      'انقطع اتصال الجسر: الكاميرا لا تُنذر الآن. الجسر داخل مؤسستكم وتحت مسؤوليتها؛ تحققوا من الحاسوب والكهرباء والإنترنت. لا تُعلَم الحماية المدنية بذلك.';

  @override
  String get ewBridgeStopped =>
      'أُوقف الجسر (أُطفئ الحاسوب أو أُوقفت الخدمة): الكاميرا لا تُنذر الآن. الجسر مسؤولية مؤسستكم، ولا تُعلَم الحماية المدنية بذلك.';

  @override
  String get ewBridgeOfflinePill => 'الجسر منقطع';

  @override
  String get staffKitTitle => 'المحتوى والصلاحية';

  @override
  String get staffKitComplete => 'مكتمل';

  @override
  String get staffKitShort => 'نقص';

  @override
  String get staffKitEssentialShort => 'نقص أساسي';

  @override
  String get staffKitItemOk => 'سليم';

  @override
  String get staffKitItemExpiring => 'صلاحية قريبة';

  @override
  String get staffKitItemShort => 'تحت الحد الأدنى';

  @override
  String get staffKitCheckAsk => 'هل يطابق محتوى المركبة ما هو مسجل؟';

  @override
  String get staffKitAsShown => 'مطابق';

  @override
  String get staffKitDifferent => 'مختلف';

  @override
  String get staffKitNote => 'ما الذي وجدته؟';

  @override
  String get staffKitChecked => 'أُكّد المحتوى عند بدء المناوبة';

  @override
  String get staffKitCheckedDifferent => 'أُبلغ عن اختلاف في المحتوى';

  @override
  String get staffKitFailed => 'لم يُحفظ: تحقّق من الشبكة وأعد المحاولة';

  @override
  String get staffKitNoStandard => 'لا عدّة نموذجية لنوع هذه المركبة.';

  @override
  String get staffKitCorrect => 'تصحيح';

  @override
  String get staffKitRemove => 'حذف';

  @override
  String get staffKitReason => 'السبب (5 أحرف على الأقل)';

  @override
  String get staffKitQty => 'الكمية';

  @override
  String get staffKitAdd => 'تسجيل دفعة';

  @override
  String get staffKitBatch => 'رقم الدفعة';

  @override
  String get staffKitExpires => 'تاريخ انتهاء الصلاحية';

  @override
  String get staffKitSave => 'حفظ';

  @override
  String get staffKitCancel => 'إلغاء';

  @override
  String get staffKitExpired => 'منتهية';

  @override
  String staffKitInDays(int n) {
    return 'بعد $n يوما';
  }

  @override
  String staffKitHave(int qty, int min, int full, String unit) {
    return '$qty $unit على المتن · الحد الأدنى $min · الكاملة $full';
  }

  @override
  String get staffKitUsedTitle => 'مستهلكات أخرى من محتوى المركبة';

  @override
  String get staffOdoTitle => 'عداد الوسيلة';

  @override
  String get staffOdoStart => 'العداد قبل التدخل (كم)';

  @override
  String get staffOdoEnd => 'العداد بعد التدخل (كم)';

  @override
  String get staffOdoMissing => 'تُحسب المسافة المقطوعة عند إدخال العدادين';

  @override
  String get staffOdoOrder => 'العداد بعد التدخل أقل من العداد قبله';

  @override
  String staffOdoDistance(int n) {
    return 'المسافة المقطوعة: $n كم';
  }

  @override
  String get staffHoursTitle => 'عدّاد ساعات المحرك أو المضخة';

  @override
  String get staffHoursStart => 'العدّاد قبل التدخل (ساعة)';

  @override
  String get staffHoursEnd => 'العدّاد بعد التدخل (ساعة)';

  @override
  String get staffHoursMissing => 'تُحسب ساعات التشغيل عند إدخال العدّادين';

  @override
  String get staffHoursOrder => 'العدّاد بعد التدخل أقل من العدّاد قبله';

  @override
  String staffHoursWorked(String n) {
    return 'ساعات التشغيل: $n ساعة';
  }

  @override
  String get staffRosterTitle => 'مناوباتي';

  @override
  String get staffRosterSub => 'التبادل والشواغر وتأكيد الحضور';

  @override
  String get staffRosterNotInRegister =>
      'حسابك غير مربوط بسجل الأعوان؛ اتصل بالقاعة.';

  @override
  String get staffRosterDuties => 'مناوباتي القادمة';

  @override
  String get staffRosterNoDuty => 'لا مناوبات قادمة.';

  @override
  String get staffRosterAsk => 'طلب تبادل';

  @override
  String get staffRosterIncoming => 'طلبات موجهة إليك';

  @override
  String get staffRosterMine => 'طلباتي';

  @override
  String get staffRosterOpen => 'مناوبات شاغرة';

  @override
  String get staffRosterNoOpen => 'لا مناوبات شاغرة.';

  @override
  String get staffRosterAccept => 'قبول';

  @override
  String get staffRosterDecline => 'اعتذار';

  @override
  String get staffRosterCancel => 'إلغاء الطلب';

  @override
  String get staffRosterSignup => 'التسجيل';

  @override
  String get staffRosterWithdraw => 'سحب التسجيل';

  @override
  String get staffRosterSigned => 'مسجّل';

  @override
  String get staffRosterAnyAgent => 'أي عون مستوفٍ للشروط';

  @override
  String get staffRosterPickAgent => 'من يأخذ المناوبة؟';

  @override
  String get staffRosterReason => 'السبب (اختياري)';

  @override
  String get staffRosterSend => 'إرسال الطلب';

  @override
  String get staffRosterFailed => 'تعذّر الإرسال. أعد المحاولة.';

  @override
  String get staffRosterRule => 'لا يتغيّر الجدول إلا باعتماد رئيس القاعة.';

  @override
  String staffRosterFrom(String name) {
    return 'من $name';
  }

  @override
  String staffRosterTo(String name) {
    return 'إلى $name';
  }

  @override
  String get staffRosterStAsked => 'بانتظار العون';

  @override
  String get staffRosterStAccepted => 'بانتظار الاعتماد';

  @override
  String get staffRosterStApproved => 'معتمد';

  @override
  String get staffRosterStRefused => 'مرفوض';

  @override
  String get staffRosterStDeclined => 'اعتذر العون';

  @override
  String get staffRosterStCancelled => 'أُلغي';

  @override
  String get staffRosterStExpired => 'انتهى أجله';

  @override
  String get staffRosterStOpen => 'مفتوحة';

  @override
  String get staffRosterStFilled => 'شُغلت';

  @override
  String get staffRosterStWithdrawn => 'سُحبت';

  @override
  String get staffRosterWhySpeciality => 'ليس له الاختصاص';

  @override
  String get staffRosterWhyCertificate => 'شهادة منتهية';

  @override
  String get staffRosterWhySameTime => 'مناوبة في الوقت نفسه';

  @override
  String get staffRosterWhyRest => 'راحة غير كافية';

  @override
  String get staffRosterWhyLeave => 'في إجازة';

  @override
  String get staffRosterWhyVolunteers => 'التطوع غير مفتوح';

  @override
  String get staffRosterWhyUnavailable => 'غير متاح';

  @override
  String get staffRosterWhyNotice => 'الأجل قصير';

  @override
  String get staffRosterWhyStarted => 'بدأت المناوبة';

  @override
  String get staffRosterWhyCap => 'بلغت حد الشهر';

  @override
  String get staffRosterWhyLive => 'طلب جار';

  @override
  String get staffPostLeader => 'قائد الفريق';

  @override
  String get staffPostDriver => 'السائق';

  @override
  String get staffPostMedic => 'مسعف';

  @override
  String get staffPostFirefighter => 'رجل إطفاء';

  @override
  String get staffPostDiver => 'غطّاس';

  @override
  String get staffPostOperator => 'مشغّل';

  @override
  String get staffPostOther => 'مهمة أخرى';

  @override
  String get staffCheckinTitle => 'تأكيد الحضور';

  @override
  String get staffCheckinAsk => 'بدأت مناوبتك: أكّد أنك في المركز.';

  @override
  String get staffCheckinCode => 'رمز المركز (على الملصق)';

  @override
  String get staffCheckinByCode => 'حاضر بالرمز';

  @override
  String get staffCheckinByPlace => 'حاضر بموقعي';

  @override
  String get staffCheckinPrivacy =>
      'يُقرأ موقعك مرة واحدة عند الضغط فقط، للتحقق أنك في المركز، ثم تُحفظ المسافة وحدها. لا تتبّع.';

  @override
  String get staffCheckinWrongCode => 'الرمز غير صحيح.';

  @override
  String get staffCheckinTooFar => 'أنت بعيد عن المركز.';

  @override
  String get staffCheckinNoPlace => 'الموقع غير متاح: استعمل الرمز.';

  @override
  String get staffCheckinPresent => 'حاضر';

  @override
  String get staffCheckinLateIn => 'حاضر متأخرا';

  @override
  String get staffCheckinPending => 'لم يؤكَّد';

  @override
  String get staffCheckinLate => 'متأخر';

  @override
  String get staffCheckinAbsent => 'غائب';

  @override
  String get staffCheckinUpcoming => 'لم تبدأ';

  @override
  String get staffCrewTitle => 'طاقم المناوبة';

  @override
  String get staffCrewConfirm => 'تأكيد حضوره';

  @override
  String get staffCrewMarkAbsent => 'غائب';

  @override
  String get staffCrewNoDuty => 'لا مناوبة جارية.';

  @override
  String get bldTitle => 'تقييم أضرار المباني';

  @override
  String bldCardLine(String axis, int count, int waiting) {
    return 'المحور $axis · $count بطاقة، $waiting في الانتظار';
  }

  @override
  String bldIntro(String axis) {
    return 'هذا التدخل ملحق بمحور الكارثة $axis: بطاقة لكل مبنى يُفحص. اللون أخضر صالح، أصفر استعمال محدود، أحمر ممنوع الدخول. تُحفظ البطاقة في الهاتف وتُرسل عند عودة الشبكة.';
  }

  @override
  String get bldNew => 'بطاقة مبنى جديدة';

  @override
  String bldAgain(String no) {
    return 'إعادة تقييم $no';
  }

  @override
  String get bldNearby => 'مبان قُيّمت قربك';

  @override
  String bldNearbyLine(String colour, int metres) {
    return '$colour · على بعد $metres م';
  }

  @override
  String bldMine(int count) {
    return 'بطاقاتي ($count)';
  }

  @override
  String get bldWaiting => 'في انتظار الشبكة';

  @override
  String get bldNone => 'لا بطاقة بعد.';

  @override
  String get bldPlace => 'موقع المبنى';

  @override
  String get bldPinHint => 'الموقع غير دقيق: حرّك الخريطة لتضع المبنى بيدك.';

  @override
  String get bldAddress => 'العنوان أو الوصف';

  @override
  String get bldSector => 'الحي';

  @override
  String get bldUse => 'الاستعمال';

  @override
  String get bldUseHome => 'سكن';

  @override
  String get bldUseSchool => 'مدرسة';

  @override
  String get bldUseHealth => 'مؤسسة صحية';

  @override
  String get bldUsePublic => 'مبنى عمومي';

  @override
  String get bldUseShop => 'محل تجاري';

  @override
  String get bldUseWorship => 'معلم ديني';

  @override
  String get bldUseIndustry => 'منشأة صناعية';

  @override
  String get bldUseFarm => 'مستغلة فلاحية';

  @override
  String get bldUseOther => 'آخر';

  @override
  String get bldStoreys => 'الطوابق';

  @override
  String get bldDwellings => 'المساكن';

  @override
  String get bldSeen => 'ما رأيناه';

  @override
  String get bldNote => 'ملاحظة (اكتب أو أملِ)';

  @override
  String get bldRead => 'حوّل الملاحظة إلى معايير';

  @override
  String get bldReadDone => 'أُضيفت المعايير المذكورة: راجعها قبل الحفظ.';

  @override
  String get bldReadOffline => 'القراءة تحتاج الشبكة: اختر المعايير بيدك.';

  @override
  String get bldColour => 'اللون';

  @override
  String bldSuggested(String colour) {
    return 'تقترح الشبكة: $colour';
  }

  @override
  String get bldRed => 'أحمر';

  @override
  String get bldYellow => 'أصفر';

  @override
  String get bldGreen => 'أخضر';

  @override
  String get bldReason => 'لماذا لون أخفّ من الشبكة؟';

  @override
  String get bldRestriction => 'القيد (مثلا: الطابق الأرضي فقط)';

  @override
  String get bldHabitable => 'يمكن المبيت فيه الليلة';

  @override
  String get bldTrapped => 'أشخاص عالقون أو مفقودون';

  @override
  String bldPhotos(int count) {
    return 'الصور ($count)';
  }

  @override
  String get bldPhoto => 'التقط صورة';

  @override
  String bldSave(String colour) {
    return 'حفظ البطاقة ($colour)';
  }

  @override
  String get bldSaved => 'حُفظت البطاقة: تُرسل مع مهام التدخل.';

  @override
  String get bldErrNotInAxis => 'هذا التدخل لم يعد ملحقا بمحور كارثة.';

  @override
  String get bldErrReason => 'اكتب سبب اللون الأخفّ.';

  @override
  String get bldErrPhoto => 'صورة واحدة على الأقل للأصفر والأحمر.';

  @override
  String get bldErrPin => 'ضع المبنى على الخريطة.';

  @override
  String get bldErrRestriction => 'اكتب القيد للأصفر.';

  @override
  String get bldErrAddress => 'اكتب العنوان أو وصفا للمبنى.';

  @override
  String get bldErrBuilding => 'هذا المبنى غير موجود في المحور.';

  @override
  String get bldErrFailed => 'تعذّر حفظ البطاقة.';

  @override
  String get staffSurveyTitle => 'مسح ميداني';

  @override
  String staffSurveyLayers(int n) {
    return '$n طبقة مكلف بها';
  }

  @override
  String get staffSurveyIntro =>
      'قف في المكان، اضغط «أضف موقعي»، املأ البطاقة ثم أكد. يدمج الخادم التسجيلات ويحسم مدير النظام.';

  @override
  String staffSurveyWaiting(int n) {
    return '$n تسجيل في انتظار الإرسال';
  }

  @override
  String get staffSurveyNone => 'لا طبقة مسح مكلف بها.';

  @override
  String staffSurveyMine(int n) {
    return 'تسجيلاتي: $n';
  }

  @override
  String staffSurveyVia(String via) {
    return 'عن طريق: $via';
  }

  @override
  String staffSurveyConfirmTitle(String one) {
    return 'تأكيد تسجيل $one';
  }

  @override
  String staffSurveyAccuracy(int m) {
    return 'الدقة: $m م';
  }

  @override
  String get staffSurveyCancel => 'إلغاء';

  @override
  String get staffSurveyConfirm => 'تأكيد';

  @override
  String get staffSurveyDelete => 'حذف';

  @override
  String get staffSurveyDeleteAsk => 'حذف هذا التسجيل من الهاتف؟';

  @override
  String get staffSurveyWithdrawAsk => 'سحب هذا التسجيل من الخادم؟';

  @override
  String get staffSurveyRetry => 'تعذر الاتصال، أعد المحاولة.';

  @override
  String get staffSurveyHere => 'موقعي الآن';

  @override
  String get staffSurveyNoLocation => 'الموقع غير متاح: فعل تحديد الموقع.';

  @override
  String get staffSurveyLocating => 'جار تحديد الموقع…';

  @override
  String get staffSurveyAddHere => 'أضف موقعي';

  @override
  String get staffSurveyMineTitle => 'تسجيلاتي';

  @override
  String get staffSurveyNoCapture => 'لا تسجيل بعد.';

  @override
  String get staffSurveyApprovedTitle => 'مُقرّة ومحيّنة';

  @override
  String get staffSurveyApprovedHere =>
      'هذه النقطة مُقرّة ومحيّنة، لا حاجة لإعادة مسحها.';

  @override
  String get staffSurveyPending => 'في الهاتف';

  @override
  String get staffSurveyReceived => 'وصل الخادم';

  @override
  String get staffSurveyWeak => 'دقة ضعيفة';

  @override
  String get staffSurveyWithdrawn => 'مسحوب';

  @override
  String get staffSurveyRefused => 'غير مكلف بهذه الطبقة';

  @override
  String get staffSurveyClosed => 'الحملة مغلقة';

  @override
  String get staffSurveyYes => 'نعم';

  @override
  String get staffSurveyNo => 'لا';

  @override
  String get staffSurveyPhotoLater => 'تضاف الصورة من لوحة القيادة.';

  @override
  String get staffSurveyNext => 'التالي';

  @override
  String get unitLogTitle => 'سجل نشاط الوحدة';

  @override
  String get unitLogDraft => 'يمتلئ آليا أثناء المهمة';

  @override
  String get unitLogReview => 'راجعه ثم أكّده ووقّعه';

  @override
  String unitLogConfirmedAt(String time) {
    return 'أُكّد ووُقّع على الساعة $time';
  }

  @override
  String get unitLogStateDraft => 'مسودة آلية';

  @override
  String get unitLogStateReview => 'بانتظارك';

  @override
  String get unitLogStateConfirmed => 'مؤكدة وموقّعة';

  @override
  String get unitLogLeader => 'قائد الوحدة';

  @override
  String get unitLogPeople => 'الأعوان';

  @override
  String get unitLogVehicles => 'الآليات والتجهيزات';

  @override
  String get unitLogLines => 'سجل النشاط';

  @override
  String get unitLogAddenda => 'ملاحق بعد التوقيع';

  @override
  String get unitLogAdd => 'أضف سطرا';

  @override
  String get unitLogAddendum => 'أضف ملحقا';

  @override
  String get unitLogCorrect => 'صحّح هذا السطر';

  @override
  String get unitLogCorrection => 'تصحيح';

  @override
  String get unitLogTime => 'الساعة';

  @override
  String get unitLogKind => 'ما الذي حدث';

  @override
  String get unitLogAbout => 'يخصّ من أو ماذا';

  @override
  String get unitLogText => 'بالكلمات';

  @override
  String get unitLogTextRequired => 'اكتبه بالكلمات';

  @override
  String get unitLogSend => 'احفظ السطر';

  @override
  String get unitLogConfirm => 'أؤكد وأوقّع';

  @override
  String get unitLogStatement => 'أؤكد أن هذه الورقة صحيحة وكاملة.';

  @override
  String get unitLogPrint => 'الورقة بصيغة PDF';

  @override
  String get unitLogFailed => 'لم يُحفظ، أعد المحاولة';

  @override
  String get unitLogOutOfPeriod => 'هذه الساعة خارج فترة المهمة';

  @override
  String get unitLogMissionOpen => 'تؤكدها بعد إخلاء سبيل الآلية.';

  @override
  String get unitLogConfirmedNote =>
      'الورقة مؤكدة: السطور الجديدة ملاحق مؤرّخة.';

  @override
  String unitLogDigest(String digest) {
    return 'البصمة $digest';
  }

  @override
  String get unitLogSourceVehicle => 'حالة الآلية';

  @override
  String get unitLogSourceMission => 'سجل المهمة';

  @override
  String get unitLogSourceSitrep => 'تقرير الوضع';

  @override
  String get unitLogSourcePar => 'نداء الحضور';

  @override
  String get unitLogSourceLeader => 'أضافه القائد';

  @override
  String get unitLogKindWaterFuel => 'تزوّد بالماء أو الوقود';

  @override
  String get unitLogKindCrewChange => 'تبديل أو تعويض عون';

  @override
  String get unitLogKindInjury => 'إصابة عون';

  @override
  String get unitLogKindEquipment => 'عطب أو تجهيز تالف';

  @override
  String get unitLogKindCoordination => 'تنسيق مع جهة أخرى';

  @override
  String get unitLogKindRest => 'استراحة الفريق';

  @override
  String get unitLogKindOther => 'أخرى';

  @override
  String get mapZoomIn => 'تكبير';

  @override
  String get mapZoomOut => 'تصغير';

  @override
  String get mapHome => 'العودة إلى منطقة العرض';

  @override
  String get mapToStreet => 'خريطة';

  @override
  String get mapToSatellite => 'ساتيليت';

  @override
  String get mapSatelliteOffline => 'صور الساتيليت تحتاج اتصالا بالإنترنت';

  @override
  String get mapNoInternet => 'دون إنترنت';

  @override
  String get mapPlaceNames => 'أسماء الأماكن';

  @override
  String get securingsTitle => 'التأمينات';

  @override
  String get securingsMine => 'تأميناتي';

  @override
  String get securingPlanned => 'مبرمج';

  @override
  String get securingRunning => 'جارٍ';

  @override
  String get securingMajor => 'تظاهرة كبرى';

  @override
  String get securingResources => 'الموارد والمراكز';

  @override
  String get securingOnPost => 'في المركز';

  @override
  String get securingDocuments => 'الوثائق';

  @override
  String get securingCases => 'الحالات';

  @override
  String get securingNoCase => 'لا حالات بعد';

  @override
  String get securingTimeline => 'سجل القائد';

  @override
  String get securingAddCase => 'سجّل حالة';

  @override
  String get securingAddLine => 'أضف إلى السجل';

  @override
  String get securingLogArrival => 'وصول';

  @override
  String get securingLogAway => 'مغادرة المركز';

  @override
  String get securingLogBack => 'عودة للمركز';

  @override
  String get securingLogAttendance => 'الحضور الفعلي';

  @override
  String get securingLogIncident => 'حادثة';

  @override
  String get securingLogSupport => 'طلب دعم';

  @override
  String get securingLogPar => 'تفقّد الأفراد';

  @override
  String get securingLogNote => 'ملاحظة';

  @override
  String get securingLogAlert => 'إنذار';

  @override
  String get securingLogLevel => 'المستوى';

  @override
  String get securingLogStatus => 'الحالة';

  @override
  String get securingCaseMalaise => 'توعّك';

  @override
  String get securingCaseInjury => 'إصابة';

  @override
  String get securingCaseFall => 'سقوط';

  @override
  String get securingCaseBurn => 'حرق';

  @override
  String get securingCaseCrush => 'تدافع أو انضغاط';

  @override
  String get securingCaseLostChild => 'طفل تائه';

  @override
  String get securingCaseOther => 'حالة أخرى';

  @override
  String get securingCount => 'العدد';

  @override
  String get securingSeverity => 'الخطورة';

  @override
  String get securingPost => 'المركز';

  @override
  String get securingOutcome => 'المآل';

  @override
  String get securingOutcomeTreated => 'عولجت';

  @override
  String get securingOutcomeEvacuated => 'أُجليت';

  @override
  String get securingOutcomeRefused => 'رفض';

  @override
  String get securingConverted => 'تدخّل';

  @override
  String get securingNote => 'التفاصيل';

  @override
  String get securingSend => 'أرسل';

  @override
  String get securingSendNow => 'اضغط للإرسال الآن';

  @override
  String get securingReport => 'تقرير المهمة';

  @override
  String get securingReportDraft => 'مسودة';

  @override
  String get securingReportSigned => 'موقّع، بانتظار القاعة';

  @override
  String get securingReportReturned => 'أعادته القاعة';

  @override
  String get securingReportApproved => 'اعتمدته القاعة';

  @override
  String get securingNarrative => 'سير المهمة';

  @override
  String get securingDifficulties => 'الصعوبات';

  @override
  String get securingRecommendations => 'التوصيات';

  @override
  String get securingPhoto => 'أضف صورة';

  @override
  String get securingSave => 'احفظ المسودة';

  @override
  String get securingSaved => 'حُفظت المسودة';

  @override
  String get securingSign => 'وقّع التقرير';

  @override
  String get securingStatement => 'أشهد أن هذا التقرير صحيح وكامل حسب علمي';

  @override
  String get securingFrozen => 'لا يُعدَّل التقرير بعد توقيعه.';

  @override
  String get securingNarrativeRequired =>
      'اكتب عشرة أحرف على الأقل في سير المهمة';

  @override
  String get securingGone => 'أُغلق هذا التأمين';

  @override
  String get securingFailed => 'تعذّر الإرسال، أعد المحاولة';

  @override
  String securingWaiting(int n) {
    return '$n بانتظار الشبكة';
  }

  @override
  String securingPhotos(int n) {
    return '$n صور';
  }

  @override
  String securingReturnedNote(String note) {
    return 'أعادته القاعة: $note';
  }

  @override
  String get staffTrainingTitle => 'تكويني';

  @override
  String get staffTrainingSub => 'الدروس والاختبارات دون اتصال';

  @override
  String staffTrainingOpen(int count) {
    return '$count درس في انتظارك';
  }

  @override
  String get staffTrainingOfflineCopy => 'نسخة محفوظة على الهاتف';

  @override
  String staffTrainingWaiting(int count) {
    return '$count محاولة في انتظار الشبكة';
  }

  @override
  String get staffTrainingAssigned => 'دروسي المسندة';

  @override
  String get staffTrainingNoAssigned => 'لا دروس مسندة حاليًا.';

  @override
  String get staffTrainingCertificates => 'شهاداتي';

  @override
  String staffTrainingLevel(int level) {
    return 'المستوى $level';
  }

  @override
  String staffTrainingCertUntil(String date) {
    return 'صالحة إلى $date';
  }

  @override
  String get staffTrainingLibrary => 'المكتبة بالمحاور';

  @override
  String staffTrainingMinutes(int minutes) {
    return '$minutes دقيقة';
  }

  @override
  String staffTrainingDue(String date) {
    return 'الأجل $date';
  }

  @override
  String staffTrainingBest(int pct) {
    return 'أفضل نتيجة $pct%';
  }

  @override
  String get staffTrainingMedia => 'الفيديو والوثائق';

  @override
  String get staffTrainingVideo => 'فيديو (يتطلب الشبكة)';

  @override
  String get staffTrainingPdf => 'وثيقة PDF (تتطلب الشبكة)';

  @override
  String staffTrainingStartQuiz(int pct) {
    return 'بدء الاختبار (النجاح $pct%)';
  }

  @override
  String get staffTrainingQuizPaused =>
      'الاختبار موقوف مؤقتًا: بعض أسئلته قيد التحيين. الدرس متاح للقراءة.';

  @override
  String get staffTrainingQuiz => 'الاختبار';

  @override
  String staffTrainingQuestion(int n, int total) {
    return 'السؤال $n من $total';
  }

  @override
  String get staffTrainingSubmit => 'تأكيد الإجابات';

  @override
  String staffTrainingPassed(int pct) {
    return 'نجحت: $pct%';
  }

  @override
  String staffTrainingFailed(int pct, int pass) {
    return '$pct%، والنجاح من $pass%. راجع الفقرات وأعد المحاولة.';
  }

  @override
  String staffTrainingWhy(String text) {
    return 'الشرح: $text';
  }

  @override
  String get fieldMapTitle => 'خريطة التدخل الميدانية';

  @override
  String get fieldMapHint =>
      'الرموز التي يرسمها قائد الميدان والقاعة على هذا التدخل.';

  @override
  String fieldMapCount(int count) {
    return '$count عنصرًا على الخريطة';
  }

  @override
  String get fieldMapAlert =>
      'أنت داخل منطقة ساخنة وفريقك غير مسجّل في نداء الحضور.';

  @override
  String fieldMapAlertOther(String team) {
    return '$team داخل منطقة ساخنة دون نداء الحضور.';
  }

  @override
  String get fieldMapAlertAct => 'سجّل دخول فريقي في نداء الحضور';

  @override
  String get fieldMapFrozen => 'أُغلق التدخل فجُمّدت خريطته.';

  @override
  String get fieldMapDraw => 'ارسم رمزًا';

  @override
  String get fieldMapHintPoint => 'المس الخريطة لوضعه.';

  @override
  String get fieldMapHintLine => 'المس نقطتين أو أكثر.';

  @override
  String get fieldMapHintArea => 'المس ثلاث نقاط أو أكثر.';

  @override
  String get fieldMapText => 'نص';

  @override
  String get fieldMapNumber => 'العدد';

  @override
  String get fieldMapSave => 'حفظ على الخريطة';

  @override
  String get fieldMapUndo => 'تراجع عن آخر نقطة';

  @override
  String get fieldMapCancel => 'إلغاء';

  @override
  String get fieldMapWaiting => 'في انتظار الشبكة';

  @override
  String get fieldMapSaved => 'رُسم، ويصل إلى القاعة متى توفّرت الشبكة.';

  @override
  String get fieldMapFailed => 'تعذّر تحديث الخريطة.';

  @override
  String get fieldMapElements => 'عناصر الخريطة';

  @override
  String get fieldMapEmpty => 'لم يُرسم شيء بعد.';

  @override
  String get fieldMapDelete => 'حذف';

  @override
  String get fieldMapByRoom => 'القاعة';

  @override
  String get fieldMapByField => 'الميدان';

  @override
  String get fieldMapLate => 'وصل بعد الإغلاق';

  @override
  String fieldMapWarnings(int count) {
    return '$count عنوانًا خطرًا قريبًا';
  }

  @override
  String get fieldMapInsideZone => 'داخل منطقة مرسومة';

  @override
  String get listSearch => 'بحث';

  @override
  String get listNoMatch => 'لا نتيجة لهذا البحث.';

  @override
  String get bodyAppTitle => 'الجهة الشريكة';

  @override
  String get bodyAppIntro =>
      'تعليمات لجنة الأزمة والسلطات الموجّهة إلى جهتك. سجّل هنا استلامها وتنفيذها.';

  @override
  String get bodyAppInactive =>
      'هذا الحساب غير مفعّل: أوقفه مدير النظام أو عادت الجهة إلى العمل بالهاتف.';

  @override
  String get bodyAppEmpty => 'لا تعليمات موجّهة إلى جهتك.';

  @override
  String get bodyAppDecision => 'قرار';

  @override
  String get bodyAppRecommendation => 'توصية';

  @override
  String get bodyAppIssued => 'صادرة';

  @override
  String get bodyAppReceived => 'تم الاستلام';

  @override
  String get bodyAppInProgress => 'قيد التنفيذ';

  @override
  String get bodyAppDone => 'نُفّذت';

  @override
  String get bodyAppFailed => 'تعذّر التنفيذ';

  @override
  String bodyAppSubUnit(String name) {
    return 'الوحدة الفرعية: $name';
  }

  @override
  String bodyAppRefused(String code) {
    return 'لم يُسجَّل ($code).';
  }

  @override
  String get bodyMembersOpen => 'أعضاء الجهة';

  @override
  String get bodyMembersTitle => 'أعضاء الجهة';

  @override
  String get bodyMembersIntro =>
      'بصفتك مسؤول حسابات جهتك، تقدّم قائمة أعضائها وتحيّنها. يقبل مدير النظام كل حساب أو يرفضه.';

  @override
  String get bodyMembersEmpty => 'لا أعضاء في القائمة.';

  @override
  String get bodyMembersAdd => 'إضافة';

  @override
  String get bodyMembersEdit => 'تحيين';

  @override
  String get bodyMembersArchive => 'أرشفة';

  @override
  String get bodyMembersArchiveReason => 'سبب الأرشفة';

  @override
  String get bodyMembersSave => 'حفظ';

  @override
  String get bodyMembersCancel => 'إلغاء';

  @override
  String get bodyMembersName => 'الاسم واللقب';

  @override
  String get bodyMembersUsername => 'اسم المستعمل';

  @override
  String get bodyMembersPhone => 'الهاتف';

  @override
  String get bodyMembersEmail => 'البريد الإلكتروني';

  @override
  String get bodyMembersJobTitle => 'الصفة';

  @override
  String get bodyMembersSubUnit => 'الوحدة الفرعية';

  @override
  String get bodyMembersManager => 'مسؤول الحسابات';

  @override
  String get bodyMembersPending => 'في انتظار مدير النظام';

  @override
  String get bodyMembersActive => 'مفعّل';

  @override
  String get bodyMembersSuspended => 'موقوف';

  @override
  String get bodyMembersRefused => 'مرفوض أو مسحوب';

  @override
  String get bodyMembersFull => 'بلغت الجهة سقف حساباتها: يرفعه مدير النظام.';

  @override
  String bodyMembersCap(int used, int cap) {
    return 'الحسابات $used من $cap';
  }

  @override
  String bodyMembersRefusedCode(String code) {
    return 'لم يُحفظ ($code).';
  }

  @override
  String get bodySeatsOpen => 'تمثيليتي في لجنة الأزمة';

  @override
  String get bodySeatsTitle => 'التمثيلية في لجنة الأزمة';

  @override
  String get bodySeatsIntro =>
      'تمثيلية جهتك في الأزمة المفتوحة: البلاغات الموجّهة إلى مجالك، وحيثياتك على مجالك وحده.';

  @override
  String get bodySeatsEmpty => 'لا تمثيلية مفتوحة لك.';

  @override
  String get bodySeatsRouted => 'البلاغات الموجّهة إليك';

  @override
  String get bodySeatsNoRouted => 'لم يُوجَّه إليك أي بلاغ بعد.';

  @override
  String get bodySeatsInfo => 'للعلم';

  @override
  String get bodySeatsRequest => 'طلب تدخّل';

  @override
  String get bodySeatsReceive => 'استلمت';

  @override
  String get bodySeatsReceived => 'سُجّل الاستلام';

  @override
  String get bodySeatsUpdates => 'الحيثيات';

  @override
  String get bodySeatsNoUpdates => 'لا حيثيات بعد.';

  @override
  String get bodySeatsPost => 'رفع الحيثيات';

  @override
  String get bodySeatsDone => 'ما أُنجز';

  @override
  String get bodySeatsNeeds => 'الحاجيات';

  @override
  String get bodySeatsDifficulties => 'الصعوبات';

  @override
  String get bodySeatsTally => 'الحصيلة في مجالك';

  @override
  String get bodySeatsMeans => 'الوسائل المنخرطة';

  @override
  String get bodySeatsMeansPersonnel => 'أفراد';

  @override
  String get bodySeatsMeansVehicles => 'عربات';

  @override
  String get bodySeatsMeansAircraft => 'طائرات';

  @override
  String get bodySeatsMeansBoats => 'زوارق';

  @override
  String get bodySeatsMeansMachines => 'آليات';

  @override
  String get bodySeatsShared => 'مشتركة مع بقية الجهات';

  @override
  String get bodySeatsCommittee => 'للجنة فقط';

  @override
  String get bodySeatsSend => 'إرسال';

  @override
  String get bodySeatsEmptyUpdate =>
      'اكتب جزءًا واحدًا على الأقل أو عُدّ وسيلة.';

  @override
  String get bodyMemoryOpen => 'ذاكرة المحاور المغلقة';

  @override
  String get bodyMemoryIntro =>
      'محاور الأزمة التي أغلقها القائد وفتحها لجهتكم بطلبها، للقراءة فقط: ذاكرة وطنية للاستئناس.';

  @override
  String get bodyMemoryEmpty => 'لا محور مغلق مفتوح لجهتكم بعد.';

  @override
  String bodyMemoryFigures(
    int incidents,
    int deceased,
    int injured,
    int rescued,
    int evacuated,
  ) {
    return 'التدخلات $incidents · الوفيات $deceased · الإصابات $injured · المُنقَذون $rescued · المُجلَون $evacuated';
  }

  @override
  String bodyMemoryHours(String hours) {
    return 'المدة $hours ساعة';
  }

  @override
  String get bodyMemoryPartial => 'مغلق جزئيًا';

  @override
  String get bookletsTitle => 'كتيّبات التوعية';

  @override
  String get bookletsIntro =>
      'كتيّبات للطباعة والتوزيع: المشاركة المجتمعية في الوقاية والسلامة، ودليل الميسّر لحصص التحسيس.';

  @override
  String bookletsMeta(int pages, String size) {
    return '$pages صفحة · $size م.ب · PDF';
  }

  @override
  String get bookletsOpenFailed => 'تعذّر فتح الكتيّب.';

  @override
  String get bookletsWord => 'Word';

  @override
  String get partnerAppTitle => 'ء-حماية شريك';

  @override
  String get partnerTabRequests => 'الطلبات';

  @override
  String get partnerTabMap => 'الخريطة';

  @override
  String get partnerTabDirectives => 'التعليمات';

  @override
  String get partnerTabAccount => 'حسابي';

  @override
  String get partnerMapIntro =>
      'البلاغات الموجّهة إلى جهتك فقط. مواقع الأعوان والوسائل لا تظهر إلا عند طلب موجّه إلى جهتك.';

  @override
  String get partnerMapEmpty => 'لا بلاغ موجّه إلى جهتك الآن.';

  @override
  String get partnerOnlyTitle => 'هذا التطبيق للجهات الشريكة';

  @override
  String get partnerOnlyBody =>
      'حسابك ليس حساب عضو في جهة شريكة. استعمل تطبيق ء-حماية التدخل الميداني.';

  @override
  String get partnerNoTabs => 'أخفى مدير النظام كل تبويبات التطبيق عن حسابك.';

  @override
  String get partnerAccountBody => 'الجهة';

  @override
  String get partnerAccountMember => 'العضو';

  @override
  String get bodyRequestsOpen => 'طلبات الجهة';

  @override
  String get bodyRequestsTitle => 'الطلبات';

  @override
  String get bodyRequestsIntro =>
      'البلاغات التي شاركتها القاعة مع جهتك، والطلبات الموجّهة إليها من جهة أخرى، وطلبات جهتك. أجب بخطوات الطلب، والقاعة تتابع كل طلب.';

  @override
  String get bodyRequestsEmpty => 'لا طلب الآن.';

  @override
  String get bodyRequestsAdd => 'طلب جديد';

  @override
  String get bodyRequestIn => 'وارد';

  @override
  String get bodyRequestOut => 'صادر';

  @override
  String get bodyRequestPending => 'لم يُستلم';

  @override
  String get bodyRequestReceived => 'استلمت';

  @override
  String get bodyRequestAccepted => 'قبلت';

  @override
  String get bodyRequestEnRoute => 'في الطريق';

  @override
  String get bodyRequestOnScene => 'على عين المكان';

  @override
  String get bodyRequestDeclined => 'رفضت';

  @override
  String get bodyRequestRoomNew => 'في انتظار القاعة';

  @override
  String get bodyRequestRoomCreated => 'فتحت القاعة بلاغا';

  @override
  String get bodyRequestRoomLinked => 'ألحقته القاعة ببلاغ';

  @override
  String get bodyRequestClosed => 'مغلق';

  @override
  String get bodyRequestTeams => 'فرقنا على البلاغ';

  @override
  String get bodyRequestMessageHint => 'رسالة قصيرة';

  @override
  String get bodyRequestSend => 'إرسال';

  @override
  String get bodyRequestTo => 'إلى';

  @override
  String get bodyRequestToRoom => 'القاعة';

  @override
  String get bodyRequestNature => 'النوع';

  @override
  String get bodyRequestSupport => 'طلب دعم';

  @override
  String get bodyRequestIncident => 'إبلاغ عن حادث';

  @override
  String get bodyRequestTitleField => 'الموضوع';

  @override
  String get bodyRequestDescription => 'التفاصيل';

  @override
  String get bodyRequestAddress => 'العنوان';

  @override
  String get bodyRequestHere => 'إرفاق موقعي الحالي';

  @override
  String get bodyRequestMeansField => 'الوسائل';

  @override
  String get bodyRequestEtaField => 'الوصول بعد (دقائق)';

  @override
  String get bodyRequestReasonField => 'سبب الرفض';

  @override
  String bodyRequestFromTo(String from, String to) {
    return '$from ← $to';
  }

  @override
  String bodyRequestMeans(String means) {
    return 'الوسائل: $means';
  }

  @override
  String bodyRequestEta(String time) {
    return 'الوصول المتوقع: $time';
  }

  @override
  String bodyRequestReason(String reason) {
    return 'السبب: $reason';
  }

  @override
  String get bodySmsTitle => 'رد برسالة قصيرة';

  @override
  String bodySmsOffer(String code, String step) {
    return 'لا يوجد اتصال بالإنترنت. نجهّز جوابك «$step» برمز قصير ($code) في رسالة موقّعة إلى رقم المنظومة، ثم تضغط «إرسال» في تطبيق الرسائل.';
  }

  @override
  String get bodySmsSend => 'أرسل بالـ SMS';

  @override
  String get bodyHandoverOpen => 'تسليم المهمة';

  @override
  String get bodyHandoverWhat => 'ما يُسلَّم';

  @override
  String get bodyHandoverSend => 'سلّم';

  @override
  String get bodyHandoverInjured => 'تسليم المصاب';

  @override
  String get bodyHandoverFire => 'تسليم الحريق';

  @override
  String get bodyHandoverScene => 'تسليم مكان التدخل';

  @override
  String get bodyHandoverOther => 'تسليم المهمة';

  @override
  String bodyHandedTo(String to, String step) {
    return 'سُلّمت إلى $to: $step';
  }
}
