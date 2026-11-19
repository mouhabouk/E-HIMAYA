import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'kit.dart';
import 'reposition.dart';
import 'roster.dart';
import 'screens/address_warnings_screen.dart';
import 'screens/buildings_screen.dart';
import 'screens/field_map_screen.dart';
import 'screens/par_screen.dart';
import 'screens/report_life_card.dart';
import 'screens/unit_log_screen.dart';
import 'securings.dart';
import 'staff_api.dart';
import 'staff_controller.dart';
import 'training.dart';

/// The kinds the leader's phone reloads by name (tests/test_sync_registry.py
/// checks this list against the server's).
const staffSyncKinds = {
  'kit',
  'stock',
  'shift_exchange',
  'resource_request',
  'roster',
  'agent',
  'reposition',
  'unit',
  'unit_log',
  'par',
  'field_drawing',
  'field_symbol',
  'aw_marker',
  'building',
  'crisis',
  'hospital',
  'incident_site',
  'layer_feature',
  'layer',
  'programme_point',
  'securing',
  'report_template',
  'reference',
  'features',
  'setting',
};

/// Data sync (Yamen 2026-11-18): the leader's phone follows the system's single change feed
/// (`GET /api/v1/crew/sync/changes?surface=staff_app`) on the administrator's period, so a kit, a
/// roster, a hospital or an incident site updated on the dashboard reads the same here. An item says
/// what changed, never its content: each screen reloads through its own endpoint.
class StaffSyncFollower extends ConsumerStatefulWidget {
  const StaffSyncFollower({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<StaffSyncFollower> createState() => _StaffSyncFollowerState();
}

class _StaffSyncFollowerState extends ConsumerState<StaffSyncFollower> {
  String? _cursor;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    unawaited(_poll());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _poll() async {
    var every = 0;
    try {
      final j = await ref
          .read(staffApiProvider)
          .syncChangesJson(_cursor, 'staff_app');
      if (!mounted) return;
      final rule = j['rule'] as Map<String, dynamic>? ?? const {};
      final first = _cursor == null || j['reset'] == true;
      _cursor = j['cursor'] as String?;
      if (!first) _apply(j['items'] as List? ?? const []);
      every = rule['on'] == false
          ? 0
          : (rule['every_s'] as num?)?.toInt() ?? 20;
    } on CrewError {
      // The administrator hid the idea: no polling.
      every = 0;
    } on Object {
      // No network: try again on the default period.
      every = 20;
    }
    if (mounted && every > 0) {
      _timer = Timer(Duration(seconds: every < 5 ? 5 : every), () {
        unawaited(_poll());
      });
    }
  }

  void _apply(List<Object?> items) {
    final kinds = {
      for (final i in items)
        if (i is Map && i['kind'] is String) i['kind'] as String,
    };
    if (kinds.isEmpty) return;
    // A kind this build does not know yet (an idea added after it, named
    // «schema.table» by the server): everything on the phone reloads.
    final unknown = kinds.any((k) => !staffSyncKinds.contains(k));
    bool any(Set<String> these) => unknown || kinds.any(these.contains);
    if (any(const {'kit', 'stock'})) {
      ref
        ..invalidate(crewKitProvider)
        ..invalidate(vehicleKitProvider);
    }
    if (any(const {'shift_exchange', 'resource_request', 'roster', 'agent'})) {
      ref
        ..invalidate(rosterProvider)
        ..invalidate(crewProvider);
    }
    if (any(const {'reposition', 'unit'})) ref.invalidate(repositionsProvider);
    if (any(const {'unit_log'})) ref.invalidate(unitLogProvider);
    if (any(const {'par'})) {
      ref
        ..invalidate(parProvider)
        // OS25: «under control» comes from the team's report.
        ..invalidate(missionLifeProvider);
    }
    // OS26: a symbol drawn or removed on the field map, or the administrator's list of symbols.
    if (any(const {'field_drawing', 'field_symbol', 'par'})) {
      ref.invalidate(fieldMapProvider);
    }
    if (any(const {'aw_marker'})) ref.invalidate(missionWarningsProvider);
    if (any(const {'building', 'crisis'})) {
      ref.invalidate(crewBuildingsProvider);
    }
    // OS21: a securing changed by the room (resources, documents, level, report
    // returned) or closed.
    if (any(const {'securing'})) {
      ref
        ..invalidate(mySecuringsProvider)
        ..invalidate(securingProvider);
    }
    if (any(const {
      'hospital',
      'incident_site',
      'layer_feature',
      'layer',
      'programme_point',
      'report_template',
      'reference',
      'features',
      'setting',
    })) {
      unawaited(ref.read(staffControllerProvider.notifier).poll());
    }
    // OS16: the library, my lessons and their results (the library comes again only when its
    // revision changed).
    if (kinds.any((k) => k.startsWith('training_'))) {
      unawaited(ref.read(trainingControllerProvider.notifier).load());
    }
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
