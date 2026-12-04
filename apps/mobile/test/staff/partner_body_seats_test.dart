import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

Map<String, dynamic> _seat() => {
  'seat': {
    'id': 's-1',
    'body_name': 'Garde nationale',
    'sub_unit': 'Garde maritime',
    'zone': 'coast',
    'zone_label': 'Coastal strip and harbours',
    'updates': 0,
    'routed': 1,
    'unreceived': 1,
  },
  'axis_id': 'a-1',
  'axis_number': 'AX-2026-07',
  'axis_name': '[SIM] Nabeul floods',
  'route': 'request',
};

Map<String, dynamic> _routed() => {
  'seat_id': 's-1',
  'incident_id': 'i-1',
  'category': 'drowning',
  'delegation': 'Hammamet',
  'opened_at': '2026-12-04T08:10:00Z',
  'mode': 'request',
  'injured': 0,
  'received_at': null,
};

Future<FakeCrewServer> _open(
  WidgetTester tester, {
  List<String> hidden = const [],
}) async {
  final server = FakeCrewServer()
    ..partnerBody = true
    ..hiddenFeatures = hidden
    ..bodySeats.add(_seat())
    ..bodyRouted.add(_routed());
  final store = await signedInStore();
  await store.write('staff_roles_v1', 'partner_body');
  await pumpStaffApp(tester, server, store: store);
  await enterPin(tester, '123456');
  await enterPin(tester, '123456');
  await tester.pumpAndSettle();
  return server;
}

void main() {
  testWidgets(
    '0156: the member reads its representation, receives a routed report and posts an update',
    (tester) async {
      final server = await _open(tester);
      await tester.tap(find.byKey(const Key('body-seats-open')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('body-seat-s-1')), findsOneWidget);
      expect(find.text('Drowning · Hammamet'), findsOneWidget);

      await tester.tap(find.byKey(const Key('body-receive-i-1')));
      await tester.pumpAndSettle();
      expect(server.bodyReceipts, ['i-1']);
      expect(find.byKey(const Key('body-receive-i-1')), findsNothing);

      await reveal(tester, 'body-seat-post-s-1');
      await tester.tap(find.byKey(const Key('body-seat-post-s-1')));
      await tester.pumpAndSettle();
      // An empty update is refused on the phone.
      await reveal(tester, 'body-seat-send');
      await tester.tap(find.byKey(const Key('body-seat-send')));
      await tester.pumpAndSettle();
      expect(server.bodySeatPosts, isEmpty);
      await reveal(tester, 'body-seat-done');
      await tester.enterText(
        find.byKey(const Key('body-seat-done')),
        '3 people rescued at sea',
      );
      await reveal(tester, 'body-seat-send');
      await tester.tap(find.byKey(const Key('body-seat-send')));
      await tester.pumpAndSettle();
      expect(server.bodySeatPosts.single['done'], '3 people rescued at sea');
      expect(server.bodySeatPosts.single['visibility'], 'shared');
      expect(find.text('Done: 3 people rescued at sea'), findsOneWidget);
    },
  );

  testWidgets('0156: the administrator hides the update and the receipt', (
    tester,
  ) async {
    await _open(
      tester,
      hidden: ['partner_body_seats.update', 'partner_body_seats.receipt'],
    );
    await tester.tap(find.byKey(const Key('body-seats-open')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('body-seat-s-1')), findsOneWidget);
    expect(find.byKey(const Key('body-receive-i-1')), findsNothing);
    expect(find.byKey(const Key('body-seat-post-s-1')), findsNothing);
  });

  testWidgets('0156: the whole page hidden, no entry', (tester) async {
    await _open(tester, hidden: ['partner_body_seats']);
    expect(find.byKey(const Key('body-seats-open')), findsNothing);
  });
}
