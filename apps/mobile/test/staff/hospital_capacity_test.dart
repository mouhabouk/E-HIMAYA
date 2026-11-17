// OS5: the transport screen's hospitals inside an activated crisis axis: the emergency room's status
// and «الأنسب» (rank 1); outside an axis, the plain card as before. The crew decides.
import 'package:ehimaya/staff/staff_models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('a ranked hospital inside an activated axis is «الأنسب»', () {
    final h = Hospital.fromJson({
      'id': 'f-1',
      'name': 'المستشفى الجهوي بطبرقة',
      'distance_m': 26000,
      'simulated': true,
      'in_axis': true,
      'er_status': 'normal',
      'stale': false,
      'rank': 1,
      'er_phone': '78670000',
    });
    expect(h.best, isTrue);
    expect(h.erStatus, 'normal');
    expect(h.erPhone, '78670000');
  });

  test('outside an axis, the card only: no status, no ranking', () {
    final h = Hospital.fromJson({
      'id': 'f-2',
      'name': 'Hôpital La Rabta',
      'distance_m': 2600,
      'simulated': true,
    });
    expect(h.best, isFalse);
    expect(h.inAxis, isFalse);
    expect(h.erStatus, isNull);
    expect(h.rank, isNull);
  });

  test('a closed emergency room is never «الأنسب», whatever its distance', () {
    final h = Hospital.fromJson({
      'id': 'f-3',
      'name': 'المستشفى المحلي بفرنانة',
      'distance_m': 900,
      'in_axis': true,
      'er_status': 'closed',
      'rank': null,
    });
    expect(h.best, isFalse);
  });
}
