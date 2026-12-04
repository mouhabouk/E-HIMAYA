/// Crisis management, phase 3: a partner body's member inside the platform, and the directives
/// the crisis committee and the authorities give its body (`/api/v1/staff/body`).
library;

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
  );

  final String bodyId;
  final String bodyName;
  final String fullName;
  final String? subUnit;
  final String? title;

  /// Phase 3c: the member the system administrator named to keep the body's list of members.
  final bool accountsManager;
  final Set<String> hiddenFeatures;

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

/// A closed crisis axis the commander opened to the body (Yamen 2026-12-04): its closing record only.
class BodyMemoryAxis {
  const BodyMemoryAxis({
    required this.axisId,
    required this.number,
    required this.name,
    required this.openedAt,
    required this.figures,
    this.closedAt,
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
  final double? hours;
  final String? summary;
  final Map<String, int> figures;

  int figure(String key) => figures[key] ?? 0;
}
