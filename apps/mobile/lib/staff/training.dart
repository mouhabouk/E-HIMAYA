import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:uuid/uuid.dart';

import '../core/storage/secure_store.dart';
import '../core/ui/components.dart';
import '../core/ui/list_search.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import 'mission_box.dart' show MissionBox;
import 'prevention/prevention_store.dart';
import 'screens/field_widgets.dart' show push;
import 'staff_api.dart';
import 'staff_chrome.dart';
import 'staff_controller.dart' show staffApiProvider, staffControllerProvider;

/// OS16 continuous training (additions/40-staff-training, Yamen 2026-11-18): «تكويني» in the staff
/// app. The agent reads the library by axis, their assigned lessons and their certificates, and
/// takes the quizzes, all without a network: the library is kept sealed on the phone and asked
/// again with its revision (304 when unchanged); an attempt waits on the phone until the server
/// has it. The library follows the one change feed and the silent push: a question under update or
/// withdrawn leaves the phone at the next refresh, and a lesson whose quiz is paused still reads.
/// The administrator reveals or withholds it (features `field_training`, `field_training.quiz`).

String _name(Map<String, dynamic> j, String lang) =>
    (j['name_$lang'] as String?) ?? (j['name_ar'] as String? ?? '');

List<String> _strings(Object? v) => [
  for (final x in v as List? ?? const []) x as String,
];

class TrainingTopic {
  const TrainingTopic({required this.id, this.parentId, required this.names});

  factory TrainingTopic.fromJson(Map<String, dynamic> j) => TrainingTopic(
    id: j['id'] as String,
    parentId: j['parent_id'] as String?,
    names: j,
  );

  final String id;
  final String? parentId;
  final Map<String, dynamic> names;

  String name(String lang) => _name(names, lang);
}

class TrainingQuestion {
  const TrainingQuestion({
    required this.id,
    required this.text,
    required this.options,
    required this.correct,
    this.explanation,
    this.paragraph,
  });

  factory TrainingQuestion.fromJson(Map<String, dynamic> j) => TrainingQuestion(
    id: j['id'] as String,
    text: j['text'] as String,
    options: _strings(j['options']),
    correct: (j['correct'] as num).toInt(),
    explanation: j['explanation'] as String?,
    paragraph: (j['paragraph'] as num?)?.toInt(),
  );

  final String id;
  final String text;
  final List<String> options;
  final int correct;
  final String? explanation;
  final int? paragraph;
}

class TrainingMedia {
  const TrainingMedia({
    required this.id,
    required this.kind,
    required this.title,
    this.durationS,
    this.pages,
  });

  factory TrainingMedia.fromJson(Map<String, dynamic> j) => TrainingMedia(
    id: j['id'] as String,
    kind: j['kind'] as String,
    title: j['title'] as String,
    durationS: (j['duration_s'] as num?)?.toInt(),
    pages: (j['pages'] as num?)?.toInt(),
  );

  final String id;
  final String kind;
  final String title;
  final int? durationS;
  final int? pages;
}

class TrainingLesson {
  const TrainingLesson({
    required this.id,
    required this.title,
    this.summary,
    this.topicIds = const [],
    this.minutes = 0,
    this.paragraphs = const [],
    this.media = const [],
    this.questions = const [],
    this.passPct = 80,
    this.quizSize = 5,
    this.maxAttempts = 3,
    this.quizOpen = true,
  });

  factory TrainingLesson.fromJson(Map<String, dynamic> j) => TrainingLesson(
    id: j['id'] as String,
    title: j['title'] as String,
    summary: j['summary'] as String?,
    topicIds: _strings(j['topic_ids']),
    minutes: (j['minutes'] as num?)?.toInt() ?? 0,
    paragraphs: [
      for (final p in j['paragraphs'] as List? ?? const [])
        (
          title: (p as Map)['title'] as String? ?? '',
          body: p['body'] as String? ?? '',
        ),
    ],
    media: [
      for (final m in j['media'] as List? ?? const [])
        TrainingMedia.fromJson(m as Map<String, dynamic>),
    ],
    questions: [
      for (final q in j['questions'] as List? ?? const [])
        TrainingQuestion.fromJson(q as Map<String, dynamic>),
    ],
    passPct: (j['pass_pct'] as num?)?.toInt() ?? 80,
    quizSize: (j['quiz_size'] as num?)?.toInt() ?? 5,
    maxAttempts: (j['max_attempts'] as num?)?.toInt() ?? 3,
    quizOpen: j['quiz_open'] as bool? ?? true,
  );

  final String id;
  final String title;
  final String? summary;
  final List<String> topicIds;
  final int minutes;
  final List<({String title, String body})> paragraphs;
  final List<TrainingMedia> media;
  final List<TrainingQuestion> questions;
  final int passPct;
  final int quizSize;
  final int maxAttempts;

  /// False while too many of its questions are under update or withdrawn: it reads, the quiz waits.
  final bool quizOpen;

  bool get sim => title.startsWith('[SIM]');
}

class TrainingAssignment {
  const TrainingAssignment({
    required this.id,
    required this.lessonId,
    required this.reason,
    this.campaignTitle,
    this.due,
    this.attempts = 0,
    this.bestPct,
    this.state = 'open',
  });

  factory TrainingAssignment.fromJson(Map<String, dynamic> j) =>
      TrainingAssignment(
        id: j['id'] as String,
        lessonId: j['lesson_id'] as String,
        reason: j['reason'] as String? ?? 'manual',
        campaignTitle: j['campaign_title'] as String?,
        due: j['due'] == null ? null : DateTime.parse(j['due'] as String),
        attempts: (j['attempts'] as num?)?.toInt() ?? 0,
        bestPct: (j['best_pct'] as num?)?.toInt(),
        state: j['state'] as String? ?? 'open',
      );

  final String id;
  final String lessonId;
  final String reason;
  final String? campaignTitle;
  final DateTime? due;
  final int attempts;
  final int? bestPct;
  final String state;
}

class TrainingCertificate {
  const TrainingCertificate({
    required this.names,
    required this.level,
    this.expires,
  });

  factory TrainingCertificate.fromJson(Map<String, dynamic> j) =>
      TrainingCertificate(
        names: (j['skill_name'] as Map?)?.cast<String, dynamic>() ?? const {},
        level: (j['level'] as num?)?.toInt() ?? 0,
        expires: j['cert_expires'] == null
            ? null
            : DateTime.parse(j['cert_expires'] as String),
      );

  final Map<String, dynamic> names;
  final int level;
  final DateTime? expires;

  String name(String lang) => (names[lang] ?? names['ar'] ?? '') as String;
}

/// What the phone keeps: the library (with its revision) and my lessons, read as the server gave
/// them, so the same parsing serves the network and the offline copy.
class TrainingData {
  const TrainingData({required this.library, required this.mine});

  factory TrainingData.fromJson(
    Map<String, dynamic> library,
    Map<String, dynamic> mine,
  ) => TrainingData(library: library, mine: mine);

  final Map<String, dynamic> library;
  final Map<String, dynamic> mine;

  String? get etag => library['_etag'] as String?;

  List<TrainingTopic> get topics => [
    for (final t in library['topics'] as List? ?? const [])
      TrainingTopic.fromJson(t as Map<String, dynamic>),
  ];

  /// The library's lessons and my own lessons (an assigned lesson outside my axes still reads).
  List<TrainingLesson> get lessons {
    final seen = <String>{};
    return [
      for (final l in [
        ...library['lessons'] as List? ?? const [],
        ...mine['lessons'] as List? ?? const [],
      ])
        if (seen.add((l as Map)['id'] as String))
          TrainingLesson.fromJson(l as Map<String, dynamic>),
    ];
  }

  List<TrainingAssignment> get assignments => [
    for (final a in mine['assignments'] as List? ?? const [])
      TrainingAssignment.fromJson(a as Map<String, dynamic>),
  ];

  List<TrainingAssignment> get suggested => [
    for (final a in mine['suggested'] as List? ?? const [])
      TrainingAssignment.fromJson(a as Map<String, dynamic>),
  ];

  List<TrainingCertificate> get certificates => [
    for (final c in mine['certificates'] as List? ?? const [])
      TrainingCertificate.fromJson(c as Map<String, dynamic>),
  ];

  int get doneThisYear => (mine['done_this_year'] as num?)?.toInt() ?? 0;
}

/// The library and the attempts that wait, sealed with the key of the missions' box (erased with it).
class TrainingBox {
  TrainingBox(BlobStore blobs, SecureStore secure)
    : _sealed = SealedBlobs(blobs, secure, MissionBox.keyName);

  final SealedBlobs _sealed;
  static const _library = 'training-library.bin';
  static const _mine = 'training-mine.bin';
  static const _attempts = 'training-attempts.bin';

  Future<TrainingData?> data() async {
    if (!await _sealed.opened()) return null;
    final library = await _sealed.readJson(_library);
    if (library is! Map<String, dynamic>) return null;
    final mine = await _sealed.readJson(_mine);
    return TrainingData(
      library: library,
      mine: mine is Map<String, dynamic> ? mine : const {},
    );
  }

  Future<void> save(TrainingData d) async {
    await _sealed.writeJson(_library, d.library);
    await _sealed.writeJson(_mine, d.mine);
  }

  Future<List<Map<String, dynamic>>> attempts() async {
    if (!await _sealed.opened()) return const [];
    final j = await _sealed.readJson(_attempts) as List? ?? const [];
    return [for (final a in j) (a as Map).cast<String, dynamic>()];
  }

  Future<void> saveAttempts(List<Map<String, dynamic>> rows) =>
      _sealed.writeJson(_attempts, rows);
}

final trainingBlobStoreProvider = Provider<BlobStore>(
  (ref) => FileBlobStore(folder: 'staff_training'),
);

final trainingBoxProvider = Provider<TrainingBox>(
  (ref) => TrainingBox(
    ref.watch(trainingBlobStoreProvider),
    ref.watch(secureStoreProvider),
  ),
);

/// The silent push of the library (`type: training`) received while the app is open.
final trainingPushes = StreamController<void>.broadcast();

@immutable
class TrainingState {
  const TrainingState({
    this.loading = false,
    this.hidden = false,
    this.offline = false,
    this.data,
    this.waiting = 0,
  });

  final bool loading;

  /// The administrator withheld it, or the account is not in the staff register.
  final bool hidden;

  /// The last refresh failed: the phone shows its offline copy.
  final bool offline;
  final TrainingData? data;

  /// Attempts kept on the phone until the server has them.
  final int waiting;

  TrainingState copyWith({
    bool? loading,
    bool? hidden,
    bool? offline,
    TrainingData? data,
    int? waiting,
  }) => TrainingState(
    loading: loading ?? this.loading,
    hidden: hidden ?? this.hidden,
    offline: offline ?? this.offline,
    data: data ?? this.data,
    waiting: waiting ?? this.waiting,
  );
}

/// The score of a quiz as the phone shows it at once (the server scores again).
({int pct, bool passed, List<int> review}) trainingScore(
  List<TrainingQuestion> asked,
  Map<String, int> choices,
  int passPct,
) {
  if (asked.isEmpty) return (pct: 0, passed: false, review: const []);
  var right = 0;
  final review = <int>{};
  for (final q in asked) {
    if (choices[q.id] == q.correct) {
      right++;
    } else if (q.paragraph != null) {
      review.add(q.paragraph!);
    }
  }
  final pct = (right * 100 / asked.length).round();
  return (pct: pct, passed: pct >= passPct, review: review.toList()..sort());
}

class TrainingController extends Notifier<TrainingState> {
  StaffApi get _api => ref.read(staffApiProvider);
  TrainingBox get _box => ref.read(trainingBoxProvider);
  Future<void>? _running;

  @override
  TrainingState build() => const TrainingState();

  /// The offline copy first, then the network (the library only when its revision changed).
  Future<void> load() =>
      _running ??= _load().whenComplete(() => _running = null);

  Future<void> _load() async {
    final kept = state.data ?? await _box.data();
    final waiting = (await _box.attempts()).length;
    state = state.copyWith(loading: true, data: kept, waiting: waiting);
    try {
      await _sendAttempts();
      final fresh = await _api.trainingLibraryJson(kept?.etag);
      final mine = await _api.trainingMineJson();
      final data = TrainingData(
        library: fresh ?? kept?.library ?? const {},
        mine: mine,
      );
      await _box.save(data);
      state = TrainingState(
        data: data,
        waiting: (await _box.attempts()).length,
      );
    } on CrewError catch (e) {
      // 403: the administrator withheld it (or no staff file); the copy is kept for a later reveal.
      state = TrainingState(
        hidden: e.status == 403 || e.status == 404,
        data: kept,
        waiting: waiting,
      );
    } on Object {
      state = TrainingState(offline: true, data: kept, waiting: waiting);
    }
  }

  Future<void> _sendAttempts() async {
    final rows = await _box.attempts();
    if (rows.isEmpty) return;
    final left = <Map<String, dynamic>>[];
    for (final a in rows) {
      try {
        await _api.trainingAttemptJson(a);
      } on CrewError {
        // Refused for good (the lesson withdrawn, no attempts left): not sent again.
      } on Object {
        left.add(a);
      }
    }
    await _box.saveAttempts(left);
  }

  /// Keeps the attempt on the phone, then tries to send it and refreshes my lessons.
  Future<void> answer(
    TrainingLesson lesson,
    List<TrainingQuestion> asked,
    Map<String, int> choices,
  ) async {
    final rows = await _box.attempts();
    rows.add({
      'lesson_id': lesson.id,
      'local_id': const Uuid().v4().replaceAll('-', ''),
      'taken_at': DateTime.now().toUtc().toIso8601String(),
      'practice': false,
      'answers': [
        for (final q in asked) {'question_id': q.id, 'choice': choices[q.id]},
      ],
    });
    await _box.saveAttempts(rows);
    state = state.copyWith(waiting: rows.length);
    unawaited(load());
  }
}

final trainingControllerProvider =
    NotifierProvider<TrainingController, TrainingState>(TrainingController.new);

String _lang(BuildContext context) =>
    Localizations.localeOf(context).languageCode;

/// «تكويني» on the shift and missions screens: my open lessons at a glance.
class TrainingCard extends ConsumerStatefulWidget {
  const TrainingCard({super.key});

  @override
  ConsumerState<TrainingCard> createState() => _TrainingCardState();
}

class _TrainingCardState extends ConsumerState<TrainingCard> {
  StreamSubscription<void>? _pushes;

  @override
  void initState() {
    super.initState();
    Future.microtask(
      () => ref.read(trainingControllerProvider.notifier).load(),
    );
    _pushes = trainingPushes.stream.listen(
      (_) => unawaited(ref.read(trainingControllerProvider.notifier).load()),
    );
  }

  @override
  void dispose() {
    unawaited(_pushes?.cancel());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(staffControllerProvider).me;
    final s = ref.watch(trainingControllerProvider);
    if (!(me?.shows('field_training') ?? true) || s.hidden || s.data == null) {
      return const SizedBox.shrink();
    }
    final l10n = AppLocalizations.of(context);
    final open = s.data!.assignments.where((a) => a.state == 'open').length;
    return NavCard(
      key: const Key('training-card'),
      icon: Icons.school,
      tone: Tone.teal,
      title: l10n.staffTrainingTitle,
      subtitle: open > 0 ? l10n.staffTrainingOpen(open) : l10n.staffTrainingSub,
      onTap: () => push(context, const TrainingScreen()),
    );
  }
}

class TrainingScreen extends ConsumerWidget {
  const TrainingScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(trainingControllerProvider);
    final d = s.data;
    final lang = _lang(context);
    final lessons = {
      for (final l in d?.lessons ?? const <TrainingLesson>[]) l.id: l,
    };
    final open = [
      for (final a in d?.assignments ?? const <TrainingAssignment>[])
        if (a.state == 'open') a,
    ];
    return Scaffold(
      appBar: StaffAppBar(
        title: l10n.staffTrainingTitle,
        subtitle: l10n.staffTrainingSub,
      ),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () =>
                  ref.read(trainingControllerProvider.notifier).load(),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (s.offline)
                    Pill(
                      l10n.staffTrainingOfflineCopy,
                      tone: Tone.amber,
                      icon: Icons.cloud_off,
                    ),
                  if (s.waiting > 0)
                    Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: Pill(
                        l10n.staffTrainingWaiting(s.waiting),
                        tone: Tone.amber,
                        icon: Icons.schedule_send,
                      ),
                    ),
                  if (d == null && s.loading)
                    const Padding(
                      padding: EdgeInsets.all(24),
                      child: Center(child: CircularProgressIndicator()),
                    ),
                  SectionTitle(l10n.staffTrainingAssigned),
                  if (open.isEmpty)
                    AppCard(child: Text(l10n.staffTrainingNoAssigned)),
                  for (final a in open)
                    if (lessons[a.lessonId] case final lesson?)
                      _AssignmentTile(assignment: a, lesson: lesson),
                  if (d != null && d.certificates.isNotEmpty) ...[
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffTrainingCertificates),
                    for (final c in d.certificates)
                      AppCard(
                        child: Text(
                          [
                            c.name(lang),
                            l10n.staffTrainingLevel(c.level),
                            if (c.expires != null)
                              l10n.staffTrainingCertUntil(
                                MaterialLocalizations.of(context)
                                    .formatMediumDate(c.expires!),
                              ),
                          ].join(' · '),
                        ),
                      ),
                  ],
                  if (d != null) ...[
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffTrainingLibrary),
                    _Library(data: d, lang: lang),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// The library by axis, as the training team ordered it, with the search box of the page (قاعدة
/// الأزرار): a word lists the lessons whose title, summary or axis holds it.
class _Library extends ConsumerStatefulWidget {
  const _Library({required this.data, required this.lang});

  final TrainingData data;
  final String lang;

  @override
  ConsumerState<_Library> createState() => _LibraryState();
}

class _LibraryState extends ConsumerState<_Library> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final searches =
        ref.watch(staffControllerProvider).me?.shows('field_training.search') ??
        true;
    final d = widget.data;
    final q = searches ? _q.trim() : '';
    final names = {for (final t in d.topics) t.id: t.name(widget.lang)};
    final found = [
      for (final l in d.lessons)
        if (matchesQuery(q, [
          l.title,
          l.summary,
          for (final id in l.topicIds) names[id],
        ]))
          l,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (searches) ListSearchField(onChanged: (v) => setState(() => _q = v)),
        if (q.isEmpty)
          ..._axes(context, d, null, widget.lang)
        else if (found.isEmpty)
          Text(AppLocalizations.of(context).listNoMatch)
        else
          for (final l in found) _lessonTile(context, l),
      ],
    );
  }

  Widget _lessonTile(BuildContext context, TrainingLesson l) => ListTile(
    key: Key('lesson-${l.id}'),
    leading: const Icon(Icons.menu_book),
    title: Text(l.title),
    subtitle: Text(
      AppLocalizations.of(context).staffTrainingMinutes(l.minutes),
    ),
    onTap: () => push(context, TrainingLessonScreen(lesson: l)),
  );

  /// The library by axis, as the training team ordered it.
  List<Widget> _axes(
    BuildContext context,
    TrainingData d,
    String? parent,
    String lang,
  ) {
    final topics = d.topics;
    final lessons = d.lessons;
    return [
      for (final t in topics)
        if (t.parentId == parent)
          ExpansionTile(
            key: Key('axis-${t.id}'),
            title: Text(t.name(lang)),
            childrenPadding: const EdgeInsetsDirectional.only(start: 16),
            children: [
              ..._axes(context, d, t.id, lang),
              for (final l in lessons)
                if (l.topicIds.contains(t.id)) _lessonTile(context, l),
            ],
          ),
    ];
  }
}

class _AssignmentTile extends StatelessWidget {
  const _AssignmentTile({required this.assignment, required this.lesson});

  final TrainingAssignment assignment;
  final TrainingLesson lesson;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final due = assignment.due;
    return NavCard(
      key: Key('assignment-${assignment.id}'),
      icon: Icons.assignment,
      tone: due != null && due.isBefore(DateTime.now()) ? Tone.red : Tone.navy,
      title: lesson.title,
      subtitle: [
        ?assignment.campaignTitle,
        if (due != null)
          l10n.staffTrainingDue(
            MaterialLocalizations.of(context).formatMediumDate(due),
          ),
        if (assignment.bestPct != null)
          l10n.staffTrainingBest(assignment.bestPct!),
      ].join(' · '),
      onTap: () => push(context, TrainingLessonScreen(lesson: lesson)),
    );
  }
}

class TrainingLessonScreen extends ConsumerWidget {
  const TrainingLessonScreen({super.key, required this.lesson});

  final TrainingLesson lesson;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final me = ref.watch(staffControllerProvider).me;
    final quiz = me?.shows('field_training.quiz') ?? true;
    return Scaffold(
      appBar: StaffAppBar(
        title: lesson.title,
        subtitle: l10n.staffTrainingMinutes(lesson.minutes),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (lesson.sim)
            const Align(
              alignment: AlignmentDirectional.centerStart,
              child: Pill('[SIM]', tone: Tone.amber),
            ),
          if (lesson.summary != null) ...[
            const SizedBox(height: 8),
            Text(lesson.summary!),
          ],
          for (final (i, p) in lesson.paragraphs.indexed) ...[
            const SizedBox(height: 16),
            if (p.title.isNotEmpty)
              Text(
                '${i + 1}. ${p.title}',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            const SizedBox(height: 4),
            Text(p.body),
          ],
          if (lesson.media.isNotEmpty) ...[
            const SizedBox(height: 16),
            SectionTitle(l10n.staffTrainingMedia),
            for (final m in lesson.media)
              NavCard(
                icon: m.kind == 'video'
                    ? Icons.play_circle
                    : Icons.picture_as_pdf,
                tone: Tone.sky,
                title: m.title,
                subtitle: m.kind == 'video'
                    ? l10n.staffTrainingVideo
                    : l10n.staffTrainingPdf,
                onTap: () => unawaited(_open(ref, m)),
              ),
          ],
          const SizedBox(height: 24),
          if (quiz && lesson.quizOpen && lesson.questions.isNotEmpty)
            FilledButton.icon(
              key: const Key('training-quiz'),
              icon: const Icon(Icons.quiz),
              label: Text(l10n.staffTrainingStartQuiz(lesson.passPct)),
              onPressed: () =>
                  push(context, TrainingQuizScreen(lesson: lesson)),
            )
          else if (quiz)
            AppCard(
              key: const Key('training-quiz-paused'),
              child: Text(l10n.staffTrainingQuizPaused),
            ),
        ],
      ),
    );
  }

  Future<void> _open(WidgetRef ref, TrainingMedia m) async {
    try {
      final j = await ref.read(staffApiProvider).trainingMediaJson(m.id);
      final url = Uri.tryParse(j['url'] as String? ?? '');
      if (url != null) {
        await launchUrl(url, mode: LaunchMode.externalApplication);
      }
    } on Object {
      // No network: the media needs one (the text of the lesson stays readable).
    }
  }
}

class TrainingQuizScreen extends ConsumerStatefulWidget {
  const TrainingQuizScreen({super.key, required this.lesson, this.random});

  final TrainingLesson lesson;
  final Random? random;

  @override
  ConsumerState<TrainingQuizScreen> createState() => _TrainingQuizScreenState();
}

class _TrainingQuizScreenState extends ConsumerState<TrainingQuizScreen> {
  late final List<TrainingQuestion> _asked;
  final _choices = <String, int>{};
  ({int pct, bool passed, List<int> review})? _score;

  @override
  void initState() {
    super.initState();
    final all = [...widget.lesson.questions]
      ..shuffle(widget.random ?? Random());
    _asked = all.take(widget.lesson.quizSize).toList();
  }

  Future<void> _submit() async {
    final score = trainingScore(_asked, _choices, widget.lesson.passPct);
    setState(() => _score = score);
    await ref
        .read(trainingControllerProvider.notifier)
        .answer(widget.lesson, _asked, _choices);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final score = _score;
    return Scaffold(
      appBar: StaffAppBar(
        title: l10n.staffTrainingQuiz,
        subtitle: widget.lesson.title,
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (score != null)
            AppCard(
              key: const Key('training-score'),
              child: Text(
                score.passed
                    ? l10n.staffTrainingPassed(score.pct)
                    : l10n.staffTrainingFailed(
                        score.pct,
                        widget.lesson.passPct,
                      ),
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
          for (final (i, q) in _asked.indexed) ...[
            const SizedBox(height: 12),
            Text(
              l10n.staffTrainingQuestion(i + 1, _asked.length),
              style: Theme.of(context).textTheme.labelLarge,
            ),
            Text(q.text, style: Theme.of(context).textTheme.titleMedium),
            for (final (k, o) in q.options.indexed)
              ListTile(
                key: Key('q${i}o$k'),
                leading: Icon(
                  score != null && k == q.correct
                      ? Icons.check_circle
                      : _choices[q.id] == k
                      ? Icons.radio_button_checked
                      : Icons.radio_button_unchecked,
                ),
                title: Text(o),
                selected: _choices[q.id] == k,
                onTap: score != null
                    ? null
                    : () => setState(() => _choices[q.id] = k),
              ),
            if (score != null &&
                _choices[q.id] != q.correct &&
                q.explanation != null)
              Text(l10n.staffTrainingWhy(q.explanation!)),
          ],
          const SizedBox(height: 24),
          if (score == null)
            FilledButton(
              key: const Key('training-submit'),
              onPressed: _choices.length == _asked.length ? _submit : null,
              child: Text(l10n.staffTrainingSubmit),
            ),
        ],
      ),
    );
  }
}
