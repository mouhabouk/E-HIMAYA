import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/ui/components.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import 'screens/field_widgets.dart' show push;
import 'staff_api.dart';
import 'staff_chrome.dart';
import 'staff_controller.dart' show staffApiProvider, staffControllerProvider;

/// OS6 (docs/phase-os6/design-os6.md §4, Yamen 2026-11-16): the consumables on the vehicle of the
/// shift. The leader confirms the kit at the start of the shift (as shown, or different with what
/// was found), and records or deletes what is actually on board. The system administrator reveals
/// or withdraws it (features `consumables` and `field_kit`): a refused call hides every part.
class KitLotRow {
  const KitLotRow({
    required this.id,
    required this.qty,
    this.batch,
    this.expiresOn,
    this.expired = false,
    this.days,
  });

  factory KitLotRow.fromJson(Map<String, dynamic> j) => KitLotRow(
    id: j['id'] as String,
    qty: j['qty'] as int,
    batch: j['batch'] as String?,
    expiresOn: j['expires_on'] as String?,
    expired: j['expired'] as bool? ?? false,
    days: j['days'] as int?,
  );

  final String id;
  final int qty;
  final String? batch;

  /// `YYYY-MM-DD`, or null for an item that does not expire.
  final String? expiresOn;
  final bool expired;
  final int? days;
}

class KitLineRow {
  const KitLineRow({
    required this.item,
    required this.minQty,
    required this.fullQty,
    required this.essential,
    required this.qty,
    required this.state,
    this.lots = const [],
  });

  factory KitLineRow.fromJson(Map<String, dynamic> j) => KitLineRow(
    item: j['item_key'] as String,
    minQty: j['min_qty'] as int,
    fullQty: j['full_qty'] as int,
    essential: j['essential'] as bool? ?? false,
    qty: j['qty'] as int,
    state: j['state'] as String,
    lots: [
      for (final l in j['lots'] as List? ?? const [])
        KitLotRow.fromJson(l as Map<String, dynamic>),
    ],
  );

  final String item;
  final int minQty;
  final int fullQty;
  final bool essential;
  final int qty;

  /// `ok`, `expiring` or `short`.
  final String state;
  final List<KitLotRow> lots;
}

class CrewKit {
  const CrewKit({
    required this.vehicleId,
    required this.label,
    required this.lines,
    this.state,
    this.names = const {},
    this.units = const {},
    this.expires = const {},
    this.fromRecord = const {},
    this.check,
    this.canManage = false,
  });

  factory CrewKit.fromJson(Map<String, dynamic> j) {
    Map<String, Map<String, String>> words(Object? v) => {
      if (v is Map)
        for (final e in v.entries)
          e.key as String: {
            for (final w in (e.value as Map).entries)
              w.key as String: w.value as String,
          },
    };
    return CrewKit(
      vehicleId: j['vehicle_id'] as String,
      label: j['label'] as String,
      state: j['state'] as String?,
      lines: [
        for (final i in j['items'] as List? ?? const [])
          KitLineRow.fromJson(i as Map<String, dynamic>),
      ],
      names: words(j['names']),
      units: words(j['units']),
      expires: {
        for (final e in (j['expires'] as Map? ?? const {}).entries)
          e.key as String: e.value as bool,
      },
      fromRecord: {
        for (final k in j['from_record'] as List? ?? const []) k as String,
      },
      check: j['check'] as String?,
      canManage: j['can_manage'] as bool? ?? false,
    );
  }

  final String vehicleId;
  final String label;

  /// `complete`, `short`, `essential_short`, or null when the type has no standard kit.
  final String? state;
  final List<KitLineRow> lines;
  final Map<String, Map<String, String>> names;
  final Map<String, Map<String, String>> units;
  final Map<String, bool> expires;

  /// The items the mission record already counts (foam, powder ...).
  final Set<String> fromRecord;

  /// `as_shown`, `different`, or null before the leader's check.
  final String? check;
  final bool canManage;

  String name(String item, String lang) =>
      names[item]?[lang] ?? names[item]?['ar'] ?? item;
  String unit(String item, String lang) =>
      units[item]?[lang] ?? units[item]?['ar'] ?? '';
}

extension KitApi on StaffApi {
  Future<CrewKit> kit({String? resourceId}) async =>
      CrewKit.fromJson(await kitJson(resourceId: resourceId));

  Future<CrewKit> kitCheck(String check, String? note) async =>
      CrewKit.fromJson(await kitCheckJson(check, note));

  Future<CrewKit> kitAddLot(
    String item,
    int qty, {
    String? batch,
    String? expiresOn,
  }) async => CrewKit.fromJson(
    await kitAddLotJson({
      'item_key': item,
      'qty': qty,
      'batch': ?batch,
      'expires_on': ?expiresOn,
    }),
  );

  Future<CrewKit> kitCorrectLot(String lotId, int qty, String reason) async =>
      CrewKit.fromJson(await kitCorrectLotJson(lotId, qty, reason));

  Future<CrewKit> kitRemoveLot(String lotId, String reason) async =>
      CrewKit.fromJson(await kitRemoveLotJson(lotId, reason));
}

/// The kit of the vehicle on shift; null when the administrator withdrew it or the type has none.
final crewKitProvider = FutureProvider.autoDispose<CrewKit?>((ref) async {
  try {
    return await ref.read(staffApiProvider).kit();
  } on CrewError {
    return null;
  }
});

/// The kit of a vehicle the leader is about to take (the shift screen).
final vehicleKitProvider = FutureProvider.autoDispose.family<CrewKit?, String>((
  ref,
  id,
) async {
  try {
    return await ref.read(staffApiProvider).kit(resourceId: id);
  } on CrewError {
    return null;
  }
});

String kitStateLabel(AppLocalizations l10n, String state) => switch (state) {
  'complete' => l10n.staffKitComplete,
  'essential_short' => l10n.staffKitEssentialShort,
  _ => l10n.staffKitShort,
};

Tone kitStateTone(String state) => switch (state) {
  'complete' => Tone.green,
  'essential_short' => Tone.red,
  _ => Tone.amber,
};

String _itemStateLabel(AppLocalizations l10n, String state) => switch (state) {
  'ok' => l10n.staffKitItemOk,
  'expiring' => l10n.staffKitItemExpiring,
  _ => l10n.staffKitItemShort,
};

Tone _itemStateTone(String state) => switch (state) {
  'ok' => Tone.green,
  'expiring' => Tone.amber,
  _ => Tone.red,
};

/// The kit's state as a pill, under a vehicle the leader is about to take.
class VehicleKitPill extends ConsumerWidget {
  const VehicleKitPill(this.vehicleId, {super.key});

  final String vehicleId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final kit = ref.watch(vehicleKitProvider(vehicleId)).asData?.value;
    final state = kit?.state;
    if (state == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 4),
      child: Align(
        alignment: AlignmentDirectional.centerStart,
        child: Pill(
          '${l10n.staffKitTitle}: ${kitStateLabel(l10n, state)}',
          key: Key('vehicle-kit-$vehicleId'),
          tone: kitStateTone(state),
          icon: Icons.medical_services,
        ),
      ),
    );
  }
}

/// On the home of the shift: the kit's state, and the leader's check until it is given.
class KitCard extends ConsumerStatefulWidget {
  const KitCard({super.key, required this.leader});

  final bool leader;

  @override
  ConsumerState<KitCard> createState() => _KitCardState();
}

class _KitCardState extends ConsumerState<KitCard> {
  bool _busy = false;
  bool _failed = false;

  Future<void> _check(String check) async {
    final l10n = AppLocalizations.of(context);
    String? note;
    if (check == 'different') {
      note = await _askText(context, l10n.staffKitDifferent, l10n.staffKitNote);
      if (note == null) return;
    }
    setState(() {
      _busy = true;
      _failed = false;
    });
    try {
      await ref.read(staffApiProvider).kitCheck(check, note);
    } on Object {
      _failed = true;
    } finally {
      if (mounted) setState(() => _busy = false);
      ref.invalidate(crewKitProvider);
    }
  }

  @override
  Widget build(BuildContext context) {
    final kit = ref.watch(crewKitProvider).asData?.value;
    final state = kit?.state;
    if (kit == null || state == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final short = [
      for (final l in kit.lines)
        if (l.state == 'short') l,
    ];
    final lang = Localizations.localeOf(context).languageCode;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        NavCard(
          key: const Key('open-kit'),
          icon: Icons.medical_services,
          tone: kitStateTone(state),
          title: '${l10n.staffKitTitle}: ${kitStateLabel(l10n, state)}',
          subtitle: short.isEmpty
              ? null
              : [for (final l in short) kit.name(l.item, lang)].join('، '),
          onTap: () => push(context, const KitScreen()),
        ),
        if (kit.check == null && widget.leader) ...[
          AppCard(
            key: const Key('kit-check'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(l10n.staffKitCheckAsk),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        key: const Key('kit-as-shown'),
                        onPressed: _busy ? null : () => _check('as_shown'),
                        icon: const Icon(Icons.check),
                        label: Text(l10n.staffKitAsShown),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: OutlinedButton.icon(
                        key: const Key('kit-different'),
                        onPressed: _busy ? null : () => _check('different'),
                        icon: const Icon(Icons.edit_note),
                        label: Text(l10n.staffKitDifferent),
                      ),
                    ),
                  ],
                ),
                if (_failed)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(
                      l10n.staffKitFailed,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ] else if (kit.check != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text(
              kit.check == 'as_shown'
                  ? l10n.staffKitChecked
                  : l10n.staffKitCheckedDifferent,
              key: const Key('kit-checked'),
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
      ],
    );
  }
}

/// «المحتوى والصلاحية»: each item against its standard, its lots, and the leader's records.
class KitScreen extends ConsumerStatefulWidget {
  const KitScreen({super.key});

  @override
  ConsumerState<KitScreen> createState() => _KitScreenState();
}

class _KitScreenState extends ConsumerState<KitScreen> {
  bool _busy = false;
  bool _failed = false;

  Future<void> _run(Future<CrewKit> Function(StaffApi api) call) async {
    setState(() {
      _busy = true;
      _failed = false;
    });
    try {
      await call(ref.read(staffApiProvider));
    } on Object {
      _failed = true;
    } finally {
      if (mounted) setState(() => _busy = false);
      ref.invalidate(crewKitProvider);
    }
  }

  Future<void> _add(CrewKit kit, String item) async {
    final lot = await showModalBottomSheet<(int, String?, String?)>(
      context: context,
      isScrollControlled: true,
      builder: (_) =>
          _LotSheet(kit: kit, item: item, expires: kit.expires[item] ?? false),
    );
    if (lot == null) return;
    await _run(
      (api) => api.kitAddLot(item, lot.$1, batch: lot.$2, expiresOn: lot.$3),
    );
  }

  Future<void> _correct(KitLotRow lot) async {
    final l10n = AppLocalizations.of(context);
    final qty = await _askText(
      context,
      l10n.staffKitCorrect,
      l10n.staffKitQty,
      number: true,
      initial: '${lot.qty}',
    );
    final n = int.tryParse(qty ?? '');
    if (n == null || !mounted) return;
    final reason = await _askText(
      context,
      l10n.staffKitCorrect,
      l10n.staffKitReason,
      min: 5,
    );
    if (reason == null) return;
    await _run((api) => api.kitCorrectLot(lot.id, n, reason));
  }

  Future<void> _remove(KitLotRow lot) async {
    final l10n = AppLocalizations.of(context);
    final reason = await _askText(
      context,
      l10n.staffKitRemove,
      l10n.staffKitReason,
      min: 5,
    );
    if (reason == null) return;
    await _run((api) => api.kitRemoveLot(lot.id, reason));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final async = ref.watch(crewKitProvider);
    final kit = async.asData?.value;
    final lang = Localizations.localeOf(context).languageCode;
    // Add, correct and remove are three keys the administrator reveals or withholds one by one.
    bool can(String key) =>
        (kit?.canManage ?? false) &&
        !(s.me?.readOnly ?? false) &&
        !_busy &&
        (s.me?.shows(key) ?? true);
    return Scaffold(
      appBar: StaffAppBar(title: l10n.staffKitTitle, subtitle: kit?.label),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async => ref.invalidate(crewKitProvider),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (async.isLoading)
                    const Padding(
                      padding: EdgeInsets.all(24),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  else if (kit == null || kit.lines.isEmpty)
                    AppCard(child: Text(l10n.staffKitNoStandard))
                  else ...[
                    if (kit.state != null)
                      Align(
                        alignment: AlignmentDirectional.centerStart,
                        child: Pill(
                          kitStateLabel(l10n, kit.state!),
                          tone: kitStateTone(kit.state!),
                        ),
                      ),
                    if (_failed) ...[
                      const SizedBox(height: 8),
                      Text(
                        l10n.staffKitFailed,
                        key: const Key('kit-failed'),
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                    const SizedBox(height: 8),
                    for (final line in kit.lines)
                      _LineCard(
                        line: line,
                        name: kit.name(line.item, lang),
                        unit: kit.unit(line.item, lang),
                        canAdd: can('field_kit.add'),
                        canEdit: can('field_kit.edit'),
                        canDelete: can('field_kit.delete'),
                        onAdd: () => _add(kit, line.item),
                        onCorrect: _correct,
                        onRemove: _remove,
                      ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _LineCard extends StatelessWidget {
  const _LineCard({
    required this.line,
    required this.name,
    required this.unit,
    required this.canAdd,
    required this.canEdit,
    required this.canDelete,
    required this.onAdd,
    required this.onCorrect,
    required this.onRemove,
  });

  final KitLineRow line;
  final String name;
  final String unit;
  final bool canAdd;
  final bool canEdit;
  final bool canDelete;
  final VoidCallback onAdd;
  final ValueChanged<KitLotRow> onCorrect;
  final ValueChanged<KitLotRow> onRemove;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: AppCard(
        key: Key('kit-line-${line.item}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(child: Text(name, style: theme.textTheme.titleSmall)),
                Pill(
                  _itemStateLabel(l10n, line.state),
                  tone: _itemStateTone(line.state),
                ),
              ],
            ),
            Text(
              l10n.staffKitHave(line.qty, line.minQty, line.fullQty, unit),
              style: theme.textTheme.bodySmall,
            ),
            for (final lot in line.lots)
              Row(
                children: [
                  Expanded(
                    child: Text(
                      [
                        '${lot.qty}',
                        ?lot.batch,
                        if (lot.expiresOn != null)
                          lot.expired
                              ? '${lot.expiresOn} (${l10n.staffKitExpired})'
                              : '${lot.expiresOn} (${l10n.staffKitInDays(lot.days ?? 0)})',
                      ].join(' · '),
                      style: TextStyle(
                        color: lot.expired ? theme.colorScheme.error : null,
                      ),
                    ),
                  ),
                  if (canEdit)
                    IconButton(
                      key: Key('kit-correct-${lot.id}'),
                      tooltip: l10n.staffKitCorrect,
                      onPressed: () => onCorrect(lot),
                      icon: const Icon(Icons.edit),
                    ),
                  if (canDelete)
                    IconButton(
                      key: Key('kit-remove-${lot.id}'),
                      tooltip: l10n.staffKitRemove,
                      onPressed: () => onRemove(lot),
                      icon: const Icon(Icons.delete_outline),
                    ),
                ],
              ),
            if (canAdd)
              Align(
                alignment: AlignmentDirectional.centerEnd,
                child: TextButton.icon(
                  key: Key('kit-add-${line.item}'),
                  onPressed: onAdd,
                  icon: const Icon(Icons.add),
                  label: Text(l10n.staffKitAdd),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// A lot found on board: quantity, batch and expiry (required for an item that expires).
class _LotSheet extends StatefulWidget {
  const _LotSheet({
    required this.kit,
    required this.item,
    required this.expires,
  });

  final CrewKit kit;
  final String item;
  final bool expires;

  @override
  State<_LotSheet> createState() => _LotSheetState();
}

class _LotSheetState extends State<_LotSheet> {
  final _qty = TextEditingController();
  final _batch = TextEditingController();
  DateTime? _expiry;

  @override
  void dispose() {
    _qty.dispose();
    _batch.dispose();
    super.dispose();
  }

  String? get _day => _expiry == null
      ? null
      : '${_expiry!.year.toString().padLeft(4, '0')}-'
            '${_expiry!.month.toString().padLeft(2, '0')}-'
            '${_expiry!.day.toString().padLeft(2, '0')}';

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final qty = int.tryParse(_qty.text.trim());
    final ok = qty != null && qty >= 1 && (!widget.expires || _expiry != null);
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        16,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            '${l10n.staffKitAdd}: ${widget.kit.name(widget.item, lang)}',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          NumberStepper(
            controller: _qty,
            fieldKey: const ValueKey('kit-lot-qty'),
            label:
                '${l10n.staffKitQty} (${widget.kit.unit(widget.item, lang)})',
            min: 1,
            max: 10000,
            start: 1,
            onChanged: (_) => setState(() {}),
          ),
          TextField(
            key: const Key('kit-lot-batch'),
            controller: _batch,
            maxLength: 40,
            decoration: InputDecoration(
              labelText: l10n.staffKitBatch,
              helperText: l10n.staffOptional,
            ),
          ),
          OutlinedButton.icon(
            key: const Key('kit-lot-expiry'),
            icon: const Icon(Icons.event),
            label: Text(_day ?? l10n.staffKitExpires),
            onPressed: () async {
              final now = DateTime.now();
              final picked = await showDatePicker(
                context: context,
                firstDate: now.subtract(const Duration(days: 365)),
                lastDate: now.add(const Duration(days: 3650)),
                initialDate: _expiry ?? now,
              );
              if (picked != null) setState(() => _expiry = picked);
            },
          ),
          const SizedBox(height: 12),
          FilledButton(
            key: const Key('kit-lot-save'),
            onPressed: ok
                ? () => Navigator.of(context).pop((
                    qty,
                    _batch.text.trim().isEmpty ? null : _batch.text.trim(),
                    _day,
                  ))
                : null,
            child: Text(l10n.staffKitSave),
          ),
        ],
      ),
    );
  }
}

/// A short text (a note, a reason, a quantity) in a dialog; null when cancelled.
Future<String?> _askText(
  BuildContext context,
  String title,
  String label, {
  bool number = false,
  int min = 1,
  String initial = '',
}) => showDialog<String>(
  context: context,
  builder: (_) => _AskText(
    title: title,
    label: label,
    number: number,
    min: min,
    initial: initial,
  ),
);

class _AskText extends StatefulWidget {
  const _AskText({
    required this.title,
    required this.label,
    required this.number,
    required this.min,
    required this.initial,
  });

  final String title;
  final String label;
  final bool number;
  final int min;
  final String initial;

  @override
  State<_AskText> createState() => _AskTextState();
}

class _AskTextState extends State<_AskText> {
  late final _text = TextEditingController(text: widget.initial);

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final v = _text.text.trim();
    final ok = widget.number ? int.tryParse(v) != null : v.length >= widget.min;
    return AlertDialog(
      title: Text(widget.title),
      content: TextField(
        key: const Key('kit-ask'),
        controller: _text,
        autofocus: true,
        maxLength: widget.number ? 5 : 300,
        keyboardType: widget.number ? TextInputType.number : null,
        decoration: InputDecoration(labelText: widget.label),
        onChanged: (_) => setState(() {}),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l10n.staffKitCancel),
        ),
        FilledButton(
          key: const Key('kit-ask-ok'),
          onPressed: ok ? () => Navigator.of(context).pop(v) : null,
          child: Text(l10n.staffKitSave),
        ),
      ],
    );
  }
}

/// On the mission record: the kit items the record does not already count (bandages, gloves ...).
class KitUsedSection extends ConsumerWidget {
  const KitUsedSection({super.key, required this.controllers});

  /// One controller per item, filled by the caller from the mission's `kit_used`.
  final Map<String, TextEditingController> controllers;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final kit = ref.watch(crewKitProvider).asData?.value;
    if (kit == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final lines = [
      for (final l in kit.lines)
        if (!kit.fromRecord.contains(l.item)) l,
    ];
    if (lines.isEmpty) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 16),
        SectionTitle(l10n.staffKitUsedTitle),
        for (final l in lines) ...[
          NumberStepper(
            controller: controllers.putIfAbsent(
              l.item,
              TextEditingController.new,
            ),
            fieldKey: ValueKey('record-kit-${l.item}'),
            label: '${kit.name(l.item, lang)} (${kit.unit(l.item, lang)})',
            max: 10000,
          ),
          const SizedBox(height: 8),
        ],
      ],
    );
  }
}
