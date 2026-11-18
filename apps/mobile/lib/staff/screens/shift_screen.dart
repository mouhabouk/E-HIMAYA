import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../kit.dart';
import '../prevention/visits_screen.dart';
import '../roster.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import '../staff_labels.dart';
import '../staff_models.dart';
import '../survey.dart';
import '../training.dart';
import 'field_widgets.dart';

/// F-STF-02: the leader takes a vehicle of the gouvernorat and gives the crew size.
class ShiftScreen extends ConsumerStatefulWidget {
  const ShiftScreen({super.key});

  @override
  ConsumerState<ShiftScreen> createState() => _ShiftScreenState();
}

class _ShiftScreenState extends ConsumerState<ShiftScreen> {
  late Future<List<CrewVehicle>> _vehicles;
  late Future<List<CrewAgent>> _agents;
  CrewVehicle? _chosen;
  int _crew = 4;
  final _names = TextEditingController();

  /// Phase F: the activated agents the leader puts on the shift (they read its missions).
  final _picked = <String>{};

  bool get _readOnly => ref.read(staffControllerProvider).me?.readOnly ?? false;

  @override
  void initState() {
    super.initState();
    final c = ref.read(staffControllerProvider.notifier);
    _vehicles = _readOnly ? Future.value(const []) : c.vehicles();
    _agents = _readOnly ? Future.value(const []) : c.crewAgents();
  }

  @override
  void dispose() {
    _names.dispose();
    super.dispose();
  }

  void _reload() {
    final c = ref.read(staffControllerProvider.notifier);
    if (_readOnly) {
      unawaited(c.refresh());
      return;
    }
    setState(() {
      _vehicles = c.vehicles();
      _agents = c.crewAgents();
    });
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final c = ref.read(staffControllerProvider.notifier);
    final chosen = _chosen;
    return Scaffold(
      appBar: StaffAppBar(
        title: l10n.staffShiftTitle,
        subtitle: s.me?.name,
        actions: [
          PopupMenuButton<String>(
            key: const Key('staff-menu'),
            onSelected: (_) => unawaited(c.signOut()),
            itemBuilder: (_) => [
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
              onRefresh: () async => _reload(),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (s.me?.name != null)
                    Text(
                      l10n.staffHello(s.me!.name!),
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  if ((s.me?.inspector ?? false) &&
                      (s.me?.shows('field_prevention') ?? true))
                    NavCard(
                      key: const Key('open-visits'),
                      icon: Icons.fact_check,
                      tone: Tone.navy,
                      title: l10n.prevVisitsTitle,
                      onTap: () =>
                          push(context, const PreventionVisitsScreen()),
                    ),
                  // OS4: my duties, the swaps, the open shifts and the check-in.
                  const SizedBox(height: 8),
                  const RosterCard(),
                  const TrainingCard(),
                  // FS1: «مسح ميداني» for the agents assigned to a survey layer.
                  const SurveyCard(),
                  if (s.me?.readOnly ?? false) ...[
                    const SizedBox(height: 8),
                    AppCard(
                      key: const Key('agent-waiting'),
                      child: Text(l10n.staffAgentWaitShift),
                    ),
                  ] else ...[
                    const SizedBox(height: 8),
                    SectionTitle(l10n.staffChooseVehicle),
                    FutureBuilder<List<CrewVehicle>>(
                      future: _vehicles,
                      builder: (context, snap) {
                        if (snap.connectionState != ConnectionState.done) {
                          return const Padding(
                            padding: EdgeInsets.all(24),
                            child: Center(child: CircularProgressIndicator()),
                          );
                        }
                        final list = snap.data ?? const <CrewVehicle>[];
                        if (list.isEmpty) {
                          return AppCard(child: Text(l10n.staffNoVehicles));
                        }
                        return Column(
                          children: [
                            for (final v in list)
                              Padding(
                                padding: const EdgeInsets.only(bottom: 8),
                                child: ChoiceTile(
                                  key: Key('vehicle-${v.id}'),
                                  icon: vehicleKindIcon(v.kind),
                                  tone: v.onShift ? Tone.slate : Tone.navy,
                                  title: v.label,
                                  caption: [
                                    vehicleKindLabel(l10n, v.kind),
                                    v.unitName,
                                    if (v.onShift) l10n.staffVehicleTaken,
                                  ].join(' · '),
                                  selected: chosen?.id == v.id,
                                  onTap: v.onShift
                                      ? null
                                      : () => setState(() => _chosen = v),
                                ),
                              ),
                            // OS6: the kit of the vehicle chosen, before the shift starts.
                            if (chosen != null &&
                                (s.me?.shows('field_kit') ?? true))
                              VehicleKitPill(chosen.id),
                          ],
                        );
                      },
                    ),
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffCrewSize),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        IconButton.filledTonal(
                          key: const Key('crew-minus'),
                          tooltip: l10n.staffLess,
                          iconSize: 32,
                          onPressed: _crew > 1
                              ? () => setState(() => _crew--)
                              : null,
                          icon: const Icon(Icons.remove),
                        ),
                        Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 24),
                          child: Semantics(
                            liveRegion: true,
                            label: l10n.staffCrewCount(_crew),
                            excludeSemantics: true,
                            child: Text(
                              '$_crew',
                              key: const Key('crew-size'),
                              style: Theme.of(context).textTheme.displaySmall,
                            ),
                          ),
                        ),
                        IconButton.filledTonal(
                          key: const Key('crew-plus'),
                          tooltip: l10n.staffMore,
                          iconSize: 32,
                          onPressed: _crew < 20
                              ? () => setState(() => _crew++)
                              : null,
                          icon: const Icon(Icons.add),
                        ),
                      ],
                    ),
                    FutureBuilder<List<CrewAgent>>(
                      future: _agents,
                      builder: (context, snap) {
                        final agents = snap.data ?? const <CrewAgent>[];
                        if (agents.isEmpty) return const SizedBox.shrink();
                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const SizedBox(height: 12),
                            SectionTitle(l10n.staffCrewAgents),
                            Wrap(
                              spacing: 8,
                              runSpacing: 6,
                              children: [
                                for (final a in agents)
                                  FilterChip(
                                    key: Key('crew-agent-${a.id}'),
                                    label: Text(a.name),
                                    selected: _picked.contains(a.id),
                                    onSelected: (v) => setState(() {
                                      v
                                          ? _picked.add(a.id)
                                          : _picked.remove(a.id);
                                      if (_crew < _picked.length + 1) {
                                        _crew = _picked.length + 1;
                                      }
                                    }),
                                  ),
                              ],
                            ),
                          ],
                        );
                      },
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      key: const Key('crew-names'),
                      controller: _names,
                      maxLength: 300,
                      decoration: InputDecoration(
                        labelText: l10n.staffCrewNames,
                        helperText: l10n.staffOptional,
                      ),
                    ),
                    if (s.error != null) ...[
                      const SizedBox(height: 8),
                      Text(
                        crewErrorLabel(l10n, s.error!),
                        key: const Key('staff-error'),
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
      bottomNavigationBar:
          (s.me?.readOnly ?? false) ||
              !(s.me?.shows('field_shift.manage') ?? true)
          ? null
          : BottomActionBar(
              actions: [
                BarAction(
                  key: const Key('start-shift'),
                  label: l10n.staffStartShift,
                  icon: Icons.play_arrow,
                  tone: Tone.green,
                  onPressed: chosen == null || s.busy
                      ? null
                      : () async {
                          if (!await c.startShift(
                            chosen,
                            _crew,
                            _names.text,
                            crewAgentIds: _picked.toList(),
                          )) {
                            _reload();
                          }
                        },
                ),
              ],
            ),
    );
  }
}
