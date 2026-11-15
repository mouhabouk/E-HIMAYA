import 'package:ehimaya/core/push/push_payload.dart';
import 'package:ehimaya/core/routing/app_router.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../helpers/app_harness.dart';
import '../helpers/fake_http.dart';

Future<void> go(WidgetTester tester, String location) async {
  final context = tester.element(find.byType(Scaffold).first);
  ProviderScope.containerOf(context).read(routerProvider).go(location);
  await tester.pumpAndSettle();
}

/// Early-warning cameras (Yamen 2026-11-14): the trial, a camera, a code, a written request.
Map<String, Object?> _overview({bool withCamera = true}) => {
  'trial': withCamera
      ? {
          'serial_number': 'DS2TD1',
          'started_at': DateTime.now().toUtc().toIso8601String(),
          'ends_at': DateTime.now()
              .toUtc()
              .add(const Duration(days: 20))
              .toIso8601String(),
          'days_left': 20,
        }
      : null,
  'trial_available': !withCamera,
  'trial_months': 3,
  'bridge_paid': true,
  'needs_bridge': false,
  'cameras': [
    if (withCamera)
      {
        'id': 'c-1',
        'label': 'Warehouse',
        'serial_number': 'DS2TD1',
        'origin': 'org',
        'monitored_by': 'owner',
        'status': 'live',
        'state': 'trial',
        'until': DateTime.now()
            .toUtc()
            .add(const Duration(days: 20))
            .toIso8601String(),
        'license_id': null,
        'bridge_seen_at': null,
        'created_at': DateTime.now().toUtc().toIso8601String(),
      },
  ],
  'licenses': <Object?>[],
  'requests': <Object?>[],
};

FakeResponse _api(SeenRequest r) => switch ((r.method, r.path)) {
  ('GET', '/api/v1/orgs/mine') => FakeResponse(
    200,
    json: [
      {
        'id': 'org-1',
        'name': 'Textile Sfax',
        'kind': 'industrial',
        'status': 'active',
        'my_role': 'admin',
      },
    ],
  ),
  ('GET', '/api/v1/orgs/org-1/cameras') => FakeResponse(200, json: _overview()),
  ('POST', '/api/v1/orgs/org-1/camera-licenses/redeem') => FakeResponse(
    200,
    json: {
      'id': 'l-1',
      'code_hint': 'ABCD',
      'devices': 2,
      'months': 12,
      'serials': ['A1', 'A2'],
      'state': 'active',
    },
  ),
  ('POST', '/api/v1/orgs/org-1/camera-requests') => FakeResponse(
    201,
    json: {'id': 'q-1', 'state': 'pending', 'lines': <Object?>[]},
  ),
  _ => defaultApiResponse(r),
};

void main() {
  test('a camera push opens the institution\'s cameras', () {
    final p = PushPayload.parse({
      'type': 'camera_license',
      'org_id': 'org-1',
      'id': 'l-1',
      'what': 'license',
      'days': '7',
      'redacted': '1',
    })!;
    expect(p.kind, PushKind.cameraLicense);
    expect(p.route, Routes.orgCameras('org-1'));
    final told = PushPayload.parse({
      'type': 'prealert_reported',
      'org_id': 'org-1',
      'prealert_id': 'p-1',
      'redacted': '1',
    })!;
    expect(told.route, Routes.prealert('org-1', 'p-1'));
  });

  testWidgets('the trial, a code and a written request', (tester) async {
    tester.view.physicalSize = const Size(1080, 2800);
    tester.view.devicePixelRatio = 2;
    addTearDown(tester.view.reset);
    final h = await pumpApp(
      tester,
      prefs: registeredPrefs(locale: 'en'),
      session: testSession,
      api: _api,
    );
    await go(tester, Routes.orgCameras('org-1'));
    expect(find.textContaining('Trial: 20 day(s) left'), findsOneWidget);
    expect(find.byKey(const Key('ew-camera-c-1')), findsOneWidget);
    // A code from the e-mail.
    await tester.tap(find.byKey(const Key('ew-redeem')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('ew-code')),
      'EH-ABCD-EFGH-JKMN-PQRS',
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Enter a code'));
    await tester.pumpAndSettle();
    expect(
      h.adapter.requests.lastWhere((r) => r.path.endsWith('/redeem')).json,
      {'code': 'EH-ABCD-EFGH-JKMN-PQRS'},
    );
    expect(find.text('2 device(s) activated for 12 month(s).'), findsOneWidget);
    // The written request: two devices for 12 months.
    await tester.tap(find.byKey(const Key('ew-request')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('ew-reference')), 'M/2026/114');
    await tester.enterText(
      find.byKey(const Key('ew-line-0')),
      'ds2td2, DS2TD3',
    );
    // The purchase terms are accepted before the request goes.
    await tester.ensureVisible(find.byKey(const Key('ew-accept')));
    await tester.tap(find.byKey(const Key('ew-accept')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('ew-send')));
    await tester.tap(find.byKey(const Key('ew-send')));
    await tester.pumpAndSettle();
    final sent =
        h.adapter.requests
                .lastWhere((r) => r.path.endsWith('/camera-requests'))
                .json!
            as Map<String, Object?>;
    expect(sent['reference'], 'M/2026/114');
    expect(sent['accept_terms'], isTrue);
    expect(sent['lines'], [
      {
        'serials': ['DS2TD2', 'DS2TD3'],
        'months': 12,
      },
    ]);
    await unmountApp(tester);
  });
}
