import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/http/api_client.dart';
import '../../core/logging/log.dart';
import '../charter/charter_controller.dart';
import '../guide/guide_providers.dart';
import '../institution/institution_providers.dart';
import '../places/places_providers.dart';
import '../tips/tips_providers.dart';

final _log = logger('data_sync');

/// Kinds of the system's change feed that move a place of the public map.
const _placeKinds = {'layer', 'layer_feature', 'beach', 'hospital'};

/// The kinds the citizen app reloads (tests/test_sync_registry.py checks them against the server's public kinds):
/// the public map, the institution cards of the reader, and the emergency guide and safety tips, which the app keeps
/// a local copy of and used to refresh only when it started.
const citizenSyncKinds = {..._placeKinds, 'org', 'guide', 'tips'};

/// Data sync (Yamen 2026-11-18): the citizen app and its institution space follow the system's
/// single change feed (`GET /api/v1/sync/changes?surface=citizen_app`). A place of the public map
/// or an institution card updated anywhere (dashboard, mapping team, portal) is read again at
/// start (once the charter is accepted), each time the app comes back to the front, and on the period the administrator set; an
/// item says what changed, never its content: each screen reloads through its own endpoint.
class DataSyncFollower extends ConsumerStatefulWidget {
  const DataSyncFollower({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<DataSyncFollower> createState() => _DataSyncFollowerState();
}

class _DataSyncFollowerState extends ConsumerState<DataSyncFollower>
    with WidgetsBindingObserver {
  String? _cursor;
  Timer? _timer;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    // Nothing is sent before the charter is accepted (privacy): the follow starts then.
    ref.listenManual(charterAcceptedProvider, (_, accepted) {
      if (accepted) unawaited(_poll());
    }, fireImmediately: true);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      unawaited(_poll());
    } else if (state == AppLifecycleState.paused) {
      _timer?.cancel();
    }
  }

  Future<void> _poll() async {
    if (_busy || !ref.read(charterAcceptedProvider)) return;
    _busy = true;
    _timer?.cancel();
    var every = 0;
    try {
      final r = await ref
          .read(apiDioProvider)
          .get<Object?>(
            '/api/v1/sync/changes',
            queryParameters: {'surface': 'citizen_app', 'since': ?_cursor},
          );
      final body = r.data;
      if (!mounted || body is! Map || body['cursor'] is! String) return;
      final rule = body['rule'];
      if (rule is! Map || rule['on'] == false) return;
      final first = _cursor == null || body['reset'] == true;
      _cursor = body['cursor'] as String;
      if (!first) _apply(body['items'] as List? ?? const []);
      every = (rule['every_s'] as num?)?.toInt() ?? 0;
    } on Object catch (e) {
      // No network, or the administrator hid the idea: no timer, the next resume tries again.
      _log.info('sync not read: $e');
    } finally {
      _busy = false;
    }
    if (mounted && every > 0) {
      _timer = Timer(Duration(seconds: every < 5 ? 5 : every), () {
        unawaited(_poll());
      });
    }
  }

  void _apply(List<Object?> items) {
    var places = false;
    var guide = false;
    var tips = false;
    for (final i in items) {
      if (i is! Map) continue;
      final kind = i['kind'];
      final id = i['id'];
      if (_placeKinds.contains(kind)) places = true;
      if (kind == 'guide') guide = true;
      if (kind == 'tips') tips = true;
      if (kind == 'org' && id is String) {
        ref
          ..invalidate(orgSummaryProvider(id))
          ..invalidate(orgCardProvider(id))
          ..invalidate(orgEquipmentProvider(id))
          ..invalidate(orgFeaturesProvider(id))
          ..invalidate(orgMembersProvider(id))
          ..invalidate(orgCertificatesProvider(id));
        // Invalidating a provider nobody reads does nothing.
        ref.invalidate(myOrgsProvider);
      }
    }
    // The places show the offline copy at once, then read the server again (ETag).
    if (places) ref.invalidate(placesProvider);
    // The local copies of the guide and the tips read the server again (ETag): no one keeps an old version.
    if (guide) unawaited(ref.read(emergencyGuideProvider.notifier).refresh());
    if (tips) unawaited(ref.read(safetyTipsProvider.notifier).refresh());
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
