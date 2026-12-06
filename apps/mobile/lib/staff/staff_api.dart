import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:uuid/uuid.dart';

import '../core/http/api_error.dart';
import '../core/http/models.dart' show GeoPoint;
import '../core/http/stream_models.dart';
import '../features/live/live_controller.dart' show LiveStreamApi;
import 'mission_box.dart';
import 'partner_body_models.dart';
import 'prevention/prevention_models.dart';
import 'staff_auth.dart';
import 'staff_models.dart';

/// The phone was revoked from the dashboard: everything on it must be erased (remote wipe).
class DeviceRevoked implements Exception {
  const DeviceRevoked();
}

/// The server answered with an error code (`detail`), e.g. `not_on_scene`, `resource_on_shift`.
class CrewError implements Exception {
  const CrewError(this.status, this.code);

  final int status;
  final String code;

  @override
  String toString() => 'CrewError($status, $code)';
}

/// `/api/v1/crew` with the leader's token and the phone's id. Tokens are refreshed shortly before
/// they expire; every write carries an id generated here, so a write retried after a dropped
/// connection is applied once by the server.
class StaffApi {
  StaffApi(
    this._dio,
    this._auth,
    this._vault, {
    DateTime Function()? clock,
    String Function()? newId,
  }) : _clock = clock ?? DateTime.now,
       _newId = newId ?? const Uuid().v4;

  final Dio _dio;
  final StaffAuth _auth;
  final StaffVault _vault;
  final DateTime Function() _clock;
  final String Function() _newId;
  Future<StaffTokens>? _refreshing;

  String get _base => _auth.config.apiBaseUrl;

  Future<String> _token() async {
    var t = await _vault.tokens();
    if (t == null) throw const StaffSignedOut();
    if (t.expiresAt.isBefore(_clock().add(const Duration(seconds: 30)))) {
      final pending = _refreshing ??= _auth.refresh(t);
      try {
        t = await pending;
        await _vault.saveTokens(t);
      } on FieldDeviceRevoked {
        throw const DeviceRevoked();
      } finally {
        _refreshing = null;
      }
    }
    return t.accessToken;
  }

  Future<Map<String, dynamic>> _call(
    String method,
    String path, {
    Object? body,
    Map<String, dynamic>? query,
    String? contentType,
    bool withDevice = true,
    String root = '/api/v1/crew',
  }) async {
    final headers = {'Authorization': 'Bearer ${await _token()}'};
    if (withDevice) {
      final device = await _vault.deviceId();
      if (device != null) headers['X-Staff-Device'] = device;
    }
    final r = await _dio.request<Object>(
      '$_base$root$path',
      data: body,
      queryParameters: query,
      options: Options(
        method: method,
        headers: headers,
        contentType: contentType,
        validateStatus: (_) => true,
      ),
    );
    final status = r.statusCode ?? 0;
    final data = r.data;
    if (status == 410) throw const DeviceRevoked();
    if (status == 401) throw const StaffSignedOut();
    if (status >= 400) {
      final detail = data is Map ? data['detail'] : null;
      throw CrewError(status, detail is String ? detail : 'http_$status');
    }
    return data is Map<String, dynamic> ? data : {'items': data};
  }

  /// OS16: the library by axis (lessons, questions with their answers, media), asked again with
  /// the revision it holds: null when unchanged (304), so the phone keeps its offline copy.
  Future<Map<String, dynamic>?> trainingLibraryJson(String? etag) async {
    final headers = {'Authorization': 'Bearer ${await _token()}'};
    final device = await _vault.deviceId();
    if (device != null) headers['X-Staff-Device'] = device;
    if (etag != null) headers['If-None-Match'] = etag;
    final r = await _dio.request<Object>(
      '$_base/api/v1/crew/training/library',
      options: Options(
        method: 'GET',
        headers: headers,
        validateStatus: (_) => true,
      ),
    );
    final status = r.statusCode ?? 0;
    if (status == 304) return null;
    if (status == 410) throw const DeviceRevoked();
    if (status == 401) throw const StaffSignedOut();
    final data = r.data;
    if (status >= 400) {
      final detail = data is Map ? data['detail'] : null;
      throw CrewError(status, detail is String ? detail : 'http_$status');
    }
    final j = data is Map<String, dynamic> ? data : <String, dynamic>{};
    final tag = r.headers.value('etag');
    return {...j, '_etag': ?tag};
  }

  /// OS16: my lessons (assigned, suggested), my certificates.
  Future<Map<String, dynamic>> trainingMineJson() =>
      _call('GET', '/training/mine');

  /// OS16: one attempt at a quiz, sent once (the server knows it again by its local id).
  Future<Map<String, dynamic>> trainingAttemptJson(Map<String, dynamic> body) =>
      _call('POST', '/training/attempts', body: body);

  /// OS16: a short-lived address of a video or a PDF file of the library.
  Future<Map<String, dynamic>> trainingMediaJson(String id) =>
      _call('GET', '/training/media/$id');

  /// FS1: the survey layers given to the agent and the agent's own captures (see survey.dart).
  Future<Map<String, dynamic>> surveyJson() => _call('GET', '/survey');

  /// Data sync (Yamen 2026-11-17): what changed since [since] (kind, row, who, when, never the
  /// content), with the administrator's rule for this surface (period, on/off).
  Future<Map<String, dynamic>> syncChangesJson(String? since, String surface) =>
      _call(
        'GET',
        '/sync/changes',
        query: {'surface': surface, 'since': ?since},
      );

  /// FS1: the captures kept on the phone, sent together; each one is answered on its own.
  Future<Map<String, dynamic>> surveyCapturesJson(
    List<Map<String, dynamic>> captures,
  ) => _call('POST', '/survey/captures', body: {'captures': captures});

  /// FS1: the agent withdraws a capture the server already has.
  Future<Map<String, dynamic>> surveyWithdrawJson(String clientId) =>
      _call('POST', '/survey/captures/$clientId/withdraw');

  /// OS3-1: the repositioning orders of the vehicle on shift (see reposition.dart).
  Future<Map<String, dynamic>> repositionsJson() =>
      _call('GET', '/repositions');

  /// OS3-1: the leader says the crew saw the order, left or arrived, at [at].
  Future<Map<String, dynamic>> repositionStepJson(
    String id,
    String step,
    DateTime at,
  ) => _call(
    'POST',
    '/repositions/$id/$step',
    body: {'at': at.toUtc().toIso8601String()},
  );

  /// OS6: the kit of the vehicle about to be taken ([resourceId]) or held on the shift (see kit.dart).
  Future<Map<String, dynamic>> kitJson({String? resourceId}) =>
      _call('GET', '/kit', query: {'resource_id': ?resourceId});

  /// OS6: the leader's check at the start of the shift (`as_shown` or `different` with a note).
  Future<Map<String, dynamic>> kitCheckJson(String check, String? note) =>
      _call('POST', '/kit/check', body: {'check': check, 'note': ?note});

  /// OS6: a lot the leader finds on board.
  Future<Map<String, dynamic>> kitAddLotJson(Map<String, dynamic> body) =>
      _call('POST', '/kit/lots', body: body);

  /// OS6: the quantity of a lot as found, with the reason.
  Future<Map<String, dynamic>> kitCorrectLotJson(
    String lotId,
    int qty,
    String reason,
  ) => _call('PATCH', '/kit/lots/$lotId', body: {'qty': qty, 'reason': reason});

  /// OS6: a lot no longer on board, with the reason.
  Future<Map<String, dynamic>> kitRemoveLotJson(String lotId, String reason) =>
      _call('DELETE', '/kit/lots/$lotId', body: {'reason': reason});

  /// OS4: «my shifts», the swaps and the open shifts, and the check-in at the start of a duty
  /// (see roster.dart).
  Future<Map<String, dynamic>> rosterGet(String path) => _call('GET', path);

  /// OS4: a write of «my shifts» or of the attendance; the answer comes back.
  Future<Map<String, dynamic>> rosterPost(
    String path, [
    Map<String, dynamic> body = const {},
  ]) => _call('POST', path, body: body);

  /// OS25: the life of the report of a mission: the report's line and the team's own.
  Future<Map<String, dynamic>> missionLife(String missionId) =>
      _call('GET', '/missions/$missionId/life');

  /// OS8: the address warnings of a mission the team sees, most dangerous first.
  Future<Map<String, dynamic>> addressWarnings(String missionId) =>
      _call('GET', '/missions/$missionId/address-warnings');

  /// OS26: the shared field map of the mission's intervention (the symbols, the drawings, the
  /// hot-zone alerts, the dangerous addresses nearby, whether the leader may draw).
  Future<Map<String, dynamic>> fieldMap(String missionId) =>
      _call('GET', '/missions/$missionId/field-map');

  /// OS26: removes a drawing the leader made (another's answers 404).
  Future<void> deleteFieldDrawing(String missionId, String drawingId) =>
      _call('DELETE', '/missions/$missionId/field-map/drawings/$drawingId');

  /// OS15: the building damage cards of a mission (the axis, the grid, my cards, the buildings
  /// near [at]); `axis` is null when the intervention is not in a disaster or crisis axis.
  Future<Map<String, dynamic>> crewBuildings(
    String missionId, {
    GeoPoint? at,
  }) => _call(
    'GET',
    '/missions/$missionId/buildings',
    query: {'lat': ?at?.lat, 'lon': ?at?.lon},
  );

  /// OS15: the leader's dictated note read into the criteria of the axis (a proposal).
  Future<Map<String, dynamic>> readBuildingNote(
    String missionId,
    String text,
  ) => _call(
    'POST',
    '/missions/$missionId/buildings/read',
    body: {'text': text},
  );

  /// OS7 (optional module): the danger-zone check of a mission; 404 while the module is off.
  Future<Map<String, dynamic>> par(String missionId) =>
      _call('GET', '/missions/$missionId/par');

  /// OS7: enter, confirm, away, back, missing, sitrep or exit; the new state comes back.
  Future<Map<String, dynamic>> parAction(
    String missionId,
    String action, [
    Map<String, dynamic> body = const {},
  ]) => _call('POST', '/missions/$missionId/par/$action', body: body);

  /// OS12: the activity sheet of the leader's unit in this mission's intervention (ICS-214 style).
  Future<Map<String, dynamic>> unitLog(String missionId) =>
      _call('GET', '/missions/$missionId/unit-log');

  /// OS12: a line the system could not know, or a correction under an automatic line.
  Future<Map<String, dynamic>> unitLogLine(
    String missionId,
    Map<String, dynamic> line,
  ) => _call('POST', '/missions/$missionId/unit-log/lines', body: _write(line));

  /// OS12: the leader confirms and signs (an SVG path); the sheet is frozen with its digest.
  Future<Map<String, dynamic>> unitLogConfirm(
    String missionId,
    String signature,
  ) => _call(
    'POST',
    '/missions/$missionId/unit-log/confirm',
    body: _write({'statement': true, 'signature': signature}),
  );

  /// OS21: the open securings this leader commands (planned or running).
  Future<Map<String, dynamic>> securings() => _call('GET', '/securings');

  /// OS21: one securing on the commander's phone, with the documents shared with the commander.
  Future<Map<String, dynamic>> securing(String id) =>
      _call('GET', '/securings/$id');

  /// OS21: the signed link of a document shared with the commander.
  Future<Map<String, dynamic>> securingDocument(String id, String docId) =>
      _call('GET', '/securings/$id/documents/$docId');

  /// OS21 «سجل القائد»: a line already carrying its `client_id` and `at` (kept once by the server).
  Future<Map<String, dynamic>> securingLog(
    String id,
    Map<String, dynamic> line,
  ) => _call('POST', '/securings/$id/log', body: line);

  /// OS21: the cases recorded on site, several at once after a time without network.
  Future<Map<String, dynamic>> securingCases(
    String id,
    List<Map<String, dynamic>> cases,
  ) => _call('POST', '/securings/$id/cases', body: cases);

  /// OS21: the draft of the mission report.
  Future<Map<String, dynamic>> securingReport(
    String id,
    Map<String, dynamic> report,
  ) => _call('PUT', '/securings/$id/report', body: report);

  /// OS21: a photo joined to the mission report.
  Future<Map<String, dynamic>> securingPhoto(String id, CapturedMedia media) =>
      _call(
        'POST',
        '/securings/$id/report/photos',
        body: media.bytes,
        contentType: media.contentType,
      );

  /// OS21: the commander signs the report; the room approves it or returns it.
  Future<Map<String, dynamic>> securingSign(String id, String signature) =>
      _call(
        'POST',
        '/securings/$id/report/sign',
        body: {
          'client_id': _newId(),
          'statement': true,
          'signature': signature,
        },
      );

  /// OS8: «قرأت التحذيرات», every warning shown at once.
  Future<Map<String, dynamic>> ackAddressWarnings(String missionId) => _call(
    'POST',
    '/missions/$missionId/address-warnings/ack',
    body: {'marker_ids': <String>[]},
  );

  /// OS8: a mark proposed from the scene, pending until the room approves it.
  Future<void> proposeAddressWarning(
    String missionId, {
    required String category,
    required String description,
    GeoPoint? location,
  }) => _call(
    'POST',
    '/missions/$missionId/address-warnings/propose',
    body: {
      'category': category,
      'description': description,
      if (location != null)
        'location': {'lat': location.lat, 'lon': location.lon},
    },
  );

  /// The mission sheet (أمر مهمة) as a PDF: the order, the incident, the place with its QR code, the team, and the
  /// page of the intervention report the leader fills in by hand (`GET /missions/{id}/sheet`).
  Future<Uint8List> missionSheet(String missionId) =>
      _pdf('/missions/${Uri.encodeComponent(missionId)}/sheet');

  /// OS12: the activity sheet of the leader's unit in the mission's intervention, as a PDF.
  Future<Uint8List> unitLogPdf(String missionId) =>
      _pdf('/missions/${Uri.encodeComponent(missionId)}/unit-log/print');

  Future<Uint8List> _pdf(String path) async {
    final headers = {
      'Authorization': 'Bearer ${await _token()}',
      'Accept': 'application/pdf',
    };
    final device = await _vault.deviceId();
    if (device != null) headers['X-Staff-Device'] = device;
    final r = await _dio.get<List<int>>(
      '$_base/api/v1/crew$path',
      options: Options(
        headers: headers,
        responseType: ResponseType.bytes,
        validateStatus: (_) => true,
      ),
    );
    final status = r.statusCode ?? 0;
    if (status == 410) throw const DeviceRevoked();
    if (status == 401) throw const StaffSignedOut();
    if (status >= 400) throw CrewError(status, 'http_$status');
    return Uint8List.fromList(r.data ?? const []);
  }

  Map<String, dynamic> _write([
    Map<String, dynamic> body = const {},
    DateTime? at,
  ]) => {
    'client_id': _newId(),
    'device_at': (at ?? _clock()).toUtc().toIso8601String(),
    ...body,
  };

  Future<String> registerDevice({
    required String platform,
    String? label,
    int? appBuild,
    String? pushToken,
  }) async {
    final j = await _call(
      'POST',
      '/devices',
      withDevice: false,
      body: {
        'platform': platform,
        'label': ?label,
        'app_build': ?appBuild,
        'push_token': ?pushToken,
      },
    );
    return j['id'] as String;
  }

  Future<void> updatePushToken(String token) =>
      _call('PATCH', '/devices/current', body: {'push_token': token});

  Future<CrewMe> me() async => CrewMe.fromJson(await _call('GET', '/me'));

  // Crisis management, phase 3: the window of a partner body's member (`/api/v1/staff/body`).
  static const _body = '/api/v1/staff/body';

  Future<BodyMe> bodyMe() async => BodyMe.fromJson(
    await _call('GET', '/me', root: _body, withDevice: false),
  );

  /// Phase 3b: the member's phone token; a new directive for its body rings it.
  Future<void> registerBodyDevice(String token, String platform) => _call(
    'PUT',
    '/device',
    root: _body,
    withDevice: false,
    body: {'push_token': token, 'platform': platform},
  );

  /// On sign-out: the phone stops ringing for this member.
  Future<void> forgetBodyDevice(String token, String platform) => _call(
    'DELETE',
    '/device',
    root: _body,
    withDevice: false,
    body: {'push_token': token, 'platform': platform},
  );

  Future<List<BodyDirective>> bodyDirectives() async {
    final j = await _call('GET', '/directives', root: _body, withDevice: false);
    return [
      for (final d in j['items'] as List)
        BodyDirective.fromJson(d as Map<String, dynamic>),
    ];
  }

  /// The body records its own receipt or execution of a directive.
  Future<BodyDirective> recordBodyStatus(
    String directiveId,
    String status, {
    String reason = '',
  }) async => BodyDirective.fromJson(
    await _call(
      'POST',
      '/directives/${Uri.encodeComponent(directiveId)}/status',
      root: _body,
      withDevice: false,
      body: {'status': status, 'reason': reason},
    ),
  );

  /// 0156: the member's representations in the crisis committee, on the open crisis axes.
  Future<List<BodySeat>> bodySeats() async {
    final j = await _call('GET', '/seats', root: _body, withDevice: false);
    return [
      for (final s in j['items'] as List)
        BodySeat.fromJson(s as Map<String, dynamic>),
    ];
  }

  /// The reports routed to the representation (the facts only).
  Future<List<BodyRouted>> bodySeatIncidents(String seatId) async {
    final j = await _call(
      'GET',
      '/seats/${Uri.encodeComponent(seatId)}/incidents',
      root: _body,
      withDevice: false,
    );
    return [
      for (final r in j['items'] as List)
        BodyRouted.fromJson(r as Map<String, dynamic>),
    ];
  }

  /// The body records the receipt of a routed report.
  Future<void> bodySeatReceipt(String seatId, String incidentId) => _call(
    'POST',
    '/seats/${Uri.encodeComponent(seatId)}/incidents/${Uri.encodeComponent(incidentId)}/receipt',
    root: _body,
    withDevice: false,
  );

  /// Its own updates and the other representations' shared ones.
  Future<List<BodySeatUpdate>> bodySeatUpdates(String seatId) async {
    final j = await _call(
      'GET',
      '/seats/${Uri.encodeComponent(seatId)}/updates',
      root: _body,
      withDevice: false,
    );
    return [
      for (final u in j['items'] as List)
        BodySeatUpdate.fromJson(u as Map<String, dynamic>),
    ];
  }

  /// A structured update on the representation's own field.
  Future<BodySeatUpdate> postBodySeatUpdate(
    String seatId,
    Map<String, Object?> update,
  ) async => BodySeatUpdate.fromJson(
    await _call(
      'POST',
      '/seats/${Uri.encodeComponent(seatId)}/updates',
      root: _body,
      withDevice: false,
      body: update,
    ),
  );

  /// «ء-حماية شريك» phase 2: the reports the room shared with the body, the requests another
  /// body asked of it, and its own.
  Future<List<BodyRequest>> bodyRequests({String q = ''}) async {
    final j = await _call(
      'GET',
      '/requests',
      root: _body,
      withDevice: false,
      query: q.trim().isEmpty ? null : {'q': q.trim()},
    );
    return [
      for (final r in j['items'] as List)
        BodyRequest.fromJson(r as Map<String, dynamic>),
    ];
  }

  /// The other bodies inside the platform a request may be addressed to.
  Future<List<BodyPeer>> bodyPeers() async {
    final j = await _call('GET', '/peers', root: _body, withDevice: false);
    return [
      for (final p in j['items'] as List)
        BodyPeer.fromJson(p as Map<String, dynamic>),
    ];
  }

  /// A request of the body: to the room (no [toBodyId]) or to another body.
  Future<BodyRequest> askBody(Map<String, Object?> request) async =>
      BodyRequest.fromJson(
        await _call(
          'POST',
          '/requests',
          root: _body,
          withDevice: false,
          body: request,
        ),
      );

  /// The member's key for its short SMS answers, made on the first call (`partner_body_requests.sms`).
  Future<BodySmsKey> bodySmsKey() async => BodySmsKey.fromJson(
    await _call('POST', '/sms-key', root: _body, withDevice: false),
  );

  /// The body's answer to a request asked of it.
  Future<BodyRequest> answerBodyRequest(
    String requestId,
    String state, {
    String? means,
    int? etaMin,
    String? reason,
  }) async => BodyRequest.fromJson(
    await _call(
      'POST',
      '/requests/${Uri.encodeComponent(requestId)}/answer',
      root: _body,
      withDevice: false,
      body: {
        'state': state,
        'means': ?means,
        'eta_min': ?etaMin,
        'reason': ?reason,
      },
    ),
  );

  /// A short message on a request.
  Future<BodyRequest> messageBodyRequest(String requestId, String text) async =>
      BodyRequest.fromJson(
        await _call(
          'POST',
          '/requests/${Uri.encodeComponent(requestId)}/messages',
          root: _body,
          withDevice: false,
          body: {'text': text},
        ),
      );

  /// The closed crisis axes the commander opened to the body, read-only (Yamen 2026-12-04).
  Future<List<BodyMemoryAxis>> bodyMemory({String q = ''}) async {
    final j = await _call(
      'GET',
      '/memory',
      root: _body,
      withDevice: false,
      query: q.trim().isEmpty ? null : {'q': q.trim()},
    );
    return [
      for (final a in j['items'] as List)
        BodyMemoryAxis.fromJson(a as Map<String, dynamic>),
    ];
  }

  /// Phase 3c: the body's members, kept by its accounts manager (its own body only).
  Future<BodyMembers> bodyMembers({String q = ''}) async =>
      BodyMembers.fromJson(
        await _call(
          'GET',
          '/members',
          root: _body,
          withDevice: false,
          query: q.trim().isEmpty ? null : {'q': q.trim()},
        ),
      );

  /// A member the manager submits; the system administrator accepts or refuses it.
  Future<BodyMember> addBodyMember(Map<String, Object?> member) async =>
      BodyMember.fromJson(
        await _call(
          'POST',
          '/members',
          root: _body,
          withDevice: false,
          body: member,
        ),
      );

  Future<BodyMember> editBodyMember(
    String id,
    Map<String, Object?> changes,
  ) async => BodyMember.fromJson(
    await _call(
      'PATCH',
      '/members/${Uri.encodeComponent(id)}',
      root: _body,
      withDevice: false,
      body: changes,
    ),
  );

  /// Off the list, never deleted: an active member suspended, a waiting request withdrawn.
  Future<BodyMember> archiveBodyMember(String id, String reason) async =>
      BodyMember.fromJson(
        await _call(
          'POST',
          '/members/${Uri.encodeComponent(id)}/archive',
          root: _body,
          withDevice: false,
          body: {'reason': reason},
        ),
      );

  Future<List<CrewVehicle>> vehicles() async {
    final j = await _call('GET', '/resources');
    return [
      for (final v in j['items'] as List)
        CrewVehicle.fromJson(v as Map<String, dynamic>),
    ];
  }

  Future<CrewShift> startShift(
    String vehicleId,
    int crewSize,
    String? crewNames, {
    List<String> crewAgentIds = const [],
  }) async => CrewShift.fromJson(
    await _call(
      'POST',
      '/shifts',
      body: _write({
        'resource_id': vehicleId,
        'crew_size': crewSize,
        if (crewNames != null && crewNames.trim().isNotEmpty)
          'crew_names': crewNames.trim(),
        if (crewAgentIds.isNotEmpty) 'crew_agent_ids': crewAgentIds,
      }),
    ),
  );

  /// Phase F: the activated agents of the gouvernorat, for the crew of the shift.
  Future<List<CrewAgent>> crewAgents() async {
    final j = await _call('GET', '/agents');
    return [
      for (final a in j['items'] as List)
        CrewAgent.fromJson(a as Map<String, dynamic>),
    ];
  }

  /// Phase F: the charter the agent accepted, with the consent to text messages and location.
  Future<void> acceptCharter({
    required String version,
    required bool sms,
    required bool location,
  }) => _call(
    'POST',
    '/charter',
    body: {'version': version, 'sms': sms, 'location': location},
  );

  /// Phase F: a mission the team opens from the field; the room sees the new incident at once.
  Future<Mission> openMission({
    required String nature,
    required double lat,
    required double lon,
    String? note,
  }) async => Mission.fromJson(
    await _call(
      'POST',
      '/missions/open',
      body: _write({
        'nature': nature,
        'lat': lat,
        'lon': lon,
        if (note != null && note.trim().isNotEmpty) 'note': note.trim(),
      }),
    ),
  );

  /// Phase F: a spoken toll or intervention report, transcribed by the platform (the audio is
  /// deleted there); the text comes back for the leader to correct.
  Future<SpokenText> transcribe(
    String missionId,
    CapturedMedia media, {
    String lang = 'ar',
  }) async {
    final j = await _call(
      'POST',
      '/missions/$missionId/voice',
      body: media.bytes,
      contentType: media.contentType,
      query: {'lang': lang},
    );
    return SpokenText(
      voiceId: j['voice_id'] as String,
      text: j['text'] as String,
    );
  }

  /// A spoken word of the scene, from «انطلقنا» on: transcribed (the audio deleted there), then
  /// tidied; nothing reaches the room until the leader sends the corrected text.
  Future<StageVoice> stageVoice(
    String missionId,
    CapturedMedia media, {
    String lang = 'ar',
  }) async => StageVoice.fromJson(
    await _call(
      'POST',
      '/missions/$missionId/stage-voice',
      body: media.bytes,
      contentType: media.contentType,
      query: {'lang': lang},
    ),
  );

  Future<void> endShift() => _call('POST', '/shifts/current/end');

  Future<List<Mission>> missions() async {
    final j = await _call('GET', '/missions');
    return [
      for (final m in j['items'] as List)
        Mission.fromJson(m as Map<String, dynamic>),
    ];
  }

  /// A write of a mission, stamped now: it keeps its id and time however late it is sent
  /// (phase P4d, design §9.1).
  /// OS26: the write of a symbol drawn on the field map (`/missions/{id}/field-map/drawings`).
  static const fieldDrawingAction = 'field-map/drawings';

  MissionWrite write(
    String missionId,
    String action,
    Map<String, dynamic> body, {
    String? mediaType,
    Map<String, dynamic> shown = const {},
    DateTime? at,
  }) => MissionWrite(
    missionId: missionId,
    action: action,
    body: _write(body, at),
    mediaType: mediaType,
    shown: shown,
  );

  /// Sends a write kept on the phone; an attachment's [media] goes as the raw body with its
  /// type and the write's fields as the query.
  Future<Mission?> send(MissionWrite w, {Uint8List? media}) async {
    final path = '/missions/${w.missionId}/${w.action}';
    // OS15: a building card answers with the building, not the mission.
    if (w.action == 'buildings') {
      await _call('POST', path, body: w.body);
      return null;
    }
    // OS26: a symbol drawn on the field map answers with the drawing; its unique id and the
    // phone's time are the write's own, so a drawing sent twice is stored once.
    if (w.action == fieldDrawingAction) {
      final b = Map<String, dynamic>.of(w.body);
      final id = b.remove('client_id');
      final at = b.remove('device_at');
      await _call('POST', path, body: {...b, 'client_uid': id, 'drawn_at': at});
      return null;
    }
    return Mission.fromJson(
      media == null
          ? await _call('POST', path, body: w.body)
          : await _call(
              'POST',
              path,
              body: media,
              contentType: w.mediaType,
              query: w.body,
            ),
    );
  }

  /// The vehicle's positions during a mission (design §9.2); the number the server kept.
  Future<int> positions(String missionId, List<QueuedPosition> points) async {
    final j = await _call(
      'POST',
      '/missions/$missionId/positions',
      body: {
        'points': [for (final p in points) p.wire],
      },
    );
    return j['accepted'] as int? ?? 0;
  }

  /// The phone's own key that signs its text messages (design §9.3).
  Future<String> smsKey() async =>
      (await _call('POST', '/devices/current/sms-key'))['key'] as String;

  // ---------------------------------------------------------------- live (phase D, review point 17)

  /// Opens the live stream of a mission: the app publishes with WHIP like the citizen app.
  /// `409 stream_already_active`, `409 mission_closed`.
  Future<LiveStreamGrant> startMissionStream(String missionId) async =>
      LiveStreamGrant.fromJson(
        await _call(
          'POST',
          '/missions/${Uri.encodeComponent(missionId)}/stream',
        ),
      );

  /// News from the field (Yamen 2026-11-09): any agent on shift streams what they see, without a mission.
  /// `409 no_open_shift`, `409 stream_already_active`.
  Future<LiveStreamGrant> startNewsStream() async =>
      LiveStreamGrant.fromJson(await _call('POST', '/streams'));

  Future<void> postCrewStreamLocation(String streamId, GeoPoint p) => _call(
    'POST',
    '/streams/${Uri.encodeComponent(streamId)}/location',
    body: {'lat': p.lat, 'lon': p.lon, 'accuracy_m': ?p.accuracyM},
  );

  Future<LiveStreamInfo> stopCrewStream(String streamId) async =>
      LiveStreamInfo.fromJson(
        await _call('POST', '/streams/${Uri.encodeComponent(streamId)}/stop'),
      );

  Future<LiveStreamInfo> crewStream(String streamId) async =>
      LiveStreamInfo.fromJson(
        await _call('GET', '/streams/${Uri.encodeComponent(streamId)}'),
      );

  /// The nearest hospitals, ranked inside an activated crisis axis (OS5); the plain list when the
  /// administrator withheld the ranking.
  Future<List<Hospital>> hospitals(String id) async {
    Map<String, dynamic> j;
    try {
      j = await _call('GET', '/missions/$id/hospitals/ranked');
    } on CrewError catch (e) {
      if (e.status != 403 && e.status != 404) rethrow;
      j = await _call('GET', '/missions/$id/hospitals');
    }
    return [
      for (final h in j['items'] as List)
        Hospital.fromJson(h as Map<String, dynamic>),
    ];
  }

  /// The hospital the crew chose, with the order it saw (the axis counts the casualties from it).
  Future<void> chooseHospital(
    String id,
    String featureId,
    List<String> ranking,
  ) => _call(
    'POST',
    '/missions/$id/hospitals/choice',
    body: {'feature_id': featureId, 'ranking': ranking},
  );

  // ---------------------------------------------------------------- prevention (phase P4c)

  Future<List<FieldVisit>> visits() async {
    final j = await _call('GET', '/prevention/visits');
    return [
      for (final v in j['items'] as List) FieldVisit(v as Map<String, dynamic>),
    ];
  }

  Future<FieldVisit> visit(String id) async =>
      FieldVisit(await _call('GET', '/prevention/visits/$id'));

  /// «آخذها»: the visit is the inspector's, on this phone.
  Future<FieldVisit> claimVisit(String id) async =>
      FieldVisit(await _call('POST', '/prevention/visits/$id/claim'));

  /// A photo of the visit kept on the phone; [photo]'s id is its `client_id`.
  Future<FieldVisit> visitPhoto(
    String id,
    DraftPhoto photo,
    Uint8List bytes,
  ) async => FieldVisit(
    await _call(
      'POST',
      '/prevention/visits/$id/photos',
      body: bytes,
      contentType: photo.contentType,
      query: {
        'client_id': photo.id,
        'device_at': photo.takenAt.toUtc().toIso8601String(),
        'item_key': ?photo.itemKey,
      },
    ),
  );

  /// The inspection with both signatures, built on the phone (it carries its own `client_id`).
  Future<FieldVisit> visitInspection(
    String id,
    Map<String, dynamic> body,
  ) async => FieldVisit(
    await _call('POST', '/prevention/visits/$id/inspection', body: body),
  );

  Future<FieldVisit> visitDecision(
    String id,
    Map<String, dynamic> body,
  ) async => FieldVisit(
    await _call('POST', '/prevention/visits/$id/decision', body: body),
  );
}

/// The target id of a stream without a mission: news from the field (Yamen 2026-11-09).
const newsStreamTarget = 'news';

/// The live session of the shared controller on a mission (the target id is the mission's), or
/// news from the field ([newsStreamTarget]). Crew errors become [ApiException]s, as the controller
/// expects.
class CrewLiveStreamApi implements LiveStreamApi {
  const CrewLiveStreamApi(this._api);
  final StaffApi _api;

  Future<T> _guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } on CrewError catch (e) {
      throw ApiException(
        ApiErrorCode.fromWire(e.code) ??
            (e.status >= 500 ? ApiErrorCode.server : ApiErrorCode.unknown),
        statusCode: e.status,
      );
    } on DioException {
      throw const ApiException(ApiErrorCode.network);
    }
  }

  @override
  Future<LiveStreamGrant> startStream(String targetId) => _guard(
    () => targetId == newsStreamTarget
        ? _api.startNewsStream()
        : _api.startMissionStream(targetId),
  );

  @override
  Future<void> postStreamLocation(String streamId, GeoPoint position) =>
      _guard(() => _api.postCrewStreamLocation(streamId, position));

  @override
  Future<LiveStreamInfo?> stopStream(String streamId) =>
      _guard(() => _api.stopCrewStream(streamId));

  @override
  Future<LiveStreamInfo> getStream(String streamId) =>
      _guard(() => _api.crewStream(streamId));
}
