import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'kit.dart';
import 'roster.dart';
import 'securings.dart';
import 'staff_api.dart';
import 'staff_controller.dart';
import 'training.dart';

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
        if (i is Map) i['kind'],
    };
    if (kinds.contains('kit')) {
      ref
        ..invalidate(crewKitProvider)
        ..invalidate(vehicleKitProvider);
    }
    if (kinds.contains('shift_exchange') ||
        kinds.contains('resource_request')) {
      ref
        ..invalidate(rosterProvider)
        ..invalidate(crewProvider);
    }
    // OS21: a securing changed by the room (resources, documents, level, report returned) or closed.
    if (kinds.contains('securing')) {
      ref
        ..invalidate(mySecuringsProvider)
        ..invalidate(securingProvider);
    }
    if (kinds.contains('hospital') ||
        kinds.contains('incident_site') ||
        kinds.contains('layer_feature')) {
      unawaited(ref.read(staffControllerProvider.notifier).poll());
    }
    // OS16: the library, my lessons and their results (the library comes again only when its
    // revision changed).
    if (kinds.any((k) => k is String && k.startsWith('training_'))) {
      unawaited(ref.read(trainingControllerProvider.notifier).load());
    }
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
