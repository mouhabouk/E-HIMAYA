import 'dart:typed_data';

import '../core/http/models.dart';

/// Wire models of `/api/v1/crew` (docs/api/openapi.json, phase P4a).

DateTime? _date(Object? v) => v == null ? null : DateTime.parse(v as String);

class CrewVehicle {
  const CrewVehicle({
    required this.id,
    required this.label,
    required this.kind,
    required this.unitName,
    this.status,
    this.onShift = false,
  });

  factory CrewVehicle.fromJson(Map<String, dynamic> j) => CrewVehicle(
    id: j['id'] as String,
    label: j['label'] as String,
    kind: j['kind'] as String,
    unitName: j['unit_name'] as String,
    status: j['status'] as String?,
    onShift: j['on_shift'] as bool? ?? false,
  );

  final String id;
  final String label;
  final String kind;
  final String unitName;
  final String? status;
  final bool onShift;
}

class CrewShift {
  const CrewShift({
    required this.id,
    required this.vehicle,
    required this.crewSize,
    required this.startedAt,
    this.crewNames,
    this.leaderName,
    this.crew = const [],
  });

  factory CrewShift.fromJson(Map<String, dynamic> j) => CrewShift(
    id: j['id'] as String,
    vehicle: CrewVehicle.fromJson(j['resource'] as Map<String, dynamic>),
    crewSize: j['crew_size'] as int,
    crewNames: j['crew_names'] as String?,
    startedAt: DateTime.parse(j['started_at'] as String),
    leaderName: j['leader_name'] as String?,
    crew: [
      for (final a in j['crew'] as List? ?? const [])
        CrewAgent.fromJson(a as Map<String, dynamic>),
    ],
  );

  final String id;
  final CrewVehicle vehicle;
  final int crewSize;
  final String? crewNames;
  final DateTime startedAt;

  /// Phase F: the leader and the activated agents on the shift.
  final String? leaderName;
  final List<CrewAgent> crew;
}

/// Phase F: an agent activated with a code, picked for the crew of a shift.
class CrewAgent {
  const CrewAgent({
    required this.id,
    required this.name,
    required this.function,
    this.matricule,
  });

  factory CrewAgent.fromJson(Map<String, dynamic> j) => CrewAgent(
    id: j['id'] as String,
    name: j['name'] as String,
    function: j['function'] as String? ?? 'agent',
    matricule: j['matricule'] as String?,
  );

  final String id;
  final String name;

  /// `leader`, `agent` or `driver`.
  final String function;
  final String? matricule;
}

/// Phase F: what the platform heard in a spoken toll or report, for the leader to correct.
class SpokenText {
  const SpokenText({required this.voiceId, required this.text});

  final String voiceId;
  final String text;
}

/// A spoken word of the scene: what the platform heard, and the same text tidied for the room.
class StageVoice {
  const StageVoice({
    required this.voiceId,
    required this.transcript,
    required this.text,
    required this.byModel,
    required this.stage,
  });

  factory StageVoice.fromJson(Map<String, dynamic> j) => StageVoice(
    voiceId: j['voice_id'] as String,
    transcript: j['transcript'] as String,
    text: j['text'] as String,
    byModel: j['tidied_by'] == 'model',
    stage: j['stage'] as String,
  );

  final String voiceId;
  final String transcript;
  final String text;
  final bool byModel;
  final String stage;
}

class CrewMe {
  const CrewMe({
    required this.name,
    required this.gouvernoratCode,
    required this.deviceId,
    this.shift,
    this.roles = const ['team_leader'],
    this.json = const {},
    this.activatedAgent = false,
    this.charterAccepted = true,
    this.holdMs = 1500,
    this.undoSeconds = 10,
    this.damageLists = DamageLists.defaults,
    this.hiddenFeatures = const {},
    this.announcement,
  });

  factory CrewMe.fromJson(Map<String, dynamic> j) => CrewMe(
    json: j,
    name: j['name'] as String?,
    gouvernoratCode: j['gouvernorat_code'] as int,
    deviceId: (j['device'] as Map<String, dynamic>)['id'] as String,
    shift: j['shift'] == null
        ? null
        : CrewShift.fromJson(j['shift'] as Map<String, dynamic>),
    roles: j['roles'] == null
        ? const ['team_leader']
        : [for (final r in j['roles'] as List) r as String],
    activatedAgent: j['activated_agent'] as bool? ?? false,
    charterAccepted: j['charter_accepted'] as bool? ?? true,
    holdMs: (j['field'] as Map?)?['hold_ms'] as int? ?? 1500,
    undoSeconds: (j['field'] as Map?)?['undo_seconds'] as int? ?? 10,
    damageLists: j['damage_lists'] == null
        ? DamageLists.defaults
        : DamageLists.fromJson(j['damage_lists'] as Map<String, dynamic>),
    hiddenFeatures: {
      for (final k in j['hidden_features'] as List? ?? const []) k as String,
    },
    announcement: Announcement.fromJson(j['announcement']),
  );

  final String? name;
  final int gouvernoratCode;
  final String deviceId;
  final CrewShift? shift;

  /// `team_leader` and/or `org_auditor` (phase P4c): the app opens the shift, the prevention
  /// visits, or the shift with a button to the visits.
  final List<String> roles;

  /// The server's answer, kept sealed on the phone for a start without network (phase P4d).
  final Map<String, dynamic> json;

  /// Phase F: an agent activated with a code (not an account of the identity provider), whether
  /// they accepted the charter, and how the round button behaves (settings of the room).
  final bool activatedAgent;
  final bool charterAccepted;
  final int holdMs;
  final int undoSeconds;

  /// Phase 2: the places and crops of a damage line (the room's reference lists).
  final DamageLists damageLists;

  /// Phase 5: the buttons the system administrator hid from this account (catalogue keys such
  /// as `field_missions.record`; a hidden page hides its buttons), and the administrator's message.
  final Set<String> hiddenFeatures;
  final Announcement? announcement;

  /// False when the administrator hid [key] or its page; the server refuses it anyway.
  bool shows(String key) =>
      !hiddenFeatures.contains(key) &&
      !hiddenFeatures.contains(key.split('.').first);

  bool get leader => roles.contains('team_leader');
  bool get inspector => roles.contains('org_auditor');

  /// Phase F: an agent of the crew reads the missions; only the leader's phone records them.
  bool get readOnly => !leader && roles.contains('field_agent');
}

enum MissionStatus { ordered, enRoute, onScene, released, cancelled }

MissionStatus _status(String s) => switch (s) {
  'en_route' => MissionStatus.enRoute,
  'on_scene' => MissionStatus.onScene,
  'released' => MissionStatus.released,
  'cancelled' => MissionStatus.cancelled,
  _ => MissionStatus.ordered,
};

/// The live counters of an incident (phase P4b: light and serious injuries); `transported`
/// is counted by the server from the hospital transports.
class Casualties {
  const Casualties({
    this.injuredLight = 0,
    this.injuredSerious = 0,
    this.deceased = 0,
    this.rescued = 0,
    this.trapped = 0,
    this.transported = 0,
  });

  factory Casualties.fromJson(Map<String, dynamic> j) => Casualties(
    injuredLight: j['injured_light'] as int? ?? 0,
    injuredSerious: j['injured_serious'] as int? ?? 0,
    deceased: j['deceased'] as int? ?? 0,
    rescued: j['rescued'] as int? ?? 0,
    trapped: j['trapped'] as int? ?? 0,
    transported: j['transported'] as int? ?? 0,
  );

  final int injuredLight;
  final int injuredSerious;
  final int deceased;
  final int rescued;
  final int trapped;
  final int transported;

  int get injured => injuredLight + injuredSerious;

  int of(CasualtyCounter c) => switch (c) {
    CasualtyCounter.injuredLight => injuredLight,
    CasualtyCounter.injuredSerious => injuredSerious,
    CasualtyCounter.deceased => deceased,
    CasualtyCounter.rescued => rescued,
    CasualtyCounter.trapped => trapped,
  };
}

enum CasualtyCounter {
  injuredLight('injured_light'),
  injuredSerious('injured_serious'),
  deceased('deceased'),
  rescued('rescued'),
  trapped('trapped');

  const CasualtyCounter(this.wire);

  final String wire;
}

enum Triage { green, yellow, red, black }

/// Approximate age (design §5.6); `legacy` reads the bands of phase P4a.
enum AgeBand {
  under12('under_12'),
  from12('12_17'),
  from18('18_29'),
  from30('30_44'),
  from45('45_59'),
  from60('60_plus'),
  unknown('unknown'),
  legacy('legacy');

  const AgeBand(this.wire);

  final String wire;

  static const choices = [
    under12,
    from12,
    from18,
    from30,
    from45,
    from60,
    unknown,
  ];

  static AgeBand fromWire(String v) => AgeBand.values.firstWhere(
    (a) => a.wire == v,
    orElse: () => AgeBand.legacy,
  );
}

enum Sex { female, male, unknown }

class Transport {
  const Transport({
    required this.id,
    required this.triage,
    required this.ageBand,
    required this.sex,
    required this.hospital,
    this.createdAt,
  });

  factory Transport.fromJson(Map<String, dynamic> j) => Transport(
    id: j['id'] as String,
    triage: Triage.values.byName(j['triage'] as String),
    ageBand: AgeBand.fromWire(j['age_band'] as String),
    sex: Sex.values.byName(j['sex'] as String),
    hospital: j['hospital'] as String,
    createdAt: _date(j['created_at']),
  );

  final String id;
  final Triage triage;
  final AgeBand ageBand;
  final Sex sex;
  final String hospital;
  final DateTime? createdAt;
}

/// Chips of "backup" (design §5.4), in the order shown.
const backupKinds = [
  'fire_engine',
  'ambulance',
  'extrication',
  'ladder',
  'water_tanker',
  'hazmat',
  'police',
  'heavy_equipment',
  'boat',
  'divers',
  // Report 15 (ح1): the air means of a large forest fire.
  'water_bomber',
  'helicopter',
];

/// Chips of "danger to the crew".
const dangerKinds = [
  'fire_spread',
  'collapse',
  'gas',
  'electricity',
  'violence',
  'traffic',
];

/// A situation report (first, then updates) or the detailed report of a template.
class FieldReport {
  const FieldReport({
    required this.kind,
    required this.category,
    required this.severity,
    required this.backupNeeded,
    required this.crewDanger,
    this.backupKinds = const [],
    this.templateVersion,
    this.answers = const {},
    this.note,
    this.createdAt,
  });

  factory FieldReport.fromJson(Map<String, dynamic> j) => FieldReport(
    kind: j['kind'] as String? ?? 'first',
    category: ReportCategory.fromWire(j['category'] as String?),
    severity: j['severity'] as int?,
    backupNeeded: j['backup_needed'] as bool? ?? false,
    crewDanger: j['crew_danger'] as bool? ?? false,
    backupKinds: [
      for (final k in j['backup_kinds'] as List? ?? const []) k as String,
    ],
    templateVersion: j['template_version'] as int?,
    answers: j['answers'] as Map<String, dynamic>? ?? const {},
    note: j['note'] as String?,
    createdAt: _date(j['created_at']),
  );

  /// `first`, `update` or `detailed`.
  final String kind;
  final ReportCategory? category;
  final int? severity;
  final bool backupNeeded;
  final bool crewDanger;
  final List<String> backupKinds;
  final int? templateVersion;
  final Map<String, dynamic> answers;
  final String? note;
  final DateTime? createdAt;
}

/// "Backup" or "danger to the crew", and when the room saw it.
class CrewAlert {
  const CrewAlert({
    required this.id,
    required this.kind,
    required this.items,
    required this.createdAt,
    this.seenAt,
    this.seenBy,
    this.pending = false,
  });

  factory CrewAlert.fromJson(Map<String, dynamic> j) => CrewAlert(
    id: j['id'] as String,
    kind: j['kind'] as String,
    items: [for (final k in j['items'] as List? ?? const []) k as String],
    createdAt: DateTime.parse(j['created_at'] as String),
    seenAt: _date(j['seen_at']),
    seenBy: j['seen_by_name'] as String?,
    pending: j['pending'] == true,
  );

  /// `backup` or `danger`.
  final String kind;
  final String id;
  final List<String> items;
  final DateTime createdAt;
  final DateTime? seenAt;
  final String? seenBy;

  /// Kept on the phone, not yet received by the room (phase P4d).
  final bool pending;
}

/// A photo, a voice note or a short text sent from the scene.
class FieldAttachment {
  const FieldAttachment({
    required this.id,
    required this.kind,
    required this.createdAt,
    this.body,
    this.durationS,
    this.stage,
    this.spoken = false,
  });

  factory FieldAttachment.fromJson(Map<String, dynamic> j) => FieldAttachment(
    id: j['id'] as String,
    kind: j['kind'] as String,
    body: j['body'] as String?,
    durationS: (j['duration_s'] as num?)?.toDouble(),
    createdAt: DateTime.parse(j['created_at'] as String),
    stage: j['stage'] as String?,
    spoken: j['spoken'] as bool? ?? false,
  );

  /// A message of the scene: the step the mission had reached (`en_route` … `back_at_unit`).
  final String? stage;

  /// Spoken, transcribed, tidied and corrected before it was sent.
  final bool spoken;

  /// `photo`, `voice` or `text`.
  final String kind;
  final String id;
  final String? body;
  final double? durationS;
  final DateTime createdAt;
}

/// Words of a template in the three languages; falls back to Arabic, then to any.
class Localized {
  const Localized(this.values);

  factory Localized.fromJson(Object? j) => Localized({
    for (final e in (j as Map<String, dynamic>? ?? const {}).entries)
      e.key: e.value as String,
  });

  final Map<String, String> values;

  String of(String code) =>
      values[code] ?? values['ar'] ?? values.values.firstOrNull ?? '';
}

class TemplateOption {
  const TemplateOption(this.key, this.label);

  factory TemplateOption.fromJson(Map<String, dynamic> j) =>
      TemplateOption(j['key'] as String, Localized.fromJson(j['label']));

  final String key;
  final Localized label;
}

enum FieldType { single, multi, yesno, count }

/// One question of a detailed report, answered with a tap.
class TemplateField {
  const TemplateField({
    required this.key,
    required this.type,
    required this.label,
    this.options = const [],
    this.required = false,
    this.unit,
    this.max,
  });

  factory TemplateField.fromJson(Map<String, dynamic> j) => TemplateField(
    key: j['key'] as String,
    type: FieldType.values.byName(j['type'] as String),
    label: Localized.fromJson(j['label']),
    options: [
      for (final o in j['options'] as List? ?? const [])
        TemplateOption.fromJson(o as Map<String, dynamic>),
    ],
    required: j['required'] as bool? ?? false,
    unit: j['unit'] == null ? null : Localized.fromJson(j['unit']),
    max: j['max'] as int?,
  );

  final String key;
  final FieldType type;
  final Localized label;
  final List<TemplateOption> options;
  final bool required;
  final Localized? unit;
  final int? max;
}

class ReportTemplate {
  const ReportTemplate({
    required this.id,
    required this.version,
    required this.fields,
    this.simulated = false,
  });

  factory ReportTemplate.fromJson(Map<String, dynamic> j) => ReportTemplate(
    id: j['id'] as String,
    version: j['version'] as int,
    simulated: j['simulated'] as bool? ?? false,
    fields: [
      for (final f in j['fields'] as List)
        TemplateField.fromJson(f as Map<String, dynamic>),
    ],
  );

  final String id;
  final int version;
  final bool simulated;
  final List<TemplateField> fields;
}

/// A hospital of the map layers near the incident. Inside an activated crisis axis (OS5) it also
/// carries its emergency room's status and its place in the ranking («الأنسب»); the crew decides.
class Hospital {
  const Hospital({
    required this.id,
    required this.name,
    required this.distanceM,
    this.simulated = false,
    this.inAxis = false,
    this.erStatus,
    this.stale = false,
    this.rank,
    this.erPhone,
  });

  factory Hospital.fromJson(Map<String, dynamic> j) => Hospital(
    id: j['id'] as String,
    name: j['name'] as String,
    distanceM: j['distance_m'] as int,
    simulated: j['simulated'] as bool? ?? false,
    inAxis: j['in_axis'] as bool? ?? false,
    erStatus: j['er_status'] as String?,
    stale: j['stale'] as bool? ?? false,
    rank: j['rank'] as int?,
    erPhone: j['er_phone'] as String?,
  );

  final String id;
  final String name;
  final int distanceM;
  final bool simulated;
  final bool inAxis;

  /// `normal`, `saturated` or `closed`; null outside an activated axis or before the first entry.
  final String? erStatus;
  final bool stale;

  /// 1 is «الأنسب»; null outside an activated axis.
  final int? rank;
  final String? erPhone;

  bool get best => inAxis && rank == 1;
}

/// The system administrator's message (phase 5), shown at once in the apps.
class Announcement {
  const Announcement({
    required this.warn,
    required this.ar,
    this.fr = '',
    this.en = '',
  });

  static Announcement? fromJson(Object? j) {
    if (j is! Map) return null;
    final ar = j['ar'] as String? ?? '';
    if (ar.trim().isEmpty) return null;
    return Announcement(
      warn: j['tone'] == 'warn',
      ar: ar,
      fr: j['fr'] as String? ?? '',
      en: j['en'] as String? ?? '',
    );
  }

  final bool warn;
  final String ar;
  final String fr;
  final String en;

  /// The text in [code] ('ar', 'fr', 'en'), the Arabic one when missing.
  String textIn(String code) => switch (code) {
    'fr' when fr.trim().isNotEmpty => fr,
    'en' when en.trim().isNotEmpty => en,
    _ => ar,
  };
}

/// The unit of a damage line: hectares, bales (hay, straw) or bags.
enum DamageUnit {
  ha,
  bale,
  bag;

  static DamageUnit? fromWire(String? s) => switch (s) {
    'ha' => ha,
    'bale' => bale,
    'bag' => bag,
    _ => null,
  };
}

/// A crop or fodder of the reference list, with its usual unit.
class DamageCrop {
  const DamageCrop(this.label, this.unit);

  final String label;
  final DamageUnit? unit;
}

/// The items a team picks a damage line from (`/me`, kept on the phone). The defaults are the
/// Office's lists, for a phone that never reached the server since the update.
class DamageLists {
  const DamageLists({
    required this.forestPlaces,
    required this.agriPlaces,
    required this.crops,
  });

  factory DamageLists.fromJson(Map<String, dynamic> j) => DamageLists(
    forestPlaces: [for (final x in j['forest_place'] as List) x as String],
    agriPlaces: [for (final x in j['agri_place'] as List) x as String],
    crops: [
      for (final x in j['crop_loss'] as List)
        DamageCrop(
          (x as Map<String, dynamic>)['label'] as String,
          DamageUnit.fromWire(x['unit'] as String?),
        ),
    ],
  );

  static const defaults = DamageLists(
    forestPlaces: ['غابة مورقة', 'أعشاب جافة', 'أرض بيضاء', 'غابة شعراء'],
    agriPlaces: ['مواد علفية وفلاحية', 'مزرعة', 'منطقة فلاحية', 'ضيعة فلاحية'],
    crops: [
      DamageCrop('قمح', DamageUnit.ha),
      DamageCrop('شعير', DamageUnit.ha),
      DamageCrop('زراعات أخرى', DamageUnit.ha),
      DamageCrop('حصيدة', DamageUnit.ha),
      DamageCrop('قرط', DamageUnit.bale),
      DamageCrop('تبن', DamageUnit.bale),
    ],
  );

  final List<String> forestPlaces;
  final List<String> agriPlaces;
  final List<DamageCrop> crops;
}

/// What a fire destroyed (Yamen, 2026-11-01): a forest burnt, in hectares, or a crop or fodder
/// lost, in hectares, bales or bags.
class DamageEntry {
  const DamageEntry({
    required this.forest,
    required this.place,
    required this.unit,
    required this.value,
    this.crop,
  });

  factory DamageEntry.fromJson(Map<String, dynamic> j) => DamageEntry(
    forest: j['kind'] == 'forest',
    place: j['place'] as String,
    crop: j['crop'] as String?,
    unit: DamageUnit.fromWire(j['unit'] as String?) ?? DamageUnit.ha,
    value: (j['value'] as num).toDouble(),
  );

  final bool forest;
  final String place;
  final String? crop;
  final DamageUnit unit;
  final double value;

  Map<String, dynamic> toJson() => {
    'kind': forest ? 'forest' : 'agri',
    'place': place,
    if (!forest) 'crop': crop,
    'unit': forest ? 'ha' : unit.name,
    'value': value,
  };
}

/// OS2: one question of the call-taking card, as the team reads it.
class CardQuestion {
  const CardQuestion({
    required this.id,
    required this.text,
    this.help,
    this.key = false,
    this.whenQuestion,
    this.whenAnswer,
  });

  factory CardQuestion.fromJson(Map<String, dynamic> j) {
    final when = j['when'] as Map<String, dynamic>?;
    return CardQuestion(
      id: j['id'] as String,
      text: j['text'] as String,
      help: j['help'] as String?,
      key: j['key'] as bool? ?? false,
      whenQuestion: when?['question'] as String?,
      whenAnswer: when?['answer'] as String?,
    );
  }

  final String id;
  final String text;
  final String? help;
  final bool key;
  final String? whenQuestion;
  final String? whenAnswer;
}

/// OS2: the card the room answered during the call, and what the team answered from the scene.
/// The team's answers never lower the band the call gave (Yamen, 2026-11-10).
class MissionCallCard {
  const MissionCallCard({
    required this.title,
    required this.version,
    required this.band,
    required this.answers,
    required this.questions,
    this.sim = false,
    this.flags = const [],
    this.fieldBand,
    this.fieldAnswers = const {},
    this.fieldAt,
    this.instructions = const {},
  });

  factory MissionCallCard.fromJson(Map<String, dynamic> j) {
    final outcome = j['outcome'] as Map<String, dynamic>;
    final field = j['field_outcome'] as Map<String, dynamic>?;
    Map<String, String> answers(Object? x) => {
      for (final e in (x as Map? ?? const {}).entries)
        e.key as String: e.value as String,
    };
    return MissionCallCard(
      title: j['title'] as String,
      version: j['card_version'] as int,
      sim: j['sim'] as bool? ?? false,
      band: outcome['band'] as String,
      flags: [
        for (final f in (field ?? outcome)['flags'] as List? ?? const [])
          f as String,
      ],
      answers: answers(j['answers']),
      fieldBand: field?['band'] as String?,
      fieldAnswers: answers(j['field_answers']),
      fieldAt: _date(j['field_at']),
      questions: [
        for (final q in j['questions'] as List? ?? const [])
          CardQuestion.fromJson(q as Map<String, dynamic>),
      ],
      instructions: {
        for (final e in (j['instructions'] as Map? ?? const {}).entries)
          (e.value as Map)['title'] as String: [
            for (final x in (e.value as Map)['steps'] as List) x as String,
          ],
      },
    );
  }

  final String title;
  final int version;
  final bool sim;

  /// The band of the call (`critical`, `high`, `normal`, `low`) and, once the team answered, the
  /// band with the team's answers.
  final String band;
  final String? fieldBand;
  final List<String> flags;
  final Map<String, String> answers;
  final Map<String, String> fieldAnswers;
  final DateTime? fieldAt;
  final List<CardQuestion> questions;

  /// The instructions read to the caller: title → steps.
  final Map<String, List<String>> instructions;

  String get currentBand => fieldBand ?? band;

  /// What is known for a question: the team's answer over the caller's.
  String? answerOf(String id) => fieldAnswers[id] ?? answers[id];
}

class Mission {
  const Mission({
    required this.id,
    required this.status,
    required this.createdAt,
    required this.incidentId,
    this.order,
    this.acknowledgedAt,
    this.enRouteAt,
    this.onSceneAt,
    this.releasedAt,
    this.leftSceneAt,
    this.atHospitalAt,
    this.availableAt,
    this.backAtUnitAt,
    this.crewCount,
    this.consumables = const {},
    this.kitUsed = const {},
    this.odoStartKm,
    this.odoEndKm,
    this.hoursStart,
    this.hoursEnd,
    this.damages = const [],
    this.category,
    this.classification,
    this.title,
    this.location,
    this.delegationAr,
    this.delegationFr,
    this.opLevel = 1,
    this.fieldReport,
    this.detailedReport,
    this.casualties = const Casualties(),
    this.transports = const [],
    this.alerts = const [],
    this.attachments = const [],
    this.template,
    this.contactPhone,
    this.distanceM,
    this.json = const {},
    this.target,
    this.targetNote,
    this.crewNature,
    this.skipped = const {},
    this.noInterventionReason,
    this.fieldInitiated = false,
    this.toll,
    this.interventionReport,
    this.callCard,
  });

  factory Mission.fromJson(Map<String, dynamic> j) {
    final inc = j['incident'] as Map<String, dynamic>;
    final loc = inc['location'] as Map<String, dynamic>?;
    Map<String, dynamic>? obj(String k) => j[k] as Map<String, dynamic>?;
    List<Map<String, dynamic>> list(String k) => [
      for (final x in j[k] as List? ?? const []) x as Map<String, dynamic>,
    ];
    return Mission(
      json: j,
      id: j['id'] as String,
      status: _status(j['status'] as String),
      order: j['order'] as String?,
      createdAt: DateTime.parse(j['created_at'] as String),
      acknowledgedAt: _date(j['acknowledged_at']),
      enRouteAt: _date(j['en_route_at']),
      onSceneAt: _date(j['on_scene_at']),
      releasedAt: _date(j['released_at']),
      leftSceneAt: _date(j['left_scene_at']),
      atHospitalAt: _date(j['at_hospital_at']),
      availableAt: _date(j['available_at']),
      backAtUnitAt: _date(j['back_at_unit_at']),
      crewCount: j['crew_count'] as int?,
      consumables: {
        for (final e in (j['consumables'] as Map? ?? const {}).entries)
          e.key as String: (e.value as num).toInt(),
      },
      kitUsed: {
        for (final e in (j['kit_used'] as Map? ?? const {}).entries)
          e.key as String: (e.value as num).toInt(),
      },
      odoStartKm: (j['odo_start_km'] as num?)?.toInt(),
      odoEndKm: (j['odo_end_km'] as num?)?.toInt(),
      hoursStart: (j['hours_start'] as num?)?.toDouble(),
      hoursEnd: (j['hours_end'] as num?)?.toDouble(),
      damages: [for (final d in list('damages')) DamageEntry.fromJson(d)],
      incidentId: inc['id'] as String,
      category: ReportCategory.fromWire(inc['category'] as String?),
      classification: inc['classification'] as String?,
      title: inc['title'] as String?,
      location: loc == null
          ? null
          : GeoPoint(
              lat: (loc['lat'] as num).toDouble(),
              lon: (loc['lon'] as num).toDouble(),
            ),
      delegationAr: inc['delegation_ar'] as String?,
      delegationFr: inc['delegation_fr'] as String?,
      opLevel: inc['op_level'] as int? ?? 1,
      fieldReport: obj('field_report') == null
          ? null
          : FieldReport.fromJson(obj('field_report')!),
      detailedReport: obj('detailed_report') == null
          ? null
          : FieldReport.fromJson(obj('detailed_report')!),
      casualties: Casualties.fromJson(obj('casualties') ?? const {}),
      transports: [for (final t in list('transports')) Transport.fromJson(t)],
      alerts: [for (final a in list('alerts')) CrewAlert.fromJson(a)],
      attachments: [
        for (final a in list('attachments')) FieldAttachment.fromJson(a),
      ],
      template: obj('template') == null
          ? null
          : ReportTemplate.fromJson(obj('template')!),
      contactPhone: j['contact_phone'] as String?,
      distanceM: j['distance_m'] as int?,
      target: switch (obj('target')) {
        final t? => GeoPoint(
          lat: (t['lat'] as num).toDouble(),
          lon: (t['lon'] as num).toDouble(),
        ),
        null => null,
      },
      targetNote: j['target_note'] as String?,
      crewNature: j['crew_nature'] as String?,
      skipped: {
        for (final e in (j['skipped'] as Map? ?? const {}).entries)
          e.key as String: e.value as String,
      },
      noInterventionReason: j['no_intervention_reason'] as String?,
      fieldInitiated: j['field_initiated'] as bool? ?? false,
      toll: obj('toll') == null ? null : FieldReport.fromJson(obj('toll')!),
      interventionReport: obj('intervention_report') == null
          ? null
          : FieldReport.fromJson(obj('intervention_report')!),
      callCard: obj('call_card') == null
          ? null
          : MissionCallCard.fromJson(obj('call_card')!),
    );
  }

  final String id;
  final MissionStatus status;
  final String? order;
  final DateTime createdAt;
  final DateTime? acknowledgedAt;
  final DateTime? enRouteAt;
  final DateTime? onSceneAt;
  final DateTime? releasedAt;

  /// Phase S2: the rest of the mission's times, the crew and what it used (design-s2 §3).
  final DateTime? leftSceneAt;
  final DateTime? atHospitalAt;

  /// Free for another mission on the way back, before reaching the unit.
  final DateTime? availableAt;
  final DateTime? backAtUnitAt;
  final int? crewCount;
  final Map<String, int> consumables;

  /// OS6: the kit items the record does not count (bandages, gloves ...), in kit units.
  final Map<String, int> kitUsed;

  /// OS6 (Yamen 2026-11-16): the vehicle's odometer before and after the mission (km).
  final int? odoStartKm;
  final int? odoEndKm;

  int? get distanceKm =>
      odoStartKm != null && odoEndKm != null ? odoEndKm! - odoStartKm! : null;

  /// The engine or pump hour meter before and after the mission (Yamen 2026-11-30).
  final double? hoursStart;
  final double? hoursEnd;

  /// Phase 2: the burnt areas and the farm losses.
  final List<DamageEntry> damages;
  final String incidentId;
  final ReportCategory? category;
  final String? classification;
  final String? title;
  final GeoPoint? location;
  final String? delegationAr;
  final String? delegationFr;
  final int opLevel;

  /// The last situation report (first or update).
  final FieldReport? fieldReport;
  final FieldReport? detailedReport;
  final Casualties casualties;
  final List<Transport> transports;
  final List<CrewAlert> alerts;
  final List<FieldAttachment> attachments;

  /// The approved detailed-report template of the incident's type, if any.
  final ReportTemplate? template;

  /// A number the room added to call on the scene (never the citizen's own, automatically).
  final String? contactPhone;
  final int? distanceM;

  /// The server's answer, kept sealed on the phone and changed there by the writes that wait to
  /// be sent (phase P4d, design §9.1).
  final Map<String, dynamic> json;

  /// Phase F: the point the room picked on the map (it may differ from the incident's centre).
  final GeoPoint? target;
  final String? targetNote;

  /// The nature the team confirmed (`fire`, `traffic_accident`...), the room's category first.
  final String? crewNature;

  /// The steps skipped (`at_hospital`, `available`) and why.
  final Map<String, String> skipped;
  final String? noInterventionReason;
  final bool fieldInitiated;
  final FieldReport? toll;
  final FieldReport? interventionReport;

  /// OS2: the call-taking card the room answered for this incident, with the team's answers.
  final MissionCallCard? callCard;

  /// Where the team goes: the room's point, else the incident's centre.
  GeoPoint? get destination => target ?? location;

  /// The round button's next step (phase F): left the unit, arrived, left the scene, at the
  /// hospital, free on the way back, back at the unit; skipped steps are passed.
  String? get nextStep {
    if (status == MissionStatus.cancelled || backAtUnitAt != null) return null;
    if (status == MissionStatus.ordered) return 'en_route';
    if (status == MissionStatus.enRoute) return 'on_scene';
    if (leftSceneAt == null) {
      return status == MissionStatus.onScene ? 'left_scene' : 'back_at_unit';
    }
    if (atHospitalAt == null &&
        availableAt == null &&
        !skipped.containsKey('at_hospital')) {
      return 'at_hospital';
    }
    if (availableAt == null && !skipped.containsKey('available')) {
      return 'available';
    }
    return 'back_at_unit';
  }

  /// The steps «تجاوز المرحلة» may pass now (with a reason).
  bool get canSkip => nextStep == 'at_hospital' || nextStep == 'available';

  /// The end without intervention, while the team has not left the scene.
  bool get canEndWithout =>
      active && leftSceneAt == null && noInterventionReason == null;

  /// The mission is over for the team: the toll is due.
  bool get over =>
      backAtUnitAt != null ||
      noInterventionReason != null ||
      status == MissionStatus.cancelled;

  bool get active =>
      status == MissionStatus.ordered ||
      status == MissionStatus.enRoute ||
      status == MissionStatus.onScene;

  /// The steps after the arrival the leader can give now, the main one first: leaving the scene,
  /// then the hospital (first when someone was taken) and the return to the unit, which ends the
  /// mission. A mission the room ended still takes its return.
  List<String> get nextMilestones {
    final arrived =
        status == MissionStatus.onScene || status == MissionStatus.released;
    if (!arrived || backAtUnitAt != null) return const [];
    if (leftSceneAt == null) {
      return status == MissionStatus.onScene
          ? const ['left_scene']
          : const ['back_at_unit'];
    }
    if (availableAt != null) return const ['back_at_unit'];
    if (atHospitalAt == null) {
      return transports.isNotEmpty
          ? const ['at_hospital', 'available', 'back_at_unit']
          : const ['back_at_unit', 'available', 'at_hospital'];
    }
    return const ['back_at_unit', 'available'];
  }

  /// Rings full screen until the leader acknowledges it.
  bool get unacknowledged => active && acknowledgedAt == null;

  /// From the second operational level on, the card shows "high priority".
  bool get highPriority => opLevel >= 2;
}

/// A photo or a voice note ready to send, from the camera or the microphone.
class CapturedMedia {
  const CapturedMedia({
    required this.bytes,
    required this.contentType,
    this.durationS,
  });

  final Uint8List bytes;
  final String contentType;
  final double? durationS;
}
