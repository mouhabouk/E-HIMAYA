// OS21 (additions/39-event-coverage): the field commander of a securing on the leader's phone: the
// arrival of a resource, the real attendance, a case kept on the phone while the network is gone
// and sent once it is back, then the mission report written and signed.
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

void main() {
  testWidgets('no securing for this leader: no card on the home', (
    tester,
  ) async {
    await _home(tester, FakeCrewServer()..shiftOpen = true);
    expect(find.byKey(const Key('open-securing-s-1')), findsNothing);
  });

  testWidgets('the administrator hid it: no card either', (tester) async {
    final server = FakeCrewServer()
      ..shiftOpen = true
      ..securing = demoSecuring()
      ..hiddenFeatures = ['field_securings'];
    await _home(tester, server);
    expect(find.byKey(const Key('open-securing-s-1')), findsNothing);
  });

  testWidgets('the commander logs, records a case offline, then signs', (
    tester,
  ) async {
    final server = FakeCrewServer()
      ..shiftOpen = true
      ..securing = demoSecuring();
    await _home(tester, server);
    await reveal(tester, 'open-securing-s-1');
    await tester.tap(find.byKey(const Key('open-securing-s-1')));
    await tester.pumpAndSettle();
    expect(find.text('Tabarka jazz festival'), findsWidgets);
    expect(find.text('Major event'), findsOneWidget);
    expect(find.text('Site plan.pdf'), findsOneWidget);

    // The vehicle reaches its post.
    await tester.tap(find.byKey(const Key('securing-arrival-r-1')));
    await tester.pumpAndSettle();
    final (what, arrival) = server.securingCalls.single;
    expect(what, '/log');
    final line = arrival! as Map<String, dynamic>;
    expect(line['kind'], 'arrival');
    expect(line['resource_id'], 'r-1');
    expect(line['client_id'], isNotNull);
    expect(find.text('On post'), findsOneWidget);

    // The real attendance.
    await tester.tap(find.byKey(const Key('securing-add-line')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('securing-line-attendance')));
    await tester.pump();
    await tester.enterText(
      find.byKey(const Key('securing-line-figure')),
      '12000',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('securing-line-send')));
    await tester.pumpAndSettle();
    expect((server.securingCalls.last.$2! as Map)['figure'], 12000);
    expect(find.text('Real attendance: 12000'), findsOneWidget);

    // No network: the case waits on the phone.
    server.down = true;
    await tester.tap(find.byKey(const Key('securing-add-case')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('securing-case-malaise')));
    await tester.tap(find.byKey(const Key('securing-count-plus')));
    await tester.tap(find.byKey(const Key('securing-post-Gate A')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('securing-case-send')));
    await tester.pumpAndSettle();
    expect(server.securingCalls, hasLength(2));
    expect(find.text('1 waiting for the network'), findsOneWidget);

    // The network is back: the case leaves, once.
    server.down = false;
    await tester.tap(find.byKey(const Key('securing-waiting')));
    await tester.pumpAndSettle();
    final (sent, cases) = server.securingCalls.last;
    expect(sent, '/cases');
    final c = (cases! as List).single as Map;
    expect(c['kind'], 'malaise');
    expect(c['count'], 2);
    expect(c['post'], 'Gate A');
    expect(find.byKey(const Key('securing-waiting')), findsNothing);
    expect(find.text('Cases (2)'), findsOneWidget);

    // The report: too short to sign, then written and signed.
    await reveal(tester, 'securing-open-report');
    await tester.tap(find.byKey(const Key('securing-open-report')));
    await tester.pumpAndSettle();
    expect(
      tester.getSemantics(find.byKey(const Key('securing-attendance'))),
      isNotNull,
    );
    await tester.enterText(
      find.byKey(const Key('securing-narrative')),
      'Calm evening, two malaises at gate A.',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('securing-sign')));
    await tester.pumpAndSettle();
    final send = find.byKey(const Key('securing-sign-send'));
    expect(tester.widget<FilledButton>(send).onPressed, isNull);
    await tester.tap(find.byKey(const Key('securing-statement')));
    await tester.drag(
      find.byKey(const ValueKey('securing-pad')),
      const Offset(120, 30),
    );
    await tester.pumpAndSettle();
    await tester.tap(send);
    await tester.pumpAndSettle();
    final (saved, draft) =
        server.securingCalls[server.securingCalls.length - 2];
    expect(saved, '/report');
    expect((draft! as Map)['attendance'], 12000);
    final (signed, body) = server.securingCalls.last;
    expect(signed, '/report/sign');
    expect((body! as Map)['statement'], isTrue);
    expect(find.text('Signed, waiting for the room'), findsOneWidget);
    expect(find.byKey(const Key('securing-sign')), findsNothing);
  });
}

Future<void> _home(WidgetTester tester, FakeCrewServer server) async {
  final s = await signedInStore();
  await StaffVault(s).setPin('123456', 'salt');
  await pumpStaffApp(tester, server, store: s);
  await enterPin(tester, '123456');
}
