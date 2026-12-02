# التصرف في التفقدات

التفقدات الدورية للوحدات وغرف العمليات: نموذج الحساب، المتفقدون، أوامر المهمة، التقارير المختومة، وما تقرؤه الغرف.

- المفتاح: `inspections` · الإصدار 2.0.0
- يعتمد على: base
- النماذج: `inspections.profile`، `inspections.order_note`، `inspections.policy`، `inspections.inspector`، `inspections.mission`،
  `inspections.mission_site`، `inspections.inspection`، `inspections.answer`، `inspections.recommendation`، `inspections.room_result`،
  وسجل الإصدار الأول `inspections.site` و`inspections.visit` للاطلاع
- مهمة دورية: `tick` كل ساعة (إعلام المتفقد قبل يوم وتذكيره يوم المهمة، إغلاق الحسابات الخارجية المنتهية)
- التفتيش العام هو مدير النظام؛ المتفقد مستخدم يطابق اسم دخوله حساب المتفقد النشط
