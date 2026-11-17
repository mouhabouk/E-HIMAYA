// OS12 (docs/phase-os12/design-os12.md): the unit activity log on the leader's phone: review, a line,
// a correction under an automatic line, then the statement and the drawn signature.
import 'package:ehimaya/staff/screens/unit_log_screen.dart';
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

/// The server's `SIGNATURE` pattern (unit_log.py).
final _signature = RegExp(r'^[MLQCZmlqcz0-9 .,\-]{8,20000}$');

void main() {
  test('the drawing becomes a path in the printed box', () async {
    final path = await unitLogSignaturePath([
      [const Offset(0, 0), const Offset(640, 220)],
      [const Offset(10, 10)],
    ], const Size(640, 220));
    expect(path, 'M0.0 0.0 L320.0 110.0 M5.0 5.0 L5.3 5.3');
    expect(_signature.hasMatch(path), isTrue);
  });

  testWidgets('no sheet for this account: no card on the mission', (
    tester,
  ) async {
    final server = _onMission();
    await _openMission(tester, server);
    expect(find.byKey(const Key('open-unit-log')), findsNothing);
  });

  testWidgets('the leader corrects, adds a line, then confirms and signs', (
    tester,
  ) async {
    final server = _onMission()..unitLog = demoUnitLog();
    await _openMission(tester, server);
    await reveal(tester, 'open-unit-log');
    expect(find.text('Review it, then confirm and sign'), findsOneWidget);
    await tester.tap(find.byKey(const Key('open-unit-log')));
    await tester.pumpAndSettle();
    expect(find.text('Fire spreading'), findsOneWidget);
    expect(find.text('Situation report'), findsOneWidget);

    // A correction stays under the automatic line, which is never erased.
    await tester.tap(find.byKey(const Key('unit-log-correct-sitrep:1')));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilledButton>(find.byKey(const Key('unit-log-send')))
          .onPressed,
      isNull,
    );
    await tester.enterText(
      find.byKey(const Key('unit-log-text')),
      'It was 09:40',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('unit-log-send')));
    await tester.pumpAndSettle();
    final (_, fix) = server.unitLogCalls.single;
    expect(fix['kind'], 'correction');
    expect(fix['corrects'], 'sitrep:1');
    expect(fix['client_id'], isNotNull);
    expect(find.text('It was 09:40', skipOffstage: false), findsOneWidget);

    await tester.tap(find.byKey(const Key('unit-log-add')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('unit-log-kind-water_fuel')));
    await tester.tap(find.text('FPT-12'));
    await tester.pump();
    await tester.tap(find.byKey(const Key('unit-log-send')));
    await tester.pumpAndSettle();
    final (_, line) = server.unitLogCalls.last;
    expect(line['kind'], 'water_fuel');
    expect(line['about'], ['FPT-12']);
    expect(line['at'], '2026-10-26T10:30:00.000Z');

    await tester.tap(find.byKey(const Key('unit-log-confirm')));
    await tester.pumpAndSettle();
    final sign = find.byKey(const Key('unit-log-sign'));
    expect(tester.widget<FilledButton>(sign).onPressed, isNull);
    await tester.tap(find.byKey(const Key('unit-log-statement')));
    await tester.drag(
      find.byKey(const ValueKey('unit-log-pad')),
      const Offset(120, 30),
    );
    await tester.pumpAndSettle();
    await tester.tap(sign);
    await tester.pumpAndSettle();
    final (what, body) = server.unitLogCalls.last;
    expect(what, 'confirm');
    expect(body['statement'], isTrue);
    expect(_signature.hasMatch(body['signature'] as String), isTrue);
    expect(find.text('Confirmed and signed'), findsOneWidget);
    expect(find.byKey(const Key('unit-log-confirm')), findsNothing);
    expect(find.text('Add an addendum'), findsOneWidget);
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
