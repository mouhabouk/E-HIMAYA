import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/location/location_service.dart';
import '../../core/ui/components.dart';
import '../../core/ui/list_search.dart';
import '../../core/ui/tokens.dart';
import '../../features/report/sms_fallback.dart' show smsUri;
import '../../l10n/app_localizations.dart';
import '../body_sms.dart';
import '../partner_body_models.dart';
import '../staff_api.dart';
import '../staff_app.dart' show staffLauncherProvider;
import '../staff_chrome.dart';
import '../staff_controller.dart';
import '../staff_push.dart' show bodyDirectivePushes;
import 'partner_body_seats_screen.dart' show bodyCategoryLabel;

/// The body's requests, asked again on every pull and on every push.
final bodyRequestsProvider = FutureProvider.autoDispose<List<BodyRequest>>(
  (ref) => ref.read(staffApiProvider).bodyRequests(),
);

const _stepTones = {
  'pending': Tone.slate,
  'new': Tone.slate,
  'received': Tone.sky,
  'accepted': Tone.navy,
  'en_route': Tone.amber,
  'on_scene': Tone.green,
  'created': Tone.green,
  'linked': Tone.green,
  'declined': Tone.red,
};

String bodyStepLabel(AppLocalizations l10n, String step) => switch (step) {
  'received' => l10n.bodyRequestReceived,
  'accepted' => l10n.bodyRequestAccepted,
  'en_route' => l10n.bodyRequestEnRoute,
  'on_scene' => l10n.bodyRequestOnScene,
  'declined' => l10n.bodyRequestDeclined,
  'new' => l10n.bodyRequestRoomNew,
  'created' => l10n.bodyRequestRoomCreated,
  'linked' => l10n.bodyRequestRoomLinked,
  _ => l10n.bodyRequestPending,
};

/// «ء-حماية شريك» phase 2 (Yamen 2026-12-06, PTN-01/PTN-03): a request in every direction. The
/// member reads the reports the room shared with its body, the requests another body asked of it
/// and its own; answers with the steps of a share, writes short messages, and asks the room or
/// another body. Our teams' positions show only inside a request addressed to its body. The
/// buttons follow the catalogue keys `partner_body_requests.*`.
class PartnerBodyRequestsScreen extends ConsumerStatefulWidget {
  const PartnerBodyRequestsScreen({super.key, required this.me, this.extra});

  final BodyMe me;

  /// A widget above the list (the partner app puts the representations' entry there).
  final Widget? extra;

  @override
  ConsumerState<PartnerBodyRequestsScreen> createState() =>
      _PartnerBodyRequestsScreenState();
}

class _PartnerBodyRequestsScreenState
    extends ConsumerState<PartnerBodyRequestsScreen> {
  String _q = '';
  String? _busy;
  String? _error;
  StreamSubscription<void>? _pushes;

  @override
  void initState() {
    super.initState();
    // A request pushed while the screen is open shows at once (the same channel as directives).
    _pushes = bodyDirectivePushes.stream.listen(
      (_) => ref.invalidate(bodyRequestsProvider),
    );
    // The key for the short SMS answers is asked while there is network, kept for when there is none.
    if (_smsShown) unawaited(ref.read(bodySmsKeyProvider.future));
  }

  bool get _smsShown =>
      widget.me.shows('partner_body_requests.sms') &&
      ref.read(bodySmsNumberProvider) != null;

  @override
  void dispose() {
    unawaited(_pushes?.cancel());
    super.dispose();
  }

  /// No internet: the answer as a signed short SMS (R, A 9, E, S, D) in the SMS app, to the
  /// platform's number; the member presses Send. The server applies it as the app's answer.
  Future<void> _offerSms(BodyRequest r, String step, int? eta) async {
    final number = ref.read(bodySmsNumberProvider);
    final key = await ref.read(bodySmsKeyProvider.future);
    if (number == null || key == null || !mounted) return;
    final l10n = AppLocalizations.of(context);
    final send = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.bodySmsTitle),
        content: Text(
          l10n.bodySmsOffer(bodySmsShort(step, eta), bodyStepLabel(l10n, step)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.actionCancel),
          ),
          FilledButton.icon(
            key: const Key('request-sms-send'),
            onPressed: () => Navigator.pop(context, true),
            icon: const Icon(Icons.sms_outlined),
            label: Text(l10n.bodySmsSend),
          ),
        ],
      ),
    );
    if (send != true || !mounted) return;
    final body = eh4Body(
      key: key.key,
      memberId: key.memberId,
      requestId: r.id,
      step: step,
      eta: eta,
      at: DateTime.now(),
    );
    final opened = await ref.read(staffLauncherProvider)(smsUri(number, body));
    if (opened && mounted) {
      setState(() => _error = null);
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(
        SnackBar(
          content: Text(l10n.staffSmsOpened),
          duration: const Duration(seconds: 8),
        ),
      );
    }
  }

  Future<void> _run(String id, Future<void> Function(StaffApi api) call) async {
    setState(() {
      _busy = id;
      _error = null;
    });
    try {
      await call(ref.read(staffApiProvider));
      ref.invalidate(bodyRequestsProvider);
    } on CrewError catch (e) {
      setState(() => _error = e.code);
    } on Object {
      setState(() => _error = 'network');
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _answer(BodyRequest r, String step) async {
    String? means;
    int? eta;
    String? reason;
    if (step == 'accepted') {
      final values = await showDialog<(String, int?)>(
        context: context,
        builder: (_) => const _AcceptDialog(),
      );
      if (values == null) return;
      (means, eta) = (values.$1, values.$2);
    } else if (step == 'declined') {
      reason = await showDialog<String>(
        context: context,
        builder: (_) => const _ReasonDialog(),
      );
      if (reason == null) return;
    }
    await _run(
      r.id,
      (api) => api.answerBodyRequest(
        r.id,
        step,
        means: means,
        etaMin: eta,
        reason: reason,
      ),
    );
    if (_error == 'network' && _smsShown && mounted) {
      await _offerSms(r, step, eta);
    }
  }

  /// Hand-over (Yamen 2026-12-06): the mission goes to another body or to the room, on one
  /// record; the report and the place of this request go with it.
  Future<void> _handOver(BodyRequest r) async {
    final peers = await ref
        .read(staffApiProvider)
        .bodyPeers()
        .then<List<BodyPeer>>((p) => p, onError: (_) => const <BodyPeer>[]);
    if (!mounted) return;
    final values = await showDialog<(String?, String)>(
      context: context,
      builder: (_) => _HandoverDialog(peers: peers),
    );
    if (values == null || !mounted) return;
    final l10n = AppLocalizations.of(context);
    await _run(
      r.id,
      (api) => api.askBody({
        'to_body_id': ?values.$1,
        'nature': 'handover',
        'handover_of': r.id,
        'handover_what': values.$2,
        'title': '${bodyHandoverLabel(l10n, values.$2)} · ${r.title}'.characters
            .take(200)
            .toString(),
      }),
    );
  }

  Future<void> _ask() async {
    final peers = await ref
        .read(staffApiProvider)
        .bodyPeers()
        .then<List<BodyPeer>>((p) => p, onError: (_) => const <BodyPeer>[]);
    if (!mounted) return;
    final values = await showDialog<Map<String, Object?>>(
      context: context,
      builder: (_) => _AskDialog(peers: peers),
    );
    if (values == null) return;
    if (values.remove('here') == true) {
      final at = await ref.read(locationServiceProvider).bestEffort();
      if (at != null) {
        values['lat'] = at.lat;
        values['lon'] = at.lon;
      }
    }
    await _run('new', (api) => api.askBody(values));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final me = widget.me;
    final async = ref.watch(bodyRequestsProvider);
    final data = async.asData?.value;
    final canAnswer = me.shows('partner_body_requests.answer');
    final canMessage = me.shows('partner_body_requests.message');
    final rows = [
      for (final r in data ?? const <BodyRequest>[])
        if (matchesQuery(_q, [
          r.title,
          r.description,
          r.address,
          r.fromName,
          r.toName,
          r.byName,
        ]))
          r,
    ];
    return Scaffold(
      appBar: StaffAppBar(title: l10n.bodyRequestsTitle, subtitle: me.bodyName),
      body: RefreshIndicator(
        onRefresh: () async {
          await ref
              .refresh(bodyRequestsProvider.future)
              .then<void>((_) {}, onError: (_) {});
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              l10n.bodyRequestsIntro,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 12),
            ?widget.extra,
            if (me.shows('partner_body_requests.search'))
              ListSearchField(onChanged: (v) => setState(() => _q = v)),
            if (me.shows('partner_body_requests.add'))
              Align(
                alignment: AlignmentDirectional.centerEnd,
                child: FilledButton.icon(
                  key: const Key('request-add'),
                  onPressed: _busy == null ? () => unawaited(_ask()) : null,
                  icon: const Icon(Icons.add),
                  label: Text(l10n.bodyRequestsAdd),
                ),
              ),
            const SizedBox(height: 8),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(
                  l10n.bodyAppRefused(_error!),
                  key: const Key('request-error'),
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ),
            if (async.isLoading && data == null)
              const Center(child: CircularProgressIndicator()),
            if (async.hasError)
              AppCard(
                color: Tone.amber.colors(context).tint,
                child: Text(l10n.staffOffline),
              ),
            if (data != null && rows.isEmpty)
              Text(l10n.bodyRequestsEmpty, key: const Key('requests-empty')),
            for (final r in rows)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: _RequestCard(
                  request: r,
                  busy: _busy != null,
                  canAnswer: canAnswer && r.canAnswer,
                  canMessage: canMessage && r.canMessage,
                  onAnswer: (step) => unawaited(_answer(r, step)),
                  onMessage: (text) =>
                      _run(r.id, (api) => api.messageBodyRequest(r.id, text)),
                  onHandOver: me.shows('partner_body_requests.handover')
                      ? () => unawaited(_handOver(r))
                      : null,
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _RequestCard extends StatefulWidget {
  const _RequestCard({
    required this.request,
    required this.busy,
    required this.canAnswer,
    required this.canMessage,
    required this.onAnswer,
    required this.onMessage,
    this.onHandOver,
  });

  final BodyRequest request;
  final bool busy;
  final bool canAnswer;
  final bool canMessage;

  /// Hand the mission over (`partner_body_requests.handover`); null hides the button.
  final VoidCallback? onHandOver;
  final void Function(String step) onAnswer;
  final Future<void> Function(String text) onMessage;

  @override
  State<_RequestCard> createState() => _RequestCardState();
}

class _RequestCardState extends State<_RequestCard> {
  final _text = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  String _time(DateTime d) {
    final l = d.toLocal();
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(l.day)}/${two(l.month)} ${two(l.hour)}:${two(l.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final r = widget.request;
    final theme = Theme.of(context);
    return AppCard(
      key: Key('request-${r.id}'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 4,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Pill(
                r.incoming ? l10n.bodyRequestIn : l10n.bodyRequestOut,
                tone: r.incoming ? Tone.orange : Tone.navy,
              ),
              Pill(
                bodyStepLabel(l10n, r.state),
                tone: _stepTones[r.state] ?? Tone.slate,
              ),
              if (r.nature == 'handover')
                Pill(
                  bodyHandoverLabel(l10n, r.handoverWhat),
                  tone: Tone.purple,
                  icon: Icons.handshake_outlined,
                ),
              if (r.closed)
                Pill(
                  l10n.bodyRequestClosed,
                  tone: Tone.slate,
                  icon: Icons.lock,
                ),
              Text(_time(r.at)),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            l10n.bodyRequestFromTo(r.fromName, r.toName),
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: 4),
          Text(r.title, style: theme.textTheme.titleSmall),
          if (r.category != null) Text(bodyCategoryLabel(l10n, r.category!)),
          if (r.description != null && r.description!.isNotEmpty)
            Text(r.description!),
          if (r.address != null && r.address!.isNotEmpty) Text(r.address!),
          if (r.byName != null)
            Text(r.byName!, style: theme.textTheme.bodySmall),
          if (r.means != null) Text(l10n.bodyRequestMeans(r.means!)),
          if (r.etaAt != null) Text(l10n.bodyRequestEta(_time(r.etaAt!))),
          if (r.reason != null) Text(l10n.bodyRequestReason(r.reason!)),
          if (r.handedTo != null)
            Text(
              l10n.bodyHandedTo(
                r.handedTo!,
                bodyStepLabel(l10n, r.handedState ?? 'pending'),
              ),
              key: Key('request-${r.id}-handed'),
              style: theme.textTheme.labelLarge,
            ),
          if (r.teams.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(l10n.bodyRequestTeams, style: theme.textTheme.labelLarge),
            for (final t in r.teams)
              Text(
                '${t.label} · ${t.status}',
                key: Key('request-${r.id}-team-${t.label}'),
              ),
          ],
          if (r.messages.isNotEmpty) ...[
            const SizedBox(height: 8),
            for (final m in r.messages)
              Align(
                alignment: (m.direction == 'in') == !r.incoming
                    ? AlignmentDirectional.centerEnd
                    : AlignmentDirectional.centerStart,
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Text(
                    m.byName == null ? m.text : '${m.byName}: ${m.text}',
                  ),
                ),
              ),
          ],
          if (widget.canAnswer) ...[
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final s in r.nextSteps)
                  OutlinedButton(
                    key: Key('request-${r.id}-$s'),
                    onPressed: widget.busy ? null : () => widget.onAnswer(s),
                    child: Text(bodyStepLabel(l10n, s)),
                  ),
              ],
            ),
          ],
          if (widget.onHandOver != null && r.canHandOver) ...[
            const SizedBox(height: 8),
            FilledButton.tonalIcon(
              key: Key('request-${r.id}-handover'),
              onPressed: widget.busy ? null : widget.onHandOver,
              icon: const Icon(Icons.handshake_outlined),
              label: Text(l10n.bodyHandoverOpen),
            ),
          ],
          if (widget.canMessage) ...[
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    key: Key('request-${r.id}-text'),
                    controller: _text,
                    maxLength: 500,
                    decoration: InputDecoration(
                      hintText: l10n.bodyRequestMessageHint,
                      counterText: '',
                    ),
                  ),
                ),
                IconButton(
                  key: Key('request-${r.id}-send'),
                  tooltip: l10n.bodyRequestSend,
                  onPressed: widget.busy
                      ? null
                      : () async {
                          final text = _text.text.trim();
                          if (text.isEmpty) return;
                          await widget.onMessage(text);
                          _text.clear();
                        },
                  icon: const Icon(Icons.send),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

String bodyHandoverLabel(AppLocalizations l10n, String? what) => switch (what) {
  'injured' => l10n.bodyHandoverInjured,
  'fire' => l10n.bodyHandoverFire,
  'scene' => l10n.bodyHandoverScene,
  _ => l10n.bodyHandoverOther,
};

class _HandoverDialog extends StatefulWidget {
  const _HandoverDialog({required this.peers});

  final List<BodyPeer> peers;

  @override
  State<_HandoverDialog> createState() => _HandoverDialogState();
}

class _HandoverDialogState extends State<_HandoverDialog> {
  String? _to;
  String _what = 'injured';

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.bodyHandoverOpen),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          DropdownButtonFormField<String?>(
            key: const Key('handover-to'),
            isExpanded: true,
            initialValue: _to,
            decoration: InputDecoration(labelText: l10n.bodyRequestTo),
            items: [
              DropdownMenuItem(child: Text(l10n.bodyRequestToRoom)),
              for (final p in widget.peers)
                DropdownMenuItem(value: p.id, child: Text(p.name)),
            ],
            onChanged: (v) => setState(() => _to = v),
          ),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            key: const Key('handover-what'),
            isExpanded: true,
            initialValue: _what,
            decoration: InputDecoration(labelText: l10n.bodyHandoverWhat),
            items: [
              for (final w in handoverWhats)
                DropdownMenuItem(
                  value: w,
                  child: Text(bodyHandoverLabel(l10n, w)),
                ),
            ],
            onChanged: (v) => setState(() => _what = v ?? _what),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(l10n.actionCancel),
        ),
        FilledButton(
          key: const Key('handover-ok'),
          onPressed: () => Navigator.pop(context, (_to, _what)),
          child: Text(l10n.bodyHandoverSend),
        ),
      ],
    );
  }
}

class _AcceptDialog extends StatefulWidget {
  const _AcceptDialog();

  @override
  State<_AcceptDialog> createState() => _AcceptDialogState();
}

class _AcceptDialogState extends State<_AcceptDialog> {
  final _means = TextEditingController();
  final _eta = TextEditingController();

  @override
  void dispose() {
    _means.dispose();
    _eta.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.bodyRequestAccepted),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            key: const Key('accept-means'),
            controller: _means,
            maxLength: 200,
            decoration: InputDecoration(labelText: l10n.bodyRequestMeansField),
          ),
          TextField(
            key: const Key('accept-eta'),
            controller: _eta,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(labelText: l10n.bodyRequestEtaField),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l10n.actionCancel),
        ),
        FilledButton(
          key: const Key('accept-ok'),
          onPressed: () =>
              Navigator.of(context)
                  .pop((_means.text.trim(), int.tryParse(_eta.text.trim()))),
          child: Text(l10n.bodyRequestSend),
        ),
      ],
    );
  }
}

class _ReasonDialog extends StatefulWidget {
  const _ReasonDialog();

  @override
  State<_ReasonDialog> createState() => _ReasonDialogState();
}

class _ReasonDialogState extends State<_ReasonDialog> {
  final _reason = TextEditingController();

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.bodyRequestDeclined),
      content: TextField(
        key: const Key('decline-reason'),
        controller: _reason,
        maxLength: 300,
        decoration: InputDecoration(labelText: l10n.bodyRequestReasonField),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l10n.actionCancel),
        ),
        FilledButton(
          key: const Key('decline-ok'),
          onPressed: () {
            final text = _reason.text.trim();
            if (text.isNotEmpty) Navigator.of(context).pop(text);
          },
          child: Text(l10n.bodyRequestSend),
        ),
      ],
    );
  }
}

class _AskDialog extends StatefulWidget {
  const _AskDialog({required this.peers});

  final List<BodyPeer> peers;

  @override
  State<_AskDialog> createState() => _AskDialogState();
}

class _AskDialogState extends State<_AskDialog> {
  String? _to;
  String _nature = 'support';
  bool _here = true;
  final _title = TextEditingController();
  final _description = TextEditingController();
  final _address = TextEditingController();

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _address.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.bodyRequestsAdd),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            DropdownButtonFormField<String?>(
              key: const Key('ask-to'),
              initialValue: _to,
              decoration: InputDecoration(labelText: l10n.bodyRequestTo),
              items: [
                DropdownMenuItem(child: Text(l10n.bodyRequestToRoom)),
                for (final p in widget.peers)
                  DropdownMenuItem(value: p.id, child: Text(p.name)),
              ],
              onChanged: (v) => setState(() => _to = v),
            ),
            DropdownButtonFormField<String>(
              key: const Key('ask-nature'),
              initialValue: _nature,
              decoration: InputDecoration(labelText: l10n.bodyRequestNature),
              items: [
                DropdownMenuItem(
                  value: 'support',
                  child: Text(l10n.bodyRequestSupport),
                ),
                DropdownMenuItem(
                  value: 'incident',
                  child: Text(l10n.bodyRequestIncident),
                ),
              ],
              onChanged: (v) => setState(() => _nature = v ?? 'support'),
            ),
            TextField(
              key: const Key('ask-title'),
              controller: _title,
              maxLength: 200,
              decoration: InputDecoration(
                labelText: l10n.bodyRequestTitleField,
              ),
            ),
            TextField(
              key: const Key('ask-description'),
              controller: _description,
              maxLength: 2000,
              maxLines: 3,
              decoration: InputDecoration(
                labelText: l10n.bodyRequestDescription,
              ),
            ),
            TextField(
              key: const Key('ask-address'),
              controller: _address,
              maxLength: 200,
              decoration: InputDecoration(labelText: l10n.bodyRequestAddress),
            ),
            CheckboxListTile(
              key: const Key('ask-here'),
              contentPadding: EdgeInsets.zero,
              value: _here,
              onChanged: (v) => setState(() => _here = v ?? false),
              title: Text(l10n.bodyRequestHere),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l10n.actionCancel),
        ),
        FilledButton(
          key: const Key('ask-send'),
          onPressed: () {
            final title = _title.text.trim();
            if (title.length < 2) return;
            Navigator.of(context).pop(<String, Object?>{
              'to_body_id': ?_to,
              'nature': _nature,
              'title': title,
              if (_description.text.trim().isNotEmpty)
                'description': _description.text.trim(),
              if (_address.text.trim().isNotEmpty)
                'address': _address.text.trim(),
              'here': _here,
            });
          },
          child: Text(l10n.bodyRequestSend),
        ),
      ],
    );
  }
}
