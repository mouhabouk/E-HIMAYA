import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../mission_sheet.dart';
import '../prevention/sign_screen.dart' show SignaturePad;
import '../staff_api.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import '../staff_labels.dart';
import 'field_widgets.dart';

/// OS12 (docs/phase-os12/design-os12.md): the unit's activity sheet (ICS-214 style) on the leader's phone.
/// The system fills it from what the mission already holds; the leader adds what it could not know,
/// corrects an automatic line without erasing it, then confirms and signs once the vehicle is released.

class UnitLogLine {
  const UnitLogLine({
    required this.key,
    required this.at,
    required this.source,
    required this.text,
    this.kind,
    this.corrects,
    this.about = const [],
    this.author,
  });

  factory UnitLogLine.fromJson(Map<String, dynamic> j) => UnitLogLine(
    key: j['key'] as String,
    at: DateTime.parse(j['at'] as String),
    source: j['source'] as String,
    text: j['text'] as String? ?? '',
    kind: j['kind'] as String?,
    corrects: j['corrects'] as String?,
    about: [for (final a in (j['about'] as List? ?? const [])) a as String],
    author: j['author'] as String?,
  );

  final String key;
  final DateTime at;
  final String source;
  final String text;
  final String? kind;
  final String? corrects;
  final List<String> about;
  final String? author;
}

class UnitLogSheet {
  const UnitLogSheet({
    required this.unit,
    required this.leader,
    required this.since,
    required this.until,
    required this.state,
    required this.people,
    required this.vehicles,
    required this.lines,
    required this.addenda,
    required this.canAdd,
    required this.canConfirm,
    this.confirmedAt,
    this.digest,
  });

  factory UnitLogSheet.fromJson(Map<String, dynamic> j) {
    final c = j['confirmation'] as Map<String, dynamic>?;
    List<UnitLogLine> lines(Object? x) => [
      for (final l in (x as List? ?? const []))
        UnitLogLine.fromJson(l as Map<String, dynamic>),
    ];
    return UnitLogSheet(
      unit: j['unit'] as String,
      leader: j['leader'] as String?,
      since: DateTime.parse(j['since'] as String),
      until: j['until'] == null ? null : DateTime.parse(j['until'] as String),
      state: j['state'] as String,
      people: [
        for (final p in (j['people'] as List? ?? const []))
          (
            name: (p as Map)['name'] as String,
            rank: p['rank'] as String?,
            function: p['function'] as String?,
          ),
      ],
      vehicles: [
        for (final v in (j['vehicles'] as List? ?? const []))
          (
            label: (v as Map)['label'] as String,
            kind: v['kind_label'] as String? ?? '',
            used: [
              for (final u in (v['used'] as List? ?? const [])) u as String,
            ],
          ),
      ],
      lines: lines(j['lines']),
      addenda: lines(j['addenda']),
      canAdd: j['can_add'] == true,
      canConfirm: j['can_confirm'] == true,
      confirmedAt: c == null ? null : DateTime.parse(c['at'] as String),
      digest: c?['digest'] as String?,
    );
  }

  final String unit;
  final String? leader;
  final DateTime since;
  final DateTime? until;

  /// draft (the mission is on), review (released, waiting for the leader) or confirmed.
  final String state;
  final List<({String name, String? rank, String? function})> people;
  final List<({String label, String kind, List<String> used})> vehicles;
  final List<UnitLogLine> lines;
  final List<UnitLogLine> addenda;
  final bool canAdd;
  final bool canConfirm;
  final DateTime? confirmedAt;
  final String? digest;

  bool get confirmed => state == 'confirmed';

  /// The names a line may be about: the crew and the vehicles.
  List<String> get subjects => [
    for (final p in people) p.name,
    for (final v in vehicles) v.label,
  ];
}

/// The sheet of a mission's unit (a 404 when the account is not the unit's leader).
final unitLogProvider = FutureProvider.autoDispose.family<UnitLogSheet, String>(
  (ref, missionId) async {
    return UnitLogSheet.fromJson(
      await ref.watch(staffApiProvider).unitLog(missionId),
    );
  },
);

/// The kinds the leader picks from (the server's `LINE_KINDS`, `correction` aside).
const unitLogKinds = [
  'water_fuel',
  'crew_change',
  'injury',
  'equipment',
  'coordination',
  'rest',
  'other',
];

String unitLogKindLabel(AppLocalizations l10n, String kind) => switch (kind) {
  'water_fuel' => l10n.unitLogKindWaterFuel,
  'crew_change' => l10n.unitLogKindCrewChange,
  'injury' => l10n.unitLogKindInjury,
  'equipment' => l10n.unitLogKindEquipment,
  'coordination' => l10n.unitLogKindCoordination,
  'rest' => l10n.unitLogKindRest,
  'correction' => l10n.unitLogCorrection,
  _ => l10n.unitLogKindOther,
};

String unitLogSourceLabel(AppLocalizations l10n, String source) =>
    switch (source) {
      'vehicle' => l10n.unitLogSourceVehicle,
      'sitrep' => l10n.unitLogSourceSitrep,
      'par' => l10n.unitLogSourcePar,
      'leader' => l10n.unitLogSourceLeader,
      _ => l10n.unitLogSourceMission,
    };

Tone unitLogSourceTone(String source) => switch (source) {
  'vehicle' => Tone.sky,
  'sitrep' => Tone.purple,
  'par' => Tone.amber,
  'leader' => Tone.green,
  _ => Tone.slate,
};

String unitLogError(AppLocalizations l10n, String code) => switch (code) {
  'line_out_of_period' => l10n.unitLogOutOfPeriod,
  'line_text_required' => l10n.unitLogTextRequired,
  'unit_log_mission_open' => l10n.unitLogMissionOpen,
  'unit_log_confirmed' => l10n.unitLogConfirmedNote,
  _ => l10n.unitLogFailed,
};

/// The drawing as an SVG path in a 320 × 110 box, as the sheet prints it.
Future<String> unitLogSignaturePath(
  List<List<Offset>> strokes,
  Size size,
) async {
  final k = [
    320 / size.width,
    110 / size.height,
  ].reduce((a, b) => a < b ? a : b);
  String n(double v) => (v * k).toStringAsFixed(1);
  final out = StringBuffer();
  for (final s in strokes) {
    if (s.isEmpty) continue;
    out.write('M${n(s.first.dx)} ${n(s.first.dy)}');
    final rest = s.length == 1 ? [s.first + const Offset(0.5, 0.5)] : s.skip(1);
    for (final p in rest) {
      out.write(' L${n(p.dx)} ${n(p.dy)}');
    }
    out.write(' ');
  }
  return out.toString().trim();
}

/// The line on the mission screen: the state of the sheet; it opens the sheet.
class UnitLogCard extends ConsumerWidget {
  const UnitLogCard({super.key, required this.missionId});

  final String missionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(unitLogProvider(missionId)).value;
    if (s == null) return const SizedBox.shrink();
    final (tone, subtitle) = switch (s.state) {
      'confirmed' => (
        Tone.green,
        l10n.unitLogConfirmedAt(hhmm(s.confirmedAt ?? s.since)),
      ),
      'review' => (Tone.orange, l10n.unitLogReview),
      _ => (Tone.slate, l10n.unitLogDraft),
    };
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: NavCard(
        key: const Key('open-unit-log'),
        icon: Icons.assignment,
        tone: tone,
        title: l10n.unitLogTitle,
        subtitle: subtitle,
        onTap: () => push(context, UnitLogScreen(missionId: missionId)),
      ),
    );
  }
}

class UnitLogScreen extends ConsumerStatefulWidget {
  const UnitLogScreen({super.key, required this.missionId});

  final String missionId;

  @override
  ConsumerState<UnitLogScreen> createState() => _UnitLogScreenState();
}

class _UnitLogScreenState extends ConsumerState<UnitLogScreen> {
  bool _busy = false;

  Future<bool> _send(
    Future<Map<String, dynamic>> Function(StaffApi api) call,
  ) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      await call(ref.read(staffApiProvider));
      ref.invalidate(unitLogProvider(widget.missionId));
      return true;
    } on CrewError catch (e) {
      messenger.showSnackBar(
        SnackBar(content: Text(unitLogError(l10n, e.code))),
      );
      return false;
    } on Object {
      messenger.showSnackBar(SnackBar(content: Text(l10n.unitLogFailed)));
      return false;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// A line or a correction: the server's word and the administrator's key field_unit_log.line.
  bool _mayWrite(UnitLogSheet s) =>
      s.canAdd &&
      (ref.read(staffControllerProvider).me?.shows('field_unit_log.line') ??
          true);

  Future<void> _addLine(UnitLogSheet s, {UnitLogLine? correcting}) async {
    final line = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _LineSheet(sheet: s, correcting: correcting),
    );
    if (line == null) return;
    await _send((api) => api.unitLogLine(widget.missionId, line));
  }

  Future<void> _confirm() async {
    final signature = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _ConfirmSheet(),
    );
    if (signature == null) return;
    await _send((api) => api.unitLogConfirm(widget.missionId, signature));
  }

  Future<void> _print() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final result = await ref.read(openUnitLogProvider)(widget.missionId);
    final text = switch (result) {
      SheetResult.opened => null,
      SheetResult.openedSaved => l10n.staffMissionSheetSaved,
      SheetResult.noViewer => l10n.staffMissionSheetNoViewer,
      SheetResult.failed => l10n.unitLogFailed,
    };
    if (text != null) messenger.showSnackBar(SnackBar(content: Text(text)));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(unitLogProvider(widget.missionId));
    ref.watch(staffControllerProvider); // the keys of _mayWrite
    final s = async.value;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.unitLogTitle, subtitle: s?.unit),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (async.isLoading && s == null)
                  const Center(child: CircularProgressIndicator()),
                if (async.hasError && s == null) Text(l10n.unitLogFailed),
                if (s != null) ..._body(context, l10n, s),
              ],
            ),
          ),
        ],
      ),
      bottomNavigationBar: s == null || !(_mayWrite(s) || s.canConfirm)
          ? null
          : BottomActionBar(
              actions: [
                if (_mayWrite(s))
                  BarAction(
                    key: const Key('unit-log-add'),
                    icon: Icons.add,
                    label: s.confirmed ? l10n.unitLogAddendum : l10n.unitLogAdd,
                    tone: Tone.navy,
                    onPressed: _busy ? null : () => unawaited(_addLine(s)),
                  ),
                if (s.canConfirm)
                  BarAction(
                    key: const Key('unit-log-confirm'),
                    icon: Icons.draw,
                    label: l10n.unitLogConfirm,
                    tone: Tone.green,
                    onPressed: _busy ? null : () => unawaited(_confirm()),
                  ),
              ],
            ),
    );
  }

  List<Widget> _body(
    BuildContext context,
    AppLocalizations l10n,
    UnitLogSheet s,
  ) {
    final theme = Theme.of(context);
    final n = Neutrals.of(context);
    final corrections = <String, List<UnitLogLine>>{};
    for (final l in s.lines) {
      if (l.corrects != null) {
        (corrections[l.corrects!] ??= []).add(l);
      }
    }
    final mayCorrect = _mayWrite(s) && !s.confirmed;
    Widget line(UnitLogLine l, {bool sub = false}) => Padding(
      padding: EdgeInsetsDirectional.only(start: sub ? 24 : 0, bottom: 6),
      child: AppCard(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        borderColor: sub ? Tone.amber.colors(context).fill : null,
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              hhmm(l.at),
              style: theme.textTheme.titleSmall?.copyWith(
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Pill(
                    sub
                        ? l10n.unitLogCorrection
                        : unitLogSourceLabel(l10n, l.source),
                    tone: sub ? Tone.amber : unitLogSourceTone(l.source),
                  ),
                  const SizedBox(height: 4),
                  Text(l.text),
                  if (l.about.isNotEmpty || l.author != null)
                    Text(
                      [...l.about, ?l.author].join(' · '),
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: n.muted,
                      ),
                    ),
                ],
              ),
            ),
            if (mayCorrect && !sub && l.source != 'leader')
              IconButton(
                key: Key('unit-log-correct-${l.key}'),
                tooltip: l10n.unitLogCorrect,
                icon: const Icon(Icons.edit_note),
                onPressed: _busy
                    ? null
                    : () => unawaited(_addLine(s, correcting: l)),
              ),
          ],
        ),
      ),
    );
    final period = s.until == null
        ? '${hhmm(s.since)} →'
        : '${hhmm(s.since)} → ${hhmm(s.until!)}';
    return [
      AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(s.unit, style: theme.textTheme.titleMedium),
                ),
                Pill(
                  switch (s.state) {
                    'confirmed' => l10n.unitLogStateConfirmed,
                    'review' => l10n.unitLogStateReview,
                    _ => l10n.unitLogStateDraft,
                  },
                  tone: switch (s.state) {
                    'confirmed' => Tone.green,
                    'review' => Tone.orange,
                    _ => Tone.slate,
                  },
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text('${l10n.unitLogLeader}: ${s.leader ?? '—'}'),
            Text(period, textDirection: TextDirection.ltr),
            if (s.confirmed && s.digest != null)
              Text(
                l10n.unitLogDigest(s.digest!.substring(0, 16)),
                style: theme.textTheme.bodySmall?.copyWith(color: n.muted),
              ),
          ],
        ),
      ),
      const SizedBox(height: 12),
      SectionTitle(l10n.unitLogPeople),
      for (final p in s.people)
        Text(
          [p.name, ?p.rank, ?p.function].join(' · '),
          style: theme.textTheme.bodyMedium,
        ),
      const SizedBox(height: 12),
      SectionTitle(l10n.unitLogVehicles),
      for (final v in s.vehicles)
        Text(
          [
            '${v.label} ${v.kind}',
            if (v.used.isNotEmpty) v.used.join('، '),
          ].join(' · '),
        ),
      const SizedBox(height: 12),
      SectionTitle(l10n.unitLogLines),
      for (final l in s.lines.where((x) => x.corrects == null)) ...[
        line(l),
        for (final c in corrections[l.key] ?? const <UnitLogLine>[])
          line(c, sub: true),
      ],
      if (s.addenda.isNotEmpty) ...[
        const SizedBox(height: 12),
        SectionTitle(l10n.unitLogAddenda),
        for (final l in s.addenda) line(l),
      ],
      if (s.state == 'draft') ...[
        const SizedBox(height: 8),
        Text(l10n.unitLogMissionOpen, style: TextStyle(color: n.muted)),
      ],
      if (s.confirmed) ...[
        const SizedBox(height: 8),
        Text(l10n.unitLogConfirmedNote, style: TextStyle(color: n.muted)),
      ],
      const SizedBox(height: 12),
      NavCard(
        key: const Key('unit-log-print'),
        icon: Icons.print,
        tone: Tone.navy,
        title: l10n.unitLogPrint,
        onTap: () => unawaited(_print()),
      ),
    ];
  }
}

/// A new line: the time (now by default), what happened, about whom, and words when needed.
class _LineSheet extends StatefulWidget {
  const _LineSheet({required this.sheet, this.correcting});

  final UnitLogSheet sheet;
  final UnitLogLine? correcting;

  @override
  State<_LineSheet> createState() => _LineSheetState();
}

class _LineSheetState extends State<_LineSheet> {
  late DateTime _at;
  String? _kind;
  final _about = <String>{};
  final _text = TextEditingController();

  @override
  void initState() {
    super.initState();
    final c = widget.correcting;
    final until = widget.sheet.until;
    final now = DateTime.now();
    _at = c?.at ?? (until != null && until.isBefore(now) ? until : now);
    _kind = c == null ? null : 'correction';
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _pickTime() async {
    final local = _at.toLocal();
    final picked = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(local),
    );
    if (picked == null) return;
    var at = DateTime(
      local.year,
      local.month,
      local.day,
      picked.hour,
      picked.minute,
    );
    // Past midnight: the hour picked belongs to the day before.
    if (at.isAfter(DateTime.now())) at = at.subtract(const Duration(days: 1));
    setState(() => _at = at);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final kind = _kind;
    final needsText = kind == 'other' || kind == 'correction';
    final ready = kind != null && (!needsText || _text.text.trim().isNotEmpty);
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: 16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionTitle(
              widget.correcting == null ? l10n.unitLogAdd : l10n.unitLogCorrect,
            ),
            if (widget.correcting != null)
              Text(
                '${hhmm(widget.correcting!.at)} · ${widget.correcting!.text}',
              ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              key: const Key('unit-log-time'),
              onPressed: () => unawaited(_pickTime()),
              icon: const Icon(Icons.schedule),
              label: Text('${l10n.unitLogTime}: ${hhmm(_at)}'),
            ),
            if (widget.correcting == null) ...[
              const SizedBox(height: 12),
              Text(l10n.unitLogKind),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final k in unitLogKinds)
                    ChoiceChip(
                      key: Key('unit-log-kind-$k'),
                      label: Text(unitLogKindLabel(l10n, k)),
                      selected: _kind == k,
                      onSelected: (_) => setState(() => _kind = k),
                    ),
                ],
              ),
              if (widget.sheet.subjects.isNotEmpty) ...[
                const SizedBox(height: 12),
                Text(l10n.unitLogAbout),
                const SizedBox(height: 6),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final a in widget.sheet.subjects)
                      FilterChip(
                        label: Text(a),
                        selected: _about.contains(a),
                        onSelected: (on) => setState(
                          () => on ? _about.add(a) : _about.remove(a),
                        ),
                      ),
                  ],
                ),
              ],
            ],
            const SizedBox(height: 12),
            TextField(
              key: const Key('unit-log-text'),
              controller: _text,
              maxLength: 500,
              maxLines: 3,
              minLines: 1,
              onChanged: (_) => setState(() {}),
              decoration: InputDecoration(
                labelText: l10n.unitLogText,
                helperText: needsText ? l10n.unitLogTextRequired : null,
              ),
            ),
            const SizedBox(height: 8),
            FilledButton(
              key: const Key('unit-log-send'),
              onPressed: ready
                  ? () => Navigator.of(context).pop(<String, dynamic>{
                      'at': _at.toUtc().toIso8601String(),
                      'kind': kind,
                      if (_text.text.trim().isNotEmpty)
                        'text': _text.text.trim(),
                      'about': _about.toList(),
                      'corrects': ?widget.correcting?.key,
                    })
                  : null,
              child: Text(l10n.unitLogSend),
            ),
          ],
        ),
      ),
    );
  }
}

/// The statement and the drawn signature; nothing is sent before both.
class _ConfirmSheet extends StatefulWidget {
  const _ConfirmSheet();

  @override
  State<_ConfirmSheet> createState() => _ConfirmSheetState();
}

class _ConfirmSheetState extends State<_ConfirmSheet> {
  bool _true = false;
  String? _signature;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final signature = _signature;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SectionTitle(l10n.unitLogConfirm),
          CheckboxListTile(
            key: const Key('unit-log-statement'),
            value: _true,
            onChanged: (v) => setState(() => _true = v ?? false),
            title: Text(l10n.unitLogStatement),
            controlAffinity: ListTileControlAffinity.leading,
            contentPadding: EdgeInsets.zero,
          ),
          SignaturePad(
            key: const ValueKey('unit-log-pad'),
            png: null,
            enabled: true,
            encode: unitLogSignaturePath,
            onSigned: (s) => setState(() => _signature = s),
          ),
          const SizedBox(height: 8),
          FilledButton(
            key: const Key('unit-log-sign'),
            onPressed: _true && signature != null && signature.length >= 8
                ? () => Navigator.of(context).pop(signature)
                : null,
            child: Text(l10n.unitLogConfirm),
          ),
        ],
      ),
    );
  }
}
