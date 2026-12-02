import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import '../core/storage/secure_store.dart';
import '../core/ui/components.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import 'mission_box.dart' show MissionBox;
import 'prevention/prevention_store.dart';
import 'prevention/sign_screen.dart' show SignaturePad;
import 'screens/field_widgets.dart' show push;
import 'screens/unit_log_screen.dart' show unitLogSignaturePath;
import 'staff_api.dart';
import 'staff_app.dart' show staffLauncherProvider;
import 'staff_capture.dart' show staffCaptureProvider;
import 'staff_chrome.dart';
import 'staff_controller.dart' show staffApiProvider, staffControllerProvider;
import 'staff_labels.dart' show hhmm;

/// OS21 «التأمينات» (additions/39-event-coverage, Yamen 2026-11-18): the field commander of a
/// securing keeps its log on the phone (arrivals, posts left, the real attendance, incidents),
/// records the cases without a name, even without network, then writes and signs the mission
/// report; the room approves it or returns it. A closed or cancelled securing leaves the phone.

class SecuringItem {
  const SecuringItem({
    required this.id,
    required this.ref,
    required this.label,
    required this.title,
    required this.place,
    required this.startsAt,
    required this.endsAt,
    required this.status,
    required this.major,
    this.reportState,
  });

  factory SecuringItem.fromJson(Map<String, dynamic> j) => SecuringItem(
    id: j['id'] as String,
    ref: j['ref'] as String,
    label: j['label'] as String,
    title: j['title'] as String,
    place: j['place_name'] as String? ?? '',
    startsAt: DateTime.parse(j['starts_at'] as String),
    endsAt: DateTime.parse(j['ends_at'] as String),
    status: j['status'] as String,
    major: j['level'] == 'major',
    reportState: j['report_state'] as String?,
  );

  final String id;
  final String ref;
  final String label;
  final String title;
  final String place;
  final DateTime startsAt;
  final DateTime endsAt;

  /// planned or running: a closed or cancelled securing is not sent to the phone.
  final String status;
  final bool major;
  final String? reportState;
}

class SecuringResource {
  const SecuringResource({
    required this.id,
    required this.kind,
    required this.label,
    required this.post,
    required this.arrived,
    required this.away,
  });

  factory SecuringResource.fromJson(Map<String, dynamic> j) => SecuringResource(
    id: j['id'] as String,
    kind: j['kind'] as String,
    label: j['label'] as String,
    post: j['post'] as String? ?? '',
    arrived: j['arrived_at'] != null,
    away: j['away'] == true,
  );

  final String id;
  final String kind;
  final String label;
  final String post;
  final bool arrived;
  final bool away;
}

class SecuringCase {
  const SecuringCase({
    required this.at,
    required this.kind,
    required this.count,
    required this.severity,
    required this.post,
    required this.outcome,
    required this.converted,
  });

  factory SecuringCase.fromJson(Map<String, dynamic> j) => SecuringCase(
    at: DateTime.parse(j['at'] as String),
    kind: j['kind'] as String,
    count: (j['count'] as num).toInt(),
    severity: (j['severity'] as num).toInt(),
    post: j['post'] as String? ?? '',
    outcome: j['outcome'] as String,
    converted: j['incident_id'] != null,
  );

  final DateTime at;
  final String kind;
  final int count;
  final int severity;
  final String post;
  final String outcome;
  final bool converted;
}

class SecuringLine {
  const SecuringLine({
    required this.at,
    required this.kind,
    this.text,
    this.figure,
    this.author,
  });

  factory SecuringLine.fromJson(Map<String, dynamic> j) => SecuringLine(
    at: DateTime.parse(j['at'] as String),
    kind: j['kind'] as String,
    text: j['text'] as String?,
    figure: (j['figure'] as num?)?.toInt(),
    author: j['author_name'] as String?,
  );

  final DateTime at;
  final String kind;
  final String? text;
  final int? figure;
  final String? author;
}

class SecuringReportView {
  const SecuringReportView({
    required this.state,
    required this.narrative,
    required this.difficulties,
    required this.recommendations,
    required this.photos,
    this.attendance,
    this.returnedNote,
  });

  factory SecuringReportView.fromJson(Map<String, dynamic> j) =>
      SecuringReportView(
        state: j['state'] as String,
        narrative: j['narrative'] as String? ?? '',
        difficulties: j['difficulties'] as String? ?? '',
        recommendations: j['recommendations'] as String? ?? '',
        photos: (j['photos'] as num?)?.toInt() ?? 0,
        attendance: (j['attendance'] as num?)?.toInt(),
        returnedNote: j['returned_note'] as String?,
      );

  static const empty = SecuringReportView(
    state: 'draft',
    narrative: '',
    difficulties: '',
    recommendations: '',
    photos: 0,
  );

  /// draft, signed, returned or approved.
  final String state;
  final String narrative;
  final String difficulties;
  final String recommendations;
  final int photos;
  final int? attendance;
  final String? returnedNote;

  /// The commander may still write: a signed or approved report is frozen.
  bool get open => state == 'draft' || state == 'returned';
}

class SecuringView {
  const SecuringView({
    required this.item,
    required this.description,
    required this.attendance,
    required this.resources,
    required this.documents,
    required this.cases,
    required this.log,
    required this.report,
  });

  factory SecuringView.fromJson(Map<String, dynamic> j) {
    List<Map<String, dynamic>> rows(String key) => [
      for (final r in (j[key] as List? ?? const [])) r as Map<String, dynamic>,
    ];
    final report = j['report'] as Map<String, dynamic>?;
    return SecuringView(
      item: SecuringItem.fromJson(j),
      description: j['description'] as String? ?? '',
      attendance: (j['attendance'] as num?)?.toInt(),
      resources: [
        for (final r in rows('resource_list')) SecuringResource.fromJson(r),
      ],
      documents: [
        for (final d in rows('documents'))
          (id: d['id'] as String, name: d['name'] as String),
      ],
      cases: [for (final c in rows('case_list')) SecuringCase.fromJson(c)],
      log: [for (final g in rows('log')) SecuringLine.fromJson(g)],
      report: report == null
          ? SecuringReportView.empty
          : SecuringReportView.fromJson(report),
    );
  }

  final SecuringItem item;
  final String description;
  final int? attendance;
  final List<SecuringResource> resources;
  final List<({String id, String name})> documents;
  final List<SecuringCase> cases;
  final List<SecuringLine> log;
  final SecuringReportView report;

  /// The posts named in the securing, for a case.
  List<String> get posts => {
    for (final r in resources)
      if (r.post.isNotEmpty) r.post,
  }.toList();
}

/// The securings this leader commands (an empty list for any other account).
final mySecuringsProvider = FutureProvider.autoDispose<List<SecuringItem>>((
  ref,
) async {
  final j = await ref.watch(staffApiProvider).securings();
  return [
    for (final x in (j['items'] as List? ?? const []))
      SecuringItem.fromJson(x as Map<String, dynamic>),
  ];
});

final securingProvider = FutureProvider.autoDispose
    .family<SecuringView, String>((ref, id) async {
      return SecuringView.fromJson(
        await ref.watch(staffApiProvider).securing(id),
      );
    });

/// The log lines and cases written while the network was gone, sealed with the key of the
/// missions' box (erased with it). Each carries its `client_id`: the server keeps it once.
class SecuringOutbox {
  SecuringOutbox(BlobStore blobs, SecureStore secure)
    : _sealed = SealedBlobs(blobs, secure, MissionBox.keyName);

  final SealedBlobs _sealed;
  static const _name = 'securing-outbox.bin';

  Future<List<Map<String, dynamic>>> pending() async {
    if (!await _sealed.opened()) return [];
    final j = await _sealed.readJson(_name) as List? ?? const [];
    return [for (final w in j) w as Map<String, dynamic>];
  }

  Future<void> _save(List<Map<String, dynamic>> rows) =>
      _sealed.writeJson(_name, rows);

  Future<void> add(
    String securingId,
    String what,
    Map<String, dynamic> body,
  ) async {
    await _save([
      ...await pending(),
      {'securing': securingId, 'what': what, 'body': body},
    ]);
  }

  /// Sends what waits, oldest first. Stops at the first dropped connection; a write the server
  /// refuses (the securing closed meanwhile, say) is dropped and its code returned.
  Future<({int left, String? refused})> flush(StaffApi api) async {
    final rows = await pending();
    String? refused;
    while (rows.isNotEmpty) {
      final w = rows.first;
      final id = w['securing'] as String;
      final body = w['body'] as Map<String, dynamic>;
      try {
        if (w['what'] == 'case') {
          await api.securingCases(id, [body]);
        } else {
          await api.securingLog(id, body);
        }
      } on CrewError catch (e) {
        if (e.status >= 500) break;
        refused = e.code;
      } on Object {
        // No network (or the account signed out): it waits for the next try.
        break;
      }
      rows.removeAt(0);
      await _save(rows);
    }
    return (left: rows.length, refused: refused);
  }
}

final securingBlobStoreProvider = Provider<BlobStore>(
  (ref) => FileBlobStore(folder: 'staff_securings'),
);

final securingOutboxProvider = Provider<SecuringOutbox>(
  (ref) => SecuringOutbox(
    ref.watch(securingBlobStoreProvider),
    ref.watch(secureStoreProvider),
  ),
);

/// How many writes of this securing wait for the network.
final securingWaitingProvider = FutureProvider.autoDispose.family<int, String>((
  ref,
  id,
) async {
  final rows = await ref.watch(securingOutboxProvider).pending();
  return rows.where((w) => w['securing'] == id).length;
});

const securingCaseKinds = [
  'malaise',
  'injury',
  'fall',
  'burn',
  'crush',
  'lost_child',
  'other',
];

/// The lines the commander writes by hand (arrival, away and back are pressed on a resource).
const securingLogKinds = ['attendance', 'incident', 'support', 'par', 'note'];

String securingCaseLabel(AppLocalizations l10n, String kind) => switch (kind) {
  'malaise' => l10n.securingCaseMalaise,
  'injury' => l10n.securingCaseInjury,
  'fall' => l10n.securingCaseFall,
  'burn' => l10n.securingCaseBurn,
  'crush' => l10n.securingCaseCrush,
  'lost_child' => l10n.securingCaseLostChild,
  _ => l10n.securingCaseOther,
};

String securingOutcomeLabel(AppLocalizations l10n, String outcome) =>
    switch (outcome) {
      'evacuated' => l10n.securingOutcomeEvacuated,
      'refused' => l10n.securingOutcomeRefused,
      _ => l10n.securingOutcomeTreated,
    };

String securingLogLabel(AppLocalizations l10n, String kind) => switch (kind) {
  'arrival' => l10n.securingLogArrival,
  'away' => l10n.securingLogAway,
  'back' => l10n.securingLogBack,
  'attendance' => l10n.securingLogAttendance,
  'incident' => l10n.securingLogIncident,
  'support' => l10n.securingLogSupport,
  'par' => l10n.securingLogPar,
  'alert' => l10n.securingLogAlert,
  'level' => l10n.securingLogLevel,
  'status' => l10n.securingLogStatus,
  _ => l10n.securingLogNote,
};

Tone securingLogTone(String kind) => switch (kind) {
  'alert' || 'incident' => Tone.red,
  'support' => Tone.orange,
  'arrival' || 'back' => Tone.green,
  'away' => Tone.amber,
  'attendance' || 'par' => Tone.sky,
  _ => Tone.slate,
};

String securingReportLabel(AppLocalizations l10n, String state) =>
    switch (state) {
      'signed' => l10n.securingReportSigned,
      'returned' => l10n.securingReportReturned,
      'approved' => l10n.securingReportApproved,
      _ => l10n.securingReportDraft,
    };

Tone securingReportTone(String state) => switch (state) {
  'signed' => Tone.sky,
  'returned' => Tone.orange,
  'approved' => Tone.green,
  _ => Tone.slate,
};

String securingError(AppLocalizations l10n, String code) => switch (code) {
  'report_narrative_required' => l10n.securingNarrativeRequired,
  'report_signed' => l10n.securingReportSigned,
  'securing_not_found' || 'securing_closed' => l10n.securingGone,
  _ => l10n.securingFailed,
};

/// The cards on the leader's home: one per securing the leader commands.
class SecuringCards extends ConsumerWidget {
  const SecuringCards({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final items = ref.watch(mySecuringsProvider).value ?? const [];
    if (items.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SectionTitle(l10n.securingsMine),
          for (final x in items)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: NavCard(
                key: Key('open-securing-${x.id}'),
                icon: Icons.health_and_safety,
                tone: x.status == 'running' ? Tone.green : Tone.navy,
                title: x.title,
                subtitle: [
                  x.label,
                  '${hhmm(x.startsAt)} → ${hhmm(x.endsAt)}',
                  if (x.place.isNotEmpty) x.place,
                ].join(' · '),
                onTap: () => push(context, SecuringScreen(securingId: x.id)),
              ),
            ),
        ],
      ),
    );
  }
}

class SecuringScreen extends ConsumerStatefulWidget {
  const SecuringScreen({super.key, required this.securingId});

  final String securingId;

  @override
  ConsumerState<SecuringScreen> createState() => _SecuringScreenState();
}

class _SecuringScreenState extends ConsumerState<SecuringScreen> {
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    // What the phone kept while the network was gone leaves first.
    Future.microtask(_flush);
  }

  String get _id => widget.securingId;

  void _refresh() {
    ref
      ..invalidate(securingProvider(_id))
      ..invalidate(securingWaitingProvider(_id))
      ..invalidate(mySecuringsProvider);
  }

  Future<void> _flush() async {
    if (!mounted) return;
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      final r = await ref
          .read(securingOutboxProvider)
          .flush(ref.read(staffApiProvider));
      if (r.refused != null) {
        messenger.showSnackBar(
          SnackBar(content: Text(securingError(l10n, r.refused!))),
        );
      }
    } on Object {
      // Signed out or revoked: the app's own screens take over.
    }
    if (mounted) _refresh();
  }

  /// A line or a case: kept on the phone first, then sent; without network it waits there.
  Future<void> _write(String what, Map<String, dynamic> body) async {
    setState(() => _busy = true);
    final outbox = ref.read(securingOutboxProvider);
    await outbox.add(_id, what, {
      'client_id': const Uuid().v4(),
      'at': DateTime.now().toUtc().toIso8601String(),
      ...body,
    });
    await _flush();
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _addCase(SecuringView v) async {
    final body = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _CaseSheet(posts: v.posts),
    );
    if (body != null) await _write('case', body);
  }

  Future<void> _addLine() async {
    final body = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _LineSheet(),
    );
    if (body != null) await _write('log', body);
  }

  Future<void> _openDocument(String docId) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      final j = await ref.read(staffApiProvider).securingDocument(_id, docId);
      await ref.read(staffLauncherProvider)(Uri.parse(j['url'] as String));
    } on Object {
      messenger.showSnackBar(SnackBar(content: Text(l10n.securingFailed)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(securingProvider(_id));
    final v = async.value;
    final waiting = ref.watch(securingWaitingProvider(_id)).value ?? 0;
    return Scaffold(
      appBar: StaffAppBar(
        title: v?.item.title ?? l10n.securingsTitle,
        subtitle: v == null ? null : '${v.item.label} · ${v.item.ref}',
      ),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: _flush,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (async.isLoading && v == null)
                    const Center(child: CircularProgressIndicator()),
                  if (async.hasError && v == null)
                    Text(
                      async.error is CrewError
                          ? securingError(
                              l10n,
                              (async.error! as CrewError).code,
                            )
                          : l10n.securingFailed,
                    ),
                  if (waiting > 0)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: NavCard(
                        key: const Key('securing-waiting'),
                        icon: Icons.cloud_off,
                        tone: Tone.amber,
                        title: l10n.securingWaiting(waiting),
                        subtitle: l10n.securingSendNow,
                        onTap: () => unawaited(_flush()),
                      ),
                    ),
                  if (v != null) ..._body(context, l10n, v),
                ],
              ),
            ),
          ),
        ],
      ),
      bottomNavigationBar:
          v == null ||
              !(ref
                      .watch(staffControllerProvider)
                      .me
                      ?.shows('field_securings.log') ??
                  true)
          ? null
          : BottomActionBar(
              actions: [
                BarAction(
                  key: const Key('securing-add-case'),
                  icon: Icons.medical_services,
                  label: l10n.securingAddCase,
                  tone: Tone.red,
                  onPressed: _busy ? null : () => unawaited(_addCase(v)),
                ),
                BarAction(
                  key: const Key('securing-add-line'),
                  icon: Icons.add_comment,
                  label: l10n.securingAddLine,
                  tone: Tone.navy,
                  onPressed: _busy ? null : () => unawaited(_addLine()),
                ),
              ],
            ),
    );
  }

  List<Widget> _body(
    BuildContext context,
    AppLocalizations l10n,
    SecuringView v,
  ) {
    final theme = Theme.of(context);
    final n = Neutrals.of(context);
    final x = v.item;
    final total = v.cases.fold<int>(0, (a, c) => a + c.count);
    return [
      AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                Pill(
                  x.status == 'running'
                      ? l10n.securingRunning
                      : l10n.securingPlanned,
                  tone: x.status == 'running' ? Tone.green : Tone.navy,
                ),
                if (x.major) Pill(l10n.securingMajor, tone: Tone.red),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              '${hhmm(x.startsAt)} → ${hhmm(x.endsAt)}',
              textDirection: TextDirection.ltr,
            ),
            if (x.place.isNotEmpty) Text(x.place),
            if (v.attendance != null)
              Text('${l10n.securingLogAttendance}: ${v.attendance}'),
            if (v.description.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                v.description,
                style: theme.textTheme.bodySmall?.copyWith(color: n.muted),
              ),
            ],
          ],
        ),
      ),
      const SizedBox(height: 12),
      SectionTitle(l10n.securingResources),
      for (final r in v.resources)
        AppCard(
          key: Key('securing-resource-${r.id}'),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          child: Row(
            children: [
              Icon(
                r.kind == 'vehicle' ? Icons.local_shipping : Icons.person,
                color: n.muted,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(r.label),
                    if (r.post.isNotEmpty)
                      Text(
                        r.post,
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: n.muted,
                        ),
                      ),
                  ],
                ),
              ),
              if (!r.arrived)
                TextButton(
                  key: Key('securing-arrival-${r.id}'),
                  onPressed: _busy
                      ? null
                      : () => unawaited(
                          _write('log', {
                            'kind': 'arrival',
                            'resource_id': r.id,
                          }),
                        ),
                  child: Text(l10n.securingLogArrival),
                )
              else if (r.away)
                TextButton(
                  key: Key('securing-back-${r.id}'),
                  onPressed: _busy
                      ? null
                      : () => unawaited(
                          _write('log', {'kind': 'back', 'resource_id': r.id}),
                        ),
                  child: Text(l10n.securingLogBack),
                )
              else ...[
                Pill(l10n.securingOnPost, tone: Tone.green),
                IconButton(
                  key: Key('securing-away-${r.id}'),
                  tooltip: l10n.securingLogAway,
                  icon: const Icon(Icons.logout),
                  onPressed: _busy
                      ? null
                      : () => unawaited(
                          _write('log', {'kind': 'away', 'resource_id': r.id}),
                        ),
                ),
              ],
            ],
          ),
        ),
      if (v.documents.isNotEmpty) ...[
        const SizedBox(height: 12),
        SectionTitle(l10n.securingDocuments),
        for (final d in v.documents)
          NavCard(
            key: Key('securing-doc-${d.id}'),
            icon: Icons.description,
            tone: Tone.slate,
            title: d.name,
            onTap: () => unawaited(_openDocument(d.id)),
          ),
      ],
      const SizedBox(height: 12),
      SectionTitle('${l10n.securingCases} ($total)'),
      if (v.cases.isEmpty)
        Text(l10n.securingNoCase, style: TextStyle(color: n.muted)),
      for (final c in v.cases.reversed)
        Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: AppCard(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            child: Row(
              children: [
                Text(hhmm(c.at), style: theme.textTheme.titleSmall),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    [
                      '${securingCaseLabel(l10n, c.kind)} × ${c.count}',
                      if (c.post.isNotEmpty) c.post,
                    ].join(' · '),
                  ),
                ),
                Pill(
                  c.converted
                      ? l10n.securingConverted
                      : securingOutcomeLabel(l10n, c.outcome),
                  tone: c.converted
                      ? Tone.red
                      : c.severity >= 3
                      ? Tone.orange
                      : Tone.slate,
                ),
              ],
            ),
          ),
        ),
      const SizedBox(height: 12),
      SectionTitle(l10n.securingTimeline),
      for (final g in v.log.reversed.take(30))
        Padding(
          padding: const EdgeInsets.only(bottom: 4),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(width: 48, child: Text(hhmm(g.at))),
              Pill(
                securingLogLabel(l10n, g.kind),
                tone: securingLogTone(g.kind),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  [
                    if (g.text != null && g.text!.isNotEmpty) g.text!,
                    if (g.figure != null) '${g.figure}',
                  ].join(' · '),
                ),
              ),
            ],
          ),
        ),
      if (ref
              .watch(staffControllerProvider)
              .me
              ?.shows('field_securings.report') ??
          true) ...[
        const SizedBox(height: 12),
        NavCard(
          key: const Key('securing-open-report'),
          icon: Icons.assignment_turned_in,
          tone: securingReportTone(v.report.state),
          title: l10n.securingReport,
          subtitle: securingReportLabel(l10n, v.report.state),
          onTap: () => push(context, SecuringReportScreen(securingId: _id)),
        ),
      ],
    ];
  }
}

/// A case on site, without a name: what, how many, how serious, where, and its outcome.
class _CaseSheet extends StatefulWidget {
  const _CaseSheet({required this.posts});

  final List<String> posts;

  @override
  State<_CaseSheet> createState() => _CaseSheetState();
}

class _CaseSheetState extends State<_CaseSheet> {
  String? _kind;
  int _count = 1;
  int _severity = 1;
  String _outcome = 'treated';
  String? _post;
  final _note = TextEditingController();

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final kind = _kind;
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: 16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionTitle(l10n.securingAddCase),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final k in securingCaseKinds)
                  ChoiceChip(
                    key: Key('securing-case-$k'),
                    label: Text(securingCaseLabel(l10n, k)),
                    selected: _kind == k,
                    onSelected: (_) => setState(() => _kind = k),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: Text(l10n.securingCount)),
                IconButton(
                  key: const Key('securing-count-minus'),
                  onPressed: _count > 1 ? () => setState(() => _count--) : null,
                  icon: const Icon(Icons.remove),
                ),
                Text('$_count'),
                IconButton(
                  key: const Key('securing-count-plus'),
                  onPressed: _count < 200
                      ? () => setState(() => _count++)
                      : null,
                  icon: const Icon(Icons.add),
                ),
              ],
            ),
            Text(l10n.securingSeverity),
            const SizedBox(height: 6),
            SegmentedButton<int>(
              segments: [
                for (final s in const [1, 2, 3, 4])
                  ButtonSegment(value: s, label: Text('$s')),
              ],
              selected: {_severity},
              onSelectionChanged: (s) => setState(() => _severity = s.first),
            ),
            if (widget.posts.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(l10n.securingPost),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final p in widget.posts)
                    ChoiceChip(
                      key: Key('securing-post-$p'),
                      label: Text(p),
                      selected: _post == p,
                      onSelected: (on) => setState(() => _post = on ? p : null),
                    ),
                ],
              ),
            ],
            const SizedBox(height: 12),
            Text(l10n.securingOutcome),
            const SizedBox(height: 6),
            Wrap(
              spacing: 8,
              children: [
                for (final o in const ['treated', 'evacuated', 'refused'])
                  ChoiceChip(
                    key: Key('securing-outcome-$o'),
                    label: Text(securingOutcomeLabel(l10n, o)),
                    selected: _outcome == o,
                    onSelected: (_) => setState(() => _outcome = o),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            TextField(
              key: const Key('securing-case-note'),
              controller: _note,
              maxLength: 300,
              decoration: InputDecoration(labelText: l10n.securingNote),
            ),
            FilledButton(
              key: const Key('securing-case-send'),
              onPressed: kind == null
                  ? null
                  : () => Navigator.of(context).pop(<String, dynamic>{
                      'kind': kind,
                      'count': _count,
                      'severity': _severity,
                      'post': _post ?? '',
                      'outcome': _outcome,
                      if (_note.text.trim().isNotEmpty)
                        'note': _note.text.trim(),
                    }),
              child: Text(l10n.securingSend),
            ),
          ],
        ),
      ),
    );
  }
}

/// A line of the commander's log: the real attendance (a figure), an incident, a request for
/// support, a PAR check or a note.
class _LineSheet extends StatefulWidget {
  const _LineSheet();

  @override
  State<_LineSheet> createState() => _LineSheetState();
}

class _LineSheetState extends State<_LineSheet> {
  String? _kind;
  final _text = TextEditingController();
  final _figure = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    _figure.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final kind = _kind;
    final figure = int.tryParse(_figure.text.trim());
    final ready =
        kind != null &&
        (kind == 'attendance'
            ? figure != null && figure >= 0
            : kind == 'par' || _text.text.trim().isNotEmpty);
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: 16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionTitle(l10n.securingAddLine),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final k in securingLogKinds)
                  ChoiceChip(
                    key: Key('securing-line-$k'),
                    label: Text(securingLogLabel(l10n, k)),
                    selected: _kind == k,
                    onSelected: (_) => setState(() => _kind = k),
                  ),
              ],
            ),
            if (kind == 'attendance') ...[
              const SizedBox(height: 12),
              TextField(
                key: const Key('securing-line-figure'),
                controller: _figure,
                keyboardType: TextInputType.number,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(
                  labelText: l10n.securingLogAttendance,
                ),
              ),
            ],
            const SizedBox(height: 12),
            TextField(
              key: const Key('securing-line-text'),
              controller: _text,
              maxLength: 500,
              maxLines: 3,
              minLines: 1,
              onChanged: (_) => setState(() {}),
              decoration: InputDecoration(labelText: l10n.securingNote),
            ),
            FilledButton(
              key: const Key('securing-line-send'),
              onPressed: ready
                  ? () => Navigator.of(context).pop(<String, dynamic>{
                      'kind': kind,
                      if (_text.text.trim().isNotEmpty)
                        'text': _text.text.trim(),
                      if (kind == 'attendance') 'figure': figure,
                    })
                  : null,
              child: Text(l10n.securingSend),
            ),
          ],
        ),
      ),
    );
  }
}

/// The mission report: how it went, the difficulties, the recommendations and the real
/// attendance; photos; then the statement and the drawn signature.
class SecuringReportScreen extends ConsumerStatefulWidget {
  const SecuringReportScreen({super.key, required this.securingId});

  final String securingId;

  @override
  ConsumerState<SecuringReportScreen> createState() =>
      _SecuringReportScreenState();
}

class _SecuringReportScreenState extends ConsumerState<SecuringReportScreen> {
  final _narrative = TextEditingController();
  final _difficulties = TextEditingController();
  final _recommendations = TextEditingController();
  final _attendance = TextEditingController();
  bool _filled = false;
  bool _busy = false;

  @override
  void dispose() {
    _narrative.dispose();
    _difficulties.dispose();
    _recommendations.dispose();
    _attendance.dispose();
    super.dispose();
  }

  void _fill(SecuringReportView r, int? attendance) {
    if (_filled) return;
    _filled = true;
    _narrative.text = r.narrative;
    _difficulties.text = r.difficulties;
    _recommendations.text = r.recommendations;
    final a = r.attendance ?? attendance;
    _attendance.text = a == null ? '' : '$a';
  }

  Future<bool> _send(
    Future<Map<String, dynamic>> Function(StaffApi api) call,
  ) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      await call(ref.read(staffApiProvider));
      ref
        ..invalidate(securingProvider(widget.securingId))
        ..invalidate(mySecuringsProvider);
      return true;
    } on CrewError catch (e) {
      messenger.showSnackBar(
        SnackBar(content: Text(securingError(l10n, e.code))),
      );
      return false;
    } on Object {
      messenger.showSnackBar(SnackBar(content: Text(l10n.securingFailed)));
      return false;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Map<String, dynamic> get _draft => {
    'narrative': _narrative.text.trim(),
    'difficulties': _difficulties.text.trim(),
    'recommendations': _recommendations.text.trim(),
    'attendance': int.tryParse(_attendance.text.trim()),
  };

  Future<void> _save() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    if (await _send((api) => api.securingReport(widget.securingId, _draft))) {
      messenger.showSnackBar(SnackBar(content: Text(l10n.securingSaved)));
    }
  }

  Future<void> _photo() async {
    final media = await ref.read(staffCaptureProvider).photo();
    if (media == null) return;
    await _send((api) => api.securingPhoto(widget.securingId, media));
  }

  Future<void> _sign() async {
    final signature = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _SignSheet(),
    );
    if (signature == null) return;
    // The text on the screen is the text signed.
    if (!await _send((api) => api.securingReport(widget.securingId, _draft))) {
      return;
    }
    await _send((api) => api.securingSign(widget.securingId, signature));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final n = Neutrals.of(context);
    final v = ref.watch(securingProvider(widget.securingId)).value;
    if (v != null) _fill(v.report, v.attendance);
    final r = v?.report;
    final open = r?.open ?? false;
    Widget field(TextEditingController c, String key, String label, int max) =>
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: TextField(
            key: Key(key),
            controller: c,
            enabled: open,
            maxLength: max,
            minLines: 2,
            maxLines: 8,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(labelText: label),
          ),
        );
    return Scaffold(
      appBar: StaffAppBar(title: l10n.securingReport, subtitle: v?.item.title),
      body: v == null || r == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Row(
                  children: [
                    Pill(
                      securingReportLabel(l10n, r.state),
                      tone: securingReportTone(r.state),
                    ),
                  ],
                ),
                if (r.state == 'returned' && r.returnedNote != null) ...[
                  const SizedBox(height: 8),
                  AppCard(
                    borderColor: Tone.orange.colors(context).fill,
                    child: Text(l10n.securingReturnedNote(r.returnedNote!)),
                  ),
                ],
                const SizedBox(height: 12),
                field(
                  _narrative,
                  'securing-narrative',
                  l10n.securingNarrative,
                  8000,
                ),
                field(
                  _difficulties,
                  'securing-difficulties',
                  l10n.securingDifficulties,
                  4000,
                ),
                field(
                  _recommendations,
                  'securing-recommendations',
                  l10n.securingRecommendations,
                  4000,
                ),
                TextField(
                  key: const Key('securing-attendance'),
                  controller: _attendance,
                  enabled: open,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: l10n.securingLogAttendance,
                  ),
                ),
                const SizedBox(height: 12),
                NavCard(
                  key: const Key('securing-photo'),
                  icon: Icons.photo_camera,
                  tone: Tone.slate,
                  title: l10n.securingPhoto,
                  subtitle: l10n.securingPhotos(r.photos),
                  onTap: open && !_busy ? () => unawaited(_photo()) : null,
                ),
                if (!open) ...[
                  const SizedBox(height: 8),
                  Text(l10n.securingFrozen, style: TextStyle(color: n.muted)),
                ],
              ],
            ),
      bottomNavigationBar: !open
          ? null
          : BottomActionBar(
              actions: [
                BarAction(
                  key: const Key('securing-save'),
                  icon: Icons.save,
                  label: l10n.securingSave,
                  tone: Tone.navy,
                  onPressed: _busy ? null : () => unawaited(_save()),
                ),
                BarAction(
                  key: const Key('securing-sign'),
                  icon: Icons.draw,
                  label: l10n.securingSign,
                  tone: Tone.green,
                  onPressed: _busy || _narrative.text.trim().length < 10
                      ? null
                      : () => unawaited(_sign()),
                ),
              ],
            ),
    );
  }
}

/// The statement and the drawn signature; nothing is sent before both.
class _SignSheet extends StatefulWidget {
  const _SignSheet();

  @override
  State<_SignSheet> createState() => _SignSheetState();
}

class _SignSheetState extends State<_SignSheet> {
  bool _true = false;
  String? _signature;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final signature = _signature;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SectionTitle(l10n.securingSign),
          CheckboxListTile(
            key: const Key('securing-statement'),
            value: _true,
            onChanged: (v) => setState(() => _true = v ?? false),
            title: Text(l10n.securingStatement),
            controlAffinity: ListTileControlAffinity.leading,
            contentPadding: EdgeInsets.zero,
          ),
          SignaturePad(
            key: const ValueKey('securing-pad'),
            png: null,
            enabled: true,
            encode: unitLogSignaturePath,
            onSigned: (s) => setState(() => _signature = s),
          ),
          const SizedBox(height: 8),
          FilledButton(
            key: const Key('securing-sign-send'),
            onPressed: _true && signature != null && signature.length >= 8
                ? () => Navigator.of(context).pop(signature)
                : null,
            child: Text(l10n.securingSign),
          ),
        ],
      ),
    );
  }
}
