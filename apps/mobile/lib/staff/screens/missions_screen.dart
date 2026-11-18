import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/http/models.dart';
import '../../core/settings/settings_controller.dart';
import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../features/report/category_labels.dart';
import '../../l10n/app_localizations.dart';
import '../kit.dart';
import '../reposition.dart';
import '../roster.dart';
import '../securings.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import '../staff_labels.dart';
import '../staff_models.dart';
import '../survey.dart';
import '../training.dart';
import 'field_flow.dart';
import 'field_widgets.dart' show push;
import 'mission_screen.dart';
import 'staff_live_screen.dart';

/// Home of a shift: the vehicle, its missions, and the full-screen alert of a new order (F-STF-03).
class MissionsScreen extends ConsumerWidget {
  const MissionsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ringing = ref.watch(staffControllerProvider.select((s) => s.ringing));
    // Phase F: an agent of the crew reads; only the leader acknowledges.
    final readOnly = ref.watch(
      staffControllerProvider.select((s) => s.me?.readOnly ?? false),
    );
    if (ringing != null && !readOnly) return MissionAlert(mission: ringing);
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final c = ref.read(staffControllerProvider.notifier);
    final shift = s.me?.shift;
    final active = [
      for (final m in s.missions)
        if (m.active) m,
    ];
    final done = [
      for (final m in s.missions)
        if (!m.active) m,
    ];
    return Scaffold(
      appBar: StaffAppBar(
        title: shift?.vehicle.label ?? l10n.staffAppTitle,
        subtitle: shift == null
            ? null
            : [
                shift.vehicle.unitName,
                l10n.staffCrewCount(shift.crewSize),
              ].join(' · '),
        actions: [
          PopupMenuButton<String>(
            key: const Key('staff-menu'),
            onSelected: (v) =>
                unawaited(v == 'end' ? _endShift(context, ref) : c.signOut()),
            itemBuilder: (_) => [
              if (!readOnly && (s.me?.shows('field_shift.manage') ?? true))
                PopupMenuItem(
                  key: const Key('end-shift'),
                  value: 'end',
                  child: Text(l10n.staffEndShift),
                ),
              PopupMenuItem(value: 'out', child: Text(l10n.staffSignOut)),
            ],
          ),
        ],
      ),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: c.poll,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (shift != null)
                    NavCard(
                      icon: vehicleKindIcon(shift.vehicle.kind),
                      tone: Tone.green,
                      title: l10n.staffOnShift,
                      subtitle: [
                        shift.vehicle.unitName,
                        l10n.staffCrewCount(shift.crewSize),
                      ].join(' · '),
                    ),
                  if (!readOnly && (s.me?.shows('field_missions.open') ?? true))
                    NavCard(
                      key: const Key('open-mission'),
                      icon: Icons.add_location_alt,
                      tone: Tone.red,
                      title: l10n.staffOpenMission,
                      subtitle: l10n.staffOpenMissionSub,
                      onTap: () => push(context, const OpenMissionScreen()),
                    ),
                  // OS6: the kit of the vehicle and the leader's check at the start of the shift.
                  if (shift != null && (s.me?.shows('field_kit') ?? true)) ...[
                    const SizedBox(height: 8),
                    KitCard(leader: !readOnly && (s.me?.leader ?? true)),
                  ],
                  if (shift != null &&
                      (s.me?.shows('field_missions.reposition') ?? true)) ...[
                    const SizedBox(height: 12),
                    RepositionCards(
                      leader: !readOnly && (s.me?.leader ?? true),
                    ),
                  ],
                  // FS1: «مسح ميداني» for the agents assigned to a survey layer.
                  const SurveyCard(),
                  // OS21: the securings this leader commands in the field.
                  if (!readOnly &&
                      (s.me?.leader ?? true) &&
                      (s.me?.shows('field_securings') ?? true))
                    const SecuringCards(),
                  const SizedBox(height: 16),
                  SectionTitle(l10n.staffActiveMissions),
                  if (active.isEmpty)
                    AppCard(
                      key: const Key('no-missions'),
                      child: Text(l10n.staffNoMission),
                    ),
                  for (final m in active) _MissionTile(m),
                  // Yamen 2026-11-09: any agent on shift, the crew included, streams news from the
                  // field without a mission.
                  if (shift != null &&
                      (s.me?.shows('field_missions.news') ?? true))
                    Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: NavCard(
                        key: const Key('open-news-live'),
                        icon: Icons.videocam,
                        tone: Tone.red,
                        title: l10n.staffNews,
                        subtitle: l10n.staffNewsSub,
                        onTap: () =>
                            push(context, const StaffLiveScreen.news()),
                      ),
                    ),
                  if (done.isNotEmpty) ...[
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffRecentMissions),
                    for (final m in done) _MissionTile(m),
                  ],
                  // OS4: my duties, the swaps, the open shifts and the check-in, after the missions.
                  const SizedBox(height: 16),
                  const RosterCard(),
                  // OS16: «تكويني», my lessons and quizzes offline.
                  const TrainingCard(),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _endShift(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.staffEndShift),
        content: Text(l10n.staffEndShiftConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.actionCancel),
          ),
          FilledButton(
            key: const Key('end-shift-confirm'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.staffEndShift),
          ),
        ],
      ),
    );
    if (ok == true) {
      final done = await ref.read(staffControllerProvider.notifier).endShift();
      final error = ref.read(staffControllerProvider).error;
      if (!done && error != null && context.mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(crewErrorLabel(l10n, error))));
      }
    }
  }
}

class _MissionTile extends ConsumerWidget {
  const _MissionTile(this.m);

  final Mission m;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final code = ref.watch(localeCodeProvider);
    final cat = m.category ?? ReportCategory.other;
    final waiting = ref.watch(
      staffControllerProvider.select((s) => s.waiting(m.id)),
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: NavCard(
        key: Key('mission-${m.id}'),
        icon: categoryIcon(cat),
        tone: missionStatusTone(m.status),
        title: m.title ?? categoryLabel(l10n, cat),
        subtitle: [
          missionStatusLabel(l10n, m.status),
          placeOf(m, code),
          if (waiting) l10n.staffWaitingBadge,
        ].where((x) => x.isNotEmpty).join(' · '),
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => MissionScreen(missionId: m.id),
          ),
        ),
      ),
    );
  }
}

/// New order: covers the whole screen, vibrates, and stays until the leader acknowledges it.
/// Inside the open app; on a locked phone the mission push opens it full screen (phase P4d,
/// design §9.4).
class MissionAlert extends ConsumerStatefulWidget {
  const MissionAlert({super.key, required this.mission});

  final Mission mission;

  @override
  ConsumerState<MissionAlert> createState() => _MissionAlertState();
}

class _MissionAlertState extends ConsumerState<MissionAlert> {
  Timer? _buzz;

  @override
  void initState() {
    super.initState();
    unawaited(HapticFeedback.vibrate());
    _buzz = Timer.periodic(
      const Duration(seconds: 2),
      (_) => unawaited(HapticFeedback.vibrate()),
    );
  }

  @override
  void dispose() {
    _buzz?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final code = ref.watch(localeCodeProvider);
    final busy = ref.watch(staffControllerProvider.select((s) => s.busy));
    final m = widget.mission;
    final cat = m.category ?? ReportCategory.other;
    final place = placeOf(m, code);
    return Scaffold(
      key: const Key('mission-alert'),
      body: Column(
        children: [
          Semantics(
            liveRegion: true,
            child: HeroHeader(
              icon: categoryIcon(cat),
              title: l10n.staffNewMission,
              meta: [
                categoryLabel(l10n, cat),
                if (place.isNotEmpty) place,
              ].join(' · '),
            ),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                if (m.title != null)
                  Text(m.title!, style: Theme.of(context).textTheme.titleLarge),
                if (m.order != null) ...[
                  const SizedBox(height: 12),
                  SectionTitle(l10n.staffOrder),
                  AppCard(child: Text(m.order!)),
                ],
              ],
            ),
          ),
        ],
      ),
      bottomNavigationBar: BottomActionBar(
        actions: [
          BarAction(
            key: const Key('ack-mission'),
            label: l10n.staffAcknowledge,
            icon: Icons.check_circle,
            tone: Tone.red,
            onPressed: busy
                ? null
                : () => unawaited(
                    ref
                        .read(staffControllerProvider.notifier)
                        .acknowledge(m.id),
                  ),
          ),
        ],
      ),
    );
  }
}
