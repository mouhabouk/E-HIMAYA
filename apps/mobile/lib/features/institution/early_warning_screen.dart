import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart' show DateFormat, NumberFormat;

import '../../core/http/ehimaya_api.dart';
import '../../core/http/error_messages.dart';
import '../../core/http/models.dart';
import '../../core/ui/components.dart';
import '../../core/ui/emergency_action.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../admin/app_features.dart';
import 'institution_providers.dart';

/// Early-warning cameras of the institution (Yamen 2026-11-14).
///
/// The first thermal camera, added by its serial number, warns for a trial (30 days). Then the
/// owner sends the written request (the formal letter's reference and date, and lines of serial
/// numbers and months); once the Civil Protection approves it and the payment is made, a code per
/// line arrives by e-mail and is entered here: those devices warn for their months. A camera out
/// of its trial or licence is «not activated»: it keeps what it sees and alerts no one.
///
/// Or, without going to the administration (Yamen 2026-11-15): the electronic form, with the
/// price list, paid online at the provider's page; the codes come by e-mail once the payment is
/// confirmed. Coming back to the app refreshes the screen.
class EarlyWarningScreen extends ConsumerStatefulWidget {
  const EarlyWarningScreen({super.key, required this.orgId});

  final String orgId;

  @override
  ConsumerState<EarlyWarningScreen> createState() => _EarlyWarningScreenState();
}

class _EarlyWarningScreenState extends ConsumerState<EarlyWarningScreen> {
  late final AppLifecycleListener _lifecycle;

  String get orgId => widget.orgId;

  @override
  void initState() {
    super.initState();
    // Back from the payment page: the server has asked the provider by now.
    _lifecycle = AppLifecycleListener(
      onResume: () => ref.invalidate(orgCamerasProvider(orgId)),
    );
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final data = ref.watch(orgCamerasProvider(orgId));
    final admin = ref.watch(myOrgRoleProvider(orgId)) == 'admin';
    // قاعدة الأزرار: the system administrator holds adding a camera (the order, the trial camera, the request).
    final adds = ref.watch(shownFeaturesProvider).shows('portal_cameras.add');
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.ewTitle),
        actions: const [StandardAppBarActions()],
      ),
      body: data.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Text(errorMessageFor(l10n, e)),
          ),
        ),
        data: (o) => RefreshIndicator(
          onRefresh: () => ref.refresh(orgCamerasProvider(orgId).future),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(l10n.ewIntro),
              const SizedBox(height: 12),
              _TrialCard(overview: o),
              if (admin) ...[
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    if (o.onlinePayment && adds)
                      FilledButton.icon(
                        key: const Key('ew-order'),
                        onPressed: () => showModalBottomSheet<void>(
                          context: context,
                          isScrollControlled: true,
                          builder: (_) =>
                              _OrderSheet(orgId: orgId, overview: o),
                        ),
                        icon: const Icon(Icons.shopping_cart_outlined),
                        label: Text(l10n.ewOrder),
                      ),
                    if (adds)
                      FilledButton.icon(
                        key: const Key('ew-add'),
                        onPressed: () => _addCamera(context, ref),
                        icon: const Icon(Icons.add_a_photo_outlined),
                        label: Text(l10n.ewAdd),
                      ),
                    OutlinedButton.icon(
                      key: const Key('ew-redeem'),
                      onPressed: () => _redeem(context, ref),
                      icon: const Icon(Icons.key),
                      label: Text(l10n.ewRedeem),
                    ),
                    if (adds)
                      OutlinedButton.icon(
                        key: const Key('ew-request'),
                        onPressed: () => showModalBottomSheet<void>(
                          context: context,
                          isScrollControlled: true,
                          builder: (_) =>
                              _RequestSheet(orgId: orgId, overview: o),
                        ),
                        icon: const Icon(Icons.description_outlined),
                        label: Text(l10n.ewRequest),
                      ),
                  ],
                ),
              ],
              if (o.onlinePayment) ...[
                const SizedBox(height: 12),
                _PriceList(prices: o.prices),
              ],
              SectionTitle(l10n.ewCameras),
              if (o.cameras.isEmpty) Text(l10n.ewNoCamera),
              for (final c in o.cameras) _CameraRow(camera: c),
              if (o.licenses.isNotEmpty) ...[
                SectionTitle(l10n.ewLicenses),
                for (final lic in o.licenses) _LicenseRow(license: lic),
              ],
              if (o.requests.isNotEmpty) ...[
                SectionTitle(l10n.ewRequests),
                for (final r in o.requests)
                  _RequestRow(orgId: orgId, request: r, admin: admin),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _addCamera(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final serial = TextEditingController();
    final label = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(l10n.ewAdd),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              key: const Key('ew-serial'),
              controller: serial,
              textCapitalization: TextCapitalization.characters,
              decoration: InputDecoration(labelText: l10n.ewSerial),
            ),
            TextField(
              key: const Key('ew-label'),
              controller: label,
              decoration: InputDecoration(labelText: l10n.ewLabel),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text(MaterialLocalizations.of(ctx).cancelButtonLabel),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(l10n.ewAdd),
          ),
        ],
      ),
    );
    if (ok != true || !context.mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      final added = await ref
          .read(apiProvider)
          .addOrgCamera(
            orgId,
            serialNumber: serial.text.trim(),
            label: label.text.trim().isEmpty
                ? serial.text.trim()
                : label.text.trim(),
          );
      ref.invalidate(orgCamerasProvider(orgId));
      if (!context.mounted) return;
      final config = const JsonEncoder.withIndent('  ')
          .convert(added['bridge_config']);
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text(l10n.ewAdded),
          content: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(l10n.ewBridgeOnce),
                const SizedBox(height: 8),
                Directionality(
                  textDirection: TextDirection.ltr,
                  child: SelectableText(
                    config,
                    key: const Key('ew-bridge-config'),
                    style: const TextStyle(
                      fontFamily: 'monospace',
                      fontSize: 11,
                    ),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton.icon(
              onPressed: () async {
                await Clipboard.setData(ClipboardData(text: config));
                messenger.showSnackBar(SnackBar(content: Text(l10n.ewCopied)));
              },
              icon: const Icon(Icons.copy),
              label: Text(l10n.ewCopy),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(MaterialLocalizations.of(ctx).closeButtonLabel),
            ),
          ],
        ),
      );
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    }
  }

  Future<void> _redeem(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final code = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(l10n.ewRedeem),
        content: TextField(
          key: const Key('ew-code'),
          controller: code,
          textCapitalization: TextCapitalization.characters,
          decoration: InputDecoration(
            labelText: l10n.ewCodeField,
            hintText: 'EH-XXXX-XXXX-XXXX-XXXX',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text(MaterialLocalizations.of(ctx).cancelButtonLabel),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(l10n.ewRedeem),
          ),
        ],
      ),
    );
    if (ok != true || !context.mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      final lic = await ref
          .read(apiProvider)
          .redeemCameraCode(orgId, code.text.trim());
      ref.invalidate(orgCamerasProvider(orgId));
      messenger.showSnackBar(
        SnackBar(content: Text(l10n.ewRedeemed(lic.devices, lic.months))),
      );
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    }
  }
}

String _day(BuildContext context, DateTime d) =>
    DateFormat.yMMMd(Localizations.localeOf(context).toLanguageTag())
        .format(d.toLocal());

class _TrialCard extends StatelessWidget {
  const _TrialCard({required this.overview});

  final CamerasOverview overview;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final ends = overview.trialEndsAt;
    final String text;
    final Tone tone;
    if (overview.trialAvailable && !overview.bridgePaid) {
      text = l10n.ewTrialNeedsBridge(
        dinars(l10n, overview.prices.bridgeMillimes),
        overview.trialMonths,
      );
      tone = Tone.sky;
    } else if (overview.trialAvailable) {
      text = l10n.ewTrialAvailable(overview.trialMonths);
      tone = Tone.sky;
    } else if (ends != null && ends.isAfter(DateTime.now())) {
      text = l10n.ewTrialRunning(
        overview.trialDaysLeft ?? 0,
        _day(context, ends),
      );
      tone = Tone.amber;
    } else {
      text = l10n.ewTrialOver;
      tone = Tone.slate;
    }
    return AppCard(
      key: const Key('ew-trial'),
      color: tone.colors(context).tint,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(text),
          const SizedBox(height: 4),
          Text(l10n.ewTrialOnce, style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}

String _stateLabel(AppLocalizations l10n, String state) => switch (state) {
  'active' => l10n.ewStateActive,
  'trial' => l10n.ewStateTrial,
  'cp' => l10n.ewStateCp,
  _ => l10n.ewStateInactive,
};

Tone _stateTone(String state) => switch (state) {
  'active' => Tone.green,
  'trial' => Tone.amber,
  'cp' => Tone.navy,
  _ => Tone.slate,
};

class _CameraRow extends StatelessWidget {
  const _CameraRow({required this.camera});

  final OrgCamera camera;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final until = camera.until;
    final seen = camera.bridgeSeenAt;
    return NavCard(
      key: Key('ew-camera-${camera.id}'),
      icon: Icons.videocam_outlined,
      tone: _stateTone(camera.state),
      title: '${camera.label ?? ''} · ${camera.serialNumber ?? ''}',
      subtitle: [
        if (camera.bridgeOffline != null)
          camera.bridgeOffline == 'stopped'
              ? l10n.ewBridgeStopped
              : l10n.ewBridgeSilent,
        if (until != null && camera.state != 'inactive')
          l10n.ewUntil(_day(context, until)),
        if (camera.state == 'inactive') l10n.ewInactiveNote,
        if (seen == null)
          l10n.ewNeverConnected
        else
          l10n.ewLastSeen(_day(context, seen)),
      ].join(' · '),
      trailing: camera.bridgeOffline != null
          ? Pill(l10n.ewBridgeOfflinePill, tone: Tone.red)
          : Pill(
              _stateLabel(l10n, camera.state),
              tone: _stateTone(camera.state),
            ),
    );
  }
}

class _LicenseRow extends StatelessWidget {
  const _LicenseRow({required this.license});

  final CameraLicenseRow license;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final ends = license.endsAt;
    final codeUntil = license.codeExpiresAt;
    final (label, tone) = switch (license.state) {
      'active' => (l10n.ewLicenseActive, Tone.green),
      'issued' => (l10n.ewLicenseIssued, Tone.amber),
      'revoked' => (l10n.ewLicenseRevoked, Tone.red),
      'lapsed' => (l10n.ewLicenseLapsed, Tone.slate),
      _ => (l10n.ewLicenseEnded, Tone.slate),
    };
    return NavCard(
      key: Key('ew-license-${license.id}'),
      icon: Icons.key,
      tone: tone,
      title:
          '${l10n.ewLine(license.devices, license.months)} · …${license.codeHint}',
      subtitle: [
        if (ends != null && license.state == 'active')
          l10n.ewUntil(_day(context, ends)),
        if (codeUntil != null && license.state == 'issued')
          l10n.ewCodeUntil(_day(context, codeUntil)),
        license.serials.join(' · '),
      ].join('\n'),
      trailing: Pill(label, tone: tone),
    );
  }
}

class _RequestRow extends ConsumerWidget {
  const _RequestRow({
    required this.orgId,
    required this.request,
    required this.admin,
  });

  final String orgId;
  final CameraRequestRow request;
  final bool admin;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final (label, tone) = switch (request.state) {
      'approved' => (l10n.ewRequestApproved, Tone.green),
      'rejected' => (l10n.ewRequestRejected, Tone.red),
      'withdrawn' => (l10n.ewRequestWithdrawn, Tone.slate),
      'cancelled' => (l10n.ewRequestCancelled, Tone.slate),
      'awaiting_payment' => (l10n.ewRequestAwaitingPayment, Tone.amber),
      _ => (l10n.ewRequestPending, Tone.amber),
    };
    final amount = request.amountMillimes;
    final failed = request.payment?.state == 'failed';
    final withdraws =
        admin &&
        ref.watch(shownFeaturesProvider).shows('portal_cameras.delete');
    return NavCard(
      key: Key('ew-request-${request.id}'),
      icon: request.online
          ? Icons.shopping_cart_outlined
          : Icons.description_outlined,
      tone: tone,
      title: request.online
          ? l10n.ewOnlineRequest(dinars(l10n, amount ?? 0))
          : l10n.ewLetter(request.reference, request.letterDate),
      subtitle: [
        if (request.bridge) l10n.ewBridgeIncluded,
        for (final l in request.lines) l10n.ewLine(l.count, l.months),
        if (failed && request.state == 'awaiting_payment') l10n.ewPaymentFailed,
        if (request.reason != null) request.reason!,
      ].join('\n'),
      trailing: admin && request.state == 'awaiting_payment'
          ? PopupMenuButton<String>(
              key: Key('ew-request-menu-${request.id}'),
              tooltip: label,
              onSelected: (choice) => choice == 'pay'
                  ? _pay(context, ref)
                  : _withdraw(context, ref),
              itemBuilder: (_) => [
                PopupMenuItem(value: 'pay', child: Text(l10n.ewPayAgain)),
                if (withdraws)
                  PopupMenuItem(value: 'cancel', child: Text(l10n.ewCancel)),
              ],
              child: Pill(label, tone: tone),
            )
          : withdraws && request.state == 'pending' && !request.online
          ? TextButton(
              onPressed: () async {
                final messenger = ScaffoldMessenger.of(context);
                try {
                  await ref
                      .read(apiProvider)
                      .withdrawCameraRequest(orgId, request.id);
                  ref.invalidate(orgCamerasProvider(orgId));
                } on Object catch (e) {
                  messenger.showSnackBar(
                    SnackBar(content: Text(errorMessageFor(l10n, e))),
                  );
                }
              },
              child: Text(l10n.ewWithdraw),
            )
          : Pill(label, tone: tone),
    );
  }

  /// The open payment's page, or a new payment when the last one failed or has no page.
  Future<void> _pay(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      final open = request.payment;
      final url =
          open != null && open.state == 'created' && open.checkoutUrl != null
          ? open.checkoutUrl!
          : (await ref.read(apiProvider).payCameraRequest(orgId, request.id))
                .checkoutUrl;
      ref.invalidate(orgCamerasProvider(orgId));
      final opened =
          url != null && await ref.read(urlOpenerProvider)(Uri.parse(url));
      messenger.showSnackBar(
        SnackBar(
          content: Text(opened ? l10n.ewPayOpened : l10n.ewPayCannotOpen),
        ),
      );
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    }
  }

  Future<void> _withdraw(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(apiProvider).withdrawCameraRequest(orgId, request.id);
      ref.invalidate(orgCamerasProvider(orgId));
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    }
  }
}

/// An amount in millimes, in dinars with its three decimals and Latin digits ("90.000 د.ت").
String dinars(AppLocalizations l10n, int millimes) =>
    '${NumberFormat('#,##0.000', 'en').format(millimes / 1000)} ${l10n.ewTnd}';

/// The price list the system administrator set: shown to the institution before it orders.
class _PriceList extends StatelessWidget {
  const _PriceList({required this.prices});

  final CameraPrices prices;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AppCard(
      key: const Key('ew-prices'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.ewPriceList,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 4),
          for (final t in prices.tiers)
            Text(
              l10n.ewPriceTier(
                t.devices,
                dinars(l10n, (t.yearTnd * 1000).round()),
              ),
            ),
          Text(
            l10n.ewPriceExtra(
              dinars(l10n, (prices.extraDeviceYearTnd * 1000).round()),
            ),
          ),
          Text(l10n.ewBridgeLine(dinars(l10n, prices.bridgeMillimes))),
          Text(
            l10n.ewPriceProRata,
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ],
      ),
    );
  }
}

/// The terms of the first purchase (Yamen 2026-11-15): the bridge, paid once, then the first
/// thermal camera free for its months.
class _BridgeTerms extends StatelessWidget {
  const _BridgeTerms({required this.overview, this.letter = false});

  final CamerasOverview overview;
  final bool letter;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AppCard(
      key: const Key('ew-bridge-terms'),
      color: Tone.sky.colors(context).tint,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.ewBridgeLine(dinars(l10n, overview.prices.bridgeMillimes)),
            style: Theme.of(context).textTheme.titleSmall,
          ),
          const SizedBox(height: 4),
          Text(l10n.ewBridgeFree(overview.trialMonths)),
          if (letter) ...[
            const SizedBox(height: 4),
            Text(
              l10n.ewRequestBridge,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ],
      ),
    );
  }
}

/// The owner accepts the purchase terms before paying or sending.
class _AcceptTerms extends StatelessWidget {
  const _AcceptTerms({
    required this.months,
    required this.value,
    required this.onChanged,
  });

  final int months;
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return CheckboxListTile(
      key: const Key('ew-accept'),
      contentPadding: EdgeInsets.zero,
      controlAffinity: ListTileControlAffinity.leading,
      value: value,
      onChanged: (v) => onChanged(v ?? false),
      title: Text(l10n.ewAcceptTerms(months)),
    );
  }
}

/// The electronic form (Yamen 2026-11-15): per line, how many devices and for how long (their
/// serial numbers are optional: a device covered by none takes any free place), the live total
/// from the price list, then the provider's payment page.
class _OrderSheet extends ConsumerStatefulWidget {
  const _OrderSheet({required this.orgId, required this.overview});

  final String orgId;
  final CamerasOverview overview;

  CameraPrices get prices => overview.prices;

  @override
  ConsumerState<_OrderSheet> createState() => _OrderSheetState();
}

class _OrderLine {
  int count = 1;
  int months = 12;
  final serials = TextEditingController();
}

class _OrderSheetState extends ConsumerState<_OrderSheet> {
  // The first purchase may be the bridge alone (its free months): no line to start with.
  late final List<_OrderLine> _lines = [
    if (!widget.overview.needsBridge) _OrderLine(),
  ];
  bool _busy = false;
  bool _accepted = false;

  bool get _bridge => widget.overview.needsBridge;

  List<String> _serialsOf(_OrderLine l) => [
    for (final s in l.serials.text.split(RegExp(r'[\s,;،]+')))
      if (s.trim().isNotEmpty) s.trim().toUpperCase(),
  ];

  int get _total => _lines.fold(
    _bridge ? widget.prices.bridgeMillimes : 0,
    (sum, l) => sum + widget.prices.lineMillimes(l.count, l.months),
  );

  @override
  void dispose() {
    for (final l in _lines) {
      l.serials.dispose();
    }
    super.dispose();
  }

  Future<void> _order() async {
    final l10n = AppLocalizations.of(context);
    for (final l in _lines) {
      if (_serialsOf(l).length > l.count) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(l10n.errorCountBelowSerials)));
        return;
      }
    }
    setState(() => _busy = true);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);
    try {
      final placed = await ref
          .read(apiProvider)
          .orderCameras(
            widget.orgId,
            lines: [
              for (final l in _lines)
                (count: l.count, serials: _serialsOf(l), months: l.months),
            ],
            acceptTerms: _accepted,
          );
      ref.invalidate(orgCamerasProvider(widget.orgId));
      final url = placed.payment.checkoutUrl;
      final opened =
          url != null && await ref.read(urlOpenerProvider)(Uri.parse(url));
      navigator.pop();
      messenger.showSnackBar(
        SnackBar(
          content: Text(opened ? l10n.ewPayOpened : l10n.ewPayCannotOpen),
        ),
      );
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: MediaQuery.viewInsetsOf(context).bottom + 16,
      ),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(l10n.ewOrder, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 4),
            Text(l10n.ewOrderHelp),
            const SizedBox(height: 8),
            _PriceList(prices: widget.prices),
            if (_bridge) ...[
              const SizedBox(height: 8),
              _BridgeTerms(overview: widget.overview),
            ],
            for (final (i, line) in _lines.indexed) ...[
              const Divider(),
              Row(
                children: [
                  Expanded(child: Text(l10n.ewDevices)),
                  if (_bridge || _lines.length > 1)
                    IconButton(
                      key: Key('ew-order-remove-$i'),
                      tooltip: l10n.ewRemoveLine,
                      onPressed: () => setState(() {
                        _lines.removeAt(i).serials.dispose();
                      }),
                      icon: const Icon(Icons.delete_outline),
                    ),
                  IconButton(
                    key: Key('ew-order-less-$i'),
                    tooltip: '−',
                    onPressed: line.count > 1
                        ? () => setState(() => line.count--)
                        : null,
                    icon: const Icon(Icons.remove_circle_outline),
                  ),
                  Text(
                    '${line.count}',
                    key: Key('ew-order-count-$i'),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  IconButton(
                    key: Key('ew-order-more-$i'),
                    tooltip: '+',
                    onPressed: line.count < 50
                        ? () => setState(() => line.count++)
                        : null,
                    icon: const Icon(Icons.add_circle_outline),
                  ),
                ],
              ),
              Row(
                children: [
                  Expanded(child: Text(l10n.ewMonths)),
                  DropdownButton<int>(
                    key: Key('ew-order-months-$i'),
                    value: line.months,
                    items: [
                      for (final m in const [1, 3, 6, 12, 24, 36, 48, 60])
                        DropdownMenuItem(value: m, child: Text('$m')),
                    ],
                    onChanged: (m) => setState(() => line.months = m ?? 12),
                  ),
                ],
              ),
              TextField(
                key: Key('ew-order-serials-$i'),
                controller: line.serials,
                minLines: 1,
                maxLines: 3,
                textCapitalization: TextCapitalization.characters,
                decoration: InputDecoration(
                  labelText: l10n.ewSerialsOptional,
                  helperText: l10n.ewLineSerialsHint,
                ),
              ),
              Align(
                alignment: AlignmentDirectional.centerEnd,
                child: Text(
                  dinars(
                    l10n,
                    widget.prices.lineMillimes(line.count, line.months),
                  ),
                ),
              ),
            ],
            if (_lines.length < 10)
              TextButton.icon(
                onPressed: () => setState(() => _lines.add(_OrderLine())),
                icon: const Icon(Icons.add),
                label: Text(l10n.ewAddLine),
              ),
            const Divider(),
            Text(
              l10n.ewTotal(dinars(l10n, _total)),
              key: const Key('ew-order-total'),
              style: Theme.of(context).textTheme.titleMedium,
            ),
            _AcceptTerms(
              months: widget.overview.trialMonths,
              value: _accepted,
              onChanged: (v) => setState(() => _accepted = v),
            ),
            const SizedBox(height: 8),
            FilledButton.icon(
              key: const Key('ew-pay'),
              onPressed: _busy || _total <= 0 || !_accepted ? null : _order,
              icon: const Icon(Icons.lock_outline),
              label: Text(l10n.ewPay(dinars(l10n, _total))),
            ),
          ],
        ),
      ),
    );
  }
}

/// The written request: the letter's reference and date, then one line per group of devices
/// (their serial numbers and how many months), e.g. two devices for 12 months and three for 24.
class _RequestSheet extends ConsumerStatefulWidget {
  const _RequestSheet({required this.orgId, required this.overview});

  final String orgId;
  final CamerasOverview overview;

  @override
  ConsumerState<_RequestSheet> createState() => _RequestSheetState();
}

class _Line {
  final serials = TextEditingController();
  int months = 12;
}

class _RequestSheetState extends ConsumerState<_RequestSheet> {
  final _reference = TextEditingController();
  DateTime _date = DateTime.now();
  final List<_Line> _lines = [_Line()];
  bool _busy = false;
  bool _accepted = false;

  List<String> _serialsOf(_Line l) => [
    for (final s in l.serials.text.split(RegExp(r'[\s,;،]+')))
      if (s.trim().isNotEmpty) s.trim().toUpperCase(),
  ];

  Future<void> _send() async {
    final l10n = AppLocalizations.of(context);
    final lines = [
      for (final l in _lines)
        if (_serialsOf(l).isNotEmpty)
          (serials: _serialsOf(l), months: l.months),
    ];
    final bridge = widget.overview.needsBridge;
    if (_reference.text.trim().isEmpty || (lines.isEmpty && !bridge)) return;
    if (!_accepted) return;
    setState(() => _busy = true);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);
    try {
      await ref
          .read(apiProvider)
          .sendCameraRequest(
            widget.orgId,
            reference: _reference.text.trim(),
            letterDate: DateFormat('yyyy-MM-dd').format(_date),
            lines: lines,
            acceptTerms: _accepted,
          );
      ref.invalidate(orgCamerasProvider(widget.orgId));
      navigator.pop();
      messenger.showSnackBar(SnackBar(content: Text(l10n.ewRequestSent)));
    } on Object catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(errorMessageFor(l10n, e))));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: MediaQuery.viewInsetsOf(context).bottom + 16,
      ),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(l10n.ewRequest, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 4),
            Text(l10n.ewRequestHelp),
            if (widget.overview.needsBridge) ...[
              const SizedBox(height: 8),
              _BridgeTerms(overview: widget.overview, letter: true),
            ],
            TextField(
              key: const Key('ew-reference'),
              controller: _reference,
              decoration: InputDecoration(labelText: l10n.ewReference),
            ),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(l10n.ewLetterDate),
              subtitle: Text(_day(context, _date)),
              trailing: const Icon(Icons.event),
              onTap: () async {
                final picked = await showDatePicker(
                  context: context,
                  initialDate: _date,
                  firstDate: DateTime.now().subtract(const Duration(days: 365)),
                  lastDate: DateTime.now(),
                );
                if (picked != null) setState(() => _date = picked);
              },
            ),
            for (final (i, line) in _lines.indexed) ...[
              const Divider(),
              TextField(
                key: Key('ew-line-$i'),
                controller: line.serials,
                minLines: 1,
                maxLines: 4,
                textCapitalization: TextCapitalization.characters,
                decoration: InputDecoration(
                  labelText: l10n.ewLineSerials,
                  helperText: l10n.ewLineSerialsHint,
                ),
              ),
              Row(
                children: [
                  Expanded(child: Text(l10n.ewMonths)),
                  DropdownButton<int>(
                    value: line.months,
                    items: [
                      for (final m in const [1, 3, 6, 12, 24, 36, 48, 60])
                        DropdownMenuItem(value: m, child: Text('$m')),
                    ],
                    onChanged: (m) => setState(() => line.months = m ?? 12),
                  ),
                ],
              ),
            ],
            if (_lines.length < 10)
              TextButton.icon(
                onPressed: () => setState(() => _lines.add(_Line())),
                icon: const Icon(Icons.add),
                label: Text(l10n.ewAddLine),
              ),
            _AcceptTerms(
              months: widget.overview.trialMonths,
              value: _accepted,
              onChanged: (v) => setState(() => _accepted = v),
            ),
            const SizedBox(height: 8),
            FilledButton(
              key: const Key('ew-send'),
              onPressed: _busy || !_accepted ? null : _send,
              child: Text(l10n.ewSend),
            ),
          ],
        ),
      ),
    );
  }
}
