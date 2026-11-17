import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../features/admin/app_features.dart';
import '../../l10n/app_localizations.dart';
import '../config/app_config.dart';
import '../config/providers.dart';
import '../connectivity/connectivity.dart';
import '../http/api_client.dart';
import '../logging/log.dart';

final _log = logger('map_controls');

/// One control on every map of the app (Yamen 2026-11-17, standing rule; additions/36-map-controls):
/// «every map has + and − buttons, moves with the hand, and shows the satellite when the internet is
/// reached». [MapBase] draws the background (street map or satellite imagery, with the place names in
/// the hybrid view) and [MapControls] the buttons. The satellite is an axis in the administrator's
/// hands («idea.map_satellite», catalogue key `app_map_satellite`): closed, the chip leaves every map
/// and the street map stays.
const satelliteFeature = 'app_map_satellite';

/// Imagery tiles that fail in a row before the map goes back to the street map.
const _failedTiles = 4;

enum MapBackgroundMode { map, satellite, hybrid }

class TileSource {
  const TileSource({
    required this.tiles,
    required this.attribution,
    required this.maxZoom,
  });

  final List<String> tiles;
  final String attribution;
  final int maxZoom;

  static TileSource fromJson(Map<String, Object?> j) => TileSource(
    tiles: [for (final t in j['tiles'] as List? ?? const []) t as String],
    attribution: j['attribution'] as String? ?? '',
    maxZoom: (j['max_zoom'] as num?)?.toInt() ?? 15,
  );
}

class MapBackgroundSource {
  const MapBackgroundSource({required this.satellite, required this.labels});

  final TileSource satellite;
  final TileSource labels;
}

/// `GET /api/v1/map-background/app`: the open imagery and the place names; null when the
/// administrator closed it, without network, or on any failure (the street map stays).
final mapBackgroundSourceProvider = FutureProvider<MapBackgroundSource?>((
  ref,
) async {
  if (!ref.watch(shownFeaturesProvider).shows(satelliteFeature)) return null;
  if (!(ref.watch(onlineProvider).value ?? false)) return null;
  try {
    final r = await ref
        .read(apiDioProvider)
        .get<Map<String, Object?>>('/api/v1/map-background/app');
    final b = r.data;
    if (b == null) return null;
    return MapBackgroundSource(
      satellite: TileSource.fromJson(b['satellite'] as Map<String, Object?>),
      labels: TileSource.fromJson(b['labels'] as Map<String, Object?>),
    );
  } on Object catch (e) {
    _log.info('map background not read: $e');
    return null;
  }
});

/// The background chosen on this phone (kept while the app runs), and whether the imagery stopped
/// arriving (back to the street map until the network comes back).
class MapBackgroundState {
  const MapBackgroundState({
    this.mode = MapBackgroundMode.map,
    this.unreachable = false,
  });

  final MapBackgroundMode mode;
  final bool unreachable;
}

class MapBackgroundController extends Notifier<MapBackgroundState> {
  int _failed = 0;

  @override
  MapBackgroundState build() {
    // Back on the network: the imagery is tried again.
    ref.listen(onlineProvider, (_, next) {
      if (next.value ?? false) {
        _failed = 0;
        state = MapBackgroundState(mode: state.mode);
      }
    });
    return const MapBackgroundState();
  }

  void choose(MapBackgroundMode mode) {
    _failed = 0;
    state = MapBackgroundState(mode: mode, unreachable: state.unreachable);
  }

  void tileFailed() {
    _failed += 1;
    if (_failed == _failedTiles) {
      state = MapBackgroundState(mode: state.mode, unreachable: true);
    }
  }

  void tileArrived() => _failed = 0;
}

final mapBackgroundProvider =
    NotifierProvider<MapBackgroundController, MapBackgroundState>(
      MapBackgroundController.new,
    );

/// What the maps draw now: the street map unless the imagery is chosen, allowed and reachable.
final effectiveMapBackgroundProvider = Provider<MapBackgroundMode>((ref) {
  final s = ref.watch(mapBackgroundProvider);
  final source = ref.watch(mapBackgroundSourceProvider).value;
  if (source == null || s.unreachable) return MapBackgroundMode.map;
  return s.mode;
});

/// The background layer of a map: put it first in the `children` of a [FlutterMap].
class MapBase extends ConsumerWidget {
  const MapBase({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppConfig config = ref.watch(appConfigProvider);
    final mode = ref.watch(effectiveMapBackgroundProvider);
    final source = ref.watch(mapBackgroundSourceProvider).value;
    final street = TileLayer(
      urlTemplate: config.mapTileUrl,
      userAgentPackageName: AppConfig.applicationId,
    );
    if (mode == MapBackgroundMode.map || source == null) return street;
    final controller = ref.read(mapBackgroundProvider.notifier);
    final satellite = TileLayer(
      urlTemplate: source.satellite.tiles.first,
      maxNativeZoom: source.satellite.maxZoom,
      userAgentPackageName: AppConfig.applicationId,
      errorTileCallback: (_, _, _) => controller.tileFailed(),
      tileBuilder: (context, child, tile) {
        controller.tileArrived();
        return child;
      },
    );
    if (mode == MapBackgroundMode.satellite) return satellite;
    return Stack(
      children: [
        satellite,
        TileLayer(
          urlTemplate: source.labels.tiles.first,
          maxNativeZoom: source.labels.maxZoom,
          userAgentPackageName: AppConfig.applicationId,
        ),
      ],
    );
  }
}

/// The attribution of the background in force (street map or imagery), for the corner of a map.
final mapAttributionProvider = Provider<String>((ref) {
  final mode = ref.watch(effectiveMapBackgroundProvider);
  final source = ref.watch(mapBackgroundSourceProvider).value;
  if (mode == MapBackgroundMode.map || source == null) {
    return ref.watch(appConfigProvider).mapAttribution;
  }
  return source.satellite.attribution;
});

/// + and −, the return to the view of the screen, and the background chip, at the bottom end of the
/// map: put it last in the `children` of a [FlutterMap] (the hand moves the map as before).
class MapControls extends ConsumerWidget {
  const MapControls({super.key, this.home, this.homeZoom, this.bottom = 12});

  /// The point of the screen (the report, the user's position): shows the button that returns
  /// there, at [homeZoom] (the zoom the screen opened with when omitted).
  final LatLng? home;
  final double? homeZoom;

  /// Distance from the bottom of the map (above an attribution).
  final double bottom;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final allowed = ref.watch(shownFeaturesProvider).shows(satelliteFeature);
    final online = ref.watch(onlineProvider).value ?? true;
    final state = ref.watch(mapBackgroundProvider);
    final source = ref.watch(mapBackgroundSourceProvider).value;
    final mode = ref.watch(effectiveMapBackgroundProvider);
    final satellite = mode != MapBackgroundMode.map;
    final offline = !online || state.unreachable;
    final canSwitch = source != null && !offline;
    final notifier = ref.read(mapBackgroundProvider.notifier);
    final controller = MapController.of(context);
    void zoom(double delta) {
      final camera = controller.camera;
      controller.move(camera.center, camera.zoom + delta);
    }

    final home = this.home;

    Widget button(IconData icon, String label, VoidCallback onTap) => Semantics(
      button: true,
      label: label,
      excludeSemantics: true,
      child: Tooltip(
        message: label,
        child: InkWell(
          onTap: onTap,
          child: SizedBox(width: 48, height: 48, child: Icon(icon)),
        ),
      ),
    );

    final stack = Material(
      color: theme.colorScheme.surface,
      elevation: 2,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.dividerColor),
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          button(Icons.add, l10n.mapZoomIn, () => zoom(1)),
          const Divider(height: 1),
          button(Icons.remove, l10n.mapZoomOut, () => zoom(-1)),
          if (home != null) ...[
            const Divider(height: 1),
            button(
              Icons.my_location,
              l10n.mapHome,
              () => controller.move(home, homeZoom ?? controller.camera.zoom),
            ),
          ],
        ],
      ),
    );
    final background = <Widget>[
      Semantics(
        button: true,
        enabled: canSwitch,
        toggled: satellite,
        label: satellite ? l10n.mapToStreet : l10n.mapToSatellite,
        hint: offline ? l10n.mapSatelliteOffline : null,
        excludeSemantics: true,
        child: Tooltip(
          message: offline
              ? l10n.mapSatelliteOffline
              : (satellite ? l10n.mapToStreet : l10n.mapToSatellite),
          child: GestureDetector(
            onTap: canSwitch
                ? () => notifier.choose(
                    satellite
                        ? MapBackgroundMode.map
                        : MapBackgroundMode.satellite,
                  )
                : null,
            child: _BackgroundChip(
              toSatellite: !satellite,
              disabled: !canSwitch,
              caption: satellite ? l10n.mapToStreet : l10n.mapToSatellite,
              offline: offline ? l10n.mapNoInternet : null,
            ),
          ),
        ),
      ),
      if (satellite) ...[
        const SizedBox(height: 8),
        FilterChip(
          label: Text(l10n.mapPlaceNames),
          selected: state.mode == MapBackgroundMode.hybrid,
          onSelected: (on) => notifier.choose(
            on ? MapBackgroundMode.hybrid : MapBackgroundMode.satellite,
          ),
        ),
      ],
    ];

    // A short map (a card of 220 dp) puts the background chip beside the buttons, not under them.
    return LayoutBuilder(
      builder: (context, constraints) {
        final tall =
            constraints.maxHeight >=
            (home != null ? 3 : 2) * 49 +
                (allowed ? 74 : 0) +
                (satellite ? 48 : 0) +
                bottom +
                4;
        return Align(
          alignment: AlignmentDirectional.bottomEnd,
          child: Padding(
            padding: EdgeInsetsDirectional.only(end: 12, bottom: bottom),
            child: tall
                ? Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      stack,
                      if (allowed) ...[
                        const SizedBox(height: 10),
                        ...background,
                      ],
                    ],
                  )
                : Row(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      if (allowed) ...[
                        Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: background,
                        ),
                        const SizedBox(width: 10),
                      ],
                      stack,
                    ],
                  ),
          ),
        );
      },
    );
  }
}

/// A 64 dp thumbnail of the view the chip switches to, with its word.
class _BackgroundChip extends StatelessWidget {
  const _BackgroundChip({
    required this.toSatellite,
    required this.disabled,
    required this.caption,
    this.offline,
  });

  final bool toSatellite;
  final bool disabled;
  final String caption;
  final String? offline;

  @override
  Widget build(BuildContext context) {
    final thumb = toSatellite
        ? const BoxDecoration(
            gradient: RadialGradient(
              center: Alignment(-0.4, -0.4),
              colors: [
                Color(0xFF6F7D3E),
                Color(0xFF4B5A2A),
                Color(0xFF8A7A52),
                Color(0xFF1D3A5C),
              ],
              stops: [0, 0.4, 0.7, 0.71],
            ),
          )
        : const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFF2EFE9), Color(0xFFF2EFE9), Color(0xFFAAD3DF)],
              stops: [0, 0.6, 0.6],
            ),
          );
    final chip = Container(
      width: 64,
      height: 64,
      decoration: BoxDecoration(
        border: Border.all(color: Colors.white, width: 2),
        borderRadius: BorderRadius.circular(12),
        boxShadow: const [
          BoxShadow(
            color: Color(0x40182038),
            blurRadius: 6,
            offset: Offset(0, 2),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(10),
        child: DecoratedBox(
          decoration: thumb,
          child: Stack(
            children: [
              if (offline != null)
                PositionedDirectional(
                  top: 0,
                  start: 0,
                  end: 0,
                  child: ColoredBox(
                    color: Theme.of(context).colorScheme.surface,
                    child: Text(
                      offline!,
                      textAlign: TextAlign.center,
                      maxLines: 1,
                      style: const TextStyle(
                        fontSize: 10,
                        height: 1.4,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ),
              PositionedDirectional(
                bottom: 0,
                start: 0,
                end: 0,
                child: ColoredBox(
                  color: const Color(0xBF182038),
                  child: Text(
                    caption,
                    textAlign: TextAlign.center,
                    maxLines: 1,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 12,
                      height: 1.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
    if (!disabled) return chip;
    return ColorFiltered(
      colorFilter: const ColorFilter.matrix(<double>[
        0.2126, 0.7152, 0.0722, 0, 0, //
        0.2126, 0.7152, 0.0722, 0, 0, //
        0.2126, 0.7152, 0.0722, 0, 0, //
        0, 0, 0, 1, 0, //
      ]),
      child: chip,
    );
  }
}
