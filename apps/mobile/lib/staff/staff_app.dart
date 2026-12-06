import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart' show ScrollCacheExtent;
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/settings/settings_controller.dart';
import '../core/ui/brand.dart';
import '../core/ui/components.dart';
import '../core/ui/theme.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import '../partner/partner_app.dart';
import 'inspect/inspect_screens.dart';
import 'prevention/visits_screen.dart';
import 'screens/field_flow.dart';
import 'screens/missions_screen.dart';
import 'screens/partner_body_screen.dart';
import 'screens/shift_screen.dart';
import 'staff_chrome.dart';
import 'staff_config.dart';
import 'staff_controller.dart';
import 'staff_sync.dart';

/// Opens a link in the phone's browser (the sign-in page). Overridden in tests.
final staffLauncherProvider = Provider<Future<bool> Function(Uri)>(
  (ref) =>
      (uri) => launchUrl(uri, mode: LaunchMode.externalApplication),
);

/// Staff app of the civil protection's team leaders (phase P4a, F-STF-01..05) and of the
/// prevention inspectors (phase P4c, F-STF-06).
class StaffApp extends ConsumerStatefulWidget {
  const StaffApp({super.key, this.clock = DateTime.now, this.partner = false});

  final DateTime Function() clock;

  /// «ء-حماية شريك» (PTN-V phase 1): the same app, sign-in and PIN for the partner bodies' own
  /// flavor (lib/main_partners.dart); its home is the body's four tabs ([PartnerHome]).
  final bool partner;

  @override
  ConsumerState<StaffApp> createState() => _StaffAppState();
}

class _StaffAppState extends ConsumerState<StaffApp>
    with WidgetsBindingObserver {
  DateTime? _hiddenAt;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) {
    if (s == AppLifecycleState.paused || s == AppLifecycleState.hidden) {
      _hiddenAt ??= widget.clock();
    } else if (s == AppLifecycleState.resumed) {
      final since = _hiddenAt;
      _hiddenAt = null;
      final c = ref.read(staffControllerProvider.notifier);
      if (since != null &&
          widget.clock().difference(since) >= StaffConfig.lockAfter) {
        c.lock();
      } else {
        unawaited(c.poll());
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final settings = ref.watch(settingsProvider);
    return MaterialApp(
      onGenerateTitle: (context) => widget.partner
          ? AppLocalizations.of(context).partnerAppTitle
          : AppLocalizations.of(context).staffAppTitle,
      debugShowCheckedModeBanner: false,
      locale: settings.locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      theme: buildTheme(Brightness.light, settings.palette),
      darkTheme: buildTheme(Brightness.dark, settings.palette),
      themeMode: settings.themeMode,
      builder: (context, child) => BrandFrame(
        palette: settings.palette,
        child: child ?? const SizedBox.shrink(),
      ),
      home: widget.partner ? const PartnerHome() : const StaffHome(),
    );
  }
}

class StaffHome extends ConsumerWidget {
  const StaffHome({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final phase = ref.watch(staffControllerProvider.select((s) => s.phase));
    final l10n = AppLocalizations.of(context);
    // The tracking notification and the mission channel, in the leader's language.
    ref.read(staffControllerProvider.notifier).labels = (
      title: l10n.staffTrackingTitle,
      text: l10n.staffTrackingText,
      channel: l10n.staffMissionChannel,
    );
    final screen = switch (phase) {
      StaffPhase.loading => const Scaffold(
        body: Center(child: CircularProgressIndicator()),
      ),
      StaffPhase.signedOut || StaffPhase.signingIn => const SignInScreen(),
      StaffPhase.setPin => const PinScreen(create: true),
      StaffPhase.locked => const PinScreen(create: false),
      StaffPhase.noShift => const ShiftScreen(),
      StaffPhase.onShift => const MissionsScreen(),
      StaffPhase.prevention => const PreventionVisitsScreen(home: true),
      StaffPhase.charter => const CharterScreen(),
      StaffPhase.partnerBody => const PartnerBodyScreen(),
    };
    // Data sync: followed while signed in and unlocked.
    return phase == StaffPhase.onShift || phase == StaffPhase.prevention
        ? StaffSyncFollower(child: screen)
        : screen;
  }
}

/// F-STF-01: the leader signs in on the phone's browser with password and second factor; the
/// app only shows the code and waits.
class SignInScreen extends ConsumerWidget {
  const SignInScreen({super.key, this.partner = false});

  /// The partner app: a body's member signs in with its account only (no agent activation, no
  /// inspector).
  final bool partner;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final c = ref.read(staffControllerProvider.notifier);
    final code = s.phase == StaffPhase.signingIn ? s.code : null;
    final reason = switch (s.reason) {
      SignOutReason.wiped => l10n.staffWiped,
      SignOutReason.pinFailures => l10n.staffPinWiped,
      SignOutReason.refused => l10n.staffSignInRefused,
      SignOutReason.expired => l10n.staffSignInExpired,
      SignOutReason.none => s.offline ? l10n.staffOffline : null,
    };
    return Scaffold(
      appBar: StaffAppBar(
        title: partner ? l10n.partnerAppTitle : l10n.staffAppTitle,
      ),
      body: ListView(
        padding: const EdgeInsets.all(20),
        scrollCacheExtent: const ScrollCacheExtent.pixels(2000),
        children: [
          const Center(child: BrandLogo(size: 72)),
          const SizedBox(height: 16),
          Text(
            l10n.staffSignInTitle,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          Text(l10n.staffSignInBody, textAlign: TextAlign.center),
          if (reason != null) ...[
            const SizedBox(height: 16),
            AppCard(
              key: const Key('staff-signout-reason'),
              color: Tone.amber.colors(context).tint,
              child: Text(reason),
            ),
          ],
          const SizedBox(height: 24),
          if (code == null) ...[
            // Phase F: agents activate the phone with their number and the room chief's code;
            // officers with an account of the identity provider sign in on the browser.
            if (!partner) ...[
              const ActivationCard(),
              const SizedBox(height: 16),
            ],
            Text(l10n.staffSignInAccount, textAlign: TextAlign.center),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              key: const Key('staff-sign-in'),
              style: OutlinedButton.styleFrom(
                minimumSize: const Size.fromHeight(52),
              ),
              onPressed: s.busy ? null : () => unawaited(c.signIn()),
              icon: const Icon(Icons.login),
              label: Text(l10n.staffSignIn),
            ),
            // Phase I3: the inspectors of the general inspectorate have their own account.
            if (!partner) ...[
              const SizedBox(height: 24),
              const Divider(),
              ListTile(
                key: const Key('open-inspector'),
                leading: const IconTile(Icons.verified, tone: Tone.navy),
                title: Text(l10n.inspOpen),
                subtitle: Text(l10n.inspOpenHelp),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => openInspector(context),
              ),
            ],
          ] else ...[
            Text(l10n.staffCodeIntro, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            Semantics(
              label: l10n.staffCodeSemantics(code.userCode.split('').join(' ')),
              excludeSemantics: true,
              child: SelectableText(
                code.userCode,
                key: const Key('staff-user-code'),
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.displaySmall
                    ?.copyWith(fontWeight: FontWeight.w700, letterSpacing: 4),
              ),
            ),
            const SizedBox(height: 16),
            ToneButton(
              action: BarAction(
                key: const Key('staff-open-browser'),
                label: l10n.staffOpenSignInPage,
                icon: Icons.open_in_browser,
                tone: Tone.navy,
                onPressed: () => unawaited(
                  ref.read(staffLauncherProvider)(
                    Uri.parse(
                      code.verificationUriComplete ?? code.verificationUri,
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                const SizedBox(width: 10),
                Flexible(child: Text(l10n.staffWaitingSignIn)),
              ],
            ),
            const SizedBox(height: 8),
            TextButton(
              key: const Key('staff-cancel-sign-in'),
              onPressed: c.cancelSignIn,
              child: Text(l10n.actionCancel),
            ),
          ],
        ],
      ),
    );
  }
}

/// Six-digit PIN: chosen after the sign-in, asked again after five minutes in the background.
/// Five wrong PINs in a row erase the phone.
class PinScreen extends ConsumerStatefulWidget {
  const PinScreen({super.key, required this.create});

  final bool create;

  @override
  ConsumerState<PinScreen> createState() => _PinScreenState();
}

class _PinScreenState extends ConsumerState<PinScreen> {
  final _pin = TextEditingController();
  String? _first;
  bool _mismatch = false;

  @override
  void dispose() {
    _pin.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final pin = _pin.text;
    if (pin.length != 6) return;
    final c = ref.read(staffControllerProvider.notifier);
    _pin.clear();
    if (!widget.create) {
      await c.unlock(pin);
      return;
    }
    if (_first == null) {
      setState(() {
        _first = pin;
        _mismatch = false;
      });
    } else if (_first == pin) {
      await c.setPin(pin);
    } else {
      setState(() {
        _first = null;
        _mismatch = true;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final title = widget.create
        ? (_first == null ? l10n.staffPinCreate : l10n.staffPinConfirm)
        : l10n.staffPinEnter;
    final error = _mismatch
        ? l10n.staffPinMismatch
        : (!widget.create && s.pinError)
        ? l10n.staffPinWrong(s.pinTriesLeft)
        : null;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.staffAppTitle),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const SizedBox(height: 12),
          const Center(child: IconTile(Icons.lock, tone: Tone.navy, size: 64)),
          const SizedBox(height: 16),
          Text(
            title,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleLarge,
          ),
          if (widget.create) ...[
            const SizedBox(height: 8),
            Text(l10n.staffPinHelp, textAlign: TextAlign.center),
          ],
          const SizedBox(height: 20),
          TextField(
            key: const Key('staff-pin'),
            controller: _pin,
            autofocus: true,
            obscureText: true,
            maxLength: 6,
            keyboardType: TextInputType.number,
            textAlign: TextAlign.center,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            style: const TextStyle(fontSize: 28, letterSpacing: 12),
            decoration: InputDecoration(
              labelText: l10n.staffPinLabel,
              errorText: error,
              counterText: '',
            ),
            onChanged: (v) {
              if (v.length == 6) unawaited(_submit());
            },
          ),
          if (!widget.create) ...[
            const SizedBox(height: 24),
            TextButton(
              key: const Key('staff-sign-out'),
              onPressed: () => unawaited(
                ref.read(staffControllerProvider.notifier).signOut(),
              ),
              child: Text(l10n.staffSignOut),
            ),
          ],
        ],
      ),
    );
  }
}
