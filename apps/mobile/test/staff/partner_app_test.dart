import 'package:ehimaya/core/ui/tokens.dart';
import 'package:ehimaya/staff/body_sms.dart';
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
  String? colour,
}) async {
  final server = FakeCrewServer()
    ..bodyColour = colour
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
    // Requests: the requests screen, the representations one tap away (the seats screen, one source).
    expect(find.byKey(const Key('requests-empty')), findsOneWidget);
    await tester.tap(find.byKey(const Key('partner-seats-open')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('body-seat-s-1')), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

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

  testWidgets(
    'PTN-V: the administrator withholds the map tab and the requests',
    (tester) async {
      await _open(tester, hidden: ['partner_app.map', 'partner_body_requests']);
      expect(find.byKey(const Key('partner-tab-map')), findsNothing);
      expect(find.byKey(const Key('partner-tab-requests')), findsNothing);
      expect(find.byKey(const Key('partner-tab-directives')), findsOneWidget);
      expect(find.byKey(const Key('partner-tab-account')), findsOneWidget);
    },
  );

  testWidgets('PTN-V: a crew account is told this app is the bodies\' own', (
    tester,
  ) async {
    await _open(tester, partnerBody: false);
    expect(find.byKey(const Key('partner-only')), findsOneWidget);
    expect(find.byKey(const Key('partner-tabs')), findsNothing);
  });

  requestsTests();
}

Map<String, dynamic> _shared() => {
  'id': 'sh-1',
  'kind': 'share',
  'direction': 'in',
  'from_name': 'القاعة',
  'to_name': 'Garde nationale',
  'by_name': 'Room agent',
  'nature': 'incident',
  'category': 'drowning',
  'title': '[SIM] Drowning near the port',
  'lat': 36.4,
  'lon': 10.6,
  'at': '2026-12-06T20:00:00Z',
  'state': 'pending',
  'closed': false,
  'can_answer': true,
  'can_message': true,
  'messages': [],
  'teams': [
    {'label': 'FPT-12', 'kind': 'resource', 'status': 'en_route'},
  ],
};

void requestsTests() {
  testWidgets('PTN-V phase 2: the body answers a shared report step by step', (
    tester,
  ) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..bodyRequests.add(_shared());
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    await pumpStaffApp(tester, server, store: store, partner: true);
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('request-sh-1')), findsOneWidget);
    // Our team inside the request addressed to the body (PTN-03).
    expect(find.byKey(const Key('request-sh-1-team-FPT-12')), findsOneWidget);
    // Received first; nothing earlier than the step it is at.
    await tester.tap(find.byKey(const Key('request-sh-1-received')));
    await tester.pumpAndSettle();
    expect(server.bodyAnswers.single['state'], 'received');
    expect(find.byKey(const Key('request-sh-1-received')), findsNothing);

    await tester.tap(find.byKey(const Key('request-sh-1-accepted')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('accept-means')), 'Vedette');
    await tester.enterText(find.byKey(const Key('accept-eta')), '12');
    await tester.tap(find.byKey(const Key('accept-ok')));
    await tester.pumpAndSettle();
    expect(server.bodyAnswers.last, {
      'id': 'sh-1',
      'state': 'accepted',
      'means': 'Vedette',
      'eta_min': 12,
    });

    await tester.enterText(
      find.byKey(const Key('request-sh-1-text')),
      'On arrive',
    );
    await tester.tap(find.byKey(const Key('request-sh-1-send')));
    await tester.pumpAndSettle();
    expect(find.text('Sami Garde: On arrive'), findsOneWidget);
  });

  testWidgets('short SMS codes: without internet the answer goes as a signed '
      'EH4 message', (tester) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..bodyAnswersDown = true
      ..bodyRequests.add(_shared());
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    final launched = <Uri>[];
    await pumpStaffApp(
      tester,
      server,
      store: store,
      partner: true,
      smsNumber: '+21671000198',
      launched: launched,
    );
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();
    // The key is asked once while there is network, kept for when there is none.
    expect(server.bodySmsKeyCalls, 1);

    await tester.tap(find.byKey(const Key('request-sh-1-received')));
    await tester.pumpAndSettle();
    expect(server.bodyAnswers, isEmpty);
    await tester.tap(find.byKey(const Key('request-sms-send')));
    await tester.pumpAndSettle();
    final uri = launched.single;
    expect(uri.scheme, 'sms');
    expect(uri.path, '+21671000198');
    final words = Uri.decodeComponent(uri.query.substring(5)).split(' ');
    // EH4 <member> <request> <code> <eta> <time> <signature>: «R», received.
    expect(words.length, 7);
    expect(words.take(2), ['EH4', '0f0e0d0c0b0a09080706050403020100']);
    expect((words[3], words[4]), ('R', '0'));
    expect(
      words.join(' '),
      eh4Body(
        key: 'body-sms-key',
        memberId: '0f0e0d0c-0b0a-0908-0706-050403020100',
        requestId: 'sh-1',
        step: 'received',
        at: DateTime.fromMillisecondsSinceEpoch(int.parse(words[5]) * 1000),
      ),
    );
  });

  testWidgets('short SMS codes: the administrator withholds them', (
    tester,
  ) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..bodyAnswersDown = true
      ..hiddenFeatures = ['partner_body_requests.sms']
      ..bodyRequests.add(_shared());
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    final launched = <Uri>[];
    await pumpStaffApp(
      tester,
      server,
      store: store,
      partner: true,
      smsNumber: '+21671000198',
      launched: launched,
    );
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();
    expect(server.bodySmsKeyCalls, 0);
    await tester.tap(find.byKey(const Key('request-sh-1-received')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('request-sms-send')), findsNothing);
    expect(find.byKey(const Key('request-error')), findsOneWidget);
    expect(launched, isEmpty);
  });

  testWidgets('hand-over: the body hands the mission over on one record', (
    tester,
  ) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..bodyRequests.add({..._shared(), 'state': 'accepted'})
      ..bodyRequests.add({
        ..._shared(),
        'id': 'sh-2',
        'state': 'on_scene',
        'handed_to': 'Santé',
        'handed_state': 'en_route',
      });
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    await pumpStaffApp(tester, server, store: store, partner: true);
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();

    // Handed over already: who took it and their step, no second hand-over.
    await tester.scrollUntilVisible(
      find.byKey(const Key('request-sh-2-handed')),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.byKey(const Key('request-sh-2-handed')), findsOneWidget);
    expect(find.byKey(const Key('request-sh-2-handover')), findsNothing);

    await tester.ensureVisible(find.byKey(const Key('request-sh-1-handover')));
    await tester.tap(find.byKey(const Key('request-sh-1-handover')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('handover-ok')));
    await tester.pumpAndSettle();
    expect(server.bodyAsked.last, {
      'nature': 'handover',
      'handover_of': 'sh-1',
      'handover_what': 'injured',
      'title': server.bodyAsked.last['title'],
    });
  });

  testWidgets('PTN-V phase 2: the body asks the room; the administrator '
      'withholds the answer', (tester) async {
    final server = FakeCrewServer()
      ..partnerBody = true
      ..hiddenFeatures = ['partner_body_requests.answer']
      ..bodyRequests.add(_shared());
    final store = await signedInStore();
    await store.write('staff_roles_v1', 'partner_body');
    await pumpStaffApp(tester, server, store: store, partner: true);
    await enterPin(tester, '123456');
    await enterPin(tester, '123456');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('request-sh-1-received')), findsNothing);

    await tester.tap(find.byKey(const Key('request-add')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('ask-title')),
      '[SIM] Need a boat',
    );
    await tester.tap(find.byKey(const Key('ask-here')));
    await tester.tap(find.byKey(const Key('ask-send')));
    await tester.pumpAndSettle();
    expect(server.bodyAsked.single, {
      'nature': 'support',
      'title': '[SIM] Need a boat',
    });
    expect(find.byKey(const Key('request-q-2')), findsOneWidget);
  });

  testWidgets('PTN-C: the body\'s colour, a band under the royal frame', (
    tester,
  ) async {
    await _open(tester, colour: 'green');
    final band = tester.widget<Container>(
      find.byKey(const Key('partner-colour-band')),
    );
    final context = tester.element(find.byKey(const Key('partner-tabs')));
    expect(band.color, Tone.green.colors(context).fill);
  });

  testWidgets('PTN-C: without a colour the band keeps the royal navy', (
    tester,
  ) async {
    await _open(tester);
    final band = tester.widget<Container>(
      find.byKey(const Key('partner-colour-band')),
    );
    final context = tester.element(find.byKey(const Key('partner-tabs')));
    expect(band.color, Tone.navy.colors(context).fill);
  });
}
