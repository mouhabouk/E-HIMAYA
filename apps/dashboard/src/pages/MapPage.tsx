import { keepPreviousData, useQueries, useQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { Suspense, useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { FiltersBar } from "../components/FiltersBar";
import { LazyMapView } from "../components/LazyMap";
import { useExposureLayer } from "../lib/exposure";
import { readsHospitalLayer, useHospitalCapacityLayer } from "../lib/hospitals";
import { readsSecurings, useSecuringsLayer } from "../lib/securings";
import { useFieldDrawingsLayer } from "../lib/fieldDrawing";
import { useReadinessLayer } from "../lib/fireReadiness";
import { useRiverLayer, useSpiLayer } from "../lib/forecastSources";
import { useSavedPlaces } from "../components/SavedPlaces";
import { useAdminLayer } from "../components/AdminLayer";
import { useAddressWarningsLayer } from "../components/AddressWarningsLayer";
import { useFleetMapLayers } from "../components/FleetMapLayers";
import { useMapDataLayers, type FolderExtra } from "../components/MapDataLayers";
import { useResourceSearchLayer } from "../components/ResourceSearchLayer";
import {
  FieldLayerNote,
  layersFromUrl,
  useCoastalLayer,
  useCrisisLayer,
  useHotspotsLayer,
  useIncidentsLayer,
  useInspectionSitesLayer,
  useOrgCamerasLayer,
  useParLayer,
  useSitesLayer,
  useStreamsLayer,
  useVehiclesLayer,
  type MapLayerId,
} from "../components/SystemLayers";
import { WhatWhereSearch } from "../components/WhatWhereSearch";
import type { HeatPoint, MapHex, MapLine, MapMarker, MapPoi, MapPolygon } from "../components/MapView";
import { MapLegend, orgKindLabel } from "../components/OrgBits";
import { useMapWeather, useWeatherGrid, WeatherControls, WeatherPointCard, type WeatherViews } from "../components/WeatherLayer";
import { useAuth } from "../context/auth";
import { useSoftphone } from "../context/softphone";
import { useLiveEvents } from "../context/live";
import { useServices } from "../context/services";
import { directionOf } from "../i18n";
import type { BBox } from "../lib/filters";
import { useDebounced, useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { mapKey } from "../lib/liveCache";
import { gouvernoratsBounds, initialBoundsFor } from "../lib/mapStyle";
import { opsKeys } from "../lib/opsApi";
import { areaRings, type Message } from "../lib/opsTypes";
import { errorMessageKey } from "../lib/api";
import {
  canOpenDisasters,
  canOpenDrones,
  canOpenCoastal,
  canReadFireReadiness,
  canReadForecastSources,
  canReadAddressWarnings,
  canReadAnalytics,
  canOpenSensors,
  canOpenTowers,
  canReadOrgs,
  canReadPar,
  canReadResources,
  canOpenVehicleCard,
  canReadUpkeep,
  canSeeFieldUnits,
  canSeeInspectionSites,
  canUseTelephony,
  hasReadAccess,
} from "../lib/roles";
import { useCan } from "../lib/features";
import { useOilLayer } from "../lib/fleetUpkeep";
import { useStopsLayer } from "../lib/stops";
import { droneKeys, isFresh, TRACK_MINUTES, type DroneTrack } from "../lib/drones";
import { sensorKeys, type SensorState } from "../lib/sensors";
import { compassOf, recentEvent, towerKeys } from "../lib/towers";
import { useNow } from "../lib/phase9";
import type { DialBody } from "../lib/telephonyTypes";
import { queryKeys } from "../lib/staffApi";
import type { Page, StaffReport } from "../lib/types";
import { useEffectiveFilters } from "./useEffectiveFilters";
import { localized } from "../lib/localized";
import { PageTitle } from "../components/PageTitle";

const PAGE_SIZE = 200; // server maximum is 500
const MAX_PAGES = 2;
const ORG_LAYER_KEY = "ehimaya.mapOrgLayer";
const RESOURCE_LAYER_KEY = "ehimaya.mapResourceLayer";
const VOLUNTEER_LAYER_KEY = "ehimaya.mapVolunteerLayer";
const ALERT_LAYER_KEY = "ehimaya.mapAlertLayer";
const WEATHER_LAYER_KEY = "ehimaya.mapWeatherLayer";
const SENSOR_LAYER_KEY = "ehimaya.mapSensorLayer";
const AW_LAYER_KEY = "ehimaya.mapAddressWarningsLayer";
const SITES_LAYER_KEY = "ehimaya.mapIncidentSitesLayer";
const TOWER_LAYER_KEY = "ehimaya.mapTowerLayer";
// The wedge of a tower's view: MapLibre paints plain colours, the same in both themes.
const TOWER_VIEW = "#ea580c";
const TOWER_VIEW_ALERT = "#dc2626";
const DRONE_LAYER_KEY = "ehimaya.mapDroneLayer";
const EXPOSURE_LAYER_KEY = "ehimaya.mapExposureLayer";
const HOSPITAL_LAYER_KEY = "ehimaya.mapHospitalCapacityLayer";
const SECURINGS_LAYER_KEY = "ehimaya.mapSecuringsLayer";
const FIELD_DRAWINGS_LAYER_KEY = "ehimaya.mapFieldDrawingsLayer";
const HOTSPOTS_LAYER_KEY = "ehimaya.mapHotspotsLayer";
const INCIDENTS_LAYER_KEY = "ehimaya.mapIncidentsLayer";
const COASTAL_LAYER_KEY = "ehimaya.mapCoastalLayer";
const CRISIS_LAYER_KEY = "ehimaya.mapCrisisLayer";
const STREAMS_LAYER_KEY = "ehimaya.mapStreamsLayer";
const INSPECTIONS_LAYER_KEY = "ehimaya.mapInspectionsLayer";
const VEHICLES_LAYER_KEY = "ehimaya.mapVehiclesLayer";
const OIL_LAYER_KEY = "ehimaya.mapOilLayer";
const STOPS_LAYER_KEY = "ehimaya.mapStopsLayer";
const PAR_LAYER_KEY = "ehimaya.mapParLayer";
const ORG_CAMERAS_LAYER_KEY = "ehimaya.mapOrgCamerasLayer";
const GLOFAS_LAYER_KEY = "ehimaya.mapGlofasLayer";
const SPI_LAYER_KEY = "ehimaya.mapSpiLayer";
const READINESS_LAYER_KEY = "ehimaya.mapReadinessLayer";
// Drones (L5b): the camera's view and the path in purple, work areas in green, no-fly zones in red.
const DRONE_VIEW = "#7c3aed";
const DRONE_WORK = "#16a34a";
const DRONE_NO_FLY = "#dc2626";

const SENSOR_POI: Record<SensorState, MapPoi["kind"]> = {
  normal: "sensor",
  watch: "sensor_watch",
  alarm: "sensor_alarm",
  silent: "sensor_silent",
  disabled: "sensor_silent",
};
const WEATHER_VIEWS_KEY = "ehimaya.mapWeatherViews";

function storedViews(): WeatherViews {
  try {
    const raw = sessionStorage.getItem(WEATHER_VIEWS_KEY);
    if (raw) {
      const v = JSON.parse(raw) as Partial<WeatherViews>;
      return { fire: v.fire !== false, wind: v.wind !== false, rain: v.rain !== false };
    }
  } catch {
    /* ignore */
  }
  return { fire: true, wind: true, rain: true };
}

function storedLayer(key: string): boolean {
  try {
    return sessionStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

function storeLayer(key: string, on: boolean): void {
  try {
    sessionStorage.setItem(key, on ? "1" : "0");
  } catch {
    /* ignore */
  }
}

/**
 * A map layer switch remembered for the tab (like the institutions layer). A source screen opens the map with its
 * layer on through `/map?layers=<id>` (Yamen 2026-11-13: the same information reachable from more than one place).
 */
function useLayer(key: string, fromUrl = false): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(() => fromUrl || storedLayer(key));
  return [
    on,
    (value: boolean) => {
      setOn(value);
      storeLayer(key, value);
    },
  ];
}

/** The paths of the flying drones (their last 30 minutes), from the track queries. */
function droneLines(results: readonly { data?: DroneTrack }[]): MapLine[] {
  return results.flatMap(({ data }) =>
    data && data.items.length > 1
      ? [
          {
            id: `drone-track-${data.drone_id}`,
            coordinates: data.items.map((p) => [p.lon, p.lat] as [number, number]),
            colour: DRONE_VIEW,
          },
        ]
      : [],
  );
}

function alertPolygons(alerts: readonly Message[]): MapPolygon[] {
  return alerts.flatMap((a) =>
    areaRings(a.area.polygon).map((coordinates, i) => ({
      id: i === 0 ? a.id : `${a.id}-${i}`,
      coordinates,
      tone: a.severity ?? "low",
    })),
  );
}

/** FR-C-02 (map): reports in the visible area, coloured by status, updated live. */
export function MapPage() {
  const { t } = useTranslation();
  const { api, mapStyleUrl } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const navigate = useNavigate();
  const { filters, national } = useEffectiveFilters();
  const [rawBBox, setRawBBox] = useState<BBox | null>(null);
  const bbox = useDebounced(rawBBox, 400);
  const [fresh, setFresh] = useState<ReadonlySet<string>>(new Set());
  const [initialBounds] = useState(() => initialBoundsFor(user?.identity.gouvernoratCode ?? null));
  const location = useLocation();
  const [asked] = useState(() => layersFromUrl(location.search));
  const wants = (id: MapLayerId) => asked.has(id);
  const roles = user?.identity.roles ?? [];
  // The inspector general opens the map for the field layers only: the reports and the room's layers stay the readers'.
  const reads = hasReadAccess(roles);
  // Yamen 2026-11-16: every layer follows the administrator's permissions too (its source screen or its axis), not only
  // the roles; a hidden screen or a stopped axis takes its layer away.
  const orgLayerAllowed = useCan("orgs", canReadOrgs(user?.identity.roles ?? []));
  const [orgLayer, setOrgLayer] = useLayer(ORG_LAYER_KEY, wants("orgs"));
  const showOrgs = orgLayerAllowed && orgLayer;
  const resourceLayerAllowed = useCan("resources", canReadResources(user?.identity.roles ?? []));
  const [resourceLayer, setResourceLayer] = useLayer(RESOURCE_LAYER_KEY, wants("resources"));
  const showResources = resourceLayerAllowed && resourceLayer;
  const [volunteerLayer, setVolunteerLayer] = useLayer(VOLUNTEER_LAYER_KEY, wants("volunteers"));
  const volunteersAllowed = useCan("volunteers", reads);
  const showVolunteers = volunteersAllowed && volunteerLayer;
  const [alertLayer, setAlertLayer] = useLayer(ALERT_LAYER_KEY, wants("alerts"));
  const alertsAllowed = useCan("notifications", reads);
  const showAlerts = alertsAllowed && alertLayer;
  const sensorLayerAllowed = useCan("sensors", canOpenSensors(user?.identity.roles ?? []));
  const [sensorLayer, setSensorLayer] = useLayer(SENSOR_LAYER_KEY, wants("sensors"));
  const showSensors = sensorLayerAllowed && sensorLayer;
  // OS8-1: the address warnings of the room's register on its map.
  const awLayerAllowed = useCan("address_warnings", canReadAddressWarnings(user?.identity.roles ?? []));
  const [awLayer, setAwLayer] = useLayer(AW_LAYER_KEY, wants("aw"));
  const towerLayerAllowed = useCan("towers", canOpenTowers(user?.identity.roles ?? []));
  const [towerLayer, setTowerLayer] = useLayer(TOWER_LAYER_KEY, wants("towers"));
  const showTowers = towerLayerAllowed && towerLayer;
  const droneLayerAllowed = useCan("drones", canOpenDrones(user?.identity.roles ?? []));
  const [droneLayer, setDroneLayer] = useLayer(DRONE_LAYER_KEY, wants("drones"));
  const showDrones = droneLayerAllowed && droneLayer;
  // OS14: the people and places exposed on the open crisis axes, read from the axes' own estimates (optional layer).
  const crisisAllowed = useCan("disasters", canOpenDisasters(user?.identity.roles ?? []));
  const exposureLayerAllowed = useCan("axes.exposure_view", crisisAllowed);
  const [exposureLayer, setExposureLayer] = useLayer(EXPOSURE_LAYER_KEY, wants("exposure"));
  const exposure = useExposureLayer(exposureLayerAllowed && exposureLayer);
  // OS5: «طاقة المستشفيات», every hospital card and its ER status inside an activated axis (optional layer).
  const hospitalLayerAllowed = useCan("map.hospital_capacity", readsHospitalLayer(user?.identity.roles ?? []));
  const [hospitalLayer, setHospitalLayer] = useLayer(HOSPITAL_LAYER_KEY, wants("hospital-capacity"));
  const hospitals = useHospitalCapacityLayer(hospitalLayerAllowed && hospitalLayer);
  // OS21: «التأمينات», the running and planned securings with their vehicles (a closed one leaves the layer).
  const securingsLayerAllowed = useCan("map.securings", readsSecurings(user?.identity.roles ?? []));
  const [securingsLayer, setSecuringsLayer] = useLayer(SECURINGS_LAYER_KEY, wants("securings"));
  const securingsMarks = useSecuringsLayer(securingsLayerAllowed && securingsLayer);
  // Yamen 2026-11-13: the data the other screens draw on their maps, as optional layers here. Each reads its source
  // screen's own request (same permissions, same scope by gouvernorat) and links back to it.
  const hotspotsAllowed = useCan("analytics", canReadAnalytics(roles));
  const [hotspotsLayer, setHotspotsLayer] = useLayer(HOTSPOTS_LAYER_KEY, wants("hotspots"));
  const hotspots = useHotspotsLayer(hotspotsAllowed && hotspotsLayer);
  // IL1: the actual incident locations (analytics tab «المواقع الفعلية»), hidden with that tab or its axis.
  const sitesAllowed = useCan("analytics.sites", canReadAnalytics(roles));
  const [sitesLayer, setSitesLayer] = useLayer(SITES_LAYER_KEY, wants("sites"));
  const sites = useSitesLayer(sitesAllowed && sitesLayer);
  const [incidentsLayer, setIncidentsLayer] = useLayer(INCIDENTS_LAYER_KEY, wants("incidents"));
  const incidentsAllowed = useCan("incidents", reads);
  const incidents = useIncidentsLayer(incidentsAllowed && incidentsLayer);
  // OS26: «خرائط التدخلات الجارية», the symbols drawn on the open interventions' field maps (a closed one leaves).
  const fieldDrawingsAllowed = useCan("map.field_drawings", reads);
  const [fieldDrawingsLayer, setFieldDrawingsLayer] = useLayer(FIELD_DRAWINGS_LAYER_KEY, wants("field-drawings"));
  const fieldDrawings = useFieldDrawingsLayer(fieldDrawingsAllowed && fieldDrawingsLayer);
  const coastalAllowed = useCan("coastal", canOpenCoastal(roles));
  const [coastalLayer, setCoastalLayer] = useLayer(COASTAL_LAYER_KEY, wants("coastal"));
  const coastal = useCoastalLayer(coastalAllowed && coastalLayer);
  // OS13: the fire readiness level of the forest zones (today, tomorrow or the day after); hidden with its feature.
  const readinessAllowed = useCan("fire_readiness", canReadFireReadiness(roles));
  const [readinessLayer, setReadinessLayer] = useLayer(READINESS_LAYER_KEY, wants("readiness"));
  const [readinessDay, setReadinessDay] = useState(0);
  const readiness = useReadinessLayer(readinessAllowed && readinessLayer, readinessDay);
  // OS23: the GloFAS river discharge forecast and the SPI drought index; hidden with their feature.
  const sourcesAllowed = useCan("forecast_sources", canReadForecastSources(roles));
  const spiAllowed = useCan("forecast_sources.spi", sourcesAllowed);
  const [glofasLayer, setGlofasLayer] = useLayer(GLOFAS_LAYER_KEY, wants("glofas"));
  const [spiLayer, setSpiLayer] = useLayer(SPI_LAYER_KEY, wants("spi"));
  const [spiScale, setSpiScale] = useState(3);
  const rivers = useRiverLayer(sourcesAllowed && glofasLayer);
  const spi = useSpiLayer(spiAllowed && spiLayer, spiScale);
  const [crisisLayer, setCrisisLayer] = useLayer(CRISIS_LAYER_KEY, wants("crisis"));
  const crisis = useCrisisLayer(crisisAllowed && crisisLayer);
  const [streamsLayer, setStreamsLayer] = useLayer(STREAMS_LAYER_KEY, wants("streams"));
  const streamsAllowed = useCan("streams", reads);
  const streams = useStreamsLayer(streamsAllowed && streamsLayer);
  // Yamen 2026-11-13: the places of the periodic inspections (inspector general), the vehicles' last positions and the
  // PAR teams (inspector general, head of the room, field commander only); the administrator reveals or hides each.
  const inspectionsAllowed = useCan("map.inspections", canSeeInspectionSites(roles));
  const [inspectionsLayer, setInspectionsLayer] = useLayer(INSPECTIONS_LAYER_KEY, wants("inspections"));
  const inspectionSites = useInspectionSitesLayer(inspectionsAllowed && inspectionsLayer);
  const vehiclesAllowed = useCan("map.vehicles", canSeeFieldUnits(roles));
  const [vehiclesLayer, setVehiclesLayer] = useLayer(VEHICLES_LAYER_KEY, wants("vehicles"));
  const vehicleCard = useCan("tracking.card", canOpenVehicleCard(roles));
  const vehicles = useVehiclesLayer(vehiclesAllowed && vehiclesLayer, {
    incidents: reads,
    card: vehicleCard,
    resources: canReadResources(roles),
  });
  // OS11 package B: the vehicles whose oil change is due or overdue (a vehicle drawn by the vehicles layer stays there).
  const oilAllowed = useCan("tracking.oil", canReadUpkeep(roles));
  const [oilLayer, setOilLayer] = useLayer(OIL_LAYER_KEY, wants("oil"));
  const oilMarks = useOilLayer(oilAllowed && oilLayer, vehicles.ids);
  // Stops outside the stations: the stops of the last week still to verify and the excluded sites (its source: the tab).
  const stopsAllowed = useCan("tracking.stops", canReadUpkeep(roles));
  const [stopsLayer, setStopsLayer] = useLayer(STOPS_LAYER_KEY, wants("stops"));
  const stopMarks = useStopsLayer(stopsAllowed && stopsLayer);
  const parAllowed = useCan("map.par", canSeeFieldUnits(roles));
  const [parLayer, setParLayer] = useLayer(PAR_LAYER_KEY, wants("par"));
  const parTeams = useParLayer(parAllowed && parLayer, canReadPar(roles));
  // Yamen 2026-11-14: the institutions' early-warning cameras, coloured by their activation.
  const [orgCamerasLayer, setOrgCamerasLayer] = useLayer(ORG_CAMERAS_LAYER_KEY, wants("orgcameras"));
  const orgCamerasAllowed = useCan("orgs.cameras", orgLayerAllowed);
  const orgCameras = useOrgCamerasLayer(orgCamerasAllowed && orgCamerasLayer);
  const systemLayers = [hotspots, sites, incidents, coastal, crisis, streams, inspectionSites, vehicles, parTeams, orgCameras];
  const systemError = systemLayers.find((l) => l.error);
  // A minute is fine enough for "a fire or smoke in the last hour".
  const clock = useNow(60_000);
  const qc = useQueryClient();
  const gouvernorats = useGouvernorats();
  const adminLayer = useAdminLayer();
  const savedPlaces = useSavedPlaces(reads);
  // The view follows the last of two choices (phase N, design §6): the gouvernorats picked in the filters (their joint
  // box) or a saved place. Previous values kept in state, the pattern React recommends over an effect.
  const govKey = filters.gouvernorats.join(",");
  const [focus, setFocus] = useState<BBox | null>(null);
  const [seenGov, setSeenGov] = useState(govKey);
  const [seenPlace, setSeenPlace] = useState(savedPlaces.focusBounds);
  if (govKey !== seenGov) {
    setSeenGov(govKey);
    setFocus(filters.gouvernorats.length > 0 ? gouvernoratsBounds(filters.gouvernorats) : null);
  }
  if (savedPlaces.focusBounds !== seenPlace) {
    setSeenPlace(savedPlaces.focusBounds);
    setFocus(savedPlaces.focusBounds);
  }
  const [focused, setFocused] = useState(false);

  // Outbound call from a map point (phase 7 §4, FR-C-10): reporter, volunteer or unit, through the softphone.
  const phone = useSoftphone();
  const [callNotice, setCallNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const onCall = useMemo(
    () =>
      phone && canUseTelephony(user?.identity.roles ?? [])
        ? (body: DialBody) => {
            setCallNotice({ ok: true, text: t("phone.dialing") });
            phone.dial(body).then(
              () => setCallNotice({ ok: true, text: t("phone.dialStarted") }),
              (e: unknown) =>
                setCallNotice({
                  ok: false,
                  text:
                    e instanceof Error && e.message === "softphone_not_registered"
                      ? t("errors.softphone_not_registered")
                      : t(errorMessageKey(e)),
                }),
            );
          }
        : undefined,
    [phone, user, t],
  );

  // Weather layer (phase 7 §1, FR-C-08 / FR-C-10): fire danger field, wind arrows, rain level, 48 h slider.
  const [weatherLayer, setWeatherLayer] = useLayer(WEATHER_LAYER_KEY, wants("weather"));
  const weatherAllowed = useCan("weather", reads);
  const showWeather = weatherAllowed && weatherLayer;
  const [weatherViews, setWeatherViewsState] = useState<WeatherViews>(storedViews);
  const setWeatherViews = (v: WeatherViews) => {
    setWeatherViewsState(v);
    try {
      sessionStorage.setItem(WEATHER_VIEWS_KEY, JSON.stringify(v));
    } catch {
      /* ignore */
    }
  };
  const [weatherHour, setWeatherHour] = useState(0);
  const [weatherPoint, setWeatherPoint] = useState<{ lat: number; lon: number } | null>(null);
  const weatherGrid = useWeatherGrid(showWeather, bbox, weatherHour);
  const mapWeather = useMapWeather(weatherGrid, weatherViews, showWeather);
  const onMapClick = useCallback(
    (lon: number, lat: number) => {
      if (savedPlaces.onMapClick(lon, lat)) return;
      if (showWeather) setWeatherPoint({ lat, lon });
    },
    [showWeather, savedPlaces],
  );
  const onWeatherCentre = () => {
    if (!rawBBox) return;
    setWeatherPoint({ lon: (rawBBox[0] + rawBBox[2]) / 2, lat: (rawBBox[1] + rawBBox[3]) / 2 });
  };
  const weatherPopup = useMemo(
    () =>
      showWeather && weatherPoint
        ? {
            lat: weatherPoint.lat,
            lon: weatherPoint.lon,
            key: `${weatherPoint.lat},${weatherPoint.lon}`,
            node: <WeatherPointCard lat={weatherPoint.lat} lon={weatherPoint.lon} hour={weatherHour} />,
          }
        : null,
    [showWeather, weatherPoint, weatherHour],
  );

  // Operations layers (phase 5, FR-C-06 / FR-C-10): resources and units, ready volunteers, active alerts.
  const resourcesQuery = useQuery({
    queryKey: bbox ? opsKeys.resourcesMap(bbox) : ["resources-map", "pending"],
    enabled: showResources && bbox !== null,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) => {
      if (!bbox) throw new Error("no bbox");
      return api.resourcesMap(bbox, signal);
    },
  });
  const volunteersQuery = useQuery({
    queryKey: bbox ? opsKeys.volunteersMap(bbox, "") : ["volunteers-map", "pending"],
    enabled: showVolunteers && bbox !== null,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) => {
      if (!bbox) throw new Error("no bbox");
      return api.volunteersMap(bbox, "", signal);
    },
  });
  const alertsQuery = useQuery({
    queryKey: opsKeys.activeAlerts,
    enabled: showAlerts,
    queryFn: ({ signal }) => api.activeAlerts(signal),
  });

  // Sensors of the local network (L5b, design-l5 §3.1): few points, the room's own; the API keeps the scope.
  const sensorsQuery = useQuery({
    queryKey: sensorKeys.all,
    enabled: showSensors,
    queryFn: ({ signal }) => api.sensors(signal),
  });

  // Watch towers (L5b, design-l5 §3.2): each tower and the wedge of its camera's view.
  const towersQuery = useQuery({
    queryKey: towerKeys.all,
    enabled: showTowers,
    queryFn: ({ signal }) => api.towers(signal),
  });

  // Drones (L5b, design-l5 §3.3, read only): each drone, its camera's view, its path and the zones of the rooms.
  const dronesQuery = useQuery({
    queryKey: droneKeys.list,
    enabled: showDrones,
    queryFn: ({ signal }) => api.drones(signal),
  });
  const zonesQuery = useQuery({
    queryKey: droneKeys.zones,
    enabled: showDrones,
    queryFn: ({ signal }) => api.droneZones(signal),
  });
  const flying = useMemo(
    () => (showDrones ? (dronesQuery.data?.items ?? []).filter((d) => isFresh(d, clock)) : []),
    [showDrones, dronesQuery.data, clock],
  );
  const lines = useQueries({
    queries: flying.map((d) => ({
      queryKey: droneKeys.track(d.id, TRACK_MINUTES),
      queryFn: ({ signal }: { signal: AbortSignal }) => api.droneTrack(d.id, TRACK_MINUTES, signal),
      refetchInterval: 30_000,
    })),
    combine: droneLines,
  });

  // Institutions layer «المؤسسات» (FR-C-10): refetched with the same debounced bbox as the reports.
  const orgsQuery = useQuery({
    queryKey: bbox ? queryKeys.orgsMap(bbox) : ["orgs-map", "pending"],
    enabled: showOrgs && bbox !== null,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) => {
      if (!bbox) throw new Error("no bbox");
      return api.orgsMap(bbox, signal);
    },
  });

  const query = useQuery({
    queryKey: bbox ? mapKey(filters, bbox) : ["map-reports", "pending"],
    enabled: reads && bbox !== null,
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }): Promise<InfiniteData<Page<StaffReport>, string | null>> => {
      if (!bbox) throw new Error("no bbox");
      const items: StaffReport[] = [];
      let cursor: string | null = null;
      for (let i = 0; i < MAX_PAGES; i += 1) {
        const page: Page<StaffReport> = await api.reports(filters, { cursor, bbox, limit: PAGE_SIZE, signal });
        items.push(...page.items);
        cursor = page.next_cursor;
        if (!cursor) break;
      }
      return { pages: [{ items, next_cursor: cursor }], pageParams: [null] };
    },
  });

  useLiveEvents(
    useCallback((event) => {
      if (event.type === "report.created") setFresh((prev) => new Set(prev).add(event.report.id));
      if (event.type === "sensor.reading") void qc.invalidateQueries({ queryKey: sensorKeys.all });
      if (event.type === "stream.alert") void qc.invalidateQueries({ queryKey: towerKeys.all });
      if (event.type === "drone.telemetry" || event.type === "drone.alert") {
        void qc.invalidateQueries({ queryKey: droneKeys.list });
      }
    }, [qc]),
  );

  const reports = useMemo(() => query.data?.pages.flatMap((p) => p.items) ?? [], [query.data]);
  const truncated = Boolean(query.data?.pages.at(-1)?.next_cursor);

  const markers = useMemo<MapMarker[]>(
    () =>
      reports.map((r) => ({
        id: r.id,
        lon: r.location.lon,
        lat: r.location.lat,
        status: r.status,
        category: r.category,
        title: `${r.tracking_code} · ${t(`category.${r.category}`)}`,
        subtitle: `${t(`status.${r.status}`)} · ${fmt.dateTime(r.received_at)}`,
        highlight: fresh.has(r.id),
      })),
    [reports, fresh, t, fmt],
  );

  const onOpen = useCallback((id: string) => void navigate(`/reports/${encodeURIComponent(id)}`), [navigate]);
  const onOpenPoi = useCallback((href: string) => void navigate(href), [navigate]);

  const orgFeatures = useMemo(() => (showOrgs ? (orgsQuery.data?.features ?? []) : []), [showOrgs, orgsQuery.data]);
  const pois = useMemo<MapPoi[]>(
    () =>
      orgFeatures.map((f) => {
        const p = f.properties;
        const parts = [orgKindLabel(t, p.kind)];
        if (p.capacity !== null) parts.push(t("orgs.layer.capacity", { capacity: fmt.number(p.capacity) }));
        if (p.hazmat_count > 0) parts.push(t("orgs.hazmatBadge", { count: fmt.number(p.hazmat_count) }));
        return {
          id: p.id,
          lon: f.geometry.coordinates[0],
          lat: f.geometry.coordinates[1],
          kind: p.hazmat_count > 0 ? ("org_hazmat" as const) : ("org" as const),
          title: p.name,
          subtitle: parts.join(" · "),
          href: `/orgs/${encodeURIComponent(p.id)}`,
        };
      }),
    [orgFeatures, t, fmt],
  );
  const opsPois = useMemo<MapPoi[]>(() => {
    const out: MapPoi[] = [];
    if (showResources) {
      for (const f of resourcesQuery.data?.features ?? []) {
        const [lon, lat] = f.geometry.coordinates;
        const p = f.properties;
        if (p.layer === "unit") {
          out.push({
            id: `unit-${p.id}`,
            lon,
            lat,
            kind: "unit",
            title: lang === "ar" ? p.name : p.name_fr || p.name,
            subtitle: [t(`resources.units.kind.${p.kind}`), p.phone].filter(Boolean).join(" · "),
            href: "/resources",
            ...(p.phone ? { call: { number: p.phone } } : {}),
          });
        } else if (!vehicles.ids.has(p.id)) {
          // A vehicle on the vehicles' last positions layer is drawn there only.
          out.push({
            id: `resource-${p.id}`,
            lon,
            lat,
            kind: p.status === "assigned" ? "resource_busy" : "resource",
            title: `${p.label} · ${t(`resources.kind.${p.kind}`)}`,
            subtitle: `${t(`resources.status.${p.status}`)} · ${p.unit_name}`,
            href: p.incident_id ? `/incidents/${encodeURIComponent(p.incident_id)}` : "/resources",
          });
        }
      }
    }
    if (showVolunteers) {
      for (const f of volunteersQuery.data?.features ?? []) {
        const p = f.properties;
        out.push({
          id: `volunteer-${p.id}`,
          lon: f.geometry.coordinates[0],
          lat: f.geometry.coordinates[1],
          kind: "volunteer",
          title: p.full_name ?? t("ops.volunteer"),
          subtitle: p.skills.map((sk) => t(`volunteers.skill.${sk}`)).join(t("common.listSeparator")),
          href: `/volunteers/${encodeURIComponent(p.id)}`,
          call: { volunteer_id: p.id },
        });
      }
    }
    if (showSensors) {
      for (const sn of sensorsQuery.data?.items ?? []) {
        const value =
          sn.last_value === null ? t("sensors.map.noReading") : `${fmt.decimal(sn.last_value)} ${t(`sensors.unit.${sn.kind}`)}`;
        out.push({
          id: `sensor-${sn.id}`,
          lon: sn.lon,
          lat: sn.lat,
          kind: SENSOR_POI[sn.state],
          title: `${sn.name}${sn.simulated ? " [SIM]" : ""}`,
          subtitle: [t(`sensors.kind.${sn.kind}`), t(`sensors.state.${sn.state}`), value].join(" · "),
          href: "/sensors",
        });
      }
    }
    if (showTowers) {
      for (const tw of towersQuery.data?.items ?? []) {
        const recent = recentEvent(tw, clock);
        out.push({
          id: `tower-${tw.id}`,
          lon: tw.lon,
          lat: tw.lat,
          kind: recent ? "tower_alert" : "tower",
          title: `${tw.label}${tw.simulated ? " [SIM]" : ""}`,
          subtitle: [
            recent ? t(`towers.label.${recent}`) : null,
            t("towers.view", {
              direction: t(`towers.compass.${compassOf(tw.bearing_deg)}`),
              bearing: fmt.number(tw.bearing_deg),
              fov: fmt.number(tw.fov_deg),
              km: fmt.decimal(tw.range_m / 1000),
            }),
          ]
            .filter(Boolean)
            .join(" · "),
          href: "/towers",
        });
      }
    }
    if (showDrones) {
      for (const d of dronesQuery.data?.items ?? []) {
        if (!d.last) continue;
        out.push({
          id: `drone-${d.id}`,
          lon: d.last.lon,
          lat: d.last.lat,
          kind: d.open_alerts > 0 ? "drone_alert" : "drone",
          title: d.label,
          subtitle: [
            d.open_alerts > 0 ? t("drones.openAlerts", { n: fmt.number(d.open_alerts) }) : null,
            t(isFresh(d, clock) ? "drones.position.fresh" : "drones.position.stale"),
            d.last.alt_m !== null ? t("drones.altitude", { m: fmt.number(Math.round(d.last.alt_m)) }) : null,
            d.last.battery_pct !== null
              ? t("drones.battery", { pct: fmt.number(Math.round(d.last.battery_pct)) })
              : null,
            fmt.dateTime(d.last.at),
          ]
            .filter(Boolean)
            .join(" · "),
          href: "/drones",
        });
      }
    }
    return out;
  }, [
    showResources,
    resourcesQuery.data,
    vehicles.ids,
    showVolunteers,
    volunteersQuery.data,
    showSensors,
    sensorsQuery.data,
    showTowers,
    towersQuery.data,
    showDrones,
    dronesQuery.data,
    clock,
    lang,
    t,
    fmt,
  ]);
  // Phase R2: the units and resources of the operations and a resources search sent from the register sit in the
  // «موارد الحماية المدنية» folder of the layer panel, beside the file layers of that folder.
  const resourceSearch = useResourceSearchLayer(bbox);
  const awMarks = useAddressWarningsLayer(bbox, awLayerAllowed && awLayer);
  // OS3 follow-ups: the live coverage, the repositioning orders and the fleet readiness, in the civil protection folder.
  const fleetLayers = useFleetMapLayers();
  // Yamen 2026-11-13: every layer of the system in its folder of the panel, with a link to the screen that owns it.
  const src = (to: string, key: string) => ({ to, label: t(key) });
  const folderExtras = useMemo<Record<string, FolderExtra[]>>(() => {
    const extra = (
      key: string,
      label: string,
      on: boolean,
      onChange: (on: boolean) => void,
      source?: { to: string; label: string },
      note?: FolderExtra["note"],
    ): FolderExtra => ({
      key,
      label,
      on,
      onChange,
      ...(source ? { source } : {}),
      ...(note ? { note } : {}),
      // A layer asked for by a source screen (`/map?layers=…`) opens its folder once.
      ...(asked.has(key === "ops-resources" ? "resources" : key) ? { reveal: true } : {}),
    });
    const ops: FolderExtra[] = incidentsAllowed
      ? [extra("incidents", t("mapLayers.incidents.toggle"), incidentsLayer, setIncidentsLayer, src("/incidents", "mapLayers.screen.incidents"))]
      : [];
    if (hotspotsAllowed) {
      ops.push(extra("hotspots", t("mapLayers.hotspots.toggle"), hotspotsLayer, setHotspotsLayer, src("/analytics", "mapLayers.screen.analytics")));
    }
    if (sitesAllowed) {
      ops.push(extra("sites", t("mapLayers.sites.toggle"), sitesLayer, setSitesLayer, src("/analytics/sites", "mapLayers.screen.sites")));
    }
    const warnings: FolderExtra[] = alertsAllowed
      ? [extra("alerts", t("ops.map.alertsToggle"), showAlerts, setAlertLayer, src("/notifications", "mapLayers.screen.notifications"))]
      : [];
    if (awLayerAllowed) {
      warnings.push(
        extra("aw", t("addressWarnings.layer.toggle"), awLayer, setAwLayer, src("/address-warnings", "mapLayers.screen.aw"), awMarks.controls),
      );
    }
    const crisisFolder: FolderExtra[] = [];
    if (crisisAllowed) {
      crisisFolder.push(
        extra("crisis", t("mapLayers.crisis.toggle"), crisisLayer, setCrisisLayer, src("/disasters", "mapLayers.screen.disasters")),
      );
    }
    if (exposureLayerAllowed) {
      crisisFolder.push(
        extra("exposure", t("crisis.map.layer.exposure"), exposureLayer, setExposureLayer, src("/disasters", "mapLayers.screen.disasters")),
      );
    }
    if (hospitalLayerAllowed) {
      crisisFolder.push(
        extra("hospital-capacity", t("hospitals.layer"), hospitalLayer, setHospitalLayer, src("/disasters", "mapLayers.screen.disasters")),
      );
    }
    const civil: FolderExtra[] = [];
    if (resourceSearch.extra) civil.push(resourceSearch.extra);
    if (securingsLayerAllowed) {
      civil.push(extra("securings", t("securings.map.toggle"), securingsLayer, setSecuringsLayer, src("/programmes/securings", "mapLayers.screen.securings")));
    }
    if (fieldDrawingsAllowed) {
      civil.push(
        extra(
          "field-drawings",
          t("fieldDrawing.layer.toggle"),
          fieldDrawingsLayer,
          setFieldDrawingsLayer,
          incidentsAllowed ? src("/incidents", "mapLayers.screen.incidents") : undefined,
        ),
      );
    }
    if (resourceLayerAllowed) {
      civil.push(extra("ops-resources", t("ops.map.resourcesToggle"), resourceLayer, setResourceLayer, src("/resources", "mapLayers.screen.resources")));
    }
    if (vehiclesAllowed) {
      civil.push(
        extra(
          "vehicles",
          t("mapLayers.vehicles.toggle"),
          vehiclesLayer,
          setVehiclesLayer,
          resourceLayerAllowed ? src("/resources", "mapLayers.screen.resources") : undefined,
          vehiclesLayer ? <FieldLayerNote layer={vehicles} kind="vehicles" /> : undefined,
        ),
      );
    }
    if (oilAllowed) {
      civil.push(extra("oil", t("upkeep.oil.layer"), oilLayer, setOilLayer, src("/fleet/tracking/oil", "mapLayers.screen.oil")));
    }
    if (stopsAllowed) {
      civil.push(extra("stops", t("stops.layer"), stopsLayer, setStopsLayer, src("/fleet/tracking/stops", "mapLayers.screen.stops")));
    }
    if (parAllowed) {
      civil.push(
        extra(
          "par",
          t("mapLayers.par.toggle"),
          parLayer,
          setParLayer,
          canReadPar(roles) ? src("/par", "mapLayers.screen.par") : undefined,
          parLayer ? <FieldLayerNote layer={parTeams} kind="par" /> : undefined,
        ),
      );
    }
    if (inspectionsAllowed) {
      civil.push(
        extra(
          "inspections",
          t("mapLayers.inspections.toggle"),
          inspectionsLayer,
          setInspectionsLayer,
          src("/inspections", "mapLayers.screen.inspections"),
          inspectionsLayer ? <FieldLayerNote layer={inspectionSites} kind="inspections" /> : undefined,
        ),
      );
    }
    civil.push(...fleetLayers.extras);
    if (volunteersAllowed) {
      civil.push(extra("volunteers", t("ops.map.volunteersToggle"), showVolunteers, setVolunteerLayer, src("/volunteers", "mapLayers.screen.volunteers")));
    }
    const monitoring: FolderExtra[] = [];
    if (sensorLayerAllowed) monitoring.push(extra("sensors", t("sensors.map.toggle"), sensorLayer, setSensorLayer, src("/sensors", "mapLayers.screen.sensors")));
    if (towerLayerAllowed) monitoring.push(extra("towers", t("towers.map.toggle"), towerLayer, setTowerLayer, src("/towers", "mapLayers.screen.towers")));
    if (droneLayerAllowed) monitoring.push(extra("drones", t("drones.map.toggle"), droneLayer, setDroneLayer, src("/drones", "mapLayers.screen.drones")));
    if (streamsAllowed) {
      monitoring.push(
        extra("streams", t("mapLayers.streams.toggle"), streamsLayer, setStreamsLayer, src("/streams/wall", "mapLayers.screen.streams")),
      );
    }
    if (weatherAllowed) {
      monitoring.push(
        extra("weather", t("weather.toggle"), showWeather, (on) => {
          setWeatherLayer(on);
          if (!on) setWeatherPoint(null);
        }),
      );
    }
    const prevention: FolderExtra[] = [];
    if (orgLayerAllowed) {
      prevention.push(
        extra(
          "orgs",
          t("orgs.layer.toggle"),
          orgLayer,
          setOrgLayer,
          src("/orgs", "mapLayers.screen.orgs"),
          <span className="muted" role="status" aria-live="polite">
            {orgsQuery.isFetching ? t("common.loading") : t("orgs.layer.count", { count: fmt.number(pois.length) })}
          </span>,
        ),
      );
    }
    if (orgCamerasAllowed) {
      prevention.push(
        extra(
          "orgcameras",
          t("mapLayers.orgCameras.toggle"),
          orgCamerasLayer,
          setOrgCamerasLayer,
          src("/streams/cameras", "mapLayers.screen.orgCameras"),
          orgCamerasLayer ? (
            <span className="muted" role="status" aria-live="polite">
              {t("mapLayers.orgCameras.count", { count: fmt.number(orgCameras.count) })}
            </span>
          ) : undefined,
        ),
      );
    }
    const seasons: FolderExtra[] = coastalAllowed
      ? [extra("coastal", t("mapLayers.coastal.toggle"), coastalLayer, setCoastalLayer, src("/coastal", "mapLayers.screen.coastal"))]
      : [];
    if (readinessAllowed) {
      seasons.push(
        extra(
          "readiness",
          t("mapLayers.readiness.toggle"),
          readinessLayer,
          setReadinessLayer,
          src("/weather/suggestions/readiness", "mapLayers.screen.readiness"),
          readinessLayer ? (
            <span className="ready-map-note">
              <label>
                <span className="visually-hidden">{t("mapLayers.readiness.day")}</span>
                <select value={readinessDay} onChange={(e) => setReadinessDay(Number(e.target.value))}>
                  {[0, 1, 2].map((d) => (
                    <option key={d} value={d}>
                      {t(`fireReadiness.day.${d}`)}
                    </option>
                  ))}
                </select>
              </label>{" "}
              <span className="muted" role="status" aria-live="polite">
                {t("mapLayers.readiness.count", { count: fmt.number(readiness.count) })}
                {readiness.simulated ? " [SIM]" : ""}
              </span>
            </span>
          ) : undefined,
        ),
      );
    }
    if (sourcesAllowed) {
      seasons.push(
        extra(
          "glofas",
          t("mapLayers.glofas.toggle"),
          glofasLayer,
          setGlofasLayer,
          src("/weather/suggestions/rivers", "mapLayers.screen.glofas"),
          glofasLayer ? (
            <span className="sources-map-note">
              <span className="muted" role="status" aria-live="polite">
                {t("mapLayers.glofas.count", { count: fmt.number(rivers.count), alerts: fmt.number(rivers.alerts) })}
                {rivers.simulated ? " [SIM]" : ""}
              </span>
              <span className="muted">{t("mapLayers.glofas.credit")}</span>
            </span>
          ) : undefined,
        ),
      );
    }
    if (spiAllowed) {
      seasons.push(
        extra(
          "spi",
          t("mapLayers.spi.toggle"),
          spiLayer,
          setSpiLayer,
          src("/weather/suggestions/rivers/spi", "mapLayers.screen.spi"),
          spiLayer ? (
            <span className="ready-map-note">
              <label>
                <span className="visually-hidden">{t("mapLayers.spi.scale")}</span>
                <select value={spiScale} onChange={(e) => setSpiScale(Number(e.target.value))}>
                  {[1, 3, 6, 12].map((s) => (
                    <option key={s} value={s}>
                      {t("forecastSources.spi.months", { count: s })}
                    </option>
                  ))}
                </select>
              </label>{" "}
              <span className="muted" role="status" aria-live="polite">
                {spi.month ? t("mapLayers.spi.count", { count: fmt.number(spi.count), month: spi.month }) : t("mapLayers.spi.none")}
                {spi.simulated ? " [SIM]" : ""}
              </span>
            </span>
          ) : undefined,
        ),
      );
    }
    return {
      ops_reports: ops,
      warnings,
      crisis: crisisFolder,
      civil_protection: civil,
      monitoring,
      prevention,
      seasons,
    };
    // The setters of useLayer are new each render, like the switches before; the values are the dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    t,
    fmt,
    asked,
    reads,
    roles,
    incidentsAllowed,
    alertsAllowed,
    crisisAllowed,
    volunteersAllowed,
    streamsAllowed,
    weatherAllowed,
    orgCamerasAllowed,
    vehiclesAllowed,
    vehiclesLayer,
    vehicles,
    oilAllowed,
    oilLayer,
    stopsAllowed,
    stopsLayer,
    parAllowed,
    parLayer,
    parTeams,
    inspectionsAllowed,
    inspectionsLayer,
    inspectionSites,
    incidentsLayer,
    hotspotsAllowed,
    hotspotsLayer,
    sitesAllowed,
    sitesLayer,
    showAlerts,
    awLayerAllowed,
    awLayer,
    awMarks.controls,
    exposureLayerAllowed,
    crisisLayer,
    exposureLayer,
    hospitalLayerAllowed,
    hospitalLayer,
    securingsLayerAllowed,
    securingsLayer,
    fieldDrawingsAllowed,
    fieldDrawingsLayer,
    resourceSearch.extra,
    fleetLayers.extras,
    resourceLayerAllowed,
    resourceLayer,
    showVolunteers,
    sensorLayerAllowed,
    sensorLayer,
    towerLayerAllowed,
    towerLayer,
    droneLayerAllowed,
    droneLayer,
    streamsLayer,
    showWeather,
    orgLayerAllowed,
    orgLayer,
    orgCamerasLayer,
    orgCameras,
    orgsQuery.isFetching,
    pois.length,
    coastalAllowed,
    coastalLayer,
    readinessAllowed,
    readinessLayer,
    readinessDay,
    readiness.count,
    readiness.simulated,
    sourcesAllowed,
    spiAllowed,
    glofasLayer,
    spiLayer,
    spiScale,
    rivers.count,
    rivers.alerts,
    rivers.simulated,
    spi.count,
    spi.month,
    spi.simulated,
  ]);
  // Map data layers loaded from files (phase B1): hospitals, shelters… any number at once.
  const dataLayers = useMapDataLayers(bbox, folderExtras);
  const hexes: MapHex[] = hotspots.hexes;
  const allPois = useMemo(
    () => [
      ...pois,
      ...opsPois,
      ...resourceSearch.pois,
      ...dataLayers.pois,
      ...awMarks.pois,
      ...savedPlaces.pois,
      ...exposure.pois,
      ...hospitals.pois,
      ...securingsMarks.pois,
      ...fieldDrawings.pois,
      ...readiness.pois,
      ...rivers.pois,
      ...incidents.pois,
      ...sites.pois,
      ...coastal.pois,
      ...crisis.pois,
      ...streams.pois,
      ...fleetLayers.pois,
      ...inspectionSites.pois,
      ...vehicles.pois,
      ...oilMarks.pois,
      ...stopMarks.pois,
      ...parTeams.pois,
    ],
    [
      pois,
      opsPois,
      resourceSearch.pois,
      dataLayers.pois,
      awMarks.pois,
      savedPlaces.pois,
      exposure.pois,
      hospitals.pois,
      securingsMarks.pois,
      fieldDrawings.pois,
      readiness.pois,
      rivers.pois,
      incidents.pois,
      sites.pois,
      coastal.pois,
      crisis.pois,
      streams.pois,
      fleetLayers.pois,
      inspectionSites.pois,
      vehicles.pois,
      oilMarks.pois,
      stopMarks.pois,
      parTeams.pois,
    ],
  );
  const allLines = useMemo(() => [...lines, ...fleetLayers.lines], [lines, fleetLayers.lines]);
  const shapes = useMemo(
    () => ({ ...dataLayers.shapes, features: [...resourceSearch.shapes, ...fieldDrawings.shapes, ...dataLayers.shapes.features] }),
    [dataLayers.shapes, resourceSearch.shapes, fieldDrawings.shapes],
  );
  const heat = useMemo<HeatPoint[]>(
    () =>
      showVolunteers
        ? (volunteersQuery.data?.features ?? []).map((f) => ({
            lon: f.geometry.coordinates[0],
            lat: f.geometry.coordinates[1],
          }))
        : [],
    [showVolunteers, volunteersQuery.data],
  );
  const alerts = useMemo(() => (showAlerts ? (alertsQuery.data ?? []) : []), [showAlerts, alertsQuery.data]);
  const polygons = useMemo<MapPolygon[]>(() => {
    const wedges: MapPolygon[] = showTowers
      ? (towersQuery.data?.items ?? []).map((tw) => ({
          id: `tower-view-${tw.id}`,
          coordinates: [tw.field_of_view],
          tone: "low",
          colour: recentEvent(tw, clock) ? TOWER_VIEW_ALERT : TOWER_VIEW,
          outline: "solid",
        }))
      : [];
    const zones: MapPolygon[] = showDrones
      ? (zonesQuery.data ?? [])
          .filter((z) => z.active)
          .map((z) => ({
            id: `drone-zone-${z.id}`,
            coordinates: [z.ring],
            tone: "low",
            colour: z.kind === "no_fly" ? DRONE_NO_FLY : DRONE_WORK,
            outline: "dashed",
          }))
      : [];
    const views: MapPolygon[] = flying
      .filter((d) => d.camera_view !== null)
      .map((d) => ({
        id: `drone-view-${d.id}`,
        coordinates: [d.camera_view ?? []],
        tone: "low",
        colour: DRONE_VIEW,
        outline: "solid",
      }));
    return [...spi.polygons, ...readiness.polygons, ...crisis.polygons, ...alertPolygons(alerts), ...wedges, ...zones, ...views, ...exposure.polygons];
  }, [spi.polygons, readiness.polygons, crisis.polygons, alerts, showTowers, towersQuery.data, clock, showDrones, zonesQuery.data, flying, exposure.polygons]);

  const legend = useMemo(() => {
    const items: { kind: MapPoi["kind"]; label: string }[] = [];
    if (showOrgs) {
      items.push({ kind: "org", label: t("orgs.layer.org") }, { kind: "org_hazmat", label: t("orgs.layer.hazmat") });
    }
    if (showResources) {
      items.push(
        { kind: "unit", label: t("ops.map.unit") },
        { kind: "resource", label: t("ops.map.resource") },
        { kind: "resource_busy", label: t("ops.map.resourceBusy") },
      );
    }
    if (showVolunteers) items.push({ kind: "volunteer", label: t("ops.map.volunteer") });
    if (showSensors) {
      items.push(
        { kind: "sensor", label: t("sensors.map.normal") },
        { kind: "sensor_watch", label: t("sensors.map.watch") },
        { kind: "sensor_alarm", label: t("sensors.map.alarm") },
        { kind: "sensor_silent", label: t("sensors.map.silent") },
      );
    }
    if (showTowers) {
      items.push({ kind: "tower", label: t("towers.map.tower") }, { kind: "tower_alert", label: t("towers.map.alert") });
    }
    if (showDrones) {
      items.push({ kind: "drone", label: t("drones.map.drone") }, { kind: "drone_alert", label: t("drones.map.alert") });
    }
    return items;
  }, [showOrgs, showResources, showVolunteers, showSensors, showTowers, showDrones, t]);

  return (
    <div className="page page--map">
      <div className="page__head">
        <PageTitle icon="map" tone="teal">{t("map.title")}</PageTitle>
        {reads && (
          <p className="muted" role="status" aria-live="polite">
            {query.isFetching ? t("common.loading") : t("map.count", { count: fmt.number(reports.length) })}
            {truncated && ` · ${t("map.truncated")}`}
          </p>
        )}
      </div>
      {reads && <FiltersBar showGouvernorat={national} />}
      {/* Yamen 2026-11-13: every switch sits in its folder of the layer panel; this row keeps the legend. The background
          (street map or satellite) is the chip on the map itself, as on every map (Yamen 2026-11-17). */}
      {legend.length > 0 && (
        <div className="map-layers" role="group" aria-label={t("ops.map.layers")}>
          <MapLegend items={legend} />
        </div>
      )}
      {dataLayers.controls}
      {adminLayer.controls}
      {showWeather && (
        <WeatherControls
          views={weatherViews}
          onViews={setWeatherViews}
          hour={weatherHour}
          onHour={setWeatherHour}
          grid={weatherGrid}
          onCentre={onWeatherCentre}
        />
      )}
      {showAlerts && (
        <section className="card map-alerts" aria-label={t("ops.map.alertsTitle")}>
          {alertsQuery.isError && <ErrorBox error={alertsQuery.error} onRetry={() => void alertsQuery.refetch()} />}
          {alertsQuery.isSuccess && alerts.length === 0 && <p className="muted">{t("ops.map.noAlert")}</p>}
          {alerts.length > 0 && (
            <ul className="alerts-list">
              {alerts.map((a) => (
                <li key={a.id}>
                  <span className={`chip chip--severity-${a.severity ?? "low"}`}>
                    {t(`ops.map.severity.${a.severity ?? "low"}`)}
                  </span>{" "}
                  <strong dir="auto">{localized(a.title, lang)}</strong>
                  <span className="muted">
                    {" · "}
                    {a.area.delegation_ids?.length
                      ? t("ops.map.delegationsArea", { count: a.area.delegation_ids.length })
                      : a.area.polygon
                      ? t("ops.map.drawnArea")
                      : a.area.gouvernorat_codes.length === 0
                        ? t("ops.map.national")
                        : a.area.gouvernorat_codes
                            .map((c) => gouvernorats.nameOf(c) ?? String(c))
                            .join(t("common.listSeparator"))}
                    {a.expires_at && ` · ${t("ops.map.until", { time: fmt.dateTime(a.expires_at) })}`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      {showResources && resourcesQuery.isError && (
        <ErrorBox error={resourcesQuery.error} onRetry={() => void resourcesQuery.refetch()} />
      )}
      {showVolunteers && volunteersQuery.isError && (
        <ErrorBox error={volunteersQuery.error} onRetry={() => void volunteersQuery.refetch()} />
      )}
      {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
      {systemError && <ErrorBox error={systemError.error} onRetry={systemError.refetch} />}
      {showOrgs && orgsQuery.isError && (
        <ErrorBox error={orgsQuery.error} onRetry={() => void orgsQuery.refetch()} />
      )}
      <p className="muted map-focus-hint" role="status" aria-live="polite">
        {focused ? t("map.focus.on") : t("map.focus.hint")}
      </p>
      <div role="status" aria-live="polite">
        {callNotice && <p className={`alert ${callNotice.ok ? "alert--info" : "alert--error"}`}>{callNotice.text}</p>}
      </div>
      {/* Phase N (design §7): "what, then where" and the saved places beside the map, not above it. */}
      <div className="map-with-side">
        <aside className="map-with-side__aside">
          <span className="feature-slot" data-feature="map.search"><WhatWhereSearch onPick={(p) => setFocus([p.lon - 0.01, p.lat - 0.008, p.lon + 0.01, p.lat + 0.008])} /></span>
          {reads && savedPlaces.controls}
        </aside>
        <div className="map-with-side__map">
          <Suspense fallback={<Loading />}>
            <LazyMapView
              className="map map--full"
              markers={markers}
              bounds={initialBounds}
              ariaLabel={t("map.label")}
              openLabel={t("map.openDetail")}
              onOpen={onOpen}
              onBoundsChange={setRawBBox}
              styleUrl={mapStyleUrl}
              dir={directionOf(lang)}
              pois={allPois}
              poiOpenLabel={t("orgs.layer.open")}
              onOpenPoi={onOpenPoi}
              polygons={polygons}
              hexes={hexes}
              lines={allLines}
              heat={heat}
              shapes={shapes}
              weather={mapWeather}
              admin={adminLayer.admin}
              onAdminClick={adminLayer.onAdminClick}
              onMapClick={onMapClick}
              popup={savedPlaces.popup ?? weatherPopup ?? adminLayer.popup}
              onPopupClose={() => {
                setWeatherPoint(null);
                adminLayer.closePopup();
                savedPlaces.closePopup();
              }}
              focusBounds={focus}
              focus={{ exitLabel: t("map.focus.exit"), enterLabel: t("map.focus.enter"), onChange: setFocused }}
              onCall={onCall}
              callLabel={t("phone.call")}
            />
          </Suspense>
        </div>
      </div>
      <details className="card map-list">
        <summary>{t("map.listToggle")}</summary>
        <ul>
          {reports.map((r) => (
            <li key={r.id}>
              <Link to={`/reports/${encodeURIComponent(r.id)}`}>
                <span dir="ltr">{r.tracking_code}</span> — {t(`category.${r.category}`)} — {t(`status.${r.status}`)}
              </Link>
            </li>
          ))}
          {allPois.map((p) => (
            <li key={`poi-${p.id}`}>
              {p.href ? (
                <Link to={p.href}>
                  <span dir="auto">{p.title}</span> — {p.subtitle}
                </Link>
              ) : (
                <span>
                  <span dir="auto">{p.title}</span>
                  {p.subtitle && ` — ${p.subtitle}`}
                  {p.details && p.details.length > 0 && ` — ${p.details.join(" · ")}`}
                </span>
              )}
            </li>
          ))}
          {showDrones &&
            (zonesQuery.data ?? [])
              .filter((z) => z.active)
              .map((z) => (
                <li key={`zone-${z.id}`}>
                  <Link to="/drones">
                    <span dir="auto">{z.name}</span> — {t(z.kind === "no_fly" ? "drones.map.noFly" : "drones.map.work")}
                  </Link>
                </li>
              ))}
        </ul>
      </details>
    </div>
  );
}
