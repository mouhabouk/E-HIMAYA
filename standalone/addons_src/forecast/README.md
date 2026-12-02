# التنبؤ بالحرائق والفيضانات والكوارث

قراءات المحطات ومؤشرات خطر الحرائق (FWI)، قواعد الإنذار والتنبيهات المقترحة، درجة التأهب اليومية لكل ولاية، النشرات،
وتقدير انتشار حريق (روثرميل) أو خطر فيضان لحادث.

- المفتاح: `forecast` · الإصدار 2.0.0
- يعتمد على: base، opscentres (حوادث تقديرات الانتشار)
- النماذج: `forecast.station`، `forecast.observation`، `forecast.climate`، `forecast.rule`، `forecast.suggestion`،
  `forecast.readiness`، `forecast.bulletin`، `forecast.run`
- مهمة دورية: `tick` كل ربع ساعة (انتهاء صلاحية التنبيهات المقترحة غير المقرَّرة)
