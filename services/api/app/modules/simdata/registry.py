"""Where the [SIM] badge lives in the database, and what may be done with each mark (Yamen 2026-12-01: «سكريبت لإزالة
وسم SIM جزئيا أو كليا خاصة عند إدخال معطيات حقيقية»).

Three kinds of marks carry the amber [SIM] badge on every surface:

* a boolean column ``simulated`` (or ``<something>_simulated``): found in the database by the CLI, so a new table is
  never missed; every such column is classified below, and ``tests/test_sim_badge.py`` fails otherwise;
* a text prefix ``"[SIM] "`` on a few columns (``PREFIX``): the starter library of the continuous training;
* a source column whose value is ``'sim'`` (``SOURCE``): rows the simulators themselves produced.

Two actions take a mark off, never anything else:

* **confirm** (``unmark``): the record was checked by its owner and is kept as real data: the flag goes to false, the
  prefix is removed. Only for the marks in ``CONFIRMABLE`` and ``PREFIX``: invented data (simulated weather, a [SIM]
  archive year, a simulated call) can never become real, it is replaced;
* **remove** (``purge``): the simulated rows are deleted once real data replaces them. Every mark allows it.

The [SIM] marks of an exercise (``drill`` injects, the trial channel of a partner link) stay on purpose: an exercise is
simulated by nature and is never «confirmed». They are not listed here.
"""

# schema.table.column → why the record may be confirmed as real by its owner.
CONFIRMABLE: dict[str, str] = {
    "inv.kit_standard.simulated": "العتاد الأدنى لكل نوع عربة: يُثبَّت حين تعتمده إدارة الصيانة",
    "inv.kit_item.simulated": "قطعة من قائمة العتاد: تُثبَّت حين تعتمدها إدارة الصيانة",
    "sensor.device.simulated": "حساس سُجّل للتجربة: يُثبَّت حين يُركَّب الجهاز الحقيقي في المكان نفسه",
    "reports.camera_tower.simulated": "برج مراقبة: يُثبَّت حين يُركَّب البرج الحقيقي",
    "ops.report_template.simulated": "نموذج التقرير المفصل: يُثبَّت حين يعتمده المكتب",
    "snacr.special_risk.simulated": "خطر خاص لولاية: يُثبَّت حين يراجعه المكتب (تحيينه من اللوحة يثبّته أيضا)",
    "weather.river_point.thresholds_simulated": "عتبات الوادي: تُثبَّت حين تعتمدها مصالح المياه",
}

# schema.table.column → why the data can only be replaced (removed), never confirmed.
GENERATED: dict[str, str] = {
    "geo.layer.simulated": "أماكن تقريبية مخترعة للتجربة: تُعوَّض بطبقة حقيقية مستوردة",
    "coastal.beach.simulated": "معطيات شاطئ مولّدة",
    "coastal.beach_day.simulated": "يوم شاطئ محسوب على طقس بحري محاكى",
    "coastal.alert.simulated": "إنذار ساحلي محسوب على طقس بحري محاكى",
    "coastal.risk_model.simulated": "نموذج خطر الغرق مدرَّب على معطيات محاكاة",
    "decision.command_decision.simulated": "قرار قيادة في تدخل محاكى",
    "forecast.run.simulated": "دورة توقع من محاكي الطقس",
    "weather.grid_point.simulated": "شبكة الطقس من المحاكي",
    "weather.alert_suggestion.simulated": "اقتراح إنذار محسوب على طقس محاكى",
    "weather.fwi_climate.simulated": "مناخ مؤشر الحرائق من المحاكي",
    "weather.fire_readiness.simulated": "جاهزية الحرائق محسوبة على طقس محاكى",
    "weather.rain_month.simulated": "أمطار شهرية من المحاكي",
    "weather.river_forecast.simulated": "تصريف أودية من المحاكي",
    "weather.forecast_issue.simulated": "توقع صادر محفوظ من محاكي الطقس",
    "weather.observed_day.simulated": "يوم مرصود من محاكي الطقس",
    "weather.spi.simulated": "مؤشر الجفاف محسوب على أمطار محاكاة",
    "snacr.dataset.simulated": "سنة أرشيف مولّدة على توزيعات 2022: تُعوَّض بملف المكتب",
    "snacr.plan.simulated": "خطة محسوبة على سنوات محاكاة",
    "snacr.study.simulated": "دراسة تضم سنوات محاكاة",
    "org.prealert.simulated": "إنذار مسبق من بث محاكى",
    "liaison.share.simulated": "مشاركة عبر قناة التجربة",
    "liaison.exchange.simulated": "تبادل عبر قناة التجربة",
    "liaison.inbound.simulated": "وارد عبر قناة التجربة",
    "ai.archive_batch.simulated": "دفعة أرشيف تدريب مولّدة",
}

# schema.table → the text columns that carry the "[SIM] " prefix; the first one decides whether a row is marked.
PREFIX: dict[str, tuple[str, ...]] = {
    "training.lesson": ("title", "summary", "created_by_name"),
}
PREFIX_TEXT = "[SIM] "

# schema.table → (column, value) of the rows the simulators produced: removed only.
SOURCE: dict[str, tuple[str, str]] = {
    "reports.live_stream": ("source", "sim"),
    "telephony.call": ("source", "sim"),
    "org.camera_payment": ("provider", "sim"),
}

# The systems, by schema, as the administrator names them.
SYSTEMS_AR: dict[str, str] = {
    "ai": "الذكاء الاصطناعي والتدريب",
    "coastal": "السلامة الساحلية",
    "decision": "دعم القرار",
    "forecast": "التوقعات",
    "geo": "الطبقات والخرائط",
    "inv": "المخزون والعتاد",
    "liaison": "الربط مع الشركاء",
    "ops": "العمليات",
    "org": "المؤسسات والكاميرات",
    "reports": "البلاغات والبث والأبراج",
    "sensor": "الحساسات",
    "snacr": "الإحصاء وتحليل المخاطر",
    "telephony": "الهاتف",
    "training": "التكوين المستمر",
    "weather": "الطقس والإنذار",
}
