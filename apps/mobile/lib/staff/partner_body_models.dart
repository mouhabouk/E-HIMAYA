/// Crisis management, phase 3: a partner body's member inside the platform, and the directives
/// the crisis committee and the authorities give its body (`/api/v1/staff/body`).
library;

import '../core/ui/tokens.dart';

/// The member and its body, with what the system administrator hides of the window.
class BodyMe {
  const BodyMe({
    required this.bodyId,
    required this.bodyName,
    required this.fullName,
    this.subUnit,
    this.title,
    this.accountsManager = false,
    this.hiddenFeatures = const {},
    this.colour,
  });

  factory BodyMe.fromJson(Map<String, dynamic> j) => BodyMe(
    bodyId: j['body_id'] as String,
    bodyName: j['body_name'] as String,
    fullName: j['full_name'] as String,
    subUnit: j['sub_unit'] as String?,
    title: j['title'] as String?,
    accountsManager: j['accounts_manager'] as bool? ?? false,
    hiddenFeatures: {
      for (final k in j['hidden_features'] as List? ?? const []) k as String,
    },
    colour: j['colour'] as String?,
  );

  final String bodyId;
  final String bodyName;
  final String fullName;
  final String? subUnit;
  final String? title;

  /// Phase 3c: the member the system administrator named to keep the body's list of members.
  final bool accountsManager;
  final Set<String> hiddenFeatures;

  /// Partner app (0173): the body's own colour, one of the design tones; null keeps the royal navy.
  final String? colour;

  /// The body's tone inside the royal frame: its own colour when the room set one, the navy otherwise.
  Tone get tone => Tone.values.asNameMap()[colour] ?? Tone.navy;

  /// False when the administrator hid [key] or its page; the server refuses it anyway.
  bool shows(String key) =>
      !hiddenFeatures.contains(key) &&
      !hiddenFeatures.contains(key.split('.').first);
}

/// The statuses a body records for a directive, in their order.
const bodyStatuses = ['received', 'in_progress', 'done', 'failed'];

/// A directive the body is given: for all the bodies, or listing it (with its sub-unit).
class BodyDirective {
  const BodyDirective({
    required this.id,
    required this.axisNumber,
    required this.number,
    required this.kind,
    required this.text,
    required this.issuedAt,
    this.dueAt,
    this.issuedBy,
    this.subUnit,
    this.status = 'issued',
    this.overridden = false,
  });

  factory BodyDirective.fromJson(Map<String, dynamic> j) {
    final targets = (j['targets'] as List? ?? const [])
        .cast<Map<String, dynamic>>();
    final own = targets.isEmpty ? null : targets.first;
    return BodyDirective(
      id: j['id'] as String,
      axisNumber: j['axis_number'] as String,
      number: (j['number'] as num).toInt(),
      kind: j['kind'] as String,
      text: j['body'] as String,
      issuedAt: DateTime.parse(j['issued_at'] as String),
      dueAt: j['due_at'] == null ? null : DateTime.parse(j['due_at'] as String),
      issuedBy: j['issued_by_name'] as String?,
      subUnit: own?['sub_unit'] as String?,
      status: own?['status'] as String? ?? 'issued',
      overridden: j['overridden_by'] != null,
    );
  }

  final String id;
  final String axisNumber;
  final int number;

  /// `recommendation` or `decision`.
  final String kind;
  final String text;
  final DateTime issuedAt;
  final DateTime? dueAt;
  final String? issuedBy;
  final String? subUnit;

  /// The body's own status: issued, received, in_progress, done or failed.
  final String status;
  final bool overridden;

  /// The body can still record a step: not replaced, not finished.
  bool get open => !overridden && status != 'done' && status != 'failed';
}

/// Phase 3c: a member on the list the body's accounts manager keeps (`/body/members`).
class BodyMember {
  const BodyMember({
    required this.id,
    required this.fullName,
    required this.username,
    required this.status,
    this.phone,
    this.email,
    this.title,
    this.subUnit,
    this.reason,
    this.manager = false,
  });

  factory BodyMember.fromJson(Map<String, dynamic> j) => BodyMember(
    id: j['id'] as String,
    fullName: j['full_name'] as String,
    username: j['username'] as String,
    status: j['status'] as String,
    phone: j['phone'] as String?,
    email: j['email'] as String?,
    title: j['title'] as String?,
    subUnit: j['sub_unit'] as String?,
    reason: j['reason'] as String?,
    manager: j['manager'] as bool? ?? false,
  );

  final String id;
  final String fullName;
  final String username;

  /// pending (waiting for the system administrator), active, suspended or refused.
  final String status;
  final String? phone;
  final String? email;
  final String? title;
  final String? subUnit;
  final String? reason;
  final bool manager;

  /// The manager corrects a waiting or active member; a suspended or refused one is read-only.
  bool get editable => status == 'pending' || status == 'active';
}

/// The body's list with the cap on its accounts (waiting or active ones count).
class BodyMembers {
  const BodyMembers({required this.items, required this.used, this.cap});

  factory BodyMembers.fromJson(Map<String, dynamic> j) => BodyMembers(
    items: [
      for (final m in j['items'] as List? ?? const [])
        BodyMember.fromJson(m as Map<String, dynamic>),
    ],
    used: (j['used'] as num? ?? 0).toInt(),
    cap: (j['cap'] as num?)?.toInt(),
  );

  final List<BodyMember> items;
  final int used;
  final int? cap;

  bool get full => cap != null && used >= cap!;
}

/// The member's representation in the crisis committee (0156): its body, sub-unit and field on
/// an open crisis axis, and how the reports routed to it arrive (for information or to intervene).
class BodySeat {
  const BodySeat({
    required this.id,
    required this.axisNumber,
    required this.axisName,
    required this.bodyName,
    required this.zone,
    this.subUnit,
    this.zoneLabel,
    this.route = 'info',
    this.updates = 0,
    this.routed = 0,
    this.unreceived = 0,
  });

  factory BodySeat.fromJson(Map<String, dynamic> j) {
    final s = j['seat'] as Map<String, dynamic>;
    return BodySeat(
      id: s['id'] as String,
      axisNumber: j['axis_number'] as String,
      axisName: j['axis_name'] as String,
      bodyName: s['body_name'] as String,
      subUnit: s['sub_unit'] as String?,
      zone: s['zone'] as String,
      zoneLabel: s['zone_label'] as String?,
      route: j['route'] as String? ?? 'info',
      updates: s['updates'] as int? ?? 0,
      routed: s['routed'] as int? ?? 0,
      unreceived: s['unreceived'] as int? ?? 0,
    );
  }

  final String id;
  final String axisNumber;
  final String axisName;
  final String bodyName;
  final String? subUnit;
  final String zone;
  final String? zoneLabel;
  final String route;
  final int updates;
  final int routed;
  final int unreceived;
}

/// A report routed to the representation: the facts only (no reporter, no team position).
class BodyRouted {
  const BodyRouted({
    required this.incidentId,
    required this.category,
    required this.openedAt,
    required this.mode,
    this.delegation,
    this.injured = 0,
    this.receivedAt,
    this.lat,
    this.lon,
  });

  factory BodyRouted.fromJson(Map<String, dynamic> j) => BodyRouted(
    incidentId: j['incident_id'] as String,
    category: j['category'] as String,
    openedAt: DateTime.parse(j['opened_at'] as String),
    mode: j['mode'] as String,
    delegation: j['delegation'] as String?,
    injured: j['injured'] as int? ?? 0,
    receivedAt: j['received_at'] == null
        ? null
        : DateTime.parse(j['received_at'] as String),
    lat: (j['lat'] as num?)?.toDouble(),
    lon: (j['lon'] as num?)?.toDouble(),
  );

  final String incidentId;
  final String category;
  final DateTime openedAt;
  final String mode;
  final String? delegation;
  final int injured;
  final DateTime? receivedAt;

  /// Where the routed intervention is (the partner app's map tab); null when it has no place yet.
  final double? lat;
  final double? lon;
}

/// The means a representation counts in its update.
const bodySeatMeans = [
  'personnel',
  'vehicles',
  'aircraft',
  'boats',
  'machines',
];

/// An update of a representation: its own, or another body's shared one.
class BodySeatUpdate {
  const BodySeatUpdate({
    required this.id,
    required this.bodyName,
    required this.postedAt,
    required this.visibility,
    this.subUnit,
    this.done,
    this.needs,
    this.difficulties,
    this.tally,
    this.means = const {},
  });

  factory BodySeatUpdate.fromJson(Map<String, dynamic> j) => BodySeatUpdate(
    id: j['id'] as String,
    bodyName: j['body_name'] as String,
    subUnit: j['sub_unit'] as String?,
    postedAt: DateTime.parse(j['posted_at'] as String),
    visibility: j['visibility'] as String,
    done: j['done'] as String?,
    needs: j['needs'] as String?,
    difficulties: j['difficulties'] as String?,
    tally: j['tally'] as String?,
    means: {
      for (final e in (j['means'] as Map? ?? const {}).entries)
        e.key as String: e.value as int,
    },
  );

  final String id;
  final String bodyName;
  final String? subUnit;
  final DateTime postedAt;
  final String visibility;
  final String? done;
  final String? needs;
  final String? difficulties;
  final String? tally;
  final Map<String, int> means;
}

/// A closed crisis axis the commander opened to the body (Yamen 2026-12-04): its closing record only.
class BodyMemoryAxis {
  const BodyMemoryAxis({
    required this.axisId,
    required this.number,
    required this.name,
    required this.openedAt,
    required this.figures,
    this.closedAt,
    this.closure,
    this.hours,
    this.summary,
  });

  factory BodyMemoryAxis.fromJson(Map<String, dynamic> j) => BodyMemoryAxis(
    axisId: j['axis_id'] as String,
    number: j['number'] as String? ?? '',
    name: j['name'] as String? ?? '',
    openedAt: DateTime.parse(j['opened_at'] as String),
    closedAt: j['closed_at'] == null
        ? null
        : DateTime.parse(j['closed_at'] as String),
    closure: j['closure'] as String?,
    hours: (j['hours'] as num?)?.toDouble(),
    summary: j['summary'] as String?,
    figures: {
      for (final e
          in (j['figures'] as Map<String, dynamic>? ?? const {}).entries)
        if (e.value is num) e.key: (e.value as num).toInt(),
    },
  );

  final String axisId;
  final String number;
  final String name;
  final DateTime openedAt;
  final DateTime? closedAt;

  /// «partial» (the commander may reopen it) or «final».
  final String? closure;
  final double? hours;
  final String? summary;
  final Map<String, int> figures;

  int figure(String key) => figures[key] ?? 0;
}

/// «ء-حماية شريك» phase 2 (0172): the steps of an answer, in their order (never back).
const bodyAnswerSteps = [
  'received',
  'accepted',
  'en_route',
  'on_scene',
  'declined',
];

/// A short message of a request, either way.
class BodyRequestMessage {
  const BodyRequestMessage({
    required this.direction,
    required this.text,
    required this.at,
    this.byName,
  });

  factory BodyRequestMessage.fromJson(Map<String, dynamic> j) =>
      BodyRequestMessage(
        direction: j['direction'] as String,
        text: j['text'] as String,
        at: DateTime.parse(j['at'] as String),
        byName: j['by_name'] as String?,
      );

  final String direction;
  final String text;
  final DateTime at;
  final String? byName;
}

/// One of the room's means on the report, inside a request addressed to the body only (PTN-03).
class BodyTeam {
  const BodyTeam({
    required this.label,
    required this.status,
    this.lat,
    this.lon,
  });

  factory BodyTeam.fromJson(Map<String, dynamic> j) => BodyTeam(
    label: j['label'] as String,
    status: j['status'] as String,
    lat: (j['lat'] as num?)?.toDouble(),
    lon: (j['lon'] as num?)?.toDouble(),
  );

  final String label;
  final String status;
  final double? lat;
  final double? lon;
}

/// A request in every direction: a report the room shared with the body (`share`), or a body's
/// request (`request`) to the room or to another body; `in` when asked of the member's body.
class BodyRequest {
  const BodyRequest({
    required this.id,
    required this.kind,
    required this.direction,
    required this.fromName,
    required this.toName,
    required this.nature,
    required this.title,
    required this.at,
    required this.state,
    required this.closed,
    required this.canAnswer,
    required this.canMessage,
    this.byName,
    this.category,
    this.description,
    this.address,
    this.lat,
    this.lon,
    this.means,
    this.etaAt,
    this.reason,
    this.messages = const [],
    this.teams = const [],
    this.handoverWhat,
    this.handoverOf,
    this.handedTo,
    this.handedState,
  });

  factory BodyRequest.fromJson(Map<String, dynamic> j) => BodyRequest(
    id: j['id'] as String,
    kind: j['kind'] as String,
    direction: j['direction'] as String,
    fromName: j['from_name'] as String,
    toName: j['to_name'] as String,
    byName: j['by_name'] as String?,
    nature: j['nature'] as String,
    category: j['category'] as String?,
    title: j['title'] as String,
    description: j['description'] as String?,
    address: j['address'] as String?,
    lat: (j['lat'] as num?)?.toDouble(),
    lon: (j['lon'] as num?)?.toDouble(),
    at: DateTime.parse(j['at'] as String),
    state: j['state'] as String,
    means: j['means'] as String?,
    etaAt: j['eta_at'] == null ? null : DateTime.parse(j['eta_at'] as String),
    reason: j['reason'] as String?,
    closed: j['closed'] as bool? ?? false,
    canAnswer: j['can_answer'] as bool? ?? false,
    canMessage: j['can_message'] as bool? ?? false,
    messages: [
      for (final m in j['messages'] as List? ?? const [])
        BodyRequestMessage.fromJson(m as Map<String, dynamic>),
    ],
    teams: [
      for (final t in j['teams'] as List? ?? const [])
        BodyTeam.fromJson(t as Map<String, dynamic>),
    ],
    handoverWhat: j['handover_what'] as String?,
    handoverOf: j['handover_of'] as String?,
    handedTo: j['handed_to'] as String?,
    handedState: j['handed_state'] as String?,
  );

  final String id;
  final String kind;

  /// Hand-over (0175): what is handed over (injured, fire, scene, other) and the request handed
  /// over; on that request, to whom it went and the receiver's step.
  final String? handoverWhat;
  final String? handoverOf;
  final String? handedTo;
  final String? handedState;

  /// The member may hand this request over: its own report, open, accepted or further, not yet
  /// handed over (the server refuses otherwise).
  bool get canHandOver =>
      !closed &&
      handedTo == null &&
      direction == 'in' &&
      const {'accepted', 'en_route', 'on_scene'}.contains(state);
  final String direction;
  final String fromName;
  final String toName;
  final String? byName;
  final String nature;
  final String? category;
  final String title;
  final String? description;
  final String? address;
  final double? lat;
  final double? lon;
  final DateTime at;
  final String state;
  final String? means;
  final DateTime? etaAt;
  final String? reason;
  final bool closed;
  final bool canAnswer;
  final bool canMessage;
  final List<BodyRequestMessage> messages;
  final List<BodyTeam> teams;

  bool get incoming => direction == 'in';

  /// The steps the answer may still move to (never back; declined at any step but once).
  List<String> get nextSteps {
    final at = bodyAnswerSteps.indexOf(state);
    return [
      for (final (i, s) in bodyAnswerSteps.indexed)
        if (s == 'declined'
            ? state != 'declined'
            : s == 'received'
            ? state == 'pending'
            : i > at && state != 'declined')
          s,
    ];
  }
}

/// Another body inside the platform a request may be addressed to.
class BodyPeer {
  const BodyPeer({required this.id, required this.name});

  factory BodyPeer.fromJson(Map<String, dynamic> j) =>
      BodyPeer(id: j['id'] as String, name: j['name'] as String);

  final String id;
  final String name;
}

/// The member's key for its signed EH4 short SMS answers (`POST /body/sms-key`, body_sms.dart).
class BodySmsKey {
  const BodySmsKey(this.key, this.memberId);

  factory BodySmsKey.fromJson(Map<String, dynamic> j) =>
      BodySmsKey(j['key'] as String, j['member_id'] as String);

  final String key;
  final String memberId;
}

/// What a body hands over, in its order.
const handoverWhats = ['injured', 'fire', 'scene', 'other'];
