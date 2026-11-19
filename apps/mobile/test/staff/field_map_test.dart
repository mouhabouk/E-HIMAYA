// OS26 (additions/41-field-map): the shared field map of the intervention on the leader's phone:
// the hot-zone alert with the roll call one tap away, a symbol drawn from the scene and kept on the
// phone without network.
import 'package:ehimaya/staff/screens/field_map_screen.dart';
import 'package:ehimaya/staff/screens/par_screen.dart';
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

Map<String, dynamic> _map({
  bool canDraw = true,
  List<Map<String, dynamic>> alerts = const [],
  List<Map<String, dynamic>> drawings = const [],
}) => {
  'incident': {
    'frozen': false,
    'centroid': {'lat': 36.4, 'lon': 10.14},
  },
  'symbols': [
    {
      'key': 'command_post',
      'name_ar': 'مركز القيادة المتقدّم',
      'name_fr': 'Poste de commandement avancé',
      'name_en': 'Forward command post',
      'colour': '#1e3a8a',
      'shape': 'point',
      'counted': false,
      'hot': false,
      'active': true,
    },
  ],
  'drawings': drawings,
  'alerts': alerts,
  'warnings': <Object>[],
  'can_draw': canDraw,
};

FakeCrewServer _onMission() => FakeCrewServer()
  ..shiftOpen = true
  ..missions.add({
    ...FakeCrewServer.mission(
      status: 'on_scene',
      acknowledgedAt: '2026-10-26T09:00:10Z',
    ),
    'en_route_at': '2026-10-26T09:01:00Z',
    'on_scene_at': '2026-10-26T09:09:00Z',
  });

Future<void> _openMap(WidgetTester tester, FakeCrewServer server) async {
  final s = await signedInStore();
  await StaffVault(s).setPin('123456', 'salt');
  await pumpStaffApp(tester, server, store: s);
  await enterPin(tester, '123456');
  await tester.tap(find.byKey(const Key('mission-m-1')));
  await tester.pumpAndSettle();
  await reveal(tester, 'open-field-map');
  await tester.tap(find.byKey(const Key('open-field-map')));
  await tester.pumpAndSettle();
}

void main() {
  test('reads a drawing and its geometry, [lon, lat] on the wire', () {
    final d = FieldShape.fromJson({
      'id': 'd-1',
      'symbol': 'hot_zone',
      'geometry': {
        'type': 'Polygon',
        'coordinates': [
          [
            [10.0, 36.0],
            [10.1, 36.0],
            [10.1, 36.1],
            [10.0, 36.0],
          ],
        ],
      },
      'by_kind': 'room',
      'mine': false,
      'late': false,
    });
    expect(d.type, 'Polygon');
    expect(d.points.first.latitude, 36.0);
    expect(d.points.first.longitude, 10.0);
    expect(d.byRoom, isTrue);
    expect(fieldColour('#1e3a8a'), const Color(0xFF1E3A8A));
  });

  testWidgets('the hot-zone alert opens the roll call', (tester) async {
    final server = _onMission()
      ..fieldMap = _map(
        canDraw: false,
        alerts: [
          {
            'assignment_id': 'm-1',
            'label': 'FPT 12',
            'mine': true,
            'location': {'lat': 36.4, 'lon': 10.14},
          },
        ],
      );
    await _openMap(tester, server);
    expect(find.byKey(const Key('field-map-alert')), findsOneWidget);
    await tester.tap(find.byKey(const Key('field-map-par')));
    await tester.pumpAndSettle();
    expect(find.byType(ParScreen), findsOneWidget);
  });

  testWidgets('a symbol drawn without network waits on the phone', (
    tester,
  ) async {
    final server = _onMission()..fieldMap = _map();
    await _openMap(tester, server);
    server.down = true;
    await tester.tap(find.byKey(const Key('field-symbol-command_post')));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(FlutterMap));
    await tester.pumpAndSettle(const Duration(milliseconds: 400));
    await tester.enterText(
      find.byKey(const Key('field-map-text')),
      'Near the gate',
    );
    await reveal(tester, 'field-map-save');
    await tester.tap(find.byKey(const Key('field-map-save')));
    await tester.pumpAndSettle();
    expect(server.fieldDrawings, isEmpty);
    expect(find.textContaining('Waiting for the network'), findsOneWidget);
    expect(find.textContaining('Near the gate'), findsOneWidget);

    // The network is back: sent once, with the phone's id and time.
    server.down = false;
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('staff-send-now')));
    await tester.pumpAndSettle();
    expect(server.fieldDrawings, hasLength(1));
    final sent = server.fieldDrawings.single;
    expect(sent['symbol'], 'command_post');
    expect(sent['text'], 'Near the gate');
    expect((sent['geometry'] as Map)['type'], 'Point');
    expect(sent['client_uid'], isA<String>());
    expect(sent['drawn_at'], isA<String>());
    expect(sent.containsKey('client_id'), isFalse);
  });
}
