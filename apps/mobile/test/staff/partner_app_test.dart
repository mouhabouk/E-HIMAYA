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
  'lat': 36.4,
  'lon': 10.6,
  'opened_at': '2026-12-04T08:10:00Z',
  'mode': 'request',
  'injured': 0,
  'received_at': null,
};

Future<FakeCrewServer> _open(
  WidgetTester tester, {
  bool partnerBody = true,
  List<String> hidden = const [],
}) async {
  final server = FakeCrewServer()
    ..partnerBody = partnerBody
    ..hiddenFeatures = hidden
    ..bodySeats.add(_seat())
    ..bodyRouted.add(_routed());
  final store = await signedInStore();
  if (partnerBody) await store.write('staff_roles_v1', 'partner_body');
  await pumpStaffApp(tester, server, store: store, partner: true);
  await enterPin(tester, '123456');
  await enterPin(tester, '123456');
  await tester.pumpAndSettle();
  return server;
}

void main() {
  testWidgets('PTN-V: the partner app opens on the body\'s four tabs', (
    tester,
  ) async {
    await _open(tester);
    expect(find.byKey(const Key('partner-tabs')), findsOneWidget);
    for (final t in ['requests', 'map', 'directives', 'account']) {
      expect(find.byKey(Key('partner-tab-$t')), findsOneWidget);
    }
    // Requests: the representation and the report routed to it (the seats screen, one source).
    expect(find.byKey(const Key('body-seat-s-1')), findsOneWidget);

    await tester.tap(find.byKey(const Key('partner-tab-map')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('partner-map')), findsOneWidget);
    expect(find.byKey(const Key('partner-map-i-1')), findsOneWidget);

    await tester.tap(find.byKey(const Key('partner-tab-directives')));
    await tester.pumpAndSettle();
    // The directives window, without its links: they are tabs here.
    expect(find.byKey(const Key('body-seats-open')), findsNothing);

    await tester.tap(find.byKey(const Key('partner-tab-account')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('partner-account-card')), findsOneWidget);
    expect(find.byKey(const Key('partner-memory-open')), findsOneWidget);
  });

  testWidgets('PTN-V: the administrator withholds the map tab and the seats', (
    tester,
  ) async {
    await _open(tester, hidden: ['partner_app.map', 'partner_body_seats']);
    expect(find.byKey(const Key('partner-tab-map')), findsNothing);
    expect(find.byKey(const Key('partner-tab-requests')), findsNothing);
    expect(find.byKey(const Key('partner-tab-directives')), findsOneWidget);
    expect(find.byKey(const Key('partner-tab-account')), findsOneWidget);
  });

  testWidgets('PTN-V: a crew account is told this app is the bodies\' own', (
    tester,
  ) async {
    await _open(tester, partnerBody: false);
    expect(find.byKey(const Key('partner-only')), findsOneWidget);
    expect(find.byKey(const Key('partner-tabs')), findsNothing);
  });
}
