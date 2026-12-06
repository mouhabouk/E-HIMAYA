import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/http/models.dart';
import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../features/report/category_labels.dart';
import '../../l10n/app_localizations.dart';
import '../partner_body_models.dart';
import '../staff_api.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';

/// The member's representations, asked again on every pull.
final bodySeatsProvider = FutureProvider.autoDispose<List<BodySeat>>(
  (ref) => ref.read(staffApiProvider).bodySeats(),
);

/// One representation: the reports routed to it and the updates it reads.
final bodySeatDetailProvider = FutureProvider.autoDispose
    .family<(List<BodyRouted>, List<BodySeatUpdate>), String>((
      ref,
      seatId,
    ) async {
      final api = ref.read(staffApiProvider);
      return (
        await api.bodySeatIncidents(seatId),
        await api.bodySeatUpdates(seatId),
      );
    });

/// The category of a routed intervention in the member's language (the seats and the partner app's map).
String bodyCategoryLabel(AppLocalizations l10n, String wire) {
  for (final c in ReportCategory.values) {
    if (c.wire == wire) return categoryLabel(l10n, c);
  }
  return wire;
}

String _means(AppLocalizations l10n, String key) => switch (key) {
  'personnel' => l10n.bodySeatsMeansPersonnel,
  'vehicles' => l10n.bodySeatsMeansVehicles,
  'aircraft' => l10n.bodySeatsMeansAircraft,
  'boats' => l10n.bodySeatsMeansBoats,
  _ => l10n.bodySeatsMeansMachines,
};

/// Partner bodies' representations in the crisis committee (0156): the member's representation
/// on an open crisis axis, scoped to its body, sub-unit and field. It reads the reports routed to
/// its field (and records their receipt), its own updates and the other bodies' shared ones, and
/// posts its structured updates. The buttons follow the catalogue keys `partner_body_seats.*`.
class PartnerBodySeatsScreen extends ConsumerWidget {
  const PartnerBodySeatsScreen({super.key, required this.me});

  final BodyMe me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(bodySeatsProvider);
    final seats = async.asData?.value;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.bodySeatsTitle, subtitle: me.bodyName),
      body: RefreshIndicator(
        onRefresh: () async {
          await ref
              .refresh(bodySeatsProvider.future)
              .then<void>((_) {}, onError: (_) {});
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(l10n.bodySeatsIntro),
            const SizedBox(height: 12),
            if (async.isLoading && seats == null)
              const Center(child: CircularProgressIndicator()),
            if (async.hasError)
              AppCard(
                color: Tone.amber.colors(context).tint,
                child: Text(l10n.staffOffline),
              ),
            if (seats != null && seats.isEmpty)
              Text(l10n.bodySeatsEmpty, key: const Key('body-seats-empty')),
            for (final s in seats ?? const <BodySeat>[])
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: _SeatCard(seat: s, me: me),
              ),
          ],
        ),
      ),
    );
  }
}

class _SeatCard extends ConsumerStatefulWidget {
  const _SeatCard({required this.seat, required this.me});

  final BodySeat seat;
  final BodyMe me;

  @override
  ConsumerState<_SeatCard> createState() => _SeatCardState();
}

class _SeatCardState extends ConsumerState<_SeatCard> {
  bool _writing = false;
  bool _busy = false;
  String? _error;
  final _done = TextEditingController();
  final _needs = TextEditingController();
  final _difficulties = TextEditingController();
  final _tally = TextEditingController();
  final Map<String, TextEditingController> _counts = {
    for (final k in bodySeatMeans) k: TextEditingController(),
  };
  String _visibility = 'shared';

  @override
  void dispose() {
    _done.dispose();
    _needs.dispose();
    _difficulties.dispose();
    _tally.dispose();
    for (final c in _counts.values) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _receive(BodyRouted r) async {
    setState(() => _busy = true);
    try {
      await ref
          .read(staffApiProvider)
          .bodySeatReceipt(widget.seat.id, r.incidentId);
      ref.invalidate(bodySeatDetailProvider(widget.seat.id));
    } on CrewError catch (e) {
      setState(() => _error = e.code);
    } on Object {
      setState(() => _error = 'network');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _post() async {
    final l10n = AppLocalizations.of(context);
    String? text(TextEditingController c) =>
        c.text.trim().isEmpty ? null : c.text.trim();
    final parts = [_done, _needs, _difficulties, _tally].map(text);
    final means = {
      for (final e in _counts.entries) e.key: int.tryParse(e.value.text) ?? 0,
    };
    if (parts.every((p) => p == null) && means.values.every((n) => n == 0)) {
      setState(() => _error = l10n.bodySeatsEmptyUpdate);
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(staffApiProvider).postBodySeatUpdate(widget.seat.id, {
        'done': text(_done),
        'needs': text(_needs),
        'difficulties': text(_difficulties),
        'tally': text(_tally),
        'means': means,
        'visibility': _visibility,
      });
      for (final c in [
        _done,
        _needs,
        _difficulties,
        _tally,
        ..._counts.values,
      ]) {
        c.clear();
      }
      setState(() => _writing = false);
      ref.invalidate(bodySeatDetailProvider(widget.seat.id));
    } on CrewError catch (e) {
      setState(() => _error = l10n.bodyAppRefused(e.code));
    } on Object {
      setState(() => _error = l10n.staffOffline);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = widget.seat;
    final detail = ref.watch(bodySeatDetailProvider(s.id)).asData?.value;
    final canReceive = widget.me.shows('partner_body_seats.receipt');
    final canPost = widget.me.shows('partner_body_seats.update');
    final textTheme = Theme.of(context).textTheme;
    return AppCard(
      key: Key('body-seat-${s.id}'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              Pill(
                s.route == 'request'
                    ? l10n.bodySeatsRequest
                    : l10n.bodySeatsInfo,
                tone: s.route == 'request' ? Tone.orange : Tone.sky,
              ),
              Text('${s.axisNumber} · ${s.axisName}'),
            ],
          ),
          if (s.subUnit != null) ...[
            const SizedBox(height: 4),
            Text(l10n.bodyAppSubUnit(s.subUnit!)),
          ],
          if (s.zoneLabel != null) Text(s.zoneLabel!),
          const SizedBox(height: 8),
          Text(l10n.bodySeatsRouted, style: textTheme.titleSmall),
          if (detail != null && detail.$1.isEmpty) Text(l10n.bodySeatsNoRouted),
          for (final r in detail?.$1 ?? const <BodyRouted>[])
            ListTile(
              key: Key('body-routed-${r.incidentId}'),
              contentPadding: EdgeInsets.zero,
              title: Text(
                [
                  bodyCategoryLabel(l10n, r.category),
                  if (r.delegation != null) r.delegation!,
                ].join(' · '),
              ),
              subtitle: Text(
                r.mode == 'request'
                    ? l10n.bodySeatsRequest
                    : l10n.bodySeatsInfo,
              ),
              trailing: r.receivedAt != null
                  ? Pill(l10n.bodySeatsReceived, tone: Tone.green)
                  : canReceive
                  ? OutlinedButton(
                      key: Key('body-receive-${r.incidentId}'),
                      onPressed: _busy ? null : () => unawaited(_receive(r)),
                      child: Text(l10n.bodySeatsReceive),
                    )
                  : null,
            ),
          const SizedBox(height: 8),
          Text(l10n.bodySeatsUpdates, style: textTheme.titleSmall),
          if (detail != null && detail.$2.isEmpty)
            Text(l10n.bodySeatsNoUpdates),
          for (final u in detail?.$2 ?? const <BodySeatUpdate>[])
            Padding(
              key: Key('body-update-${u.id}'),
              padding: const EdgeInsets.only(top: 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    [u.bodyName, if (u.subUnit != null) u.subUnit!].join(' · '),
                    style: textTheme.labelLarge,
                  ),
                  if (u.done != null) Text('${l10n.bodySeatsDone}: ${u.done}'),
                  if (u.needs != null)
                    Text('${l10n.bodySeatsNeeds}: ${u.needs}'),
                  if (u.difficulties != null)
                    Text('${l10n.bodySeatsDifficulties}: ${u.difficulties}'),
                  if (u.tally != null)
                    Text('${l10n.bodySeatsTally}: ${u.tally}'),
                  if (u.means.values.any((n) => n > 0))
                    Text(
                      '${l10n.bodySeatsMeans}: ${[for (final e in u.means.entries)
                        if (e.value > 0) '${_means(l10n, e.key)} ${e.value}'].join('، ')}',
                    ),
                ],
              ),
            ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                _error!,
                key: const Key('body-seat-error'),
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          if (canPost && !_writing)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: FilledButton.icon(
                key: Key('body-seat-post-${s.id}'),
                onPressed: () => setState(() => _writing = true),
                icon: const Icon(Icons.add),
                label: Text(l10n.bodySeatsPost),
              ),
            ),
          if (canPost && _writing) ..._form(l10n),
        ],
      ),
    );
  }

  List<Widget> _form(AppLocalizations l10n) => [
    const SizedBox(height: 8),
    for (final (key, label, c) in [
      ('done', l10n.bodySeatsDone, _done),
      ('needs', l10n.bodySeatsNeeds, _needs),
      ('difficulties', l10n.bodySeatsDifficulties, _difficulties),
      ('tally', l10n.bodySeatsTally, _tally),
    ])
      Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: TextField(
          key: Key('body-seat-$key'),
          controller: c,
          maxLines: 2,
          decoration: InputDecoration(labelText: label),
        ),
      ),
    Text(l10n.bodySeatsMeans),
    for (final k in bodySeatMeans)
      Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: NumberStepper(
          controller: _counts[k]!,
          label: _means(l10n, k),
          fieldKey: Key('body-seat-$k'),
          max: 10000,
        ),
      ),
    SegmentedButton<String>(
      segments: [
        ButtonSegment(value: 'shared', label: Text(l10n.bodySeatsShared)),
        ButtonSegment(value: 'committee', label: Text(l10n.bodySeatsCommittee)),
      ],
      selected: {_visibility},
      onSelectionChanged: (v) => setState(() => _visibility = v.first),
    ),
    const SizedBox(height: 8),
    Row(
      children: [
        FilledButton(
          key: const Key('body-seat-send'),
          onPressed: _busy ? null : () => unawaited(_post()),
          child: Text(l10n.bodySeatsSend),
        ),
        const SizedBox(width: 8),
        TextButton(
          onPressed: () => setState(() => _writing = false),
          child: Text(l10n.bodyMembersCancel),
        ),
      ],
    ),
  ];
}
