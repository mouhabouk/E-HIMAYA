import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:uuid/uuid.dart';

import '../core/http/models.dart' show GeoPoint;
import '../core/location/location_service.dart';
import '../core/storage/secure_store.dart';
import '../core/ui/components.dart';
import '../core/ui/map_controls.dart';
import '../core/ui/tokens.dart';
import '../features/places/places_models.dart' show distanceM;
import '../l10n/app_localizations.dart';
import 'mission_box.dart' show MissionBox;
import 'prevention/prevention_store.dart';
import 'screens/field_widgets.dart' show push;
import 'staff_api.dart';
import 'staff_chrome.dart';
import 'staff_controller.dart' show staffApiProvider, staffControllerProvider;

/// FS1 field survey (docs/phase-fs/design-fs.md, Yamen 2026-11-16): the agents the administrator
/// assigned to a survey layer see «مسح ميداني». They stand at the place, press «أضف موقعي», fill
/// the card and confirm. The phone checks nothing: the server merges, isolates the weak positions
/// and draws the conflicts. A capture waits on the phone until the server has it; the agent
/// deletes it there, or withdraws it once sent.

/// A card field the agent fills in (the administrator's choice per layer).
@immutable
class SurveyField {
  const SurveyField({
    required this.key,
    required this.label,
    required this.type,
    this.options = const [],
    this.min,
    this.max,
    this.required = false,
  });

  factory SurveyField.fromJson(Map<String, dynamic> j) => SurveyField(
    key: j['key'] as String,
    label: j['label'] as String? ?? j['key'] as String,
    type: j['type'] as String? ?? 'text',
    options: [for (final o in j['options'] as List? ?? const []) '$o'],
    min: (j['min'] as num?)?.toInt(),
    max: (j['max'] as num?)?.toInt(),
    required: j['required'] as bool? ?? false,
  );

  final String key;
  final String label;

  /// text, number, list, stars, yesno, photo or phone.
  final String type;
  final List<String> options;
  final int? min;
  final int? max;
  final bool required;
}

@immutable
class SurveyLayerApp {
  const SurveyLayerApp({
    required this.id,
    required this.name,
    required this.one,
    required this.colour,
    required this.campaign,
    required this.fields,
    required this.via,
    this.radiusM = 50,
    this.approved = const [],
  });

  factory SurveyLayerApp.fromJson(Map<String, dynamic> j) => SurveyLayerApp(
    id: j['id'] as String,
    name: j['name'] as String,
    one: j['one'] as String? ?? '',
    colour: j['colour'] as String? ?? '#1565C0',
    campaign: j['campaign'] as String? ?? '',
    fields: [
      for (final f in j['fields'] as List? ?? const [])
        SurveyField.fromJson(f as Map<String, dynamic>),
    ],
    via: [for (final v in j['via'] as List? ?? const []) '$v'],
    radiusM: (j['radius_m'] as num?)?.toInt() ?? 50,
    approved: [
      for (final p in j['approved'] as List? ?? const [])
        if (p is Map<String, dynamic>) SurveyApprovedPoint.fromJson(p),
    ],
  );

  final String id;
  final String name;

  /// The name of one point («نزل», «نقطة زرقاء»).
  final String one;
  final String colour;
  final String campaign;
  final List<SurveyField> fields;

  /// How the agent was assigned: «عون», «المركز», «الولاية», «المجموعة».
  final List<String> via;

  /// Data sync (Yamen 2026-11-17): the distance within which two captures are the same place.
  final int radiusM;

  /// The points already approved or updated lately: shown «مُقرّة ومحيّنة», not captured again.
  final List<SurveyApprovedPoint> approved;

  /// The approved point within [radiusM] of [at], if any.
  SurveyApprovedPoint? approvedNear(GeoPoint at) {
    SurveyApprovedPoint? best;
    var bestM = double.infinity;
    for (final p in approved) {
      final m = distanceM(at.lat, at.lon, p.lat, p.lon);
      if (m <= radiusM && m < bestM) {
        best = p;
        bestM = m;
      }
    }
    return best;
  }

  Color get color {
    final hex = int.tryParse(colour.replaceFirst('#', ''), radix: 16);
    return hex == null ? const Color(0xFF1565C0) : Color(0xFF000000 | hex);
  }
}

/// A point the administrator or the mapping team approved or updated (data sync, Yamen 2026-11-17).
@immutable
class SurveyApprovedPoint {
  const SurveyApprovedPoint({
    required this.number,
    required this.lat,
    required this.lon,
    required this.values,
    this.by,
  });

  factory SurveyApprovedPoint.fromJson(Map<String, dynamic> j) =>
      SurveyApprovedPoint(
        number: (j['number'] as num?)?.toInt() ?? 0,
        lat: (j['lat'] as num).toDouble(),
        lon: (j['lon'] as num).toDouble(),
        values: j['values'] as Map<String, dynamic>? ?? const {},
        by: j['source_synced_by'] as String? ?? j['decided_by_name'] as String?,
      );

  final int number;
  final double lat;
  final double lon;
  final Map<String, dynamic> values;
  final String? by;
}

/// One capture: on the phone until sent ([sent] false), then as the server keeps it.
@immutable
class SurveyCapture {
  const SurveyCapture({
    required this.clientId,
    required this.layerId,
    required this.lat,
    required this.lon,
    required this.accuracyM,
    required this.capturedAt,
    this.values = const {},
    this.status = 'pending',
    this.pointNumber,
    this.sent = false,
  });

  factory SurveyCapture.fromJson(Map<String, dynamic> j) => SurveyCapture(
    clientId: j['client_id'] as String,
    layerId: j['layer_id'] as String,
    lat: (j['lat'] as num).toDouble(),
    lon: (j['lon'] as num).toDouble(),
    accuracyM: (j['accuracy_m'] as num).toDouble(),
    capturedAt: DateTime.parse(j['captured_at'] as String),
    values: Map<String, dynamic>.of(
      j['values'] as Map<String, dynamic>? ?? const {},
    ),
    status: j['status'] as String? ?? 'pending',
    pointNumber: (j['point_number'] as num?)?.toInt(),
    sent: j['sent'] as bool? ?? j.containsKey('received_at'),
  );

  final String clientId;
  final String layerId;
  final double lat;
  final double lon;
  final double accuracyM;
  final DateTime capturedAt;
  final Map<String, dynamic> values;

  /// pending (on the phone), ok, weak or withdrawn; refused or closed when the server said no.
  final String status;
  final int? pointNumber;
  final bool sent;

  Map<String, dynamic> toBody() => {
    'client_id': clientId,
    'layer_id': layerId,
    'lat': lat,
    'lon': lon,
    'accuracy_m': accuracyM,
    'captured_at': capturedAt.toUtc().toIso8601String(),
    'values': values,
  };

  Map<String, dynamic> toJson() => {
    ...toBody(),
    'status': status,
    'sent': sent,
  };

  SurveyCapture copyWith({String? status}) => SurveyCapture(
    clientId: clientId,
    layerId: layerId,
    lat: lat,
    lon: lon,
    accuracyM: accuracyM,
    capturedAt: capturedAt,
    values: values,
    status: status ?? this.status,
    pointNumber: pointNumber,
    sent: sent,
  );
}

/// Coordinates with five decimals (about one metre), as on the dashboard.
/// Isolated left to right, so an Arabic line keeps the latitude first.
String surveyCoords(double lat, double lon) =>
    '\u2066${lat.toStringAsFixed(5)}, ${lon.toStringAsFixed(5)}\u2069';

/// The captures that wait on the phone, sealed with the key of the missions' box (erased with it).
class SurveyBox {
  SurveyBox(BlobStore blobs, SecureStore secure)
    : _sealed = SealedBlobs(blobs, secure, MissionBox.keyName);

  final SealedBlobs _sealed;
  static const _pending = 'survey-pending.bin';

  Future<List<SurveyCapture>> pending() async {
    if (!await _sealed.opened()) return const [];
    final j = await _sealed.readJson(_pending) as List? ?? const [];
    return [
      for (final c in j) SurveyCapture.fromJson(c as Map<String, dynamic>),
    ];
  }

  Future<void> savePending(List<SurveyCapture> rows) =>
      _sealed.writeJson(_pending, [for (final c in rows) c.toJson()]);

  Future<void> wipe() => _sealed.wipe();
}

final surveyBlobStoreProvider = Provider<BlobStore>(
  (ref) => FileBlobStore(folder: 'staff_survey'),
);

final surveyBoxProvider = Provider<SurveyBox>(
  (ref) => SurveyBox(
    ref.watch(surveyBlobStoreProvider),
    ref.watch(secureStoreProvider),
  ),
);

@immutable
class SurveyState {
  const SurveyState({
    this.layers = const [],
    this.sent = const [],
    this.pending = const [],
    this.answers = const {},
    this.loaded = false,
    this.offline = false,
    this.busy = false,
  });

  final List<SurveyLayerApp> layers;

  /// The captures the server has (the agent's own).
  final List<SurveyCapture> sent;

  /// The captures still on the phone.
  final List<SurveyCapture> pending;

  /// The server's last answer per capture: refused (not assigned) or closed (campaign over).
  final Map<String, String> answers;
  final bool loaded;
  final bool offline;
  final bool busy;

  List<SurveyCapture> mine(String layerId) => [
    for (final c in pending)
      if (c.layerId == layerId) c,
    for (final c in sent)
      if (c.layerId == layerId) c,
  ];

  SurveyState copyWith({
    List<SurveyLayerApp>? layers,
    List<SurveyCapture>? sent,
    List<SurveyCapture>? pending,
    Map<String, String>? answers,
    bool? loaded,
    bool? offline,
    bool? busy,
  }) => SurveyState(
    layers: layers ?? this.layers,
    sent: sent ?? this.sent,
    pending: pending ?? this.pending,
    answers: answers ?? this.answers,
    loaded: loaded ?? this.loaded,
    offline: offline ?? this.offline,
    busy: busy ?? this.busy,
  );
}

class SurveyController extends Notifier<SurveyState> {
  @override
  SurveyState build() => const SurveyState();

  StaffApi get _api => ref.read(staffApiProvider);
  SurveyBox get _box => ref.read(surveyBoxProvider);

  /// The layers and the agent's captures; the ones waiting on the phone are sent first.
  Future<void> load() async {
    final pending = await _box.pending();
    state = state.copyWith(pending: pending, busy: true);
    await _flush();
    try {
      final j = await _api.surveyJson();
      state = state.copyWith(
        layers: [
          for (final l in j['layers'] as List? ?? const [])
            SurveyLayerApp.fromJson(l as Map<String, dynamic>),
        ],
        sent: [
          for (final c in j['mine'] as List? ?? const [])
            SurveyCapture.fromJson({
              ...c as Map<String, dynamic>,
              'sent': true,
            }),
        ],
        loaded: true,
        offline: false,
        busy: false,
      );
    } on CrewError {
      // The administrator withdrew the idea or the screen: nothing to show.
      state = state.copyWith(layers: const [], loaded: true, busy: false);
    } on Object {
      state = state.copyWith(loaded: true, offline: true, busy: false);
    }
  }

  /// Sends what waits; a capture leaves the phone once the server answered it.
  Future<void> _flush() async {
    final pending = state.pending;
    if (pending.isEmpty) return;
    try {
      final j = await _api.surveyCapturesJson([
        for (final c in pending) c.toBody(),
      ]);
      final answers = {...state.answers};
      final done = <String>{};
      for (final r in j['results'] as List? ?? const []) {
        final m = r as Map<String, dynamic>;
        final id = m['client_id'] as String;
        done.add(id);
        final result = m['result'] as String;
        if (result == 'refused' || result == 'closed') answers[id] = result;
      }
      final left = [
        for (final c in pending)
          if (!done.contains(c.clientId)) c,
      ];
      await _box.savePending(left);
      state = state.copyWith(pending: left, answers: answers, offline: false);
    } on CrewError {
      // Kept on the phone: the agent sees it waiting and can delete it.
    } on Object {
      state = state.copyWith(offline: true);
    }
  }

  /// «أضف موقعي» then the card then the confirmation: kept on the phone, then sent.
  Future<void> add(
    SurveyLayerApp layer,
    GeoPoint at,
    Map<String, dynamic> values,
  ) async {
    final c = SurveyCapture(
      clientId: const Uuid().v4(),
      layerId: layer.id,
      lat: at.lat,
      lon: at.lon,
      accuracyM: at.accuracyM ?? 9999,
      capturedAt: DateTime.now(),
      values: values,
    );
    final pending = [...state.pending, c];
    await _box.savePending(pending);
    state = state.copyWith(pending: pending);
    await load();
  }

  /// Deletes a capture still on the phone, or withdraws one the server has. Returns false on a
  /// failure (no network: try again).
  Future<bool> remove(SurveyCapture c) async {
    if (!c.sent) {
      final left = [
        for (final p in state.pending)
          if (p.clientId != c.clientId) p,
      ];
      await _box.savePending(left);
      state = state.copyWith(pending: left);
      return true;
    }
    try {
      await _api.surveyWithdrawJson(c.clientId);
    } on Object {
      return false;
    }
    await load();
    return true;
  }

  String? _syncCursor;

  /// Data sync (Yamen 2026-11-17): asks what changed since the last call; a change of a survey
  /// point or of a map place reloads the layers, so a point approved elsewhere shows at once.
  /// Returns the period the administrator set for the survey app (seconds), 0 when it is off.
  Future<int> syncOnce() async {
    try {
      final j = await _api.syncChangesJson(_syncCursor, 'survey_app');
      final first = _syncCursor == null;
      _syncCursor = j['cursor'] as String?;
      final rule = j['rule'] as Map<String, dynamic>? ?? const {};
      final items = j['items'] as List? ?? const [];
      final touched = items.any((i) {
        final kind = (i as Map<String, dynamic>)['kind'];
        // A survey table added after this build reaches the feed as «survey.<table>».
        return kind == 'survey_point' ||
            kind == 'survey_layer' ||
            kind == 'layer_feature' ||
            kind == 'layer' ||
            (kind is String && kind.startsWith('survey.'));
      });
      if (!first && (touched || j['reset'] == true)) await load();
      if (rule['on'] == false) return 0;
      return (rule['every_s'] as num?)?.toInt() ?? 20;
    } on CrewError {
      // The administrator hid the idea: no polling.
      return 0;
    } on Object {
      // No network: try again on the default period.
      return 20;
    }
  }

  Future<void> wipe() async {
    _syncCursor = null;
    state = const SurveyState();
    await _box.wipe();
  }
}

final surveyControllerProvider =
    NotifierProvider<SurveyController, SurveyState>(SurveyController.new);

String _statusLabel(AppLocalizations l10n, SurveyState s, SurveyCapture c) {
  final answer = s.answers[c.clientId];
  if (answer == 'refused') return l10n.staffSurveyRefused;
  if (answer == 'closed') return l10n.staffSurveyClosed;
  return switch (c.status) {
    'pending' => l10n.staffSurveyPending,
    'weak' => l10n.staffSurveyWeak,
    'withdrawn' => l10n.staffSurveyWithdrawn,
    _ => l10n.staffSurveyReceived,
  };
}

Tone _statusTone(SurveyCapture c) => switch (c.status) {
  'pending' => Tone.amber,
  'weak' => Tone.orange,
  'withdrawn' => Tone.slate,
  _ => Tone.green,
};

/// On the agent's home: «مسح ميداني» when a layer is assigned to them (and the idea is shown).
class SurveyCard extends ConsumerStatefulWidget {
  const SurveyCard({super.key});

  @override
  ConsumerState<SurveyCard> createState() => _SurveyCardState();
}

class _SurveyCardState extends ConsumerState<SurveyCard> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() => ref.read(surveyControllerProvider.notifier).load());
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(staffControllerProvider).me;
    final s = ref.watch(surveyControllerProvider);
    if (!(me?.shows('field_survey_app') ?? true)) {
      return const SizedBox.shrink();
    }
    if (s.layers.isEmpty && s.pending.isEmpty) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: NavCard(
        key: const Key('open-survey'),
        icon: Icons.edit_location_alt,
        tone: Tone.teal,
        title: l10n.staffSurveyTitle,
        subtitle: l10n.staffSurveyLayers(s.layers.length),
        onTap: () => push(context, const SurveyScreen()),
      ),
    );
  }
}

/// The layers assigned to the agent.
class SurveyScreen extends ConsumerWidget {
  const SurveyScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(surveyControllerProvider);
    return Scaffold(
      appBar: StaffAppBar(title: l10n.staffSurveyTitle),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () =>
                  ref.read(surveyControllerProvider.notifier).load(),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Text(l10n.staffSurveyIntro),
                  if (s.pending.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Pill(
                      l10n.staffSurveyWaiting(s.pending.length),
                      key: const Key('survey-waiting'),
                      tone: Tone.amber,
                      icon: Icons.cloud_upload,
                    ),
                  ],
                  const SizedBox(height: 8),
                  if (s.layers.isEmpty)
                    AppCard(child: Text(l10n.staffSurveyNone))
                  else
                    for (final layer in s.layers)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: AppCard(
                          key: Key('survey-layer-${layer.id}'),
                          borderColor: layer.color,
                          onTap: () => push(
                            context,
                            SurveyLayerScreen(layerId: layer.id),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                layer.name,
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                              if (layer.campaign.isNotEmpty)
                                Text(layer.campaign),
                              Text(
                                l10n.staffSurveyMine(s.mine(layer.id).length),
                              ),
                              if (layer.via.isNotEmpty)
                                Text(
                                  l10n.staffSurveyVia(layer.via.join('، ')),
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                            ],
                          ),
                        ),
                      ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// One layer: the live position on the map, «أضف موقعي», and the agent's captures.
class SurveyLayerScreen extends ConsumerStatefulWidget {
  const SurveyLayerScreen({super.key, required this.layerId});

  final String layerId;

  @override
  ConsumerState<SurveyLayerScreen> createState() => _SurveyLayerScreenState();
}

class _SurveyLayerScreenState extends ConsumerState<SurveyLayerScreen> {
  final _map = MapController();
  Timer? _tick;
  Timer? _sync;
  GeoPoint? _here;
  bool _ready = false;
  bool _locating = false;
  bool _denied = false;

  @override
  void initState() {
    super.initState();
    unawaited(_start());
    unawaited(_follow());
  }

  /// Data sync: on the administrator's period while the layer is open.
  Future<void> _follow() async {
    final every = await ref.read(surveyControllerProvider.notifier).syncOnce();
    if (!mounted || every <= 0) return;
    _sync = Timer(Duration(seconds: every), () => unawaited(_follow()));
  }

  Future<void> _start() async {
    final loc = ref.read(locationServiceProvider);
    final ok = await loc.ensurePermission() == LocationAvailability.granted;
    if (!mounted) return;
    if (!ok) {
      setState(() => _denied = true);
      return;
    }
    await _locate();
    _tick = Timer.periodic(const Duration(seconds: 4), (_) => _locate());
  }

  Future<void> _locate() async {
    if (_locating) return;
    _locating = true;
    final p = await ref
        .read(locationServiceProvider)
        .current(timeout: const Duration(seconds: 4));
    _locating = false;
    if (!mounted || p == null) return;
    final first = _here == null;
    setState(() => _here = p);
    if (first && _ready) _map.move(LatLng(p.lat, p.lon), 17);
  }

  @override
  void dispose() {
    _tick?.cancel();
    _sync?.cancel();
    super.dispose();
  }

  Future<void> _add(SurveyLayerApp layer) async {
    final at = _here;
    if (at == null) return;
    // The point is fixed when the agent presses, whatever the GPS says afterwards.
    final values = await Navigator.of(context).push<Map<String, dynamic>>(
      MaterialPageRoute(
        builder: (_) => SurveyFormScreen(layer: layer, at: at),
      ),
    );
    if (values == null || !mounted) return;
    final l10n = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.staffSurveyConfirmTitle(layer.one)),
        content: Text(
          '${surveyCoords(at.lat, at.lon)}\n'
          '${l10n.staffSurveyAccuracy((at.accuracyM ?? 0).round())}',
          textDirection: TextDirection.ltr,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(l10n.staffSurveyCancel),
          ),
          FilledButton(
            key: const Key('survey-confirm'),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(l10n.staffSurveyConfirm),
          ),
        ],
      ),
    );
    if (ok != true) return;
    await ref.read(surveyControllerProvider.notifier).add(layer, at, values);
  }

  Future<void> _remove(SurveyCapture c) async {
    final l10n = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(
          c.sent ? l10n.staffSurveyWithdrawAsk : l10n.staffSurveyDeleteAsk,
        ),
        content: Text(
          surveyCoords(c.lat, c.lon),
          textDirection: TextDirection.ltr,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(l10n.staffSurveyCancel),
          ),
          FilledButton(
            key: const Key('survey-delete-ok'),
            style: FilledButton.styleFrom(
              backgroundColor: Theme.of(context).colorScheme.error,
            ),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(l10n.staffSurveyDelete),
          ),
        ],
      ),
    );
    if (ok != true) return;
    final done = await ref.read(surveyControllerProvider.notifier).remove(c);
    if (!done && mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(l10n.staffSurveyRetry)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final s = ref.watch(surveyControllerProvider);
    final layer = s.layers.where((l) => l.id == widget.layerId).firstOrNull;
    if (layer == null) {
      return Scaffold(
        appBar: StaffAppBar(title: l10n.staffSurveyTitle),
        body: Center(child: Text(l10n.staffSurveyNone)),
      );
    }
    final mine = s.mine(layer.id);
    final me = ref.watch(staffControllerProvider).me;
    final canAdd = me?.shows('field_survey_app.add') ?? true;
    final canDelete = me?.shows('field_survey_app.delete') ?? true;
    final here = _here;
    final near = here == null ? null : layer.approvedNear(here);
    final centre = here == null
        ? const LatLng(36.8, 10.18)
        : LatLng(here.lat, here.lon);
    return Scaffold(
      appBar: StaffAppBar(title: layer.name, subtitle: layer.campaign),
      body: Column(
        children: [
          const ConnectionStrip(),
          SizedBox(
            height: 300,
            child: Stack(
              children: [
                FlutterMap(
                  mapController: _map,
                  options: MapOptions(
                    initialCenter: centre,
                    initialZoom: here == null ? 7 : 17,
                    onMapReady: () => _ready = true,
                    interactionOptions: const InteractionOptions(
                      flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                    ),
                  ),
                  children: [
                    const MapBase(),
                    if (here?.accuracyM != null)
                      CircleLayer(
                        circles: [
                          CircleMarker(
                            point: centre,
                            radius: here!.accuracyM!,
                            useRadiusInMeter: true,
                            color: theme.colorScheme.primary.withValues(
                              alpha: 0.12,
                            ),
                            borderColor: theme.colorScheme.primary,
                            borderStrokeWidth: 1,
                          ),
                        ],
                      ),
                    MarkerLayer(
                      markers: [
                        for (final p in layer.approved)
                          Marker(
                            point: LatLng(p.lat, p.lon),
                            width: 26,
                            height: 26,
                            child: Semantics(
                              label: l10n.staffSurveyApprovedTitle,
                              child: Icon(
                                Icons.verified,
                                size: 26,
                                color: Tone.green.colors(context).fill,
                              ),
                            ),
                          ),
                        for (final c in mine)
                          if (c.status != 'withdrawn')
                            Marker(
                              point: LatLng(c.lat, c.lon),
                              width: 32,
                              height: 32,
                              alignment: Alignment.topCenter,
                              child: Icon(
                                Icons.location_pin,
                                size: 32,
                                color: c.sent ? layer.color : Colors.orange,
                              ),
                            ),
                        if (here != null)
                          Marker(
                            point: centre,
                            width: 22,
                            height: 22,
                            child: Semantics(
                              label: l10n.staffSurveyHere,
                              child: Container(
                                decoration: BoxDecoration(
                                  color: theme.colorScheme.primary,
                                  shape: BoxShape.circle,
                                  border: Border.all(
                                    color: Colors.white,
                                    width: 3,
                                  ),
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                    MapControls(
                      home: centre,
                      homeZoom: here == null ? 7 : 17,
                      bottom: 28,
                    ),
                  ],
                ),
                PositionedDirectional(
                  end: 0,
                  bottom: 0,
                  child: Container(
                    color: theme.colorScheme.surface.withValues(alpha: 0.85),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 6,
                      vertical: 2,
                    ),
                    child: Text(
                      ref.watch(mapAttributionProvider),
                      textDirection: TextDirection.ltr,
                      style: theme.textTheme.labelSmall,
                    ),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_denied)
                  Text(
                    l10n.staffSurveyNoLocation,
                    style: TextStyle(color: theme.colorScheme.error),
                  )
                else if (here == null)
                  Text(l10n.staffSurveyLocating)
                else
                  Text(
                    '${surveyCoords(here.lat, here.lon)} · '
                    '${l10n.staffSurveyAccuracy((here.accuracyM ?? 0).round())}',
                    key: const Key('survey-here'),
                    textDirection: TextDirection.ltr,
                  ),
                if (near != null) ...[
                  const SizedBox(height: 8),
                  AppCard(
                    key: const Key('survey-approved-near'),
                    padding: const EdgeInsets.all(12),
                    child: Row(
                      children: [
                        Icon(
                          Icons.verified,
                          color: Tone.green.colors(context).fill,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                '${near.values['name'] ?? layer.one}'
                                '${near.number == 0 ? '' : ' · \u2066#${near.number}\u2069'}',
                                style: theme.textTheme.titleSmall,
                              ),
                              Text(l10n.staffSurveyApprovedHere),
                              if (near.by != null)
                                Text(
                                  near.by!,
                                  style: theme.textTheme.bodySmall,
                                ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
                const SizedBox(height: 8),
                if (canAdd)
                  FilledButton.icon(
                    key: const Key('survey-add'),
                    onPressed: here == null || s.busy
                        ? null
                        : () => _add(layer),
                    icon: const Icon(Icons.add_location_alt),
                    label: Text(l10n.staffSurveyAddHere),
                  ),
                SectionTitle(l10n.staffSurveyMineTitle),
                if (mine.isEmpty) Text(l10n.staffSurveyNoCapture),
                for (final c in mine)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: AppCard(
                      key: Key('survey-capture-${c.clientId}'),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 8,
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '${c.values['name'] ?? layer.one}'
                                  '${c.pointNumber == null ? '' : ' · \u2066#${c.pointNumber}\u2069'}',
                                ),
                                Text(
                                  surveyCoords(c.lat, c.lon),
                                  textDirection: TextDirection.ltr,
                                  style: theme.textTheme.bodySmall,
                                ),
                                const SizedBox(height: 4),
                                Pill(
                                  _statusLabel(l10n, s, c),
                                  tone: _statusTone(c),
                                ),
                              ],
                            ),
                          ),
                          if (c.status != 'withdrawn' && canDelete)
                            IconButton(
                              key: Key('survey-delete-${c.clientId}'),
                              tooltip: l10n.staffSurveyDelete,
                              icon: const Icon(Icons.delete_outline),
                              onPressed: () => _remove(c),
                            ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// The card of the point, built from the layer's fields. Nothing is required by the phone.
class SurveyFormScreen extends StatefulWidget {
  const SurveyFormScreen({super.key, required this.layer, required this.at});

  final SurveyLayerApp layer;
  final GeoPoint at;

  @override
  State<SurveyFormScreen> createState() => _SurveyFormScreenState();
}

class _SurveyFormScreenState extends State<SurveyFormScreen> {
  final _values = <String, dynamic>{};
  final _texts = <String, TextEditingController>{};

  TextEditingController _text(String key) =>
      _texts.putIfAbsent(key, TextEditingController.new);

  @override
  void dispose() {
    for (final t in _texts.values) {
      t.dispose();
    }
    super.dispose();
  }

  Map<String, dynamic> _collect() {
    final out = <String, dynamic>{..._values};
    for (final f in widget.layer.fields) {
      final t = _texts[f.key]?.text.trim();
      if (t == null || t.isEmpty) continue;
      out[f.key] = f.type == 'number' ? (num.tryParse(t) ?? t) : t;
    }
    return out;
  }

  Widget _field(AppLocalizations l10n, SurveyField f) {
    final label = f.required ? '${f.label} *' : f.label;
    switch (f.type) {
      case 'list':
        return DropdownButtonFormField<String>(
          key: Key('survey-field-${f.key}'),
          initialValue: _values[f.key] as String?,
          decoration: InputDecoration(labelText: label),
          items: [
            for (final o in f.options)
              DropdownMenuItem(value: o, child: Text(o)),
          ],
          onChanged: (v) => setState(() => _values[f.key] = v),
        );
      case 'stars':
        final max = f.max ?? 5;
        final v = _values[f.key] as int? ?? 0;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label),
            Wrap(
              children: [
                for (var i = f.min ?? 1; i <= max; i++)
                  IconButton(
                    key: Key('survey-star-${f.key}-$i'),
                    icon: Icon(i <= v ? Icons.star : Icons.star_border),
                    onPressed: () => setState(() => _values[f.key] = i),
                  ),
              ],
            ),
          ],
        );
      case 'yesno':
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label),
            Wrap(
              spacing: 8,
              children: [
                for (final (v, text) in [
                  ('نعم', l10n.staffSurveyYes),
                  ('لا', l10n.staffSurveyNo),
                ])
                  ChoiceChip(
                    label: Text(text),
                    selected: _values[f.key] == v,
                    onSelected: (_) => setState(() => _values[f.key] = v),
                  ),
              ],
            ),
          ],
        );
      case 'photo':
        return ListTile(
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.photo_camera_outlined),
          title: Text(label),
          subtitle: Text(l10n.staffSurveyPhotoLater),
        );
      default:
        return TextField(
          key: Key('survey-field-${f.key}'),
          controller: _text(f.key),
          decoration: InputDecoration(labelText: label),
          maxLength: 200,
          keyboardType: switch (f.type) {
            'number' => TextInputType.number,
            'phone' => TextInputType.phone,
            _ => TextInputType.text,
          },
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final at = widget.at;
    return Scaffold(
      appBar: StaffAppBar(
        title: widget.layer.one.isEmpty ? widget.layer.name : widget.layer.one,
        subtitle: surveyCoords(at.lat, at.lon),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            l10n.staffSurveyAccuracy((at.accuracyM ?? 0).round()),
            textDirection: TextDirection.ltr,
          ),
          const SizedBox(height: 8),
          for (final f in widget.layer.fields)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: _field(l10n, f),
            ),
          FilledButton(
            key: const Key('survey-form-next'),
            onPressed: () => Navigator.of(context).pop(_collect()),
            child: Text(l10n.staffSurveyNext),
          ),
        ],
      ),
    );
  }
}
