import 'package:ehimaya/staff/prevention/prevention_store.dart';
import 'package:ehimaya/staff/staff_auth.dart';
import 'package:ehimaya/staff/training.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'staff_fakes.dart';

/// OS16 «تكويني»: the library by axis read offline, the quiz paused while its questions are under
/// update, an attempt kept on the phone until the server has it, and the library asked again only
/// when its revision changed.
Map<String, dynamic> _question(String id, {int paragraph = 0}) => {
  'id': id,
  'version': 1,
  'text': 'Question $id',
  'options': ['Right', 'Wrong'],
  'correct': 0,
  'explanation': 'Because $id',
  'paragraph': paragraph,
};

Map<String, dynamic> _lesson({bool quizOpen = true}) => {
  'id': 'l-1',
  'title': '[SIM] Stop the bleeding',
  'summary': null,
  'skill_keys': <String>[],
  'topic_ids': ['t-bleed'],
  'minutes': 8,
  'paragraphs': [
    {'title': 'Press', 'body': 'Press on the wound.'},
  ],
  'media': <Object>[],
  'questions': [_question('q1'), _question('q2'), _question('q3')],
  'pass_pct': 80,
  'quiz_size': 3,
  'max_attempts': 3,
  'quiz_open': quizOpen,
  'version': 1,
  'offline': true,
};

Map<String, dynamic> demoTraining({bool quizOpen = true}) => {
  'topics': [
    {
      'id': 't-aid',
      'parent_id': null,
      'name_ar': 'الإسعاف',
      'name_fr': 'Secourisme',
      'name_en': 'First aid',
      'sort': 1,
    },
    {
      'id': 't-bleed',
      'parent_id': 't-aid',
      'name_ar': 'النزيف',
      'name_fr': 'Hémorragies',
      'name_en': 'Bleeding',
      'sort': 1,
    },
  ],
  'lessons': [_lesson(quizOpen: quizOpen)],
  'media': <Object>[],
};

void main() {
  test('the phone scores at once and names the paragraphs to read again', () {
    final asked = [
      TrainingQuestion.fromJson(_question('a')),
      TrainingQuestion.fromJson(_question('b', paragraph: 2)),
    ];
    final s = trainingScore(asked, {'a': 0, 'b': 1}, 80);
    expect((s.pct, s.passed), (50, false));
    expect(s.review, [2]);
    expect(trainingScore(asked, {'a': 0, 'b': 0}, 80).passed, isTrue);
  });

  Future<FakeCrewServer> onShift() async => FakeCrewServer()
    ..shiftOpen = true
    ..trainingLibrary = demoTraining();

  testWidgets('the library by axis, a quiz taken offline and sent later', (
    tester,
  ) async {
    final server = await onShift();
    final store = await signedInStore();
    await StaffVault(store).setPin('123456', 'salt');
    final blobs = MemoryBlobStore();
    await pumpStaffApp(tester, server, store: store, trainingBlobs: blobs);
    await enterPin(tester, '123456');
    await tester.scrollUntilVisible(
      find.byKey(const Key('training-card')),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(find.byKey(const Key('training-card')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('First aid'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Bleeding'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('lesson-l-1')));
    await tester.pumpAndSettle();
    expect(find.text('Press on the wound.'), findsOneWidget);

    // The network goes: the quiz is answered all the same and waits on the phone.
    server.down = true;
    await tester.tap(find.byKey(const Key('training-quiz')));
    await tester.pumpAndSettle();
    for (var i = 0; i < 3; i++) {
      await tester.tap(find.byKey(Key('q${i}o0')));
      await tester.pump();
    }
    await tester.tap(find.byKey(const Key('training-submit')));
    await tester.pumpAndSettle();
    expect(find.text('Passed: 100%'), findsOneWidget);
    expect(server.trainingAttempts, isEmpty);

    // Back on the network, the attempt goes once; the unchanged library is not fetched again.
    server.down = false;
    final fetches = server.trainingLibraryFetches;
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.drag(find.byType(RefreshIndicator), const Offset(0, 400));
    await tester.pumpAndSettle();
    expect(server.trainingAttempts, hasLength(1));
    expect(server.trainingLibraryFetches, fetches);
  });

  testWidgets(
    'a lesson whose questions are under update reads, its quiz waits',
    (tester) async {
      final server = await onShift()
        ..trainingLibrary = demoTraining(quizOpen: false);
      final store = await signedInStore();
      await StaffVault(store).setPin('123456', 'salt');
      await pumpStaffApp(tester, server, store: store);
      await enterPin(tester, '123456');
      await tester.scrollUntilVisible(
        find.byKey(const Key('training-card')),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.byKey(const Key('training-card')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('First aid'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Bleeding'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('lesson-l-1')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('training-quiz')), findsNothing);
      expect(find.byKey(const Key('training-quiz-paused')), findsOneWidget);
    },
  );

  testWidgets('withheld by the administrator: no card', (tester) async {
    final server = FakeCrewServer()..shiftOpen = true;
    final store = await signedInStore();
    await StaffVault(store).setPin('123456', 'salt');
    await pumpStaffApp(tester, server, store: store);
    await enterPin(tester, '123456');
    expect(
      find.byKey(const Key('training-card'), skipOffstage: false),
      findsNothing,
    );
  });
}
