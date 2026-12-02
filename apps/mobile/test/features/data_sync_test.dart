import 'package:ehimaya/features/admin/data_sync.dart';
import 'package:ehimaya/features/institution/institution_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../helpers/fake_http.dart';
import '../helpers/phase5_fixtures.dart';

void main() {
  testWidgets(
    'Data sync: an institution card changed elsewhere is read again on the period',
    (tester) async {
      var answers = 0;
      var cardReads = 0;
      final adapter = FakeAdapter((r) {
        if (r.path == '/api/v1/sync/changes') {
          answers++;
          return FakeResponse(
            200,
            json: {
              'cursor': '$answers.0',
              'items': [
                if (answers > 1) {'kind': 'org', 'id': 'o1'},
              ],
              'rule': {'every_s': 60, 'on': true},
              'reset': answers == 1,
            },
          );
        }
        if (r.path == '/api/v1/orgs/o1') cardReads++;
        return const FakeResponse(404, json: {'detail': 'not_found'});
      });
      final c = await phase5Container(adapter);
      await tester.pumpWidget(
        UncontrolledProviderScope(
          container: c,
          child: MaterialApp(
            home: DataSyncFollower(
              child: Consumer(
                builder: (context, ref, _) {
                  ref.watch(orgCardProvider('o1'));
                  return const SizedBox();
                },
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(answers, 1);
      expect(cardReads, 1);

      // The administrator's period passes: the change is read, the card is reloaded.
      await tester.pump(const Duration(seconds: 61));
      await tester.pumpAndSettle();
      expect(answers, 2);
      final second = adapter.requests.lastWhere(
        (r) => r.path == '/api/v1/sync/changes',
      );
      expect(second.uri.queryParameters['surface'], 'citizen_app');
      expect(second.uri.queryParameters['since'], '1.0');
      expect(cardReads, 2);

      await tester.pumpWidget(const SizedBox());
    },
  );
}
