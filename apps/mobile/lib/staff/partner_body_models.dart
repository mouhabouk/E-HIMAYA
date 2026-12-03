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
    this.hiddenFeatures = const {},
  });

  factory BodyMe.fromJson(Map<String, dynamic> j) => BodyMe(
    bodyId: j['body_id'] as String,
    bodyName: j['body_name'] as String,
    fullName: j['full_name'] as String,
    subUnit: j['sub_unit'] as String?,
    title: j['title'] as String?,
    hiddenFeatures: {
      for (final k in j['hidden_features'] as List? ?? const []) k as String,
    },
  );

  final String bodyId;
  final String bodyName;
  final String fullName;
  final String? subUnit;
  final String? title;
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
