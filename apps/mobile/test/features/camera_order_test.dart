import 'package:dio/dio.dart';
import 'package:ehimaya/core/http/ehimaya_api.dart';
import 'package:ehimaya/core/http/models.dart';
import 'package:ehimaya/core/storage/app_prefs.dart';
import 'package:ehimaya/features/admin/app_features.dart';
import 'package:ehimaya/features/institution/early_warning_screen.dart';
import 'package:ehimaya/features/institution/institution_providers.dart';
import 'package:ehimaya/l10n/app_localizations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers/fake_http.dart';

/// The electronic form of the early-warning cameras, paid online (Yamen 2026-11-15).
const _grid = {
  'tiers': [
    {'devices': 1, 'year_tnd': 50},
    {'devices': 2, 'year_tnd': 90},
  ],
  'extra_device_year_tnd': 40,
  'bridge_tnd': 250,
};

Map<String, Object?> _overview({
  List<Object?> requests = const [],
  bool first = false,
}) => {
  'trial_available': first,
  'trial_months': 3,
  'bridge_paid': !first,
  'needs_bridge': first,
  'trial': first ? null : {'ends_at': '2026-01-01T00:00:00Z', 'days_left': 0},
  'cameras': const [],
  'licenses': const [],
  'requests': requests,
  'online_payment': true,
  'prices': _grid,
};

void main() {
  test('the form prices like the server: tiers, extra devices, pro rata', () {
    const prices = CameraPrices(_grid);
    expect(prices.lineMillimes(1, 12), 50000);
    expect(prices.lineMillimes(2, 12), 90000);
    expect(prices.lineMillimes(3, 12), 130000);
    expect(prices.lineMillimes(1, 6), 25000);
    expect(prices.lineMillimes(2, 24), 180000);
    expect(prices.lineMillimes(0, 12), 0);
  });

  test('an online request reads its amount, payment and lines', () {
    const r = CameraRequestRow({
      'id': 'r-1',
      'channel': 'online',
      'state': 'awaiting_payment',
      'amount_millimes': 90000,
      'lines': [
        {'count': 2, 'serials': <String>[], 'months': 12},
      ],
      'payment': {
        'id': 'p-1',
        'state': 'failed',
        'amount_millimes': 90000,
        'checkout_url': null,
      },
    });
    expect(r.online, isTrue);
    expect(r.lines.single.count, 2);
    expect(r.payment!.state, 'failed');
  });

  testWidgets(
    'the owner sees the prices, fills the form and is sent to the payment page',
    (tester) async {
      final opened = <Uri>[];
      final adapter = FakeAdapter((req) {
        if (req.path.endsWith('/camera-orders')) {
          return const FakeResponse(
            201,
            json: {
              'request': {
                'id': 'r-9',
                'channel': 'online',
                'state': 'awaiting_payment',
                'amount_millimes': 130000,
                'lines': [
                  {'count': 3, 'serials': <String>[], 'months': 12},
                ],
              },
              'payment': {
                'id': 'p-9',
                'state': 'created',
                'amount_millimes': 130000,
                'checkout_url': 'https://pay.test/p-9',
              },
            },
          );
        }
        return FakeResponse(200, json: _overview());
      });
      final api = EHimayaApi(
        Dio(BaseOptions(baseUrl: 'http://api.test'))
          ..httpClientAdapter = adapter,
      );
      SharedPreferences.setMockInitialValues({});
      final sp = await SharedPreferences.getInstance();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            apiProvider.overrideWithValue(api),
            sharedPreferencesProvider.overrideWithValue(sp),
            myOrgRoleProvider('o-1').overrideWithValue('admin'),
            urlOpenerProvider.overrideWithValue((url) async {
              opened.add(url);
              return true;
            }),
          ],
          child: const MaterialApp(
            locale: Locale('en'),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: EarlyWarningScreen(orgId: 'o-1'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('ew-prices')), findsOneWidget);
      expect(
        find.textContaining('2 devices, one year: 90.000 TND'),
        findsOneWidget,
      );
      expect(
        find.textContaining('once per institution and per device'),
        findsOneWidget,
      );

      await tester.tap(find.byKey(const Key('ew-order')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('ew-order-more-0')));
      await tester.tap(find.byKey(const Key('ew-order-more-0')));
      await tester.pumpAndSettle();
      expect(find.text('Total: 130.000 TND'), findsOneWidget);
      // The bridge is already paid: no bridge in this form.
      expect(find.byKey(const Key('ew-bridge-terms')), findsNothing);
      await tester.ensureVisible(find.byKey(const Key('ew-accept')));
      await tester.tap(find.byKey(const Key('ew-accept')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const Key('ew-pay')));
      await tester.tap(find.byKey(const Key('ew-pay')));
      await tester.pumpAndSettle();

      final sent = adapter.requests.firstWhere(
        (r) => r.path.endsWith('/camera-orders'),
      );
      expect(sent.json, {
        'lines': [
          {'count': 3, 'serials': <String>[], 'months': 12},
        ],
        'accept_terms': true,
      });
      expect(opened, [Uri.parse('https://pay.test/p-9')]);
    },
  );

  testWidgets(
    'the first purchase: the bridge, the free months stated, the terms accepted before paying',
    (tester) async {
      final adapter = FakeAdapter((req) {
        if (req.path.endsWith('/camera-orders')) {
          return const FakeResponse(
            201,
            json: {
              'request': {
                'id': 'r-1',
                'channel': 'online',
                'bridge': true,
                'state': 'awaiting_payment',
                'amount_millimes': 250000,
                'lines': <Object?>[],
              },
              'payment': {
                'id': 'p-1',
                'state': 'created',
                'amount_millimes': 250000,
                'checkout_url': 'https://pay.test/p-1',
              },
            },
          );
        }
        return FakeResponse(200, json: _overview(first: true));
      });
      final api = EHimayaApi(
        Dio(BaseOptions(baseUrl: 'http://api.test'))
          ..httpClientAdapter = adapter,
      );
      SharedPreferences.setMockInitialValues({});
      final sp = await SharedPreferences.getInstance();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            apiProvider.overrideWithValue(api),
            sharedPreferencesProvider.overrideWithValue(sp),
            myOrgRoleProvider('o-1').overrideWithValue('admin'),
            urlOpenerProvider.overrideWithValue((url) async => true),
          ],
          child: const MaterialApp(
            locale: Locale('en'),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: EarlyWarningScreen(orgId: 'o-1'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        find.textContaining('First buy the bridge (250.000 TND, once)'),
        findsOneWidget,
      );

      await tester.tap(find.byKey(const Key('ew-order')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('ew-bridge-terms')), findsOneWidget);
      expect(find.textContaining('free for 3 months'), findsWidgets);
      expect(find.text('Total: 250.000 TND'), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('ew-pay')));
      expect(
        tester
            .widget<ButtonStyleButton>(find.byKey(const Key('ew-pay')))
            .enabled,
        isFalse,
      );
      await tester.ensureVisible(find.byKey(const Key('ew-accept')));
      await tester.tap(find.byKey(const Key('ew-accept')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const Key('ew-pay')));
      await tester.tap(find.byKey(const Key('ew-pay')));
      await tester.pumpAndSettle();
      final sent = adapter.requests.firstWhere(
        (r) => r.path.endsWith('/camera-orders'),
      );
      expect(sent.json, {'lines': <Object?>[], 'accept_terms': true});
    },
  );

  testWidgets(
    'a silent bridge shows under its camera, with the institution\'s responsibility',
    (tester) async {
      final view = _overview()
        ..['cameras'] = [
          {
            'id': 'c-1',
            'label': 'Warehouse',
            'serial_number': 'DS2TD1',
            'origin': 'org',
            'monitored_by': 'owner',
            'status': 'live',
            'state': 'active',
            'until': '2027-01-01T00:00:00Z',
            'bridge_seen_at': '2026-11-15T00:00:00Z',
            'bridge_offline': 'silent',
            'bridge_offline_at': '2026-11-15T00:15:00Z',
            'created_at': '2026-11-01T00:00:00Z',
          },
        ];
      final adapter = FakeAdapter((req) => FakeResponse(200, json: view));
      final api = EHimayaApi(
        Dio(BaseOptions(baseUrl: 'http://api.test'))
          ..httpClientAdapter = adapter,
      );
      SharedPreferences.setMockInitialValues({});
      final sp = await SharedPreferences.getInstance();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            apiProvider.overrideWithValue(api),
            sharedPreferencesProvider.overrideWithValue(sp),
            myOrgRoleProvider('o-1').overrideWithValue('admin'),
          ],
          child: const MaterialApp(
            locale: Locale('en'),
            localizationsDelegates: AppLocalizations.localizationsDelegates,
            supportedLocales: AppLocalizations.supportedLocales,
            home: EarlyWarningScreen(orgId: 'o-1'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.byKey(const Key('ew-camera-c-1')),
        200,
      );
      expect(find.text('Bridge offline'), findsOneWidget);
      expect(
        find.textContaining('The Civil Protection is not told'),
        findsOneWidget,
      );
    },
  );

  // قاعدة الأزرار (Yamen 2026-11-19): the system administrator withholds adding a camera by its own key.
  testWidgets('adding a camera follows its catalogue key', (tester) async {
    final api = EHimayaApi(
      Dio(BaseOptions(baseUrl: 'http://api.test'))
        ..httpClientAdapter = FakeAdapter(
          (_) => FakeResponse(200, json: _overview()),
        ),
    );
    SharedPreferences.setMockInitialValues({});
    final sp = await SharedPreferences.getInstance();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          apiProvider.overrideWithValue(api),
          sharedPreferencesProvider.overrideWithValue(sp),
          myOrgRoleProvider('o-1').overrideWithValue('admin'),
          shownFeaturesProvider.overrideWithValue(
            const AppFeatures(hidden: {'portal_cameras.add'}),
          ),
        ],
        child: const MaterialApp(
          locale: Locale('en'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: EarlyWarningScreen(orgId: 'o-1'),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('ew-add')), findsNothing);
    expect(find.byKey(const Key('ew-order')), findsNothing);
    expect(find.byKey(const Key('ew-request')), findsNothing);
    expect(find.byKey(const Key('ew-redeem')), findsOneWidget);
  });
}
