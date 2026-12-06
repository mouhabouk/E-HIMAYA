import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/http/ehimaya_api.dart';
import '../../core/settings/settings_controller.dart';
import '../../l10n/app_localizations.dart';
import '../admin/app_features.dart';
import '../institution/institution_providers.dart' show urlOpenerProvider;
import 'booklet_models.dart';

/// `GET /api/v1/booklets`: the awareness booklets the caller may open. Empty, or failing (no
/// network, the axis stopped), the section stays out of the screen.
final bookletsProvider = FutureProvider.autoDispose<List<Booklet>>(
  (ref) => ref.watch(apiProvider).booklets(),
  retry: (_, _) => null,
);

/// Awareness booklets in the emergency centre (Yamen 2026-12-06): «شركاء في الوقاية» and the
/// facilitator's guide, printed PDFs (a tap) and Word files (the Word button) opened outside the app. The system administrator hides the
/// whole section (`citizen_booklets`) or one booklet (`citizen_booklets.<key>`).
class BookletsSection extends ConsumerWidget {
  const BookletsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final open = ref.watch(appFeaturesProvider).value ?? const AppFeatures();
    if (!open.shows('citizen_booklets')) return const SizedBox.shrink();
    final items = [
      for (final b in ref.watch(bookletsProvider).value ?? const <Booklet>[])
        if (open.shows('citizen_booklets.${b.key}')) b,
    ];
    if (items.isEmpty) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final lang = ref.watch(localeCodeProvider);
    final theme = Theme.of(context);
    return Column(
      key: const Key('guide-booklets'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 20),
        Semantics(
          header: true,
          child: Text(l10n.bookletsTitle, style: theme.textTheme.titleMedium),
        ),
        const SizedBox(height: 4),
        Text(l10n.bookletsIntro, style: theme.textTheme.bodySmall),
        const SizedBox(height: 8),
        for (final b in items)
          Card(
            child: ListTile(
              key: Key('booklet-${b.key}'),
              minTileHeight: 72,
              leading: const Icon(Icons.menu_book_rounded),
              title: Text(b.titleFor(lang)),
              subtitle: Text(
                '${b.audienceFor(lang)}\n'
                '${l10n.bookletsMeta(b.pages, b.sizeMb)}',
              ),
              isThreeLine: true,
              trailing: b.wordUrl == null
                  ? const Icon(Icons.download_rounded)
                  : TextButton(
                      key: Key('booklet-${b.key}-word'),
                      onPressed: () => _open(context, ref, b, word: true),
                      child: Text(l10n.bookletsWord),
                    ),
              onTap: () => _open(context, ref, b),
            ),
          ),
      ],
    );
  }

  static Future<void> _open(
    BuildContext context,
    WidgetRef ref,
    Booklet b, {
    bool word = false,
  }) async {
    final l10n = AppLocalizations.of(context);
    final api = ref.read(apiProvider);
    final ok = await ref.read(urlOpenerProvider)(api.bookletUrl(b, word: word));
    if (!ok && context.mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(l10n.bookletsOpenFailed)));
    }
  }
}
