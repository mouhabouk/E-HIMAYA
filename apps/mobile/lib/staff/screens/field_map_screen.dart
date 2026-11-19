import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../core/ui/components.dart';
import '../../core/ui/map_controls.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../staff_api.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import 'field_widgets.dart';
import 'par_screen.dart';

/// One civil-protection symbol the system administrator lists (OS25, additions/41-field-map).
class FieldSymbolDef {
  const FieldSymbolDef({
    required this.key,
    required this.names,
    required this.colour,
    required this.shape,
    required this.counted,
    required this.active,
  });

  factory FieldSymbolDef.fromJson(Map<String, dynamic> j) => FieldSymbolDef(
    key: j['key'] as String,
    names: {
      'ar': j['name_ar'] as String? ?? '',
      'fr': j['name_fr'] as String? ?? '',
      'en': j['name_en'] as String? ?? '',
    },
    colour: fieldColour(j['colour'] as String?),
    shape: j['shape'] as String? ?? 'point',
    counted: j['counted'] as bool? ?? false,
    active: j['active'] as bool? ?? true,
  );

  final String key;
  final Map<String, String> names;
  final Color colour;

  /// `point`, `line` or `area`.
  final String shape;
  final bool counted;
  final bool active;

  String name(String lang) => names[lang] ?? names['ar'] ?? key;
}

/// `#rrggbb` as a colour (slate when unreadable).
Color fieldColour(String? hex) {
  final v = int.tryParse((hex ?? '').replaceFirst('#', ''), radix: 16);
  return Color(0xFF000000 | (v ?? 0x5b6478));
}

List<LatLng> _positions(Object? raw) => [
  for (final p in raw as List? ?? const [])
    LatLng(((p as List)[1] as num).toDouble(), (p[0] as num).toDouble()),
];

/// A symbol drawn on the intervention: its kind of geometry and its positions.
class FieldShape {
  const FieldShape({
    required this.id,
    required this.symbol,
    required this.type,
    required this.points,
    this.text,
    this.count,
    this.byRoom = false,
    this.byName,
    this.mine = false,
    this.late = false,
    this.waiting = false,
  });

  factory FieldShape.fromJson(Map<String, dynamic> j) => FieldShape.ofGeometry(
    id: j['id'] as String,
    symbol: j['symbol'] as String,
    geometry: j['geometry'] as Map<String, dynamic>,
    text: j['text'] as String?,
    count: (j['count'] as num?)?.toInt(),
    byRoom: j['by_kind'] == 'room',
    byName: j['by_name'] as String?,
    mine: j['mine'] as bool? ?? false,
    late: j['late'] as bool? ?? false,
  );

  factory FieldShape.ofGeometry({
    required String id,
    required String symbol,
    required Map<String, dynamic> geometry,
    String? text,
    int? count,
    bool byRoom = false,
    String? byName,
    bool mine = false,
    bool late = false,
    bool waiting = false,
  }) {
    final type = geometry['type'] as String;
    final c = geometry['coordinates'];
    final points = switch (type) {
      'Point' => _positions([c]),
      'LineString' => _positions(c),
      _ => _positions((c as List).first),
    };
    return FieldShape(
      id: id,
      symbol: symbol,
      type: type,
      points: points,
      text: text,
      count: count,
      byRoom: byRoom,
      byName: byName,
      mine: mine,
      late: late,
      waiting: waiting,
    );
  }

  final String id;
  final String symbol;

  /// `Point`, `LineString` or `Polygon`.
  final String type;
  final List<LatLng> points;
  final String? text;
  final int? count;
  final bool byRoom;
  final String? byName;
  final bool mine;
  final bool late;

  /// Drawn on this phone and not yet received by the server.
  final bool waiting;
}

/// The field map of the mission's intervention, as the leader's phone reads it.
class FieldMapData {
  const FieldMapData({
    required this.frozen,
    required this.canDraw,
    required this.centre,
    required this.symbols,
    required this.drawings,
    required this.alerts,
    required this.warnings,
  });

  factory FieldMapData.fromJson(Map<String, dynamic> j) {
    final inc = j['incident'] as Map<String, dynamic>? ?? const {};
    final c = inc['centroid'] as Map<String, dynamic>?;
    return FieldMapData(
      frozen: inc['frozen'] as bool? ?? false,
      canDraw: j['can_draw'] as bool? ?? false,
      centre: c == null
          ? null
          : LatLng((c['lat'] as num).toDouble(), (c['lon'] as num).toDouble()),
      symbols: [
        for (final s in j['symbols'] as List? ?? const [])
          FieldSymbolDef.fromJson(s as Map<String, dynamic>),
      ],
      drawings: [
        for (final d in j['drawings'] as List? ?? const [])
          FieldShape.fromJson(d as Map<String, dynamic>),
      ],
      alerts: [
        for (final a in j['alerts'] as List? ?? const [])
          a as Map<String, dynamic>,
      ],
      warnings: [
        for (final w in j['warnings'] as List? ?? const [])
          w as Map<String, dynamic>,
      ],
    );
  }

  final bool frozen;
  final bool canDraw;
  final LatLng? centre;
  final List<FieldSymbolDef> symbols;
  final List<FieldShape> drawings;

  /// The hot-zone alerts: a team inside a drawn hot zone without the roll call (`mine` is ours).
  final List<Map<String, dynamic>> alerts;
  final List<Map<String, dynamic>> warnings;

  bool get myAlert => alerts.any((a) => a['mine'] == true);
}

/// The field map of a mission, read again every 20 seconds while a screen shows it.
final fieldMapProvider = FutureProvider.autoDispose
    .family<FieldMapData, String>((ref, missionId) async {
      final timer = Timer(const Duration(seconds: 20), ref.invalidateSelf);
      ref.onDispose(timer.cancel);
      return FieldMapData.fromJson(
        await ref.watch(staffApiProvider).fieldMap(missionId),
      );
    });

/// The drawings this phone made for [missionId] that still wait in the queue.
List<FieldShape> waitingDrawings(StaffState s, String missionId) => [
  for (final w in s.outbox)
    if (w.missionId == missionId && w.action == StaffApi.fieldDrawingAction)
      FieldShape.ofGeometry(
        id: w.id,
        symbol: w.body['symbol'] as String,
        geometry: w.body['geometry'] as Map<String, dynamic>,
        text: w.body['text'] as String?,
        count: (w.body['count'] as num?)?.toInt(),
        mine: true,
        waiting: true,
      ),
];

/// The line on the mission screen: red while our team is in a hot zone without the roll call.
class FieldMapCard extends ConsumerWidget {
  const FieldMapCard({super.key, required this.missionId});

  final String missionId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final f = ref.watch(fieldMapProvider(missionId)).value;
    final waiting = waitingDrawings(
      ref.watch(staffControllerProvider),
      missionId,
    ).length;
    final count = (f?.drawings.length ?? 0) + waiting;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: NavCard(
        key: const Key('open-field-map'),
        icon: Icons.map,
        tone: f?.myAlert ?? false
            ? Tone.red
            : count > 0
            ? Tone.navy
            : Tone.slate,
        title: l10n.fieldMapTitle,
        subtitle: f?.myAlert ?? false
            ? l10n.fieldMapAlert
            : f?.frozen ?? false
            ? l10n.fieldMapFrozen
            : count > 0
            ? l10n.fieldMapCount(count)
            : l10n.fieldMapHint,
        onTap: () => push(context, FieldMapScreen(missionId: missionId)),
      ),
    );
  }
}

/// The leader's field map: the symbols drawn on the intervention, the hot-zone alert with the
/// roll call one tap away, and a symbol drawn from the scene (kept on the phone without network).
class FieldMapScreen extends ConsumerStatefulWidget {
  const FieldMapScreen({super.key, required this.missionId});

  final String missionId;

  @override
  ConsumerState<FieldMapScreen> createState() => _FieldMapScreenState();
}

class _FieldMapScreenState extends ConsumerState<FieldMapScreen> {
  FieldSymbolDef? _symbol;
  final List<LatLng> _vertices = [];
  final _text = TextEditingController();
  final _count = TextEditingController(text: '1');
  bool _busy = false;

  @override
  void dispose() {
    _text.dispose();
    _count.dispose();
    super.dispose();
  }

  bool get _ready => switch (_symbol?.shape) {
    'point' => _vertices.isNotEmpty,
    'line' => _vertices.length >= 2,
    'area' => _vertices.length >= 3,
    _ => false,
  };

  Map<String, dynamic> _geometry() {
    List<double> p(LatLng x) => [x.longitude, x.latitude];
    return switch (_symbol!.shape) {
      'point' => {'type': 'Point', 'coordinates': p(_vertices.first)},
      'line' => {
        'type': 'LineString',
        'coordinates': [for (final v in _vertices) p(v)],
      },
      _ => {
        'type': 'Polygon',
        'coordinates': [
          [for (final v in _vertices) p(v), p(_vertices.first)],
        ],
      },
    };
  }

  void _tap(LatLng at) {
    final s = _symbol;
    if (s == null) return;
    setState(() {
      if (s.shape == 'point') _vertices.clear();
      _vertices.add(at);
    });
  }

  void _reset() => setState(() {
    _symbol = null;
    _vertices.clear();
    _text.clear();
    _count.text = '1';
  });

  Future<void> _save() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final s = _symbol!;
    setState(() => _busy = true);
    final ok = await ref.read(staffControllerProvider.notifier).fieldDrawing(
      widget.missionId,
      {
        'symbol': s.key,
        'geometry': _geometry(),
        if (_text.text.trim().isNotEmpty) 'text': _text.text.trim(),
        if (s.counted) 'count': int.tryParse(_count.text) ?? 1,
      },
    );
    if (!mounted) return;
    setState(() => _busy = false);
    messenger.showSnackBar(
      SnackBar(content: Text(ok ? l10n.fieldMapSaved : l10n.fieldMapFailed)),
    );
    if (ok) {
      _reset();
      ref.invalidate(fieldMapProvider(widget.missionId));
    }
  }

  Future<void> _delete(FieldShape d) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref
          .read(staffApiProvider)
          .deleteFieldDrawing(widget.missionId, d.id);
      ref.invalidate(fieldMapProvider(widget.missionId));
    } on Object {
      messenger.showSnackBar(SnackBar(content: Text(l10n.fieldMapFailed)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final s = ref.watch(staffControllerProvider);
    final readOnly = s.me?.readOnly ?? false;
    final async = ref.watch(fieldMapProvider(widget.missionId));
    final f = async.value;
    final symbols = <String, FieldSymbolDef>{
      for (final x in f?.symbols ?? const <FieldSymbolDef>[]) x.key: x,
    };
    final shapes = [...?f?.drawings, ...waitingDrawings(s, widget.missionId)];
    Color colour(FieldShape d) =>
        symbols[d.symbol]?.colour ?? fieldColour(null);
    final centre =
        f?.centre ??
        (shapes.isNotEmpty ? shapes.first.points.first : null) ??
        const LatLng(36.8, 10.18);
    final drawing = f != null && f.canDraw && !f.frozen && !readOnly;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.fieldMapTitle),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (async.isLoading && f == null)
            const Center(child: CircularProgressIndicator()),
          if (async.hasError && f == null) Text(l10n.fieldMapFailed),
          if (f != null) ...[
            if (f.myAlert)
              AppCard(
                key: const Key('field-map-alert'),
                borderColor: Tone.red.colors(context).fill,
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        const IconTile(
                          Icons.local_fire_department,
                          tone: Tone.red,
                        ),
                        const SizedBox(width: 12),
                        Expanded(child: Text(l10n.fieldMapAlert)),
                      ],
                    ),
                    const SizedBox(height: 8),
                    FilledButton.icon(
                      key: const Key('field-map-par'),
                      onPressed: () =>
                          push(context, ParScreen(missionId: widget.missionId)),
                      icon: const Icon(Icons.groups),
                      label: Text(l10n.fieldMapAlertAct),
                    ),
                  ],
                ),
              ),
            for (final a in f.alerts)
              if (a['mine'] != true)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Pill(
                    l10n.fieldMapAlertOther(a['label'] as String? ?? ''),
                    tone: Tone.red,
                    icon: Icons.warning,
                  ),
                ),
            if (f.frozen) ...[
              const SizedBox(height: 8),
              Pill(l10n.fieldMapFrozen, tone: Tone.slate, icon: Icons.lock),
            ],
            const SizedBox(height: 12),
            SizedBox(
              height: 340,
              child: Semantics(
                label: l10n.fieldMapTitle,
                child: FlutterMap(
                  options: MapOptions(
                    initialCenter: centre,
                    initialZoom: 17,
                    onTap: drawing ? (_, at) => _tap(at) : null,
                    interactionOptions: const InteractionOptions(
                      flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                    ),
                  ),
                  children: [
                    const MapBase(),
                    PolygonLayer(
                      polygons: [
                        for (final d in shapes)
                          if (d.type == 'Polygon')
                            Polygon(
                              points: d.points,
                              color: colour(d).withValues(alpha: 0.2),
                              borderColor: colour(d),
                              borderStrokeWidth: d.waiting ? 1.5 : 2.5,
                            ),
                        if (_symbol?.shape == 'area' && _vertices.length >= 3)
                          Polygon(
                            points: _vertices,
                            color: _symbol!.colour.withValues(alpha: 0.12),
                            borderColor: _symbol!.colour,
                            borderStrokeWidth: 1.5,
                          ),
                      ],
                    ),
                    PolylineLayer(
                      polylines: [
                        for (final d in shapes)
                          if (d.type == 'LineString')
                            Polyline(
                              points: d.points,
                              color: colour(d),
                              strokeWidth: 4,
                            ),
                        if (_symbol != null && _vertices.length >= 2)
                          Polyline(
                            points: _vertices,
                            color: _symbol!.colour,
                            strokeWidth: 2,
                          ),
                      ],
                    ),
                    MarkerLayer(
                      markers: [
                        for (final d in shapes)
                          if (d.type == 'Point')
                            Marker(
                              point: d.points.first,
                              width: 30,
                              height: 30,
                              child: Icon(
                                Icons.location_on,
                                size: 30,
                                color: colour(d),
                              ),
                            ),
                        for (final v in _vertices)
                          Marker(
                            point: v,
                            width: 14,
                            height: 14,
                            child: DecoratedBox(
                              decoration: BoxDecoration(
                                color: Colors.white,
                                shape: BoxShape.circle,
                                border: Border.all(
                                  color: _symbol?.colour ?? Colors.black,
                                  width: 3,
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            if (drawing) ...[
              const SizedBox(height: 12),
              SectionTitle(l10n.fieldMapDraw),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  for (final x in f.symbols.where((x) => x.active))
                    ChoiceChip(
                      key: Key('field-symbol-${x.key}'),
                      avatar: CircleAvatar(
                        backgroundColor: x.colour,
                        radius: 6,
                      ),
                      label: Text(x.name(lang)),
                      selected: _symbol?.key == x.key,
                      onSelected: (_) => setState(() {
                        _symbol = x;
                        _vertices.clear();
                      }),
                    ),
                ],
              ),
              if (_symbol != null) ...[
                const SizedBox(height: 8),
                Text(switch (_symbol!.shape) {
                  'point' => l10n.fieldMapHintPoint,
                  'line' => l10n.fieldMapHintLine,
                  _ => l10n.fieldMapHintArea,
                }, style: theme.textTheme.bodySmall),
                const SizedBox(height: 8),
                TextField(
                  key: const Key('field-map-text'),
                  controller: _text,
                  maxLength: 300,
                  decoration: InputDecoration(labelText: l10n.fieldMapText),
                ),
                if (_symbol!.counted)
                  NumberStepper(
                    controller: _count,
                    label: l10n.fieldMapNumber,
                    min: 1,
                    max: 999,
                  ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton(
                      key: const Key('field-map-save'),
                      onPressed: _ready && !_busy ? _save : null,
                      child: Text(l10n.fieldMapSave),
                    ),
                    OutlinedButton(
                      onPressed: _vertices.isEmpty
                          ? null
                          : () => setState(_vertices.removeLast),
                      child: Text(l10n.fieldMapUndo),
                    ),
                    TextButton(
                      onPressed: _reset,
                      child: Text(l10n.fieldMapCancel),
                    ),
                  ],
                ),
              ],
            ],
            const SizedBox(height: 16),
            if (f.warnings.isNotEmpty) ...[
              Pill(
                l10n.fieldMapWarnings(f.warnings.length),
                tone: Tone.amber,
                icon: Icons.warning_amber,
              ),
              const SizedBox(height: 12),
            ],
            // Every element in words too: nothing is known from the picture alone.
            SectionTitle(l10n.fieldMapElements),
            if (shapes.isEmpty) Text(l10n.fieldMapEmpty),
            for (final d in shapes)
              ListTile(
                key: Key('field-drawing-${d.id}'),
                contentPadding: EdgeInsets.zero,
                leading: Icon(
                  d.type == 'Point'
                      ? Icons.location_on
                      : d.type == 'LineString'
                      ? Icons.timeline
                      : Icons.pentagon_outlined,
                  color: colour(d),
                ),
                title: Text(
                  [
                    symbols[d.symbol]?.name(lang) ?? d.symbol,
                    if (d.count != null) '(${d.count})',
                  ].join(' '),
                ),
                subtitle: Text(
                  [
                    if (d.text != null) d.text!,
                    if (d.waiting)
                      l10n.fieldMapWaiting
                    else
                      [
                        d.byName ?? '',
                        d.byRoom ? l10n.fieldMapByRoom : l10n.fieldMapByField,
                      ].where((x) => x.isNotEmpty).join(' · '),
                    if (d.late) l10n.fieldMapLate,
                  ].join(' · '),
                ),
                trailing: d.mine && !d.waiting && drawing
                    ? IconButton(
                        tooltip: l10n.fieldMapDelete,
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () => unawaited(_delete(d)),
                      )
                    : null,
              ),
          ],
        ],
      ),
    );
  }
}
