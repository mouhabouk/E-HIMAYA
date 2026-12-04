import 'package:ehimaya/core/storage/secure_store.dart';
import 'package:ehimaya/staff/staff_push.dart';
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

  testWidgets(
    'phase 3b: the phone rings for a new directive, and stops at sign-out',
    (tester) async {
      final server = FakeCrewServer()
        ..partnerBody = true
        ..bodyDirectives.add(_directive('d-3'));
      final store = await signedInStore();
      await store.write('staff_roles_v1', 'partner_body');
      await pumpStaffApp(tester, server, store: store, push: _FakePush());
      await enterPin(tester, '123456');
      await enterPin(tester, '123456');
      await tester.pumpAndSettle();
      expect(server.bodyDevices, ['body-token-1']);
      expect(find.byKey(const Key('body-directive-d-4')), findsNothing);

      // A new directive pushed while the window is open shows at once.
      server.bodyDirectives.insert(0, _directive('d-4'));
      bodyDirectivePushes.add(null);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('body-directive-d-4')), findsOneWidget);

      await tester.tap(find.byKey(const Key('staff-menu')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Sign out and erase').last);
      await tester.pumpAndSettle();
      expect(server.bodyDevices, isEmpty);
    },
  );

  testWidgets('phase 3b: the push the administrator hides registers no phone', (
    tester,
  ) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..hiddenFeatures = ['partner_body_app.push']
      ..bodyDirectives.add(_directive('d-5'));
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    await pumpStaffApp(tester, server, store: store, push: _FakePush());
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('body-directive-d-5')), findsOneWidget);
    expect(server.bodyDevices, isEmpty);
    expect(server.bodyDeviceCalls, 0);
  });

  membersTests();
}

Map<String, dynamic> _member(
  String id,
  String name, {
  String status = 'active',
  bool manager = false,
}) => {
  'id': id,
  'full_name': name,
  'username': name.toLowerCase().replaceAll(' ', '.'),
  'status': status,
  'phone': null,
  'email': null,
  'title': null,
  'sub_unit': null,
  'reason': null,
  'manager': manager,
};

Future<void> _openWindow(WidgetTester tester, FakeCrewServer server) async {
  final store = await signedInStore();
  await store.write('staff_roles_v1', 'partner_body');
  await pumpStaffApp(tester, server, store: store);
  await enterPin(tester, '123456');
  await enterPin(tester, '123456');
  await tester.pumpAndSettle();
}

void membersTests() {
  testWidgets(
    'phase 3c: the accounts manager adds, edits and archives its members',
    (tester) async {
      final server = FakeCrewServer()
        ..partnerBody = true
        ..accountsManager = true
        ..bodyCap = 3
        ..bodyMembers.addAll([
          _member('m-1', 'Sami Garde', manager: true),
          _member('m-2', 'Ali Garde'),
        ]);
      await _openWindow(tester, server);
      await tester.tap(find.byKey(const Key('body-members-open')));
      await tester.pumpAndSettle();
      expect(find.text('Accounts 2 of 3'), findsOneWidget);
      expect(find.byKey(const Key('member-archive-m-1')), findsNothing);
      expect(find.byKey(const Key('member-archive-m-2')), findsOneWidget);

      // Add: waits for the system administrator.
      await tester.tap(find.byKey(const Key('member-add')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('member-full_name')),
        'Nour Garde',
      );
      await tester.enterText(
        find.byKey(const Key('member-username')),
        'nour.garde',
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('member-save')));
      await tester.pumpAndSettle();
      expect(server.bodyMembers.last['username'], 'nour.garde');
      expect(find.text('Accounts 3 of 3'), findsOneWidget);
      expect(find.text('Awaiting the administrator'), findsOneWidget);
      // The cap is reached: no more additions.
      final add = tester.widget<ButtonStyleButton>(
        find.byKey(const Key('member-add')),
      );
      expect(add.onPressed, isNull);

      // Edit an active member: its username stays.
      await tester.tap(find.byKey(const Key('member-edit-m-2')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('member-title')), 'Liaison');
      await tester.tap(find.byKey(const Key('member-save')));
      await tester.pumpAndSettle();
      expect(server.bodyMembers[1]['title'], 'Liaison');
      expect(server.bodyMembers[1].containsKey('username'), isTrue);

      // Archive with its reason.
      await tester.ensureVisible(find.byKey(const Key('member-archive-m-2')));
      await tester.tap(find.byKey(const Key('member-archive-m-2')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('member-archive-reason')),
        'Left the body',
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('member-archive-confirm')));
      await tester.pumpAndSettle();
      expect(server.bodyMembers[1]['status'], 'suspended');
      expect(find.byKey(const Key('member-edit-m-2')), findsNothing);
    },
  );

  testWidgets(
    'phase 3c: a plain member sees no list; the buttons the administrator hides',
    (tester) async {
      final plain = FakeCrewServer()..partnerBody = true;
      await _openWindow(tester, plain);
      expect(find.byKey(const Key('body-members-open')), findsNothing);
    },
  );

  testWidgets('phase 3c: hidden add and archive buttons', (tester) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..accountsManager = true
      ..hiddenFeatures = [
        'partner_body_members.add',
        'partner_body_members.archive',
      ]
      ..bodyMembers.add(_member('m-2', 'Ali Garde'));
    await _openWindow(tester, server);
    await tester.tap(find.byKey(const Key('body-members-open')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('member-add')), findsNothing);
    expect(find.byKey(const Key('member-archive-m-2')), findsNothing);
    expect(find.byKey(const Key('member-edit-m-2')), findsOneWidget);
    expect(find.byKey(const Key('list-search')), findsOneWidget);
  });
}

class _FakePush implements StaffPush {
  @override
  Future<String?> start(String channelName) async => 'body-token-1';
  @override
  Stream<String> get onTokenRefresh => const Stream.empty();
  @override
  Stream<void> get onMission => const Stream.empty();
}
