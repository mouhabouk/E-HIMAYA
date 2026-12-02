# إدارة الكوارث والتصرف في الأزمات

محور الأزمة وحوادثه ومراكز إيوائه وإجلاؤه وحاجياته، القرارات الموقّعة بآجالها، تقارير الوضع، إغلاق المحور بمحضره، والتمارين.

- المفتاح: `disasters` · الإصدار 2.0.0
- يعتمد على: base، opscentres (حوادث المحور)
- النماذج: `disasters.crisis` (محور أزمة)، `disasters.request` (طلب إعلان محور)، `disasters.axis_incident` (حادث في المحور)،
  `disasters.shelter` (مركز إيواء)، `disasters.evacuation` (إجلاء)، `disasters.need` (حاجة)، `disasters.directive` (قرار)،
  `disasters.sitrep` (تقرير الوضع)، `disasters.drill` (تمرين)، `disasters.inject` (حدث في السيناريو)، `disasters.response` (استجابة)
- مهمة دورية: `tick` كل خمس دقائق (تذكير قبل أجل القرار، القرار المتأخر، تقرير الوضع المتأخر؛ كل واحد مرة)
