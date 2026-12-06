import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:ehimaya/core/connectivity/connectivity.dart';
import 'package:ehimaya/core/location/location_service.dart';
import 'package:ehimaya/core/storage/app_prefs.dart';
import 'package:ehimaya/core/storage/secure_store.dart';
import 'package:ehimaya/core/webrtc/whip_client.dart';
import 'package:ehimaya/features/live/live_controller.dart';
import 'package:ehimaya/features/live/live_publisher.dart';
import 'package:ehimaya/features/rewards/rewards_providers.dart'
    show fileOpenerProvider;
import 'package:ehimaya/staff/inspect/inspect_store.dart';
import 'package:ehimaya/staff/mission_box.dart';
import 'package:ehimaya/staff/mission_sheet.dart';
import 'package:ehimaya/staff/prevention/prevention_store.dart';
import 'package:ehimaya/staff/prevention/sign_screen.dart';
import 'package:ehimaya/staff/securings.dart';
import 'package:ehimaya/staff/staff_api.dart';
import 'package:ehimaya/staff/staff_app.dart';
import 'package:ehimaya/staff/staff_capture.dart';
import 'package:ehimaya/staff/staff_config.dart';
import 'package:ehimaya/staff/staff_controller.dart';
import 'package:ehimaya/staff/staff_models.dart';
import 'package:ehimaya/staff/staff_push.dart';
import 'package:ehimaya/staff/survey.dart';
import 'package:ehimaya/staff/training.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers/app_harness.dart';
import '../helpers/fake_http.dart';
import '../helpers/live_fakes.dart';

/// Keycloak's device grant and `/api/v1/crew`, in memory (phase P4a).
class FakeCrewServer {
  FakeCrewServer() {
    adapter = FakeAdapter(_handle);
  }

  late final FakeAdapter adapter;

  /// Polls answered "authorization_pending" before the grant.
  int pendingPolls = 1;
  bool revoked = false;
  bool refuseRefresh = false;
  int refreshes = 0;
  bool shiftOpen = false;
  final missions = <Map<String, dynamic>>[];

  /// OS3-1: the repositioning orders of the vehicle on shift.
  final repositions = <Map<String, dynamic>>[];

  /// OS6: the kit of the vehicle on shift; null answers 403 as when the administrator withdrew it.
  Map<String, dynamic>? kit;

  /// OS4: my roster (duties, swaps, open shifts); null answers 403 as when the administrator withdrew it.
  Map<String, dynamic>? roster;

  /// FS1: the survey layers assigned to the agent and their captures; null answers 403 as when the
  /// administrator withdrew it.
  Map<String, dynamic>? survey;

  /// Crisis management, phase 3: the account is a partner body's member (no crew route), its
  /// window's directives and the statuses it recorded.
  bool partnerBody = false;
  bool partnerBodyInactive = false;
  final bodyDirectives = <Map<String, dynamic>>[];
  final bodyStatuses = <Map<String, dynamic>>[];

  /// Phase 3b: the member's phone tokens, as the server holds them (PUT and DELETE /body/device).
  final bodyDevices = <String>[];
  int bodyDeviceCalls = 0;

  /// Phase 3c: the member is the body's accounts manager, and the list it keeps.
  bool accountsManager = false;
  int? bodyCap;
  final bodyMembers = <Map<String, dynamic>>[];

  /// 0156: the member's representations, the reports routed to them, the updates it reads, and
  /// what it posted and received.
  final bodySeats = <Map<String, dynamic>>[];
  final bodyRouted = <Map<String, dynamic>>[];
  final bodySeatUpdates = <Map<String, dynamic>>[];
  final bodySeatPosts = <Map<String, dynamic>>[];
  final bodyReceipts = <String>[];

  /// «ء-حماية شريك» phase 2: the body's requests, the bodies it may ask, and what it sent.
  final bodyRequests = <Map<String, dynamic>>[];
  final bodyPeers = <Map<String, dynamic>>[];
  final bodyAsked = <Map<String, dynamic>>[];
  final bodyAnswers = <Map<String, dynamic>>[];

  /// OS8: the address warnings every mission shows, their reading and the marks proposed from the scene.
  final addressWarnings = <Map<String, dynamic>>[];

  /// OS26: the field map of the mission's intervention, and the drawings the phone sent.
  Map<String, dynamic> fieldMap = {
    'incident': {'frozen': false, 'centroid': null},
    'symbols': <Object>[],
    'drawings': <Object>[],
    'alerts': <Object>[],
    'warnings': <Object>[],
    'can_draw': false,
  };
  final fieldDrawings = <Map<String, dynamic>>[];
  final proposals = <Map<String, dynamic>>[];

  /// OS7: the danger-zone check of the team leader.
  Map<String, dynamic>? parTeam;
  final parMissing = <Map<String, dynamic>>[];
  final parCalls = <(String, Map<String, dynamic>)>[];

  /// OS25: the life of the report of the mission (null: 404, no card).
  Map<String, dynamic>? life;

  /// OS12: the unit's activity sheet of the leader (null: 404, no card) and what the phone sent.
  Map<String, dynamic>? unitLog;
  final unitLogCalls = <(String, Map<String, dynamic>)>[];

  /// OS21: the securing this leader commands (null: none) and what the phone sent to it.
  Map<String, dynamic>? securing;
  final securingCalls = <(String, Object?)>[];

  /// OS15: the disaster axis of the mission's intervention (null: daily work, no cards).
  Map<String, dynamic>? buildingsAxis;
  final buildingCards = <Map<String, dynamic>>[];

  /// OS16: the training library (null answers 403 as when the administrator withdrew it), my
  /// lessons, the attempts received and the library's revision (the ETag).
  Map<String, dynamic>? trainingLibrary;
  Map<String, dynamic> trainingMine = {
    'agent': true,
    'assignments': <Object>[],
    'suggested': <Object>[],
    'lessons': <Object>[],
    'certificates': <Object>[],
    'done_this_year': 0,
  };
  final trainingAttempts = <Map<String, dynamic>>[];
  int trainingRevision = 1;
  int trainingLibraryFetches = 0;

  /// The account's field roles (phase P4c: `org_auditor` for inspectors).
  List<String> roles = ['team_leader'];

  /// No network at all: every API call fails as a dropped connection.
  bool down = false;

  /// The name the server gives the inspector who takes a visit.
  String inspectorName = 'Leila Inspectrice';

  /// Prevention visits of the inspector's scope.
  final visits = <Map<String, dynamic>>[];
  final writes = <SeenRequest>[];

  /// Positions received, mission by mission (phase P4d).
  final positions = <String, List<Map<String, dynamic>>>{};

  /// Writes applied once, by `client_id` (a write sent again answers the mission as it is).
  final applied = <String>{};

  /// Phase F: the round button's settings, an agent activated with a code, and the activations
  /// and renewals of its tokens.
  int holdMs = 600;
  int undoSeconds = 0;
  bool activatedAgent = false;
  bool charterAccepted = true;
  String activationCode = 'ABCD-EFGH';
  bool fieldRevoked = false;
  int fieldRefreshes = 0;
  final crewAgents = <Map<String, dynamic>>[
    {'id': 'ag-1', 'name': 'Mounir Haj', 'function': 'driver'},
  ];
  String? pushToken;

  /// Phase 5: the buttons the administrator hid, and their message.
  List<String> hiddenFeatures = [];

  /// Partner app (0173): the body's colour inside the royal frame.
  String? bodyColour;

  /// Short SMS codes: the answers fail as without internet; the member's key for EH4.
  bool bodyAnswersDown = false;
  int bodySmsKeyCalls = 0;
  Map<String, dynamic>? announcement;

  Dio dio() => Dio()..httpClientAdapter = adapter;

  /// The phone's key for its text messages (phase P4d).
  static const smsKey = 'test-sms-key-0123456789abcdef';

  static const vehicle = {
    'id': 'v-1',
    'label': 'FPT 12',
    'kind': 'fire_engine',
    'unit_name': 'Unité Tunis-Centre',
    'status': 'available',
    'on_shift': false,
  };

  Map<String, dynamic> get _shift => {
    'id': 'sh-1',
    'resource': {
      'id': 'v-1',
      'label': 'FPT 12',
      'kind': 'fire_engine',
      'unit_name': 'Unité Tunis-Centre',
    },
    'crew_size': 5,
    'crew_names': null,
    'started_at': '2026-10-26T08:00:00Z',
    'ended_at': null,
  };

  static Map<String, dynamic> mission({
    String id = 'm-1',
    String status = 'ordered',
    String? acknowledgedAt,
  }) => {
    'id': id,
    'status': status,
    'order': 'Feu de forêt, route de Zaghouan km 4',
    'created_at': '2026-10-26T09:00:00Z',
    'acknowledged_at': acknowledgedAt,
    'en_route_at': null,
    'on_scene_at': null,
    'released_at': null,
    'cancelled_at': null,
    'incident': {
      'id': 'inc-1',
      'category': 'fire',
      'classification': null,
      'title': 'Forest fire',
      'location': {'lat': 36.8, 'lon': 10.18},
      'gouvernorat_code': 11,
      'delegation_ar': 'باب بحر',
      'delegation_fr': 'Bab Bhar',
      'op_level': 2,
      'status': 'open',
    },
    'field_report': null,
    'detailed_report': null,
    'casualties': {
      'injured_light': 0,
      'injured_serious': 0,
      'deceased': 0,
      'rescued': 0,
      'trapped': 0,
      'transported': 0,
    },
    'transports': <Object>[],
    'alerts': <Object>[],
    'attachments': <Object>[],
    'template': fireTemplate,
    'contact_phone': null,
    'distance_m': null,
  };

  /// The model fire template [SIM]: one question of each shape.
  static const fireTemplate = {
    'id': 'tpl-fire',
    'category': 'fire',
    'classification': null,
    'version': 1,
    'status': 'approved',
    'simulated': true,
    'fields': [
      {
        'key': 'place',
        'type': 'single',
        'label': {'ar': 'المكان', 'fr': 'Lieu', 'en': 'Place'},
        'required': true,
        'options': [
          {
            'key': 'home',
            'label': {'ar': 'مسكن', 'fr': 'Logement', 'en': 'Home'},
          },
          {
            'key': 'forest',
            'label': {'ar': 'غابة', 'fr': 'Forêt', 'en': 'Forest'},
          },
        ],
      },
      {
        'key': 'spread_risk',
        'type': 'yesno',
        'label': {
          'ar': 'خطر الانتشار',
          'fr': 'Risque de propagation',
          'en': 'Risk of spreading',
        },
      },
      {
        'key': 'area_ha',
        'type': 'count',
        'label': {'ar': 'المساحة', 'fr': 'Surface', 'en': 'Area'},
        'unit': {'ar': 'هكتار', 'fr': 'ha', 'en': 'ha'},
      },
    ],
  };

  static const hospitals = [
    {
      'id': 'h-1',
      'name': 'Hôpital Charles Nicolle',
      'phone': null,
      'distance_m': 1200,
      'simulated': true,
    },
    {
      'id': 'h-2',
      'name': 'Hôpital La Rabta',
      'phone': null,
      'distance_m': 2600,
      'simulated': true,
    },
  ];

  /// Phase D, review point 17: the team's live streams and their stops.
  final liveStreams = <String>[];
  final liveStops = <String>[];
  final whipPosts = <SeenRequest>[];

  FakeResponse _members(SeenRequest r, String sub) {
    if (!accountsManager) {
      return const FakeResponse(403, json: {'detail': 'not_accounts_manager'});
    }
    int used() => bodyMembers
        .where((m) => m['status'] == 'pending' || m['status'] == 'active')
        .length;
    if (r.method == 'GET' && sub == '/members') {
      return FakeResponse(
        200,
        json: {
          'body_id': 'b-1',
          'body_name': 'Garde nationale',
          'cap': bodyCap,
          'used': used(),
          'items': bodyMembers,
        },
      );
    }
    if (r.method == 'POST' && sub == '/members') {
      if (bodyCap != null && used() >= bodyCap!) {
        return const FakeResponse(
          409,
          json: {'detail': 'accounts_cap_reached'},
        );
      }
      final m = {
        'id': 'm-${bodyMembers.length + 1}',
        'status': 'pending',
        'manager': false,
        ...(r.json! as Map<String, dynamic>),
      };
      bodyMembers.add(m);
      return FakeResponse(201, json: m);
    }
    final one = RegExp(r'^/members/([^/]+)(/archive)?$').firstMatch(sub);
    if (one == null) return const FakeResponse(404);
    final m = bodyMembers.firstWhere((m) => m['id'] == one.group(1));
    if (r.method == 'PATCH') {
      m.addAll(r.json! as Map<String, dynamic>);
      return FakeResponse(200, json: m);
    }
    if (r.method == 'POST' && one.group(2) != null) {
      m['status'] = m['status'] == 'pending' ? 'refused' : 'suspended';
      m['reason'] = (r.json! as Map<String, dynamic>)['reason'];
      return FakeResponse(200, json: m);
    }
    return const FakeResponse(404);
  }

  FakeResponse _requests(SeenRequest r, String sub) {
    if (r.method == 'GET' && sub == '/requests') {
      return FakeResponse(200, json: bodyRequests);
    }
    if (r.method == 'POST' && sub == '/requests') {
      final asked = r.json! as Map<String, dynamic>;
      bodyAsked.add(asked);
      final row = <String, dynamic>{
        'id': 'q-${bodyRequests.length + 1}',
        'kind': 'request',
        'direction': 'out',
        'from_name': 'Garde nationale',
        'to_name': asked['to_body_id'] == null ? 'القاعة' : 'Santé',
        'nature': asked['nature'] ?? 'support',
        'title': asked['title'],
        'at': '2026-12-06T21:00:00Z',
        'state': asked['to_body_id'] == null ? 'new' : 'pending',
        'closed': false,
        'can_answer': false,
        'can_message': asked['to_body_id'] != null,
      };
      bodyRequests.insert(0, row);
      return FakeResponse(201, json: row);
    }
    final m = RegExp(r'^/requests/([^/]+)/(answer|messages)$').firstMatch(sub);
    if (m == null || r.method != 'POST') return const FakeResponse(404);
    final row = bodyRequests.firstWhere((x) => x['id'] == m.group(1));
    final body = r.json! as Map<String, dynamic>;
    if (m.group(2) == 'answer') {
      if (bodyAnswersDown) return const FakeResponse.network();
      bodyAnswers.add({'id': m.group(1), ...body});
      row['state'] = body['state'];
      if (body['means'] != null) row['means'] = body['means'];
      return FakeResponse(200, json: row);
    }
    row['messages'] = [
      ...(row['messages'] as List? ?? const []),
      {
        'id': 'msg-${bodyAnswers.length}',
        'direction': 'in',
        'text': body['text'],
        'by_name': 'Sami Garde',
        'at': '2026-12-06T21:05:00Z',
      },
    ];
    return FakeResponse(200, json: row);
  }

  FakeResponse _seats(SeenRequest r, String sub) {
    if (r.method == 'GET' && sub == '/seats') {
      return FakeResponse(200, json: bodySeats);
    }
    final m = RegExp(
      r'^/seats/([^/]+)/(incidents|updates)(?:/([^/]+)/receipt)?$',
    ).firstMatch(sub);
    if (m == null) return const FakeResponse(404);
    if (m.group(2) == 'incidents' && m.group(3) != null) {
      bodyReceipts.add(m.group(3)!);
      bodyRouted.firstWhere(
        (x) => x['incident_id'] == m.group(3),
      )['received_at'] = '2026-12-04T09:30:00Z';
      return const FakeResponse(204);
    }
    if (m.group(2) == 'incidents') return FakeResponse(200, json: bodyRouted);
    if (r.method == 'GET') return FakeResponse(200, json: bodySeatUpdates);
    final posted = r.json! as Map<String, dynamic>;
    bodySeatPosts.add(posted);
    final u = {
      'id': 'u-${bodySeatUpdates.length + 1}',
      'body_name': 'Garde nationale',
      'sub_unit': 'Garde maritime',
      'posted_at': '2026-12-04T09:40:00Z',
      'visibility': posted['visibility'],
      'done': posted['done'],
      'needs': posted['needs'],
      'difficulties': posted['difficulties'],
      'tally': posted['tally'],
      'means': posted['means'],
    };
    bodySeatUpdates.insert(0, u);
    return FakeResponse(201, json: u);
  }

  FakeResponse _body(SeenRequest r) {
    if (partnerBodyInactive) {
      return const FakeResponse(403, json: {'detail': 'body_account_inactive'});
    }
    final sub = r.path.substring('/api/v1/staff/body'.length);
    if (r.method == 'GET' && sub == '/me') {
      return FakeResponse(
        200,
        json: {
          'body_id': 'b-1',
          'body_name': 'Garde nationale',
          'full_name': 'Sami Garde',
          'username': 'sami.garde',
          'sub_unit': 'Garde maritime',
          'title': null,
          'roles': ['partner_body'],
          'accounts_manager': accountsManager,
          'hidden_features': hiddenFeatures,
          'colour': bodyColour,
        },
      );
    }
    if (r.method == 'GET' && sub == '/directives') {
      return FakeResponse(200, json: {'items': bodyDirectives});
    }
    if (sub.startsWith('/members')) return _members(r, sub);
    if (sub.startsWith('/seats')) return _seats(r, sub);
    if (sub == '/peers') return FakeResponse(200, json: bodyPeers);
    if (sub.startsWith('/requests')) return _requests(r, sub);
    if (r.method == 'POST' && sub == '/sms-key') {
      bodySmsKeyCalls++;
      return const FakeResponse(
        200,
        json: {
          'key': 'body-sms-key',
          'member_id': '0f0e0d0c-0b0a-0908-0706-050403020100',
        },
      );
    }
    if (sub == '/device' && (r.method == 'PUT' || r.method == 'DELETE')) {
      bodyDeviceCalls++;
      if (hiddenFeatures.contains('partner_body_app.push')) {
        return const FakeResponse(403, json: {'detail': 'feature_hidden'});
      }
      final token = (r.json! as Map<String, dynamic>)['push_token'] as String;
      bodyDevices.remove(token);
      if (r.method == 'PUT') bodyDevices.add(token);
      return const FakeResponse(204);
    }
    final status = RegExp(r'^/directives/([^/]+)/status$').firstMatch(sub);
    if (status != null && r.method == 'POST') {
      final body = r.json! as Map<String, dynamic>;
      bodyStatuses.add({'id': status.group(1), ...body});
      final d = bodyDirectives.firstWhere((d) => d['id'] == status.group(1));
      d['targets'] = [
        {
          'body_id': 'b-1',
          'sub_unit': 'Garde maritime',
          'status': body['status'],
        },
      ];
      return FakeResponse(200, json: d);
    }
    return const FakeResponse(404);
  }

  FakeResponse _handle(SeenRequest r) {
    final p = r.path;
    if (r.uri.host == 'media.test') {
      if (r.method == 'POST') {
        whipPosts.add(r);
        return FakeResponse(
          201,
          text: sdpAnswer,
          headers: {'Location': '${r.uri.path}/session-1'},
        );
      }
      return const FakeResponse(200);
    }
    final live = RegExp(r'^/api/v1/crew/missions/([^/]+)/stream$')
        .firstMatch(p);
    if (live != null && r.method == 'POST') {
      final id = 'cs-${liveStreams.length + 1}';
      liveStreams.add(live.group(1)!);
      return FakeResponse(201, json: grantJson(id));
    }
    // News from the field (Yamen 2026-11-09): a stream without a mission.
    if (p == '/api/v1/crew/streams' && r.method == 'POST') {
      final id = 'cs-${liveStreams.length + 1}';
      liveStreams.add('news');
      return FakeResponse(201, json: grantJson(id));
    }
    final crewStream = RegExp(
      r'^/api/v1/crew/streams/([^/]+)(/(location|stop))?$',
    ).firstMatch(p);
    if (crewStream != null) {
      final id = crewStream.group(1)!;
      switch (crewStream.group(3)) {
        case 'location':
          return const FakeResponse(204);
        case 'stop':
          liveStops.add(id);
          return FakeResponse(
            200,
            json: streamInfoJson(
              id,
              status: 'ended',
              reason: 'publisher_stopped',
            ),
          );
        default:
          return FakeResponse(200, json: streamInfoJson(id));
      }
    }
    if (p.endsWith('/auth/device')) {
      return const FakeResponse(
        200,
        json: {
          'device_code': 'dc-1',
          'user_code': 'WXYZ-ABCD',
          'verification_uri': 'http://kc/realms/ehimaya-staff/device',
          'verification_uri_complete':
              'http://kc/realms/ehimaya-staff/device?user_code=WXYZ-ABCD',
          'interval': 1,
          'expires_in': 600,
        },
      );
    }
    if (p.endsWith('/openid-connect/token')) {
      final form = Uri.splitQueryString(r.text);
      if (form['grant_type'] == 'refresh_token') {
        refreshes++;
        if (refuseRefresh) {
          return const FakeResponse(400, json: {'error': 'invalid_grant'});
        }
        return const FakeResponse(
          200,
          json: {
            'access_token': 'at-2',
            'refresh_token': 'rt-2',
            'expires_in': 300,
          },
        );
      }
      if (pendingPolls > 0) {
        pendingPolls--;
        return const FakeResponse(
          400,
          json: {'error': 'authorization_pending'},
        );
      }
      return const FakeResponse(
        200,
        json: {
          'access_token': 'at-1',
          'refresh_token': 'rt-1',
          'expires_in': 300,
        },
      );
    }
    if (p == '/api/v1/field/activate') {
      final body = r.json! as Map;
      if (body['code'] != activationCode || body['matricule'] != 'M1234') {
        return const FakeResponse(401, json: {'detail': 'activation_refused'});
      }
      activatedAgent = true;
      charterAccepted = false;
      return FakeResponse(200, json: _fieldTokens('at-f1', 'rf-1'));
    }
    if (p == '/api/v1/field/token') {
      fieldRefreshes++;
      if (fieldRevoked) {
        return const FakeResponse(410, json: {'detail': 'device_revoked'});
      }
      return FakeResponse(200, json: _fieldTokens('at-f2', 'rf-2'));
    }
    if (p.startsWith('/api/v1/staff/body')) return _body(r);
    if (!p.startsWith('/api/v1/crew')) return const FakeResponse(404);
    if (partnerBody) {
      return const FakeResponse(403, json: {'detail': 'partner_body_only'});
    }
    if (down) return const FakeResponse.network();
    if (revoked) {
      return const FakeResponse(410, json: {'detail': 'device_revoked'});
    }
    final sub = p.substring('/api/v1/crew'.length);
    if (r.method == 'POST') writes.add(r);
    if (sub == '/securings' || sub.startsWith('/securings/')) {
      return _securing(r, sub.substring('/securings'.length));
    }
    if (r.method == 'GET' &&
        sub.startsWith('/roster/slots/') &&
        sub.endsWith('/candidates')) {
      return FakeResponse(200, json: {'items': roster?['candidates'] ?? []});
    }
    if (r.method == 'POST' &&
        sub.startsWith('/survey/captures/') &&
        sub.endsWith('/withdraw')) {
      final id = sub.split('/')[3];
      final mine = (survey!['mine'] as List).cast<Map<String, dynamic>>();
      final c = mine.firstWhere((m) => m['client_id'] == id);
      c['status'] = 'withdrawn';
      return FakeResponse(200, json: c);
    }
    switch ((r.method, sub)) {
      case ('POST', '/devices'):
        pushToken = (r.json! as Map)['push_token'] as String?;
        return const FakeResponse(201, json: {'id': 'dev-1'});
      case ('PATCH', '/devices/current'):
        pushToken = (r.json! as Map)['push_token'] as String?;
        return const FakeResponse(200, json: {'id': 'dev-1'});
      case ('POST', '/devices/current/sms-key'):
        return const FakeResponse(200, json: {'key': smsKey});
      case ('GET', '/me'):
        return FakeResponse(
          200,
          json: {
            'name': 'Sami Ben Ali',
            'gouvernorat_code': 11,
            'device': {'id': 'dev-1'},
            'shift': shiftOpen ? _shift : null,
            'roles': roles,
            'activated_agent': activatedAgent,
            'charter_accepted': charterAccepted,
            'field': {'hold_ms': holdMs, 'undo_seconds': undoSeconds},
            'hidden_features': hiddenFeatures,
            'announcement': announcement,
          },
        );
      case ('POST', '/charter'):
        charterAccepted = true;
        return const FakeResponse(204);
      case ('GET', '/agents'):
        return FakeResponse(200, json: crewAgents);
      case ('POST', '/missions/open'):
        final body = r.json! as Map<String, dynamic>;
        final opened = {
          ...mission(id: 'm-open', acknowledgedAt: '2026-10-26T09:00:00Z'),
          'crew_nature': body['nature'],
          'field_initiated': true,
          'target': {'lat': body['lat'], 'lon': body['lon']},
        };
        missions.insert(0, opened);
        return FakeResponse(201, json: opened);
      case ('GET', '/resources'):
        return const FakeResponse(200, json: [vehicle]);
      case ('POST', '/shifts'):
        shiftOpen = true;
        return FakeResponse(201, json: _shift);
      case ('POST', '/shifts/current/end'):
        shiftOpen = false;
        return FakeResponse(200, json: _shift);
      case ('GET', '/missions'):
        return FakeResponse(200, json: {'items': missions});
      case ('GET', '/kit'):
        final k = kit;
        return k == null
            ? const FakeResponse(403, json: {'detail': 'feature_hidden'})
            : FakeResponse(200, json: k);
      case ('POST', '/kit/check'):
        final k = kit!;
        k['check'] = (r.json! as Map)['check'];
        return FakeResponse(200, json: k);
      case ('GET', '/training/library'):
        final lib = trainingLibrary;
        if (lib == null) {
          return const FakeResponse(403, json: {'detail': 'feature_hidden'});
        }
        final etag = '"training-$trainingRevision"';
        final asked = [
          for (final h in r.headers.entries)
            if (h.key.toLowerCase() == 'if-none-match') h.value,
        ];
        if (asked.contains(etag)) return const FakeResponse(304);
        trainingLibraryFetches++;
        return FakeResponse(
          200,
          json: {...lib, 'revision': trainingRevision},
          headers: {'ETag': etag},
        );
      case ('GET', '/training/mine'):
        return trainingLibrary == null
            ? const FakeResponse(403, json: {'detail': 'feature_hidden'})
            : FakeResponse(200, json: trainingMine);
      case ('POST', '/training/attempts'):
        trainingAttempts.add((r.json! as Map).cast<String, dynamic>());
        return const FakeResponse(
          200,
          json: {
            'id': 'at-1',
            'score_pct': 100,
            'passed': true,
            'review': <int>[],
            'attempts': 1,
            'max_attempts': 3,
            'created': true,
          },
        );
      case ('GET', '/survey'):
        final sv = survey;
        return sv == null
            ? const FakeResponse(403, json: {'detail': 'feature_hidden'})
            : FakeResponse(200, json: sv);
      case ('GET', '/sync/changes'):
        // Data sync: nothing changed, and the period is off so no timer outlives a test.
        return const FakeResponse(
          200,
          json: {
            'cursor': '0.0',
            'items': <Object>[],
            'rule': {
              'surface': 'survey_app',
              'mode': 'poll',
              'every_s': 20,
              'on': false,
              'pulse': true,
              'resurvey_days': 30,
            },
            'reset': false,
          },
        );
      case ('POST', '/survey/captures'):
        final rows = ((r.json! as Map)['captures'] as List)
            .cast<Map<String, dynamic>>();
        final mine = survey!['mine'] as List;
        for (final c in rows) {
          mine.add({
            ...c,
            'id': 'cap-${mine.length}',
            'agent_name': null,
            'received_at': c['captured_at'],
            'status': 'ok',
            'weak_decision': null,
            'point_id': null,
            'point_number': mine.length + 1,
          });
        }
        return FakeResponse(
          200,
          json: {
            'results': [
              for (final c in rows)
                {
                  'client_id': c['client_id'],
                  'result': 'received',
                  'lat': c['lat'],
                  'lon': c['lon'],
                },
            ],
          },
        );
      case ('GET', '/roster'):
        final ro = roster;
        return ro == null
            ? const FakeResponse(403, json: {'detail': 'feature_hidden'})
            : FakeResponse(200, json: ro);
      case ('GET', '/attendance/crew'):
        return FakeResponse(200, json: {'duty': roster?['crew']});
      case ('POST', '/attendance/checkin'):
        final d = (roster!['duties'] as List).first as Map<String, dynamic>;
        (d['slot'] as Map)['attendance'] = {'state': 'present'};
        return const FakeResponse(200, json: {'state': 'present'});
      case ('POST', '/roster/swaps/x-1/accept'):
        final x = (roster!['incoming'] as List).removeAt(0) as Map;
        x['status'] = 'accepted';
        (roster!['mine'] as List).add(x);
        return FakeResponse(200, json: x);
      case ('GET', '/repositions'):
        return FakeResponse(
          200,
          json: {'items': repositions, 'ack_minutes': 2},
        );
      case ('GET', '/prevention/visits'):
        return FakeResponse(
          200,
          json: [
            for (final v in visits)
              if (v['status'] == 'scheduled' || v['status'] == 'inspected') v,
          ],
        );
    }
    final rp = RegExp(r'^/repositions/([^/]+)/(seen|departed|arrived)$')
        .firstMatch(sub);
    if (rp != null && r.method == 'POST') {
      final o = repositions.firstWhere((x) => x['id'] == rp.group(1));
      final at = (r.json! as Map)['at'];
      final step = rp.group(2)!;
      o['seen_at'] ??= at;
      if (step != 'seen') o['departed_at'] ??= at;
      if (step == 'arrived') o['arrived_at'] ??= at;
      o['state'] = step;
      return FakeResponse(200, json: o);
    }
    final pv = RegExp(r'^/prevention/visits/([^/]+)(?:/(.+))?$')
        .firstMatch(sub);
    if (pv != null) return _visit(r, pv.group(1)!, pv.group(2));
    final m = RegExp(r'^/missions/([^/]+)/(.+)$').firstMatch(sub);
    if (m != null && r.method == 'GET' && m.group(2) == 'sheet') {
      return FakeResponse(200, bytes: utf8.encode('%PDF-1.7 mission'));
    }
    if (m != null && r.method == 'GET' && m.group(2) == 'hospitals') {
      return const FakeResponse(200, json: hospitals);
    }
    if (m != null && r.method == 'GET' && m.group(2) == 'life') {
      final l = life;
      return l == null
          ? const FakeResponse(404, json: {'detail': 'not_found'})
          : FakeResponse(200, json: l);
    }
    if (m != null && m.group(2)!.startsWith('unit-log')) {
      return _unitLog(r, m.group(2)!);
    }
    if (m != null && m.group(2)!.startsWith('buildings')) {
      return _buildings(r, m.group(2)!);
    }
    if (m != null && (m.group(2) == 'par' || m.group(2)!.startsWith('par/'))) {
      return _par(r, m.group(2)!);
    }
    if (m != null && m.group(2)!.startsWith('field-map')) {
      if (r.method == 'POST') {
        final body = r.json! as Map<String, dynamic>;
        // The phone's offline queue: a drawing sent twice is stored once.
        if (!fieldDrawings.any((d) => d['client_uid'] == body['client_uid'])) {
          fieldDrawings.add(body);
        }
        return FakeResponse(201, json: {'id': 'fd-${fieldDrawings.length}'});
      }
      return FakeResponse(200, json: fieldMap);
    }
    if (m != null && m.group(2)!.startsWith('address-warnings')) {
      switch ((r.method, m.group(2))) {
        case ('POST', 'address-warnings/ack'):
          for (final w in addressWarnings) {
            w['team_ack_at'] = '2026-10-26T09:12:00Z';
          }
        case ('POST', 'address-warnings/propose'):
          proposals.add(r.json! as Map<String, dynamic>);
          return const FakeResponse(201, json: {'status': 'pending'});
      }
      return FakeResponse(
        200,
        json: {
          'incident_id': 'i-1',
          'incident_kind': 'fire',
          'location': null,
          'items': addressWarnings,
          'unread': addressWarnings
              .where((w) => w['team_ack_at'] == null)
              .length,
        },
      );
    }
    if (m != null && r.method == 'POST') {
      final i = missions.indexWhere((x) => x['id'] == m.group(1));
      if (i < 0) return const FakeResponse(404, json: {'detail': 'not_found'});
      if (m.group(2) == 'positions') {
        final points = [
          for (final p in (r.json! as Map)['points'] as List)
            p as Map<String, dynamic>,
        ];
        positions.putIfAbsent(m.group(1)!, () => []).addAll(points);
        return FakeResponse(200, json: {'accepted': points.length});
      }
      if (m.group(2) == 'stage-voice') {
        return const FakeResponse(
          200,
          json: {
            'voice_id': 'v-2',
            'transcript': 'امم الدخان كثيف كثيف',
            'text': 'الدخان كثيف.',
            'tidied_by': 'model',
            'stage': 'en_route',
            'language': 'ar',
            'duration_s': 3.0,
          },
        );
      }
      if (m.group(2) == 'voice') {
        return const FakeResponse(
          200,
          json: {
            'voice_id': 'v-1',
            'text': 'تم اخماد الحريق',
            'language': 'ar',
            'model': 'whisper-test',
            'duration_s': 4.2,
          },
        );
      }
      final clientId =
          r.uri.queryParameters['client_id'] ??
          (r.json as Map?)?['client_id'] as String?;
      if (clientId != null && !applied.add(clientId)) {
        return FakeResponse(200, json: missions[i]);
      }
      final x = Map<String, dynamic>.of(missions[i]);
      final now = '2026-10-26T09:3${writes.length % 10}:00Z';
      if (m.group(2) == 'attachments') {
        x['attachments'] = [
          ...x['attachments'] as List,
          {
            'id': 'a-${writes.length}',
            'kind': r.uri.queryParameters['kind'],
            'body': null,
            'duration_s': double.tryParse(
              r.uri.queryParameters['duration_s'] ?? '',
            ),
            'created_at': now,
          },
        ];
        missions[i] = x;
        return FakeResponse(200, json: x);
      }
      final body = r.json! as Map<String, dynamic>;
      switch (m.group(2)) {
        case 'nature':
          x['crew_nature'] = body['nature'];
        case 'skip':
          x['skipped'] = {
            ...x['skipped'] as Map? ?? const {},
            body['step'] as String: body['reason'],
          };
        case 'no-intervention':
          x['no_intervention_reason'] = body['reason'];
          x['status'] = x['status'] == 'on_scene' ? 'released' : 'cancelled';
        case 'toll':
          x['toll'] = {
            'kind': 'toll',
            'category': 'fire',
            'severity': null,
            'answers': {'damage': body['damage']},
            'note': body['description'],
            'created_at': now,
          };
        case 'call-card':
          // OS2: the server raises the band to critical when the scene says bleeding (as in the API).
          final card = Map<String, dynamic>.from(x['call_card'] as Map);
          final field = Map<String, dynamic>.from(body['answers'] as Map);
          card['field_answers'] = field;
          card['field_outcome'] = {
            ...card['outcome'] as Map,
            'band': field['bleeding'] == 'yes'
                ? 'critical'
                : (card['outcome'] as Map)['band'],
          };
          card['field_at'] = now;
          x['call_card'] = card;
        case 'report':
          x['intervention_report'] = {
            'kind': 'report',
            'category': 'fire',
            'severity': null,
            'note': body['text'],
            'created_at': now,
          };
        case 'ack':
          x['acknowledged_at'] = '2026-10-26T09:00:10Z';
        case 'status':
          x['status'] = body['status'];
          x['${body['status']}_at'] = now;
        case 'milestone':
          final step = body['step'] as String;
          x['${step}_at'] ??= now;
          if ((step == 'available' || step == 'back_at_unit') &&
              x['status'] == 'on_scene') {
            x['status'] = 'released';
            x['released_at'] = now;
          }
        case 'record':
          x['crew_count'] = body['crew_count'];
          x['consumables'] = body['consumables'];
          if (body['damages'] != null) x['damages'] = body['damages'];
        case 'situation':
          if (x['status'] != 'on_scene') {
            return const FakeResponse(409, json: {'detail': 'not_on_scene'});
          }
          x['field_report'] = {
            'kind': x['field_report'] == null ? 'first' : 'update',
            'category': body['category'],
            'severity': body['severity'],
            'backup_needed': body['backup_needed'],
            'backup_kinds': body['backup_kinds'],
            'crew_danger': body['crew_danger'],
            'created_at': now,
          };
        case 'casualties':
          final c = Map<String, dynamic>.of(
            x['casualties'] as Map<String, dynamic>,
          );
          for (final k in CasualtyCounter.values) {
            c[k.wire] = (c[k.wire] as int) + (body[k.wire] as int? ?? 0);
          }
          x['casualties'] = c;
        case 'transports':
          final ref = body['hospital_ref'] as String?;
          x['transports'] = [
            ...x['transports'] as List,
            {
              'id': 't-${(x['transports'] as List).length + 1}',
              'triage': body['triage'],
              'age_band': body['age_band'],
              'sex': body['sex'],
              'hospital': ref == null
                  ? body['hospital']
                  : hospitals.firstWhere((h) => h['id'] == ref)['name'],
              'hospital_ref': ref,
              'created_at': now,
            },
          ];
        case 'alerts':
          x['alerts'] = [
            ...x['alerts'] as List,
            {
              'id': 'al-${writes.length}',
              'kind': body['kind'],
              'items': body['items'],
              'created_at': now,
              'seen_at': null,
              'seen_by_name': null,
            },
          ];
        case 'notes':
          x['attachments'] = [
            ...x['attachments'] as List,
            {
              'id': 'a-${writes.length}',
              'kind': 'text',
              'body': body['body'],
              'created_at': now,
            },
          ];
        case 'stage-message':
          x['attachments'] = [
            ...x['attachments'] as List,
            {
              'id': 'a-${writes.length}',
              'kind': 'text',
              'body': body['text'],
              'created_at': now,
              'stage': 'en_route',
              'spoken': body['voice_id'] != null,
            },
          ];
        case 'detailed-report':
          x['detailed_report'] = {
            'kind': 'detailed',
            'category': 'fire',
            'severity': null,
            'template_id': body['template_id'],
            'template_version': 1,
            'answers': body['answers'],
            'note': body['note'],
            'created_at': now,
          };
      }
      missions[i] = x;
      return FakeResponse(200, json: x);
    }
    return const FakeResponse(404);
  }
}

Map<String, dynamic> _fieldTokens(String access, String refresh) => {
  'access_token': access,
  'expires_at': '2099-01-01T00:00:00Z',
  'refresh_token': refresh,
  'device_id': 'dev-f',
  'name': 'Mounir Haj',
  'function': 'leader',
  'gouvernorat_code': 11,
  'charter_accepted': false,
};

extension on FakeCrewServer {
  FakeResponse _buildings(SeenRequest r, String path) {
    final body = (r.json as Map<String, dynamic>?) ?? const {};
    if (path == 'buildings/read') {
      if (buildingsAxis == null) {
        return const FakeResponse(409, json: {'detail': 'not_in_axis'});
      }
      return const FakeResponse(
        200,
        json: {
          'seen': ['water_line'],
          'reader': 'rules',
          'suggested': 'yellow',
        },
      );
    }
    if (r.method == 'POST') {
      if (buildingsAxis == null) {
        return const FakeResponse(409, json: {'detail': 'not_in_axis'});
      }
      buildingCards.add(body);
      return FakeResponse(
        200,
        json: {
          'client_id': body['client_id'],
          'building': buildingCards.length,
          'suggested': body['colour'],
          'because': <String>[],
          'colour': body['colour'],
          'reassessed': false,
        },
      );
    }
    return FakeResponse(
      200,
      json: {
        'axis': buildingsAxis,
        'grid': buildingsAxis == null
            ? null
            : {
                'kind': 'flood',
                'criteria': [
                  {
                    'key': 'scour',
                    'ar': 'تجويف تحت الأساس',
                    'fr': 'Affouillement',
                    'en': 'Scour under the foundation',
                    'tone': 'red',
                  },
                  {
                    'key': 'water_line',
                    'ar': 'ماء في الطابق الأرضي',
                    'fr': 'Eau au rez-de-chaussée',
                    'en': 'Water on the ground floor',
                    'tone': 'yellow',
                  },
                  {
                    'key': 'inside_unseen',
                    'ar': 'الداخل لم يُفحص',
                    'fr': 'Intérieur non inspecté',
                    'en': 'Inside not inspected',
                    'tone': 'info',
                  },
                ],
                'gps_max_accuracy_m': 30,
                'same_building_m': 12,
                'people_per_dwelling': 4.1,
                'max_photos': 4,
                'sim': true,
              },
        'mine': [
          for (final (i, c) in buildingCards.indexed)
            {
              'client_id': c['client_id'],
              'building': i + 1,
              'address': c['address'],
              'use': c['use'],
              'colour': c['colour'],
              'suggested': c['colour'],
              'device_at': c['device_at'],
              'lat': c['lat'],
              'lon': c['lon'],
            },
        ],
        'nearby': <Map<String, dynamic>>[],
        'sectors': ['Hay Ennour'],
      },
    );
  }

  FakeResponse _securing(SeenRequest r, String path) {
    final x = securing;
    if (path.isEmpty) return FakeResponse(200, json: [?x]);
    if (x == null || !path.startsWith('/${x['id']}')) {
      return const FakeResponse(404, json: {'detail': 'securing_not_found'});
    }
    final rest = path.substring('/${x['id']}'.length);
    if (r.method == 'GET' && rest.startsWith('/documents/')) {
      return const FakeResponse(200, json: {'url': 'https://files.test/doc'});
    }
    if (r.method != 'GET') {
      final body = r.json;
      securingCalls.add((rest, body));
      final at = '2026-10-26T10:30:00Z';
      switch (rest) {
        case '/cases':
          for (final c in (body! as List).cast<Map<String, dynamic>>()) {
            (x['case_list'] as List).add({
              ...c,
              'id': 'c-${(x['case_list'] as List).length}',
              'post': c['post'] ?? '',
              'note': c['note'],
              'incident_id': null,
              'author_name': 'Sami',
            });
          }
        case '/log':
          final b = body! as Map<String, dynamic>;
          for (final res
              in (x['resource_list'] as List).cast<Map<String, dynamic>>()) {
            if (res['id'] != b['resource_id']) continue;
            if (b['kind'] == 'arrival') res['arrived_at'] = at;
            if (b['kind'] == 'away') res['away'] = true;
            if (b['kind'] == 'back') res['away'] = false;
          }
          if (b['kind'] == 'attendance') x['attendance'] = b['figure'];
          (x['log'] as List).add({
            'id': 'g-${(x['log'] as List).length}',
            'at': b['at'],
            'kind': b['kind'],
            'text': b['text'],
            'resource_id': b['resource_id'],
            'figure': b['figure'],
            'source': 'commander',
            'author_name': 'Sami',
          });
        case '/report':
          x['report'] = {
            ...(x['report'] as Map<String, dynamic>? ?? _emptyReport),
            ...(body! as Map<String, dynamic>),
          };
        case '/report/sign':
          x['report'] = {
            ...(x['report'] as Map<String, dynamic>),
            'state': 'signed',
            'signed_at': at,
            'signed_by_name': 'Sami',
            'digest': 'cd' * 32,
          };
          x['report_state'] = 'signed';
      }
    }
    return FakeResponse(200, json: x);
  }

  static const _emptyReport = <String, dynamic>{
    'state': 'draft',
    'narrative': '',
    'difficulties': '',
    'recommendations': '',
    'attendance': null,
    'photos': 0,
    'signed_at': null,
    'signed_by_name': null,
    'digest': null,
    'returned_note': null,
    'reviewed_at': null,
    'reviewed_by_name': null,
  };

  FakeResponse _unitLog(SeenRequest r, String path) {
    final sheet = unitLog;
    if (sheet == null) {
      return const FakeResponse(404, json: {'detail': 'unit_log_not_found'});
    }
    if (path == 'unit-log/print') {
      return FakeResponse(200, bytes: utf8.encode('%PDF-1.7 unit log'));
    }
    if (r.method == 'POST') {
      final body = r.json! as Map<String, dynamic>;
      unitLogCalls.add((path.substring(9), body));
      if (path == 'unit-log/lines') {
        final confirmed = sheet['state'] == 'confirmed';
        (sheet[confirmed ? 'addenda' : 'lines'] as List).add({
          'key': 'leader-${unitLogCalls.length}',
          'at': body['at'],
          'source': 'leader',
          'text': body['text'] ?? 'Line ${body['kind']}',
          'kind': body['kind'],
          'corrects': body['corrects'],
          'about': body['about'],
          'author': 'Sami',
          'after_confirm': confirmed,
        });
      } else {
        sheet
          ..['state'] = 'confirmed'
          ..['can_confirm'] = false
          ..['confirmation'] = {
            'at': '2026-10-26T11:00:00Z',
            'by_name': 'Sami',
            'digest': 'ab' * 32,
            'signature': body['signature'],
          };
      }
    }
    return FakeResponse(200, json: sheet);
  }

  FakeResponse _par(SeenRequest r, String path) {
    final body = (r.json as Map<String, dynamic>?) ?? const {};
    if (r.method == 'POST') parCalls.add((path.substring(4), body));
    final team = parTeam;
    switch (path) {
      case 'par/enter':
        parTeam = {
          'id': 't-1',
          'zone': body['zone'],
          'status': 'ok',
          'interval_s': 600,
          'remaining_s': 600,
          'last_confirmed_at': '2026-10-26T09:00:00Z',
          'next_at': null,
          'pause_reason': null,
          'out_at': null,
          'members': [
            {'key': 'm0', 'name': 'Sami', 'role': 'Team leader'},
            {'key': 'm1', 'name': 'Ali', 'role': ''},
            {'key': 'm2', 'name': 'Mounir', 'role': ''},
          ],
        };
      case 'par/away':
        for (final x in team!['members'] as List) {
          if ((x as Map)['key'] == body['member']) x['away_why'] = body['why'];
        }
      case 'par/back':
        for (final x in team!['members'] as List) {
          if ((x as Map)['key'] == body['member']) x['away_why'] = null;
        }
      case 'par/missing':
        parMissing.add({
          'resource': body['resource'],
          'carrier': 'Ali',
          'recovered_at': null,
        });
        team!['status'] = 'missing';
      case 'par/exit':
        team!['out_at'] = '2026-10-26T09:30:00Z';
        team['status'] = 'out';
    }
    return FakeResponse(
      200,
      json: {
        'enabled': true,
        'team': parTeam,
        'missing': parMissing,
        'last_sitrep': null,
        'closed': false,
        'resources': ['Radio', 'Breathing apparatus'],
        'now': '2026-10-26T09:00:00Z',
      },
    );
  }

  FakeResponse _visit(SeenRequest r, String id, String? action) {
    final i = visits.indexWhere((v) => v['id'] == id);
    if (i < 0) return const FakeResponse(404, json: {'detail': 'not_found'});
    final v = Map<String, dynamic>.of(visits[i]);
    if (action == null) return FakeResponse(200, json: v);
    if (v['taken_by_other'] == true) {
      return const FakeResponse(409, json: {'detail': 'visit_taken'});
    }
    switch (action) {
      case 'claim':
        v['mine'] = true;
        v['inspector_name'] = inspectorName;
      case 'photos':
        final q = r.uri.queryParameters;
        final photos = [...v['photos'] as List];
        if (!photos.any((x) => (x as Map)['id'] == q['client_id'])) {
          photos.add({
            'id': q['client_id'],
            'item_key': q['item_key'],
            'content_type': r.header('content-type'),
            'bytes': r.body?.length ?? 0,
          });
        }
        v['photos'] = photos;
      case 'inspection':
        final body = r.json! as Map<String, dynamic>;
        final items = [
          for (final x in body['items'] as List) x as Map<String, dynamic>,
        ];
        final bad = items.where((x) => x['result'] == 'nonconform').length;
        final good = items.where((x) => x['result'] == 'conform').length;
        v['status'] = 'inspected';
        v['inspected_on'] = body['inspected_on'];
        v['attendees'] = body['attendees'];
        v['comparison'] = {
          'items': items,
          'conform': good,
          'nonconform': bad,
          'not_checked': (v['checklist'] as List).length - good - bad,
          'suggested': bad > 0 ? 'approved_with_reservations' : 'approved',
        };
        v['signatures'] = {
          'representative_name': body['representative_name'],
          'representative_role': body['representative_role'],
        };
      case 'decision':
        if (v['status'] != 'inspected') {
          return const FakeResponse(
            409,
            json: {'detail': 'invalid_transition'},
          );
        }
        final body = r.json! as Map<String, dynamic>;
        v['status'] = 'decided';
        v['decision'] = body['decision'];
        v['checklist'] = <Object>[];
        v['reservations'] = [
          for (final x in body['reservations'] as List)
            {...x as Map<String, dynamic>, 'state': 'open'},
        ];
        if (body['decision'] != 'refused') {
          v['certificate'] = {'code': 'EHP-61-0001'};
        }
    }
    visits[i] = v;
    return FakeResponse(200, json: v);
  }
}

/// A visit the Office scheduled, with a small grid built from the declaration.
Map<String, dynamic> fakeVisit({
  String id = 'vis-1',
  String status = 'scheduled',
  bool mine = false,
  bool takenByOther = false,
}) => {
  'id': id,
  'org_id': 'org-1',
  'origin': 'office',
  'status': status,
  'org_name': 'Hôtel Les Palmiers',
  'org_kind': 'tourism',
  'org_status': 'active',
  'org_address': 'Route de la plage, Sfax',
  'org_location': {'lat': 34.74, 'lon': 10.76},
  'gouvernorat_code': 61,
  'scheduled_on': '2026-10-27',
  'inspector_name': 'Cdt Ben Salah',
  'mine': mine,
  'taken_by_other': takenByOther,
  'inspector_on_phone': mine || takenByOther,
  'comparison': null,
  'decision': null,
  'certificate': null,
  'reservations': <Object>[],
  'photos': <Object>[],
  'signatures': null,
  'has_report': false,
  'created_at': '2026-10-20T08:00:00Z',
  'checklist': [
    {'key': 'building.capacity', 'section': 'building', 'declared': 120},
    {'key': 'equipment.extinguisher', 'section': 'equipment', 'declared': 8},
    {'key': 'evacuation.points', 'section': 'evacuation', 'declared': 1},
    {
      'key': 'safety_team.representative',
      'section': 'safety_team',
      'declared': 'Sami Trabelsi',
    },
    {'key': 'site.exits', 'section': 'site', 'declared': null},
    {'key': 'site.alarm', 'section': 'site', 'declared': null},
  ],
};

/// A signature pad that answers at once with a tiny PNG.
Future<String> fakeSignature(List<List<Offset>> strokes, Size size) async =>
    base64.encode([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0, 0]);

/// A camera and a microphone that answer at once.
class FakeCapture implements StaffCapture {
  @override
  Future<CapturedMedia?> photo() async => CapturedMedia(
    bytes: Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3]),
    contentType: 'image/jpeg',
  );

  @override
  Future<CapturedMedia?> voice(BuildContext context) async => CapturedMedia(
    bytes: Uint8List.fromList([0, 0, 0, 0x20, 0x66, 0x74, 0x79, 0x70]),
    contentType: 'audio/mp4',
    durationS: 7.5,
  );
}

/// A clock the tests move by hand (the five-minute lock).
class TestClock {
  DateTime now = DateTime.utc(2026, 10, 26, 9);
  DateTime call() => now;
}

/// Pumps the staff app over [server], with [store] as the phone's keystore.
Future<void> pumpStaffApp(
  WidgetTester tester,
  FakeCrewServer server, {
  MemorySecureStore? store,
  TestClock? clock,
  String locale = 'en',
  List<Uri>? launched,
  LocationService? location,
  MemoryBlobStore? blobs,
  MemoryBlobStore? missionBlobs,
  MemoryBlobStore? inspectBlobs,
  MemoryBlobStore? trainingBlobs,
  SignatureEncoder? signature,
  StaffPush? push,
  String smsNumber = '',
  LivePublisher? publisher,
  Directory? sheetDir,
  List<String>? opened,
  bool partner = false,
}) async {
  // A tall phone: the forms fit without scrolling.
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({'settings.locale': locale});
  final prefs = await SharedPreferences.getInstance();
  // The scope is disposed with the tree, and the mission polling with it.
  await tester.pumpWidget(
    ProviderScope(
      key: UniqueKey(),
      overrides: [
        sharedPreferencesProvider.overrideWithValue(prefs),
        secureStoreProvider.overrideWithValue(store ?? MemorySecureStore()),
        staffDioProvider.overrideWithValue(server.dio()),
        locationServiceProvider.overrideWithValue(
          location ?? FakeLocationService(),
        ),
        staffLauncherProvider.overrideWithValue((uri) async {
          launched?.add(uri);
          return true;
        }),
        staffCaptureProvider.overrideWithValue(FakeCapture()),
        if (sheetDir != null)
          missionSheetDirProvider.overrideWithValue(() async => sheetDir),
        fileOpenerProvider.overrideWithValue((path, mime) async {
          opened?.add(path);
          return true;
        }),
        blobStoreProvider.overrideWithValue(blobs ?? MemoryBlobStore()),
        missionBlobStoreProvider.overrideWithValue(
          missionBlobs ?? MemoryBlobStore(),
        ),
        // FS1: the survey captures that wait on the phone.
        surveyBlobStoreProvider.overrideWithValue(MemoryBlobStore()),
        // OS21: the commander's lines and cases that wait for the network.
        securingBlobStoreProvider.overrideWithValue(MemoryBlobStore()),
        // OS16: the training library kept on the phone.
        trainingBlobStoreProvider.overrideWithValue(
          trainingBlobs ?? MemoryBlobStore(),
        ),
        // Phase I3: the inspector's sealed box.
        inspectBlobStoreProvider.overrideWithValue(
          inspectBlobs ?? MemoryBlobStore(),
        ),
        staffPushProvider.overrideWithValue(push ?? const NoStaffPush()),
        if (smsNumber.isNotEmpty)
          staffConfigProvider.overrideWithValue(
            StaffConfig(
              apiBaseUrl: StaffConfig.fromEnvironment().apiBaseUrl,
              issuer: StaffConfig.fromEnvironment().issuer,
              clientId: StaffConfig.fromEnvironment().clientId,
              smsNumber: smsNumber,
            ),
          ),
        connectivityProvider.overrideWithValue(FakeConnectivity()),
        signatureEncoderProvider.overrideWithValue(signature ?? fakeSignature),
        // As in main_staff.dart: the live session streams a mission.
        liveStreamApiProvider.overrideWith(
          (ref) => CrewLiveStreamApi(ref.read(staffApiProvider)),
        ),
        whipDioProvider.overrideWithValue(server.dio()),
        livePublisherFactoryProvider.overrideWithValue(
          () => publisher ?? FakeLivePublisher(),
        ),
      ],
      child: StaffApp(clock: (clock ?? TestClock()).call, partner: partner),
    ),
  );
  await tester.pumpAndSettle();
}

/// A signed-in phone with a PIN (123456) and its device id, as left by a previous launch.
Future<MemorySecureStore> signedInStore({DateTime? expires}) async {
  final store = MemorySecureStore();
  await store.write(
    'staff_tokens_v1',
    '{"a":"at-1","r":"rt-1","e":"${(expires ?? DateTime.utc(2099)).toIso8601String()}"}',
  );
  await store.write('staff_device_v1', 'dev-1');
  return store;
}

/// Scrolls the mission screen until the widget of [key] is on screen (the round button pushed
/// the cards below the fold).
Future<void> reveal(WidgetTester tester, String key) async {
  await tester.ensureVisible(find.byKey(Key(key), skipOffstage: false));
  await tester.pump();
}

/// Phase F: records a step by holding the round button past the room's hold time.
Future<void> holdStep(WidgetTester tester, String step) async {
  final button = find.byKey(Key('step-$step'));
  await reveal(tester, 'step-$step');
  final g = await tester.startGesture(tester.getCenter(button));
  // The first frame starts the ring; the next ones fill it.
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 700));
  await tester.pump(const Duration(milliseconds: 100));
  await g.up();
  await tester.pumpAndSettle();
}

Future<void> enterPin(WidgetTester tester, String pin) async {
  await tester.enterText(find.byKey(const Key('staff-pin')), pin);
  await tester.pumpAndSettle();
}

/// OS4: a roster as the atlas shows it: a duty to confirm, one ahead, a swap asked, an open shift.
/// FS1 [SIM]: a survey layer of water points assigned to the agent, with one capture already sent.
Map<String, dynamic> demoSurvey() => {
  'layers': [
    {
      'id': 'L-1',
      'name': '[SIM] النقاط الزرقاء',
      'one': 'نقطة زرقاء',
      'colour': '#1565C0',
      'icon': 'water',
      'accuracy_m': 30,
      'campaign': 'صيف 2026',
      'fields': [
        {'key': 'name', 'label': 'الاسم', 'type': 'text'},
        {
          'key': 'state',
          'label': 'الحالة',
          'type': 'list',
          'options': ['صالحة', 'معطبة'],
        },
        {'key': 'flow', 'label': 'التدفق', 'type': 'stars', 'max': 5},
      ],
      'via': ['المركز'],
    },
  ],
  'mine': [
    {
      'id': 'cap-0',
      'client_id': 'c-0',
      'layer_id': 'L-1',
      'agent_name': null,
      'lat': 36.80021,
      'lon': 10.18034,
      'accuracy_m': 6,
      'captured_at': '2026-11-16T08:10:00Z',
      'received_at': '2026-11-16T08:10:04Z',
      'values': {'name': 'حنفية السوق', 'state': 'صالحة'},
      'status': 'ok',
      'weak_decision': null,
      'point_id': 'p-1',
      'point_number': 12,
    },
  ],
};

Map<String, dynamic> demoRoster() {
  final now = DateTime.now().toUtc();
  String at(Duration d) => now.add(d).toIso8601String();
  Map<String, dynamic> a(String id, String name) => {'id': id, 'name': name};
  Map<String, dynamic> duty(
    String id,
    Duration from,
    List<Map<String, dynamic>> slots,
  ) => {
    'item_id': id,
    'title': 'مناوبة الإسعاف',
    'starts_at': at(from),
    'ends_at': at(from + const Duration(hours: 12)),
    'unit_name': 'مركز باردو',
    'slots': slots,
  };
  final me = a('a-1', 'علي بن سالم');
  final crew = [
    {
      'id': 's-1',
      'post': 'leader',
      'agent': me,
      'resource_label': 'إسعاف 12',
      'attendance': {'state': 'pending'},
    },
    {
      'id': 's-3',
      'post': 'driver',
      'agent': a('a-3', 'سامي الطرابلسي'),
      'resource_label': 'إسعاف 12',
      'attendance': {'state': 'present'},
    },
    {
      'id': 's-4',
      'post': 'medic',
      'agent': a('a-4', 'هالة الكافي'),
      'resource_label': 'إسعاف 12',
      'attendance': {'state': 'late'},
    },
  ];
  return {
    'agent': me,
    'rules': {'checkin_method': 'code_or_place'},
    'duties': [
      {
        'slot': crew.first,
        'duty': duty('i-1', const Duration(minutes: -10), crew),
        'can_ask': false,
        'ask_reasons': ['duty_started'],
        'checkin_open': true,
      },
      {
        'slot': {
          'id': 's-2',
          'post': 'leader',
          'agent': me,
          'resource_label': 'إسعاف 12',
          'attendance': {'state': 'upcoming'},
        },
        'duty': duty('i-2', const Duration(days: 3), const []),
        'can_ask': true,
        'ask_reasons': <String>[],
        'checkin_open': false,
      },
    ],
    'mine': <Map<String, dynamic>>[],
    'incoming': [
      {
        'id': 'x-1',
        'kind': 'swap',
        'status': 'asked',
        'post': 'medic',
        'starts_at': at(const Duration(days: 5)),
        'ends_at': at(const Duration(days: 5, hours: 12)),
        'from_agent': a('a-5', 'منير العياري'),
        'to_agent': me,
        'unit_name': 'مركز باردو',
        'reason': 'موعد طبي',
      },
    ],
    'open_shifts': [
      {
        'request': {
          'id': 'o-1',
          'kind': 'open',
          'status': 'open',
          'post': 'driver',
          'starts_at': at(const Duration(days: 2)),
          'ends_at': at(const Duration(days: 2, hours: 12)),
          'unit_name': 'مركز باردو',
          'resource_label': 'إطفاء 7',
        },
        'eligible': true,
        'reasons': <String>[],
        'signed': false,
      },
    ],
    'candidates': [
      {
        'agent': a('a-3', 'سامي الطرابلسي'),
        'eligible': true,
        'reasons': <String>[],
      },
      {
        'agent': a('a-4', 'هالة الكافي'),
        'eligible': false,
        'reasons': ['rest_too_short'],
      },
    ],
    'crew': duty('i-1', const Duration(minutes: -10), crew),
  };
}

/// OS21: a running securing commanded by the leader, with one post and one shared document.
Map<String, dynamic> demoSecuring() => {
  'id': 's-1',
  'ref': 'SEC-23-2026-0001',
  'type_key': 'presence',
  'family': 'presence',
  'base': 'presence',
  'label': 'Preventive presence (major event)',
  'color': '#1D4ED8',
  'icon': 'shield',
  'level': 'major',
  'title': 'Tabarka jazz festival',
  'gouvernorat_code': 23,
  'extra_gouvernorats': <int>[],
  'place_name': 'Tabarka amphitheatre',
  'lat': 36.95,
  'lon': 8.75,
  'org': null,
  'source': 'room',
  'starts_at': '2026-10-26T08:00:00Z',
  'ends_at': '2026-10-26T23:00:00Z',
  'attendance': null,
  'commander_name': 'Sami',
  'status': 'running',
  'resources': 1,
  'cases': 0,
  'report_state': null,
  'closed_at': null,
  'closure_digest': null,
  'description': 'Main stage and two gates.',
  'fields': <String, dynamic>{},
  'level_reasons': ['attendance'],
  'level_note': null,
  'level_by_name': 'Room',
  'level_at': '2026-10-25T08:00:00Z',
  'case_threshold': 10,
  'commander_subject': 'sub-sami',
  'resource_list': [
    {
      'id': 'r-1',
      'kind': 'vehicle',
      'ref_id': 'v-1',
      'label': 'ASM-3',
      'post': 'Gate A',
      'starts_at': '2026-10-26T08:00:00Z',
      'ends_at': '2026-10-26T23:00:00Z',
      'arrived_at': null,
      'away': false,
      'away_count': 0,
    },
  ],
  'documents': [
    {
      'id': 'd-1',
      'name': 'Site plan.pdf',
      'content_type': 'application/pdf',
      'size': 2048,
      'digest': 'ef' * 32,
      'visibility': 'commander',
      'created_by_name': 'Room',
      'created_at': '2026-10-25T08:00:00Z',
    },
  ],
  'case_list': <Map<String, dynamic>>[],
  'log': <Map<String, dynamic>>[],
  'report': null,
  'lessons': <Map<String, dynamic>>[],
  'cancel_reason': null,
  'closed_by_name': null,
  'can': {
    'edit': false,
    'upgrade': false,
    'close': false,
    'review': false,
    'lessons': false,
  },
};

/// OS12: a released vehicle's sheet waiting for its leader.
Map<String, dynamic> demoUnitLog() => {
  'incident_id': 'i-1',
  'incident_title': 'Forest fire',
  'incident_number': 'INC-2026-0042',
  'place': 'Ain Draham',
  'axis_id': null,
  'axis_name': null,
  'unit_id': 'u-1',
  'unit': 'Ain Draham unit',
  'leader': 'Sami',
  'since': '2026-10-26T09:00:00Z',
  'until': '2026-10-26T10:30:00Z',
  'people': [
    {'name': 'Sami', 'rank': 'Captain', 'function': 'Leader'},
    {'name': 'Mounir Haj', 'rank': null, 'function': 'Driver'},
  ],
  'vehicles': [
    {
      'assignment_id': 'm-1',
      'label': 'FPT-12',
      'kind': 'fire_engine',
      'kind_label': 'Fire engine',
      'status': 'released',
      'since': '2026-10-26T09:00:00Z',
      'until': '2026-10-26T10:30:00Z',
      'distance_km': 12,
      'used': ['Water 6000 l'],
    },
  ],
  'lines': <Map<String, dynamic>>[
    {
      'key': 'vehicle:m-1:on_scene_at',
      'at': '2026-10-26T09:09:00Z',
      'source': 'vehicle',
      'text': 'On scene',
      'about': <String>[],
      'after_confirm': false,
    },
    {
      'key': 'sitrep:1',
      'at': '2026-10-26T09:30:00Z',
      'source': 'sitrep',
      'text': 'Fire spreading',
      'about': <String>[],
      'after_confirm': false,
    },
  ],
  'state': 'review',
  'confirmation': null,
  'reminded_at': null,
  'addenda': <Map<String, dynamic>>[],
  'can_add': true,
  'can_confirm': true,
};
