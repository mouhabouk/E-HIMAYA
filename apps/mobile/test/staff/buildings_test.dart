// OS15 (docs/phase-os15/design-os15.md): the building damage card of the team leader, only for a
// mission of a disaster or crisis axis.
import 'package:ehimaya/core/http/models.dart';
import 'package:ehimaya/staff/screens/buildings_screen.dart';
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

const _grid = [
  BuildingCriterion(key: 'scour', ar: '', fr: '', en: '', tone: 'red'),
  BuildingCriterion(key: 'water_line', ar: '', fr: '', en: '', tone: 'yellow'),
  BuildingCriterion(key: 'inside_unseen', ar: '', fr: '', en: '', tone: 'info'),
];

void main() {
  group('the rules of the card (the server\'s, buildings.py)', () {
    test('the grid suggests the colour', () {
      final (colour, because) = suggestColour(_grid, ['water_line', 'scour']);
      expect(colour, 'red');
      expect(because, ['scour']);
      expect(suggestColour(_grid, ['water_line']).$1, 'yellow');
      expect(suggestColour(_grid, ['inside_unseen']).$1, 'yellow');
      expect(suggestColour(_grid, ['soot']).$1, 'green');
    });

    test('what keeps a card', () {
      const here = GeoPoint(lat: 36.8, lon: 10.1, accuracyM: 8);
      List<String> errors({
        String colour = 'yellow',
        String suggested = 'yellow',
        String reason = '',
        int photos = 1,
        GeoPoint? place = here,
        String restriction = 'RDC',
      }) => cardErrors(
        colour: colour,
        suggested: suggested,
        reason: reason,
        photos: photos,
        place: place,
        maxAccuracyM: 30,
        restriction: restriction,
        address: 'Rue 1',
      );
      expect(errors(), isEmpty);
      expect(errors(colour: 'green', suggested: 'red', photos: 0), [
        'lighter_needs_reason',
      ]);
      expect(errors(photos: 0), ['photo_required']);
      expect(errors(restriction: ' '), ['restriction_required']);
      expect(errors(place: const GeoPoint(lat: 1, lon: 1, accuracyM: 80)), [
        'pin_on_map',
      ]);
      // A building placed by hand has no accuracy and is accepted.
      expect(errors(place: const GeoPoint(lat: 1, lon: 1)), isEmpty);
      expect(buildingNo(7), 'B-007');
    });
  });

  testWidgets('daily work: no card on the mission', (tester) async {
    final server = await _onMission();
    await _openMission(tester, server);
    expect(find.byKey(const Key('open-buildings')), findsNothing);
  });

  testWidgets('a yellow card with a photo, sent with the mission', (
    tester,
  ) async {
    final server = await _onMission()
      ..buildingsAxis = {
        'id': 'ax-1',
        'number': 'AX-2026-031',
        'name': 'Bou Salem floods',
        'kind': 'flood',
      };
    await _openMission(tester, server);
    await reveal(tester, 'open-buildings');
    expect(find.text('Axis AX-2026-031 · 0 cards, 0 waiting'), findsOneWidget);
    await tester.tap(find.byKey(const Key('open-buildings')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bld-new')));
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const Key('bld-address')), 'Rue 12');
    await _show(tester, 'bld-seen-water_line');
    await tester.tap(find.byKey(const Key('bld-seen-water_line')));
    await tester.pump();
    expect(find.text('The grid suggests: Yellow'), findsOneWidget);

    // Nothing is kept without the restriction and the photo of a yellow card.
    await _show(tester, 'bld-save');
    await tester.tap(find.byKey(const Key('bld-save')));
    await tester.pump();
    expect(find.text('At least one photo for yellow and red.'), findsOneWidget);
    expect(server.buildingCards, isEmpty);

    await _show(tester, 'bld-restriction');
    await tester.enterText(
      find.byKey(const Key('bld-restriction')),
      'Upper floor only',
    );
    await _show(tester, 'bld-photo');
    await tester.tap(find.byKey(const Key('bld-photo')));
    await tester.pumpAndSettle();
    expect(find.text('Photos (1)'), findsOneWidget);
    await _show(tester, 'bld-save');
    await tester.tap(find.byKey(const Key('bld-save')));
    await tester.pumpAndSettle();

    final card = server.buildingCards.single;
    expect(card['colour'], 'yellow');
    expect(card['seen'], ['water_line']);
    expect(card['restriction'], 'Upper floor only');
    expect(card['habitable'], false);
    expect(card['pinned'], false);
    expect((card['photos'] as List).length, 1);
    // The photo went first, as a photo of the mission, under the id the card names.
    final photo = server.writes.firstWhere(
      (w) => w.path.endsWith('/attachments'),
    );
    expect(
      photo.uri.queryParameters['client_id'],
      (card['photos'] as List).single,
    );
    expect(find.text('My cards (1)'), findsOneWidget);
  });
}

/// Scrolls the card form until [key] is fully on the screen.
Future<void> _show(WidgetTester tester, String key) async {
  await tester.scrollUntilVisible(
    find.byKey(Key(key)),
    100,
    scrollable: find
        .descendant(
          of: find.byKey(const Key('bld-form')),
          matching: find.byType(Scrollable),
        )
        .first,
  );
  await tester.pumpAndSettle();
}

Future<FakeCrewServer> _onMission() async => FakeCrewServer()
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
