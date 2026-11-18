// covers: additions/36-map-controls (Yamen 2026-11-17): + and − on every map of the app, the return
// to the screen's point, and the satellite chip: online it switches the map to the imagery,
// offline it stays on the street map and says why, closed by the administrator it is gone.
import 'package:ehimaya/core/config/providers.dart';
import 'package:ehimaya/core/connectivity/connectivity.dart';
import 'package:ehimaya/core/ui/map_controls.dart';
import 'package:ehimaya/features/admin/app_features.dart';
import 'package:ehimaya/l10n/app_localizations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:latlong2/latlong.dart';

import '../helpers/phase5_fixtures.dart' show testConfig;

const _source = MapBackgroundSource(
  satellite: TileSource(
    tiles: ['http://sat.test/{z}/{y}/{x}.jpg'],
    attribution: 'Sentinel-2 cloudless',
    maxZoom: 15,
  ),
  labels: TileSource(
    tiles: ['http://labels.test/{z}/{x}/{y}.png'],
    attribution: 'CARTO',
    maxZoom: 20,
  ),
);

Future<MapController> _pump(
  WidgetTester tester, {
  bool online = true,
  Set<String> hidden = const {},
}) async {
  final controller = MapController();
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appConfigProvider.overrideWithValue(testConfig),
        onlineProvider.overrideWith((ref) => Stream.value(online)),
        shownFeaturesProvider.overrideWithValue(AppFeatures(hidden: hidden)),
        mapBackgroundSourceProvider.overrideWith(
          (ref) async =>
              online && !hidden.contains(satelliteFeature) ? _source : null,
        ),
      ],
      child: MaterialApp(
        locale: const Locale('ar'),
        localizationsDelegates: AppLocalizations.localizationsDelegates,
        supportedLocales: AppLocalizations.supportedLocales,
        home: Scaffold(
          body: SizedBox(
            height: 400,
            child: FlutterMap(
              mapController: controller,
              options: const MapOptions(
                initialCenter: LatLng(36.8, 10.18),
                initialZoom: 10,
              ),
              children: const [
                MapBase(),
                MapControls(home: LatLng(36.8, 10.18), homeZoom: 10),
              ],
            ),
          ),
        ),
      ),
    ),
  );
  await tester.pump();
  await tester.pump();
  return controller;
}

void main() {
  testWidgets('zooms, returns, and switches to the satellite and back', (
    tester,
  ) async {
    final map = await _pump(tester);
    await tester.tap(find.bySemanticsLabel('تكبير'));
    await tester.pump();
    expect(map.camera.zoom, 11);
    await tester.tap(find.bySemanticsLabel('تصغير'));
    await tester.tap(find.bySemanticsLabel('تصغير'));
    await tester.pump();
    expect(map.camera.zoom, 9);
    await tester.tap(find.bySemanticsLabel('العودة إلى منطقة العرض'));
    await tester.pump();
    expect(map.camera.zoom, 10);

    TileLayer layer() => tester.widget<TileLayer>(find.byType(TileLayer).first);
    expect(layer().urlTemplate, testConfig.mapTileUrl);
    await tester.tap(find.bySemanticsLabel('ساتيليت'));
    await tester.pump();
    expect(layer().urlTemplate, _source.satellite.tiles.first);
    expect(find.text('أسماء الأماكن'), findsOneWidget);
    await tester.tap(find.text('أسماء الأماكن'));
    await tester.pump();
    expect(find.byType(TileLayer), findsNWidgets(2));
    await tester.tap(find.bySemanticsLabel('خريطة'));
    await tester.pump();
    expect(layer().urlTemplate, testConfig.mapTileUrl);
  });

  testWidgets('offline: the chip says why and the street map stays', (
    tester,
  ) async {
    await _pump(tester, online: false);
    expect(find.text('دون إنترنت'), findsOneWidget);
    await tester.tap(find.bySemanticsLabel('ساتيليت'));
    await tester.pump();
    expect(
      tester.widget<TileLayer>(find.byType(TileLayer)).urlTemplate,
      testConfig.mapTileUrl,
    );
    // Let the chip's tooltip close.
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('closed by the administrator: no chip, the buttons stay', (
    tester,
  ) async {
    await _pump(tester, hidden: {satelliteFeature});
    expect(find.bySemanticsLabel('ساتيليت'), findsNothing);
    expect(find.bySemanticsLabel('تكبير'), findsOneWidget);
  });
}
