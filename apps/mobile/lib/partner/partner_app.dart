import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../core/ui/brand.dart';
import '../core/ui/components.dart';
import '../core/ui/map_controls.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import '../staff/partner_body_models.dart';
import '../staff/screens/partner_body_members_screen.dart';
import '../staff/screens/partner_body_memory_screen.dart';
import '../staff/screens/partner_body_requests_screen.dart';
import '../staff/screens/partner_body_screen.dart';
import '../staff/screens/partner_body_seats_screen.dart';
import '../staff/staff_app.dart';
import '../staff/staff_chrome.dart';
import '../staff/staff_controller.dart';

/// «ء-حماية شريك» (PTN-V phase 1, Yamen 2026-12-06): the partner body's own app. One account, one
/// source: the same /body routes, sign-in, PIN and screens as the body's window of the staff app,
/// laid out in four tabs, each held by a catalogue key (`partner_app.*`) the system administrator
/// reveals or withholds.
class PartnerHome extends ConsumerWidget {
  const PartnerHome({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final phase = ref.watch(staffControllerProvider.select((s) => s.phase));
    return switch (phase) {
      StaffPhase.loading => const Scaffold(
        body: Center(child: CircularProgressIndicator()),
      ),
      StaffPhase.signedOut ||
      StaffPhase.signingIn => const SignInScreen(partner: true),
      StaffPhase.setPin => const PinScreen(create: true),
      StaffPhase.locked => const PinScreen(create: false),
      StaffPhase.partnerBody => const PartnerShell(),
      // A crew or inspector account signed in here: this app is the partner bodies' only.
      _ => const PartnerOnlyScreen(),
    };
  }
}

/// Shown to an account that is not a partner body member's.
class PartnerOnlyScreen extends ConsumerWidget {
  const PartnerOnlyScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: StaffAppBar(title: l10n.partnerAppTitle),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Center(child: BrandLogo(size: 72)),
          const SizedBox(height: 16),
          Text(
            l10n.partnerOnlyTitle,
            key: const Key('partner-only'),
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 8),
          Text(l10n.partnerOnlyBody, textAlign: TextAlign.center),
          const SizedBox(height: 24),
          OutlinedButton.icon(
            key: const Key('partner-only-sign-out'),
            onPressed: () =>
                unawaited(ref.read(staffControllerProvider.notifier).signOut()),
            icon: const Icon(Icons.logout),
            label: Text(l10n.staffSignOut),
          ),
        ],
      ),
    );
  }
}

/// The four tabs: requests, map, directives, my account.
enum PartnerTab { requests, map, directives, account }

extension on PartnerTab {
  /// The catalogue key of the tab, and of the page whose routes it reads.
  String get key => 'partner_app.$name';

  String? get page => switch (this) {
    PartnerTab.requests => 'partner_body_requests',
    PartnerTab.map => 'partner_body_seats',
    PartnerTab.directives => 'partner_body_app',
    PartnerTab.account => null,
  };

  bool shownTo(BodyMe me) => me.shows(key) && (page == null || me.shows(page!));

  IconData get icon => switch (this) {
    PartnerTab.requests => Icons.inbox_outlined,
    PartnerTab.map => Icons.map_outlined,
    PartnerTab.directives => Icons.assignment_outlined,
    PartnerTab.account => Icons.account_circle_outlined,
  };

  String label(AppLocalizations l10n) => switch (this) {
    PartnerTab.requests => l10n.partnerTabRequests,
    PartnerTab.map => l10n.partnerTabMap,
    PartnerTab.directives => l10n.partnerTabDirectives,
    PartnerTab.account => l10n.partnerTabAccount,
  };
}

/// The body's tabs, the ones the administrator left shown to the member.
class PartnerShell extends ConsumerStatefulWidget {
  const PartnerShell({super.key});

  @override
  ConsumerState<PartnerShell> createState() => _PartnerShellState();
}

class _PartnerShellState extends ConsumerState<PartnerShell> {
  PartnerTab _tab = PartnerTab.requests;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(partnerBodyProvider);
    final me = async.asData?.value.$1;
    if (me == null) {
      // Loading, offline or refused: the directives window already shows each case.
      return const PartnerBodyScreen(links: false);
    }
    final tabs = [
      for (final t in PartnerTab.values)
        if (t.shownTo(me)) t,
    ];
    if (tabs.isEmpty) {
      return Scaffold(
        appBar: StaffAppBar(title: me.bodyName, subtitle: me.fullName),
        body: Padding(
          padding: const EdgeInsets.all(20),
          child: Text(l10n.partnerNoTabs, key: const Key('partner-no-tabs')),
        ),
      );
    }
    final tab = tabs.contains(_tab) ? _tab : tabs.first;
    final body = switch (tab) {
      PartnerTab.requests => PartnerBodyRequestsScreen(
        me: me,
        // The representations in the crisis committee stay one tap away (the same screen).
        extra: me.shows('partner_body_seats')
            ? Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: OutlinedButton.icon(
                  key: const Key('partner-seats-open'),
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
              )
            : null,
      ),
      PartnerTab.map => PartnerMapScreen(me: me),
      PartnerTab.directives => const PartnerBodyScreen(links: false),
      PartnerTab.account => PartnerAccountScreen(me: me),
    };
    return Scaffold(
      body: Column(
        children: [
          // The body's own colour, a band under the royal frame: the frame stays the platform's, the band says whose app it is.
          SafeArea(
            bottom: false,
            child: Container(
              key: const Key('partner-colour-band'),
              height: 6,
              color: me.tone.colors(context).fill,
            ),
          ),
          Expanded(
            child: MediaQuery.removePadding(
              context: context,
              removeTop: true,
              child: body,
            ),
          ),
        ],
      ),
      bottomNavigationBar: tabs.length < 2
          ? null
          : NavigationBar(
              key: const Key('partner-tabs'),
              selectedIndex: tabs.indexOf(tab),
              onDestinationSelected: (i) => setState(() => _tab = tabs[i]),
              destinations: [
                for (final t in tabs)
                  NavigationDestination(
                    key: Key('partner-tab-${t.name}'),
                    icon: Icon(t.icon),
                    label: t.label(l10n),
                  ),
              ],
            ),
    );
  }
}

/// Every intervention routed to the body's representations, on one list for the map.
final partnerRoutedProvider = FutureProvider.autoDispose<List<BodyRouted>>((
  ref,
) async {
  final api = ref.read(staffApiProvider);
  final out = <BodyRouted>[];
  for (final seat in await api.bodySeats()) {
    out.addAll(await api.bodySeatIncidents(seat.id));
  }
  return out;
});

/// The map tab: the interventions routed to the body only (Yamen 2026-12-05: a body sees our
/// teams' positions only on a request addressed to it, PTN-03).
class PartnerMapScreen extends ConsumerWidget {
  const PartnerMapScreen({super.key, required this.me});

  final BodyMe me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(partnerRoutedProvider);
    final placed = [
      for (final r in async.asData?.value ?? const <BodyRouted>[])
        if (r.lat != null && r.lon != null) r,
    ];
    final red = Tone.red.colors(context).fill;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.partnerTabMap, subtitle: me.bodyName),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Text(l10n.partnerMapIntro),
          ),
          if (async.isLoading && !async.hasValue)
            const LinearProgressIndicator(),
          if (async.hasError)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: AppCard(
                color: Tone.amber.colors(context).tint,
                child: Text(l10n.staffOffline),
              ),
            ),
          if (async.hasValue && placed.isEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(
                l10n.partnerMapEmpty,
                key: const Key('partner-map-empty'),
              ),
            ),
          Expanded(
            child: Semantics(
              label: l10n.partnerTabMap,
              child: FlutterMap(
                key: const Key('partner-map'),
                options: MapOptions(
                  // Tunisia as a whole until the first routed intervention.
                  initialCenter: placed.isEmpty
                      ? const LatLng(34.0, 9.5)
                      : LatLng(placed.first.lat!, placed.first.lon!),
                  initialZoom: placed.isEmpty ? 6 : 11,
                  interactionOptions: const InteractionOptions(
                    flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                  ),
                ),
                children: [
                  const MapBase(),
                  MarkerLayer(
                    markers: [
                      for (final r in placed)
                        Marker(
                          point: LatLng(r.lat!, r.lon!),
                          width: 36,
                          height: 36,
                          child: Tooltip(
                            message: bodyCategoryLabel(l10n, r.category),
                            child: Icon(
                              Icons.location_on,
                              key: Key('partner-map-${r.incidentId}'),
                              color: red,
                              size: 36,
                            ),
                          ),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// My account: the member and its body, the members list (accounts manager) and the memory of
/// the closed axes, the same screens as the staff app's window.
class PartnerAccountScreen extends ConsumerWidget {
  const PartnerAccountScreen({super.key, required this.me});

  final BodyMe me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    void open(Widget screen) => unawaited(
      Navigator.of(context)
          .push(MaterialPageRoute<void>(builder: (_) => screen)),
    );
    return Scaffold(
      appBar: StaffAppBar(title: l10n.partnerTabAccount, subtitle: me.bodyName),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          AppCard(
            key: const Key('partner-account-card'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${l10n.partnerAccountBody}: ${me.bodyName}'),
                if (me.subUnit != null) Text(me.subUnit!),
                const SizedBox(height: 8),
                Text('${l10n.partnerAccountMember}: ${me.fullName}'),
                if (me.title != null) Text(me.title!),
              ],
            ),
          ),
          const SizedBox(height: 12),
          if (me.accountsManager && me.shows('partner_body_members'))
            ListTile(
              key: const Key('partner-members-open'),
              leading: const Icon(Icons.group_outlined),
              title: Text(l10n.bodyMembersOpen),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => open(PartnerBodyMembersScreen(me: me)),
            ),
          if (me.shows('partner_body_memory'))
            ListTile(
              key: const Key('partner-memory-open'),
              leading: const Icon(Icons.history_edu_outlined),
              title: Text(l10n.bodyMemoryOpen),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => open(PartnerBodyMemoryScreen(me: me)),
            ),
          const Divider(),
          ListTile(
            key: const Key('partner-sign-out'),
            leading: const Icon(Icons.logout),
            title: Text(l10n.staffSignOut),
            onTap: () =>
                unawaited(ref.read(staffControllerProvider.notifier).signOut()),
          ),
        ],
      ),
    );
  }
}
