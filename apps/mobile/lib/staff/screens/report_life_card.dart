import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../staff_controller.dart';
import '../staff_labels.dart';

/// One stage of the life of a report (OS25), as the server reads it from the times already kept.
class LifeStep {
  const LifeStep({
    required this.key,
    required this.state,
    this.at,
    this.since,
    this.lateAfterMin,
  });

  factory LifeStep.fromJson(Map<String, dynamic> j) => LifeStep(
    key: j['key'] as String,
    state: j['state'] as String,
    at: DateTime.tryParse(j['at'] as String? ?? '')?.toLocal(),
    since: DateTime.tryParse(j['since'] as String? ?? '')?.toLocal(),
    lateAfterMin: (j['late_after_min'] as num?)?.toInt(),
  );

  final String key;

  /// done, current, todo, skipped or failed.
  final String state;
  final DateTime? at;
  final DateTime? since;
  final int? lateAfterMin;

  int? waitedMin(DateTime now) =>
      since == null ? null : now.difference(since!).inMinutes;

  bool late(DateTime now) {
    final w = waitedMin(now);
    return state == 'current' &&
        w != null &&
        lateAfterMin != null &&
        w > lateAfterMin!;
  }
}

/// The report's line of a mission (the team's own steps are the mission's path, already on the screen).
class MissionLife {
  const MissionLife({required this.steps, required this.closed});

  factory MissionLife.fromJson(Map<String, dynamic> j) => MissionLife(
    steps: [
      for (final s in (j['steps'] as List? ?? const []))
        LifeStep.fromJson(s as Map<String, dynamic>),
    ],
    closed: j['closed'] as bool? ?? false,
  );

  final List<LifeStep> steps;
  final bool closed;
}

/// Read again when the mission moves (a step pressed here or by the room) and on the data sync.
final missionLifeProvider = FutureProvider.autoDispose
    .family<MissionLife, String>((ref, missionId) async {
      ref.watch(
        staffControllerProvider.select((s) => s.mission(missionId)?.status),
      );
      return MissionLife.fromJson(
        await ref.watch(staffApiProvider).missionLife(missionId),
      );
    });

String lifeStepLabel(AppLocalizations l10n, String key) => switch (key) {
  'received' => l10n.lifeReceived,
  'dispatched' => l10n.lifeDispatched,
  'en_route' => l10n.lifeEnRoute,
  'on_scene' => l10n.lifeOnScene,
  'controlled' => l10n.lifeControlled,
  'closed' => l10n.lifeClosed,
  _ => key,
};

/// «حياة البلاغ» in the mission card: whether a unit reached the scene first, whether the fire is under control.
/// Hidden with its idea; nothing shown without network.
class ReportLifeCard extends ConsumerWidget {
  const ReportLifeCard({super.key, required this.missionId});

  final String missionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final life = ref.watch(missionLifeProvider(missionId)).value;
    if (life == null || life.steps.isEmpty) return const SizedBox.shrink();
    final n = Neutrals.of(context);
    final now = DateTime.now();
    final green = Tone.green.colors(context).fill;
    final navy = Tone.navy.colors(context).fill;
    final orange = Tone.orange.colors(context).fill;
    final slate = Tone.slate.colors(context).fill;
    final red = Tone.red.colors(context).fill;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: AppCard(
        key: const Key('report-life'),
        padding: const EdgeInsets.fromLTRB(12, 12, 12, 10),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.timeline, color: navy),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    l10n.lifeTitle,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                if (life.closed)
                  Text(l10n.lifeReadOnly, style: TextStyle(color: n.muted)),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final s in life.steps)
                  Expanded(
                    child: Semantics(
                      label:
                          '${lifeStepLabel(l10n, s.key)} · ${switch (s.state) {
                            'done' => l10n.lifeStateDone,
                            'current' => s.late(now) ? l10n.lifeStateLate : l10n.lifeStateCurrent,
                            'skipped' => l10n.lifeStateSkipped,
                            'failed' => l10n.lifeStateFailed,
                            _ => l10n.lifeStateTodo,
                          }}',
                      excludeSemantics: true,
                      child: Column(
                        children: [
                          Container(
                            width: 18,
                            height: 18,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: switch (s.state) {
                                'done' => green,
                                'current' => s.late(now) ? orange : navy,
                                'skipped' => slate,
                                'failed' => red,
                                _ => n.card,
                              },
                              border: Border.all(
                                color: s.state == 'todo'
                                    ? n.line
                                    : Colors.transparent,
                                width: 2,
                              ),
                            ),
                            child: s.state == 'done'
                                ? const Icon(
                                    Icons.check,
                                    size: 12,
                                    color: Colors.white,
                                  )
                                : null,
                          ),
                          const SizedBox(height: 4),
                          Text(
                            lifeStepLabel(l10n, s.key),
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 11.5,
                              fontWeight: s.state == 'current'
                                  ? FontWeight.w700
                                  : FontWeight.w500,
                              color: s.state == 'todo' ? n.muted : n.ink,
                            ),
                          ),
                          if (s.at != null)
                            Text(
                              hhmm(s.at!),
                              style: TextStyle(fontSize: 11, color: n.muted),
                            )
                          else if (s.state == 'current' &&
                              s.waitedMin(now) != null)
                            Text(
                              l10n.lifeWaiting(s.waitedMin(now)!),
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: s.late(now) ? orange : navy,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
