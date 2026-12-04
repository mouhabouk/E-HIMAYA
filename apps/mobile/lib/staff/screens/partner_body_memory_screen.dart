import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/list_search.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../partner_body_models.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';

/// The closed axes opened to the body, asked again on every pull.
final bodyMemoryProvider = FutureProvider.autoDispose<List<BodyMemoryAxis>>(
  (ref) => ref.read(staffApiProvider).bodyMemory(),
);

/// Yamen 2026-12-04: «the commander opens the closed axis when he is asked, read-only, for reference: a national
/// memory for the bodies». The body reads the closing record of each axis opened to it (its figures, its duration and
/// its summary); nothing here changes it. Search follows the catalogue key `partner_body_memory.search`.
class PartnerBodyMemoryScreen extends ConsumerStatefulWidget {
  const PartnerBodyMemoryScreen({super.key, required this.me});

  final BodyMe me;

  @override
  ConsumerState<PartnerBodyMemoryScreen> createState() =>
      _PartnerBodyMemoryScreenState();
}

class _PartnerBodyMemoryScreenState
    extends ConsumerState<PartnerBodyMemoryScreen> {
  String _q = '';

  String _date(DateTime d) {
    final l = d.toLocal();
    String two(int n) => n.toString().padLeft(2, '0');
    return '${l.year}-${two(l.month)}-${two(l.day)}';
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(bodyMemoryProvider);
    final data = async.asData?.value;
    final rows = [
      for (final a in data ?? const <BodyMemoryAxis>[])
        if (matchesQuery(_q, [a.number, a.name, a.summary])) a,
    ];
    return Scaffold(
      appBar: StaffAppBar(
        title: l10n.bodyMemoryOpen,
        subtitle: widget.me.bodyName,
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          await ref
              .refresh(bodyMemoryProvider.future)
              .then<void>((_) {}, onError: (_) {});
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              l10n.bodyMemoryIntro,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 12),
            if (widget.me.shows('partner_body_memory.search'))
              ListSearchField(onChanged: (v) => setState(() => _q = v)),
            if (async.isLoading && data == null)
              const Center(child: CircularProgressIndicator()),
            if (async.hasError)
              AppCard(
                key: const Key('memory-error'),
                color: Tone.amber.colors(context).tint,
                child: Text(l10n.staffOffline),
              ),
            if (data != null && rows.isEmpty)
              Text(l10n.bodyMemoryEmpty, key: const Key('memory-empty')),
            for (final a in rows)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: AppCard(
                  key: Key('memory-axis-${a.axisId}'),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${a.number} · ${a.name}',
                        style: Theme.of(context).textTheme.titleSmall,
                      ),
                      if (a.closure == 'partial') ...[
                        const SizedBox(height: 4),
                        Pill(l10n.bodyMemoryPartial, tone: Tone.amber),
                      ],
                      const SizedBox(height: 4),
                      Text(
                        '${_date(a.openedAt)} → '
                        '${a.closedAt == null ? '—' : _date(a.closedAt!)}'
                        '${a.hours == null ? '' : ' · ${l10n.bodyMemoryHours(a.hours!.toStringAsFixed(1))}'}',
                      ),
                      const SizedBox(height: 4),
                      Text(
                        l10n.bodyMemoryFigures(
                          a.figure('incidents'),
                          a.figure('deceased'),
                          a.figure('injured'),
                          a.figure('rescued'),
                          a.figure('evacuated'),
                        ),
                      ),
                      if (a.summary != null && a.summary!.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Text(a.summary!),
                      ],
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
