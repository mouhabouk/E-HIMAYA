import 'package:ehimaya/core/storage/secure_store.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

Map<String, dynamic> _directive(String id, {String kind = 'decision'}) => {
  'id': id,
  'axis_id': 'a-1',
  'axis_number': 'AX-2026-04',
  'number': 3,
  'kind': kind,
  'body': 'Evacuate the district next to the wadi',
  'issued_at': '2026-12-03T08:00:00Z',
  'due_at': null,
  'issued_by_name': 'Crisis committee',
  'overridden_by': null,
  'targets': [
    {'body_id': 'b-1', 'sub_unit': 'Garde maritime', 'status': 'issued'},
  ],
};

void main() {
  testWidgets(
    'phase 3: a partner body signs in, reads its directives and records receipt',
    (tester) async {
      final server = FakeCrewServer()
        ..partnerBody = true
        ..bodyDirectives.add(_directive('d-1'));
      final store = MemorySecureStore();
      await pumpStaffApp(tester, server, store: store);

      await reveal(tester, 'staff-sign-in');
      await tester.tap(find.byKey(const Key('staff-sign-in')));
      await tester.pump(const Duration(milliseconds: 100));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));
      await tester.pumpAndSettle();
      // No crew device for a body's member: its own window, behind a PIN all the same.
      expect(store.values['staff_device_v1'], 'partner-body');
      expect(store.values['staff_roles_v1'], 'partner_body');
      await enterPin(tester, '123456');
      await enterPin(tester, '123456');

      expect(find.text('Garde nationale'), findsOneWidget);
      expect(find.byKey(const Key('body-directive-d-1')), findsOneWidget);
      expect(find.text('Sub-unit: Garde maritime'), findsOneWidget);
      await tester.tap(find.byKey(const Key('body-d-1-received')));
      await tester.pumpAndSettle();
      expect(server.bodyStatuses.single, {
        'id': 'd-1',
        'status': 'received',
        'reason': '',
      });
      expect(find.byKey(const Key('body-d-1-received')), findsNothing);
      expect(find.byKey(const Key('body-d-1-done')), findsOneWidget);
    },
  );

  testWidgets(
    'phase 3: the receipt the administrator hides, a suspended account',
    (tester) async {
      final server = FakeCrewServer()
        ..partnerBody = true
        ..hiddenFeatures = ['partner_body_app.receipt']
        ..bodyDirectives.add(_directive('d-2', kind: 'recommendation'));
      final store = await signedInStore();
      await store.write('staff_roles_v1', 'partner_body');
      await pumpStaffApp(tester, server, store: store);
      await enterPin(tester, '123456');
      await enterPin(tester, '123456');
      expect(find.byKey(const Key('body-directive-d-2')), findsOneWidget);
      expect(find.byKey(const Key('body-d-2-received')), findsNothing);

      server.partnerBodyInactive = true;
      await tester.fling(
        find.byKey(const Key('body-directive-d-2')),
        const Offset(0, 400),
        1000,
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('body-error')), findsOneWidget);
    },
  );
}
