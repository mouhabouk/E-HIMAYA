# البلاغات والإنذارات وعمليات النجدة

من النداء إلى الإغلاق: الاستقبال، التكفل، الآجال، التصعيد، الإحالة، بطاقات تلقي النداء، التدخلات.

- المفتاح: `reports` · الإصدار 2.0.0 · يحتاج المنصة 1.1.0 فما فوق
- يعتمد على: base
- النماذج: `reports.report` (بلاغ)، `reports.intervention` (تدخل)، `reports.escalation` (خطوة تصعيد)،
  `reports.call_card` (بطاقة تلقي النداء)، `reports.call_card_answer` (إجاباتها)، `reports.medical` (الملف الطبي المشفر)
- المهمة الدورية: `sla` كل 30 ثانية (البلاغات التي لم يُتكفل بها في أجلها)
- الإعدادات: `sla_bands`، `claim_delay_s`
- مشفّر في القاعدة: نص البلاغ، اسم المبلّغ وهاتفه، الملف الطبي

نُقل من `services/api/app/modules/reports` في المنظومة الحالية (domain، sla، jurisdiction، callcards، sniff).
