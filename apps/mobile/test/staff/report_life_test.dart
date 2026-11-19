// OS25: the life of the report in the mission card: the report's stages, the awaited one, and no card without it.
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

void main() {
  testWidgets('no life from the server: no card on the mission', (
    tester,
  ) async {
    final server = _onMission();
    await _openMission(tester, server);
    expect(find.byKey(const Key('report-life')), findsNothing);
  });

  testWidgets('the report\'s stages, the one reached and the one awaited', (
    tester,
  ) async {
    final since = DateTime.now()
        .subtract(const Duration(minutes: 7))
        .toUtc()
        .toIso8601String();
    final server = _onMission()
      ..life = {
        'incident_id': 'i-1',
        'status': 'open',
        'stage': 'on_scene',
        'closed': false,
        'steps': [
          {'key': 'received', 'state': 'done', 'at': '2026-10-26T08:58:00Z'},
          {'key': 'dispatched', 'state': 'done', 'at': '2026-10-26T09:00:00Z'},
          {'key': 'en_route', 'state': 'done', 'at': '2026-10-26T09:01:00Z'},
          {'key': 'on_scene', 'state': 'done', 'at': '2026-10-26T09:09:00Z'},
          {'key': 'controlled', 'state': 'current', 'since': since},
          {'key': 'closed', 'state': 'todo'},
        ],
        'units': <Object>[],
        'partners': null,
      };
    await _openMission(tester, server);
    expect(find.byKey(const Key('report-life')), findsOneWidget);
    expect(find.text('Life of the report'), findsOneWidget);
    expect(find.text('Under control'), findsOneWidget);
    expect(find.text('7 min'), findsOneWidget);
  });
}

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

Future<void> _openMission(WidgetTester tester, FakeCrewServer server) async {
  final s = await signedInStore();
  await StaffVault(s).setPin('123456', 'salt');
  await pumpStaffApp(tester, server, store: s);
  await enterPin(tester, '123456');
  await tester.tap(find.byKey(const Key('mission-m-1')));
  await tester.pumpAndSettle();
}
