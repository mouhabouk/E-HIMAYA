import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../partner_body_models.dart';
import '../staff_api.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';
import '../staff_push.dart' show bodyDirectivePushes;
import 'partner_body_members_screen.dart';
import 'partner_body_memory_screen.dart';
import 'partner_body_requests_screen.dart';
import 'partner_body_seats_screen.dart';

/// The member and the directives of its body, asked again on every pull.
final partnerBodyProvider =
    FutureProvider.autoDispose<(BodyMe, List<BodyDirective>)>((ref) async {
      final api = ref.read(staffApiProvider);
      final me = await api.bodyMe();
      return (me, await api.bodyDirectives());
    });

const _tones = {
  'issued': Tone.navy,
  'received': Tone.sky,
  'in_progress': Tone.amber,
  'done': Tone.green,
  'failed': Tone.red,
};

/// Crisis management, phase 3: a partner body's member reads the directives given to its body
/// (for all the bodies, or listing it) and records their receipt and execution itself.
class PartnerBodyScreen extends ConsumerStatefulWidget {
  const PartnerBodyScreen({super.key, this.links = true});

  /// The buttons to the members, the representations and the memory; the partner app («ء-حماية
  /// شريك») shows them as its own tabs instead.
  final bool links;

  @override
  ConsumerState<PartnerBodyScreen> createState() => _PartnerBodyScreenState();
}

class _PartnerBodyScreenState extends ConsumerState<PartnerBodyScreen> {
  String? _busy;
  String? _error;
  StreamSubscription<void>? _pushes;

  @override
  void initState() {
    super.initState();
    // Phase 3b: a new directive pushed while the window is open shows at once.
    _pushes = bodyDirectivePushes.stream.listen(
      (_) => ref.invalidate(partnerBodyProvider),
    );
  }

  @override
  void dispose() {
    unawaited(_pushes?.cancel());
    super.dispose();
  }

  Future<void> _record(BodyDirective d, String status) async {
    setState(() {
      _busy = d.id;
      _error = null;
    });
    try {
      await ref.read(staffApiProvider).recordBodyStatus(d.id, status);
      ref.invalidate(partnerBodyProvider);
    } on CrewError catch (e) {
      setState(() => _error = e.code);
    } on Object {
      setState(() => _error = 'network');
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = ref.read(staffControllerProvider.notifier);
    final async = ref.watch(partnerBodyProvider);
    final data = async.asData?.value;
    final me = data?.$1;
    final directives = data?.$2 ?? const <BodyDirective>[];
    final canRecord = me?.shows('partner_body_app.receipt') ?? false;
    final failure = async.error;
    return Scaffold(
      appBar: StaffAppBar(
        title: me?.bodyName ?? l10n.bodyAppTitle,
        subtitle: me?.fullName,
        actions: [
          PopupMenuButton<String>(
            key: const Key('staff-menu'),
            onSelected: (_) => unawaited(c.signOut()),
            itemBuilder: (_) => [
              PopupMenuItem(value: 'out', child: Text(l10n.staffSignOut)),
            ],
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          // A refused or failed reload shows on the screen (the error card), not as an exception.
          await ref
              .refresh(partnerBodyProvider.future)
              .then<void>((_) {}, onError: (_) {});
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              l10n.bodyAppIntro,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 12),
            // Phase 3c: the member named accounts manager keeps the body's list of members.
            if (widget.links &&
                me != null &&
                me.accountsManager &&
                me.shows('partner_body_members'))
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: OutlinedButton.icon(
                  key: const Key('body-members-open'),
                  onPressed: () => unawaited(
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => PartnerBodyMembersScreen(me: me),
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.group_outlined),
                  label: Text(l10n.bodyMembersOpen),
                ),
              ),
            // «ء-حماية شريك» phase 2: the requests in every direction (the same screen as the app's tab).
            if (widget.links && me != null && me.shows('partner_body_requests'))
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: OutlinedButton.icon(
                  key: const Key('body-requests-open'),
                  onPressed: () => unawaited(
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => PartnerBodyRequestsScreen(me: me),
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.swap_horiz),
                  label: Text(l10n.bodyRequestsOpen),
                ),
              ),
            // 0156: the member's representation in the crisis committee (reports routed, updates).
            if (widget.links && me != null && me.shows('partner_body_seats'))
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: OutlinedButton.icon(
                  key: const Key('body-seats-open'),
                  onPressed: () => unawaited(
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => PartnerBodySeatsScreen(me: me),
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.groups_outlined),
                  label: Text(l10n.bodySeatsOpen),
                ),
              ),
            // Yamen 2026-12-04: the closed axes the commander opened to the body, read-only.
            if (widget.links && me != null && me.shows('partner_body_memory'))
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: OutlinedButton.icon(
                  key: const Key('body-memory-open'),
                  onPressed: () => unawaited(
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => PartnerBodyMemoryScreen(me: me),
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.history_edu_outlined),
                  label: Text(l10n.bodyMemoryOpen),
                ),
              ),
            if (async.isLoading && data == null)
              const Center(child: CircularProgressIndicator()),
            if (failure != null)
              AppCard(
                key: const Key('body-error'),
                color: Tone.amber.colors(context).tint,
                child: Text(
                  failure is CrewError &&
                          failure.code == 'body_account_inactive'
                      ? l10n.bodyAppInactive
                      : l10n.staffOffline,
                ),
              ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(
                  l10n.bodyAppRefused(_error!),
                  key: const Key('body-record-error'),
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ),
            if (data != null && directives.isEmpty)
              Text(l10n.bodyAppEmpty, key: const Key('body-empty')),
            for (final d in directives)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: AppCard(
                  key: Key('body-directive-${d.id}'),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        children: [
                          Pill(
                            d.kind == 'decision'
                                ? l10n.bodyAppDecision
                                : l10n.bodyAppRecommendation,
                            tone: d.kind == 'decision' ? Tone.red : Tone.orange,
                          ),
                          Pill(
                            _statusLabel(l10n, d.status),
                            tone: _tones[d.status] ?? Tone.slate,
                          ),
                          Text('${d.axisNumber} · ${d.number}'),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(d.text),
                      if (d.subUnit != null) ...[
                        const SizedBox(height: 4),
                        Text(l10n.bodyAppSubUnit(d.subUnit!)),
                      ],
                      if (canRecord && d.open) ...[
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            for (final s in bodyStatuses)
                              if (s != d.status)
                                OutlinedButton(
                                  key: Key('body-${d.id}-$s'),
                                  onPressed: _busy == null
                                      ? () => unawaited(_record(d, s))
                                      : null,
                                  child: Text(_statusLabel(l10n, s)),
                                ),
                          ],
                        ),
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

String _statusLabel(AppLocalizations l10n, String status) => switch (status) {
  'received' => l10n.bodyAppReceived,
  'in_progress' => l10n.bodyAppInProgress,
  'done' => l10n.bodyAppDone,
  'failed' => l10n.bodyAppFailed,
  _ => l10n.bodyAppIssued,
};
