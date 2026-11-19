import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/http/models.dart';
import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../features/report/location_picker.dart';
import '../../l10n/app_localizations.dart';
import '../mission_box.dart';
import '../staff_api.dart';
import '../staff_capture.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import 'field_widgets.dart';

// OS15 (docs/phase-os15/design-os15.md): the rapid building damage card. Only for a mission of an
// intervention attached to an open disaster or crisis axis (Yamen 2026-11-16: not daily work).
// The leader ticks what the team saw, the grid of the axis's kind suggests the colour, the leader
// chooses it (lighter only with a reason), takes a photo and saves: the card waits on the phone
// with the mission's other writes until the network comes back.

/// The colours, lightest first.
const buildingColours = ['green', 'yellow', 'red'];

int colourRank(String c) => buildingColours.indexOf(c);

const buildingUses = [
  'home',
  'school',
  'health',
  'public',
  'shop',
  'worship',
  'industry',
  'farm',
  'other',
];

/// One criterion of the grid, in the three languages.
@immutable
class BuildingCriterion {
  const BuildingCriterion({
    required this.key,
    required this.ar,
    required this.fr,
    required this.en,
    required this.tone,
  });

  factory BuildingCriterion.fromJson(Map<String, dynamic> j) =>
      BuildingCriterion(
        key: j['key'] as String,
        ar: j['ar'] as String,
        fr: j['fr'] as String,
        en: j['en'] as String,
        tone: j['tone'] as String,
      );

  final String key;
  final String ar;
  final String fr;
  final String en;

  /// `red`, `yellow` or `info` (the inside not seen).
  final String tone;

  String label(String lang) => switch (lang) {
    'ar' => ar,
    'fr' => fr,
    _ => en,
  };
}

/// What the phone needs for the cards of a mission; [axis] null: nothing to show.
@immutable
class CrewBuildings {
  const CrewBuildings({
    required this.axis,
    required this.criteria,
    required this.gpsMaxAccuracyM,
    required this.maxPhotos,
    required this.mine,
    required this.nearby,
    required this.sectors,
  });

  factory CrewBuildings.fromJson(Map<String, dynamic> j) {
    final grid = j['grid'] as Map<String, dynamic>?;
    return CrewBuildings(
      axis: j['axis'] as Map<String, dynamic>?,
      criteria: [
        for (final c in grid?['criteria'] as List? ?? const [])
          BuildingCriterion.fromJson(c as Map<String, dynamic>),
      ],
      gpsMaxAccuracyM:
          (grid?['gps_max_accuracy_m'] as num?)?.toDouble() ?? 30.0,
      maxPhotos: (grid?['max_photos'] as num?)?.toInt() ?? 4,
      mine: [
        for (final c in j['mine'] as List? ?? const [])
          c as Map<String, dynamic>,
      ],
      nearby: [
        for (final c in j['nearby'] as List? ?? const [])
          c as Map<String, dynamic>,
      ],
      sectors: [for (final s in j['sectors'] as List? ?? const []) s as String],
    );
  }

  final Map<String, dynamic>? axis;
  final List<BuildingCriterion> criteria;
  final double gpsMaxAccuracyM;
  final int maxPhotos;
  final List<Map<String, dynamic>> mine;
  final List<Map<String, dynamic>> nearby;
  final List<String> sectors;

  String get axisNumber => axis?['number'] as String? ?? '';
}

/// The colour the grid suggests and the criteria behind it (the server's rule, buildings.py).
(String, List<String>) suggestColour(
  List<BuildingCriterion> grid,
  Iterable<String> seen,
) {
  final byKey = {for (final c in grid) c.key: c};
  final yes = [
    for (final k in {...seen})
      if (byKey.containsKey(k)) k,
  ];
  final reds = [
    for (final k in yes)
      if (byKey[k]!.tone == 'red') k,
  ];
  if (reds.isNotEmpty) return ('red', reds);
  final yellows = [
    for (final k in yes)
      if (byKey[k]!.tone == 'yellow') k,
  ];
  if (yellows.isNotEmpty) return ('yellow', yellows);
  if (yes.contains('inside_unseen')) return ('yellow', ['inside_unseen']);
  return ('green', const []);
}

/// What keeps a card from being kept (the server's codes, checked before saving).
List<String> cardErrors({
  required String colour,
  required String suggested,
  required String reason,
  required int photos,
  required GeoPoint? place,
  required double maxAccuracyM,
  required String restriction,
  required String address,
}) => [
  if (address.trim().length < 2) 'address_required',
  if (place == null) 'pin_on_map',
  if (place != null &&
      place.accuracyM != null &&
      place.accuracyM! > maxAccuracyM)
    'pin_on_map',
  if (colourRank(colour) < colourRank(suggested) && reason.trim().isEmpty)
    'lighter_needs_reason',
  if (colour != 'green' && photos < 1) 'photo_required',
  if (colour == 'yellow' && restriction.trim().isEmpty) 'restriction_required',
];

String buildingNo(int n) => 'B-${n.toString().padLeft(3, '0')}';

Tone colourTone(String c) => switch (c) {
  'red' => Tone.red,
  'yellow' => Tone.amber,
  _ => Tone.green,
};

String colourLabel(AppLocalizations l10n, String c) => switch (c) {
  'red' => l10n.bldRed,
  'yellow' => l10n.bldYellow,
  _ => l10n.bldGreen,
};

String useLabel(AppLocalizations l10n, String u) => switch (u) {
  'home' => l10n.bldUseHome,
  'school' => l10n.bldUseSchool,
  'health' => l10n.bldUseHealth,
  'public' => l10n.bldUsePublic,
  'shop' => l10n.bldUseShop,
  'worship' => l10n.bldUseWorship,
  'industry' => l10n.bldUseIndustry,
  'farm' => l10n.bldUseFarm,
  _ => l10n.bldUseOther,
};

String buildingError(AppLocalizations l10n, String code) => switch (code) {
  'not_in_axis' => l10n.bldErrNotInAxis,
  'lighter_needs_reason' => l10n.bldErrReason,
  'photo_required' => l10n.bldErrPhoto,
  'pin_on_map' => l10n.bldErrPin,
  'restriction_required' => l10n.bldErrRestriction,
  'address_required' => l10n.bldErrAddress,
  'building_not_found' => l10n.bldErrBuilding,
  _ => l10n.bldErrFailed,
};

String _cacheKey(String missionId) => 'buildings-$missionId';

/// The cards of a mission: read from the server, kept on the phone for the next time without
/// network (the grid comes with it); null when the module is off or never read.
final crewBuildingsProvider = FutureProvider.autoDispose
    .family<CrewBuildings?, String>((ref, missionId) async {
      final box = ref.watch(missionBoxProvider);
      try {
        final j = await ref.watch(staffApiProvider).crewBuildings(missionId);
        await box.saveMedia(_cacheKey(missionId), utf8.encode(jsonEncode(j)));
        return CrewBuildings.fromJson(j);
      } on CrewError catch (e) {
        if (e.status == 404 || e.status == 403) return null;
        rethrow;
      } on Object {
        final kept = await box.media(_cacheKey(missionId));
        if (kept == null) return null;
        return CrewBuildings.fromJson(
          jsonDecode(utf8.decode(kept)) as Map<String, dynamic>,
        );
      }
    });

/// The cards of [missionId] still on the phone.
List<Map<String, dynamic>> pendingCards(StaffState s, String missionId) => [
  for (final w in s.outbox)
    if (w.missionId == missionId && w.action == 'buildings') w.body,
];

/// The line on the mission screen; nothing when the intervention is not in an axis.
class BuildingsCard extends ConsumerWidget {
  const BuildingsCard({super.key, required this.missionId});

  final String missionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final b = ref.watch(crewBuildingsProvider(missionId)).value;
    if (b == null || b.axis == null) return const SizedBox.shrink();
    final waiting = pendingCards(ref.watch(staffControllerProvider), missionId);
    final red = b.mine.where((c) => c['colour'] == 'red').length;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: NavCard(
        key: const Key('open-buildings'),
        icon: Icons.domain_disabled,
        tone: red > 0 ? Tone.red : Tone.amber,
        title: l10n.bldTitle,
        subtitle: l10n.bldCardLine(
          b.axisNumber,
          b.mine.length + waiting.length,
          waiting.length,
        ),
        onTap: () => push(context, BuildingsScreen(missionId: missionId)),
      ),
    );
  }
}

/// The leader's cards for the mission, the buildings near, and «new card».
class BuildingsScreen extends ConsumerWidget {
  const BuildingsScreen({super.key, required this.missionId});

  final String missionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    // Sending a card is the key field_buildings.card; without it the list stays to read.
    final readOnly =
        (s.me?.readOnly ?? false) ||
        !(s.me?.shows('field_buildings.card') ?? true);
    final async = ref.watch(crewBuildingsProvider(missionId));
    final b = async.value;
    final waiting = pendingCards(s, missionId);
    return Scaffold(
      appBar: StaffAppBar(title: l10n.bldTitle),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (async.isLoading && b == null)
                  const Center(child: CircularProgressIndicator()),
                if (b != null && b.axis != null) ...[
                  Text(
                    l10n.bldIntro(b.axisNumber),
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 12),
                  if (!readOnly)
                    FilledButton.icon(
                      key: const Key('bld-new'),
                      onPressed: () => push(
                        context,
                        BuildingCardScreen(missionId: missionId, data: b),
                      ),
                      icon: const Icon(Icons.add_home_work),
                      label: Text(l10n.bldNew),
                    ),
                  if (b.nearby.isNotEmpty) ...[
                    SectionTitle(l10n.bldNearby),
                    for (final n in b.nearby)
                      NavCard(
                        key: Key('bld-near-${n['building']}'),
                        icon: Icons.history,
                        tone: colourTone(n['colour'] as String),
                        title:
                            '${buildingNo(n['building'] as int)} · ${n['address']}',
                        subtitle: l10n.bldNearbyLine(
                          colourLabel(l10n, n['colour'] as String),
                          (n['distance_m'] as num).toInt(),
                        ),
                        onTap: readOnly
                            ? null
                            : () => push(
                                context,
                                BuildingCardScreen(
                                  missionId: missionId,
                                  data: b,
                                  again: n,
                                ),
                              ),
                      ),
                  ],
                  SectionTitle(l10n.bldMine(b.mine.length + waiting.length)),
                  for (final w in waiting)
                    NavCard(
                      icon: Icons.schedule_send,
                      tone: colourTone(w['colour'] as String),
                      title: w['address'] as String,
                      subtitle:
                          '${colourLabel(l10n, w['colour'] as String)} · ${l10n.bldWaiting}',
                    ),
                  for (final c in b.mine)
                    NavCard(
                      icon: Icons.home_work,
                      tone: colourTone(c['colour'] as String),
                      title:
                          '${buildingNo(c['building'] as int)} · ${c['address']}',
                      subtitle: colourLabel(l10n, c['colour'] as String),
                    ),
                  if (b.mine.isEmpty && waiting.isEmpty) Text(l10n.bldNone),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// The card: place, use, what the team saw, the colour, the photos.
class BuildingCardScreen extends ConsumerStatefulWidget {
  const BuildingCardScreen({
    super.key,
    required this.missionId,
    required this.data,
    this.again,
  });

  final String missionId;
  final CrewBuildings data;

  /// A building of the axis chosen to assess again (its number, address and use).
  final Map<String, dynamic>? again;

  @override
  ConsumerState<BuildingCardScreen> createState() => _BuildingCardState();
}

class _BuildingCardState extends ConsumerState<BuildingCardScreen> {
  final _address = TextEditingController();
  final _sector = TextEditingController();
  final _reason = TextEditingController();
  final _restriction = TextEditingController();
  final _note = TextEditingController();
  final _seen = <String>{};
  final _photos = <String>[];
  GeoPoint? _place;
  String _use = 'home';
  int _storeys = 1;
  int _dwellings = 1;
  String? _colour;
  bool _habitable = false;
  bool _trapped = false;
  bool _spoken = false;
  bool _busy = false;
  List<String> _shownErrors = const [];

  @override
  void initState() {
    super.initState();
    final a = widget.again;
    if (a != null) {
      _address.text = a['address'] as String? ?? '';
      _use = a['use'] as String? ?? 'home';
    }
  }

  @override
  void dispose() {
    for (final c in [_address, _sector, _reason, _restriction, _note]) {
      c.dispose();
    }
    super.dispose();
  }

  String get _suggested => suggestColour(widget.data.criteria, _seen).$1;
  String get _chosen => _colour ?? _suggested;

  List<String> _errors() => cardErrors(
    colour: _chosen,
    suggested: _suggested,
    reason: _reason.text,
    photos: _photos.length,
    place: _place,
    maxAccuracyM: widget.data.gpsMaxAccuracyM,
    restriction: _restriction.text,
    address: _address.text,
  );

  Future<void> _photo() async {
    final media = await ref.read(staffCaptureProvider).photo();
    if (media == null || !mounted) return;
    setState(() => _busy = true);
    final id = await ref
        .read(staffControllerProvider.notifier)
        .buildingPhoto(widget.missionId, media);
    if (!mounted) return;
    setState(() {
      _busy = false;
      if (id != null) _photos.add(id);
    });
  }

  Future<void> _read() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final j = await ref
          .read(staffApiProvider)
          .readBuildingNote(widget.missionId, _note.text);
      final keys = {for (final c in widget.data.criteria) c.key};
      setState(() {
        _seen.addAll([
          for (final k in j['seen'] as List? ?? const [])
            if (keys.contains(k)) k as String,
        ]);
        _spoken = true;
      });
      messenger.showSnackBar(SnackBar(content: Text(l10n.bldReadDone)));
    } on Object {
      messenger.showSnackBar(SnackBar(content: Text(l10n.bldReadOffline)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    final errors = _errors();
    if (errors.isNotEmpty) {
      setState(() => _shownErrors = errors);
      return;
    }
    final l10n = AppLocalizations.of(context);
    final nav = Navigator.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    final p = _place!;
    final colour = _chosen;
    final ok = await ref.read(staffControllerProvider.notifier).buildingCard(
      widget.missionId,
      {
        'lat': p.lat,
        'lon': p.lon,
        'accuracy_m': ?p.accuracyM,
        'pinned': p.accuracyM == null,
        'address': _address.text.trim(),
        if (_sector.text.trim().length >= 2) 'sector': _sector.text.trim(),
        'use': _use,
        'storeys': _storeys,
        'dwellings': _use == 'home' ? _dwellings : 0,
        'seen': _seen.toList(),
        'colour': colour,
        if (_reason.text.trim().isNotEmpty) 'reason': _reason.text.trim(),
        'habitable': colour == 'yellow' ? _habitable : colour == 'green',
        if (colour == 'yellow') 'restriction': _restriction.text.trim(),
        if (_note.text.trim().isNotEmpty) 'note': _note.text.trim(),
        'photos': _photos,
        'trapped': _trapped,
        'spoken': _spoken,
        'building': ?widget.again?['building'],
      },
    );
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) {
      ref.invalidate(crewBuildingsProvider(widget.missionId));
      messenger.showSnackBar(SnackBar(content: Text(l10n.bldSaved)));
      nav.pop();
    } else {
      final code = ref.read(staffControllerProvider).error ?? '';
      messenger.showSnackBar(
        SnackBar(content: Text(buildingError(l10n, code))),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final theme = Theme.of(context);
    final (suggested, because) = suggestColour(widget.data.criteria, _seen);
    final chosen = _chosen;
    final lighter = colourRank(chosen) < colourRank(suggested);
    final again = widget.again;
    return Scaffold(
      appBar: StaffAppBar(
        title: again == null
            ? l10n.bldNew
            : l10n.bldAgain(buildingNo(again['building'] as int)),
      ),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: ListView(
              key: const Key('bld-form'),
              padding: const EdgeInsets.all(16),
              children: [
                SectionTitle(l10n.bldPlace),
                LocationPicker(onChanged: (p) => setState(() => _place = p)),
                if (_place != null &&
                    _place!.accuracyM != null &&
                    _place!.accuracyM! > widget.data.gpsMaxAccuracyM)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Pill(
                      l10n.bldPinHint,
                      tone: Tone.amber,
                      icon: Icons.push_pin,
                    ),
                  ),
                const SizedBox(height: 8),
                TextField(
                  key: const Key('bld-address'),
                  controller: _address,
                  maxLength: 200,
                  decoration: InputDecoration(labelText: l10n.bldAddress),
                  onChanged: (_) => setState(() {}),
                ),
                Autocomplete<String>(
                  optionsBuilder: (v) => widget.data.sectors.where(
                    (s) => s.contains(v.text.trim()),
                  ),
                  onSelected: (s) => _sector.text = s,
                  fieldViewBuilder: (context, controller, focus, submit) {
                    controller.addListener(
                      () => _sector.text = controller.text,
                    );
                    return TextField(
                      key: const Key('bld-sector'),
                      controller: controller,
                      focusNode: focus,
                      maxLength: 80,
                      decoration: InputDecoration(labelText: l10n.bldSector),
                    );
                  },
                ),
                SectionTitle(l10n.bldUse),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    for (final u in buildingUses)
                      ChoiceChip(
                        key: Key('bld-use-$u'),
                        label: Text(useLabel(l10n, u)),
                        selected: _use == u,
                        onSelected: (_) => setState(() => _use = u),
                      ),
                  ],
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: CounterCell(
                        label: l10n.bldStoreys,
                        value: _storeys,
                        keyName: 'bld-storeys',
                        tone: Tone.slate,
                        onMinus: _storeys > 0
                            ? () => setState(() => _storeys--)
                            : null,
                        onPlus: _storeys < 60
                            ? () => setState(() => _storeys++)
                            : null,
                      ),
                    ),
                    if (_use == 'home') ...[
                      const SizedBox(width: 8),
                      Expanded(
                        child: CounterCell(
                          label: l10n.bldDwellings,
                          value: _dwellings,
                          keyName: 'bld-dwellings',
                          tone: Tone.slate,
                          onMinus: _dwellings > 0
                              ? () => setState(() => _dwellings--)
                              : null,
                          onPlus: _dwellings < 500
                              ? () => setState(() => _dwellings++)
                              : null,
                        ),
                      ),
                    ],
                  ],
                ),
                SectionTitle(l10n.bldSeen),
                for (final c in widget.data.criteria)
                  CheckboxListTile(
                    key: Key('bld-seen-${c.key}'),
                    contentPadding: EdgeInsets.zero,
                    controlAffinity: ListTileControlAffinity.leading,
                    value: _seen.contains(c.key),
                    onChanged: (v) => setState(() {
                      if (v ?? false) {
                        _seen.add(c.key);
                      } else {
                        _seen.remove(c.key);
                      }
                    }),
                    title: Text(c.label(lang)),
                    secondary: Icon(
                      Icons.circle,
                      size: 12,
                      color:
                          (c.tone == 'red'
                                  ? Tone.red
                                  : c.tone == 'yellow'
                                  ? Tone.amber
                                  : Tone.slate)
                              .colors(context)
                              .fill,
                    ),
                  ),
                TextField(
                  key: const Key('bld-note'),
                  controller: _note,
                  maxLength: 1000,
                  maxLines: 3,
                  minLines: 1,
                  decoration: InputDecoration(labelText: l10n.bldNote),
                  onChanged: (_) => setState(() {}),
                ),
                Align(
                  alignment: AlignmentDirectional.centerStart,
                  child: TextButton.icon(
                    key: const Key('bld-read'),
                    onPressed: _busy || _note.text.trim().length < 2
                        ? null
                        : () => unawaited(_read()),
                    icon: const Icon(Icons.auto_fix_high),
                    label: Text(l10n.bldRead),
                  ),
                ),
                SectionTitle(l10n.bldColour),
                Text(
                  l10n.bldSuggested(colourLabel(l10n, suggested)),
                  key: const Key('bld-suggested'),
                  style: theme.textTheme.bodyMedium,
                ),
                if (because.isNotEmpty)
                  Text(
                    [
                      for (final k in because)
                        widget.data.criteria
                            .firstWhere((c) => c.key == k)
                            .label(lang),
                    ].join('، '),
                    style: theme.textTheme.bodySmall,
                  ),
                const SizedBox(height: 8),
                ChoiceRow(
                  children: [
                    for (final c in buildingColours.reversed)
                      ToneChoice(
                        key: Key('bld-colour-$c'),
                        label: colourLabel(l10n, c),
                        tone: colourTone(c),
                        selected: chosen == c,
                        onTap: () => setState(() => _colour = c),
                      ),
                  ],
                ),
                if (lighter)
                  TextField(
                    key: const Key('bld-reason'),
                    controller: _reason,
                    maxLength: 300,
                    decoration: InputDecoration(labelText: l10n.bldReason),
                    onChanged: (_) => setState(() {}),
                  ),
                if (chosen == 'yellow') ...[
                  TextField(
                    key: const Key('bld-restriction'),
                    controller: _restriction,
                    maxLength: 300,
                    decoration: InputDecoration(labelText: l10n.bldRestriction),
                    onChanged: (_) => setState(() {}),
                  ),
                  SwitchListTile(
                    key: const Key('bld-habitable'),
                    contentPadding: EdgeInsets.zero,
                    value: _habitable,
                    onChanged: (v) => setState(() => _habitable = v),
                    title: Text(l10n.bldHabitable),
                  ),
                ],
                SwitchListTile(
                  key: const Key('bld-trapped'),
                  contentPadding: EdgeInsets.zero,
                  value: _trapped,
                  onChanged: (v) => setState(() => _trapped = v),
                  title: Text(l10n.bldTrapped),
                ),
                SectionTitle(l10n.bldPhotos(_photos.length)),
                Align(
                  alignment: AlignmentDirectional.centerStart,
                  child: OutlinedButton.icon(
                    key: const Key('bld-photo'),
                    onPressed: _busy || _photos.length >= widget.data.maxPhotos
                        ? null
                        : () => unawaited(_photo()),
                    icon: const Icon(Icons.photo_camera),
                    label: Text(l10n.bldPhoto),
                  ),
                ),
                const SizedBox(height: 16),
                for (final e in _shownErrors)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Pill(
                      buildingError(l10n, e),
                      tone: Tone.red,
                      icon: Icons.error_outline,
                    ),
                  ),
                FilledButton.icon(
                  key: const Key('bld-save'),
                  onPressed: _busy ? null : () => unawaited(_save()),
                  icon: const Icon(Icons.save),
                  label: Text(l10n.bldSave(colourLabel(l10n, chosen))),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
