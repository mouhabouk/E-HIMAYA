import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/location/location_service.dart';
import '../core/ui/components.dart';
import '../core/ui/tokens.dart';
import '../l10n/app_localizations.dart';
import 'screens/field_widgets.dart' show push;
import 'staff_api.dart';
import 'staff_chrome.dart';
import 'staff_controller.dart' show staffApiProvider, staffControllerProvider;

/// OS4 (docs/phase-os4/design-os4.md, Yamen 2026-11-16): «my shifts» in the staff app. The agent
/// sees their next duties, asks a colleague (or any eligible one) to take one, accepts or declines
/// what is asked of them, signs up for an open shift, and confirms they are at the station when a
/// duty starts (the station's code of the day, or the place read once at the tap: only the
/// distance is kept). The leader confirms the crew without a phone. The roster changes only when
/// the head of the room approves. The system administrator reveals or withholds every part
/// (features `field_roster` and `field_attendance`): a refused call hides it.

class RosterAgent {
  const RosterAgent({required this.id, required this.name});

  factory RosterAgent.fromJson(Map<String, dynamic> j) =>
      RosterAgent(id: j['id'] as String, name: j['name'] as String);

  final String id;
  final String name;
}

RosterAgent? _agent(Object? j) =>
    j is Map<String, dynamic> ? RosterAgent.fromJson(j) : null;

List<String> _strings(Object? v) => [
  for (final x in v as List? ?? const []) x as String,
];

class RosterSlot {
  const RosterSlot({
    required this.id,
    required this.post,
    this.agent,
    this.resourceLabel,
    this.state,
    this.liveRequest,
  });

  factory RosterSlot.fromJson(Map<String, dynamic> j) => RosterSlot(
    id: j['id'] as String,
    post: j['post'] as String,
    agent: _agent(j['agent']),
    resourceLabel: j['resource_label'] as String?,
    state: (j['attendance'] as Map?)?['state'] as String?,
    liveRequest: j['live_request'] as String?,
  );

  final String id;
  final String post;
  final RosterAgent? agent;
  final String? resourceLabel;

  /// present, late_in, upcoming, pending, late or absent; null for a vacant post.
  final String? state;
  final String? liveRequest;
}

class RosterDuty {
  const RosterDuty({
    required this.itemId,
    required this.title,
    required this.startsAt,
    required this.endsAt,
    this.unitName,
    this.slots = const [],
  });

  factory RosterDuty.fromJson(Map<String, dynamic> j) => RosterDuty(
    itemId: j['item_id'] as String,
    title: j['title'] as String,
    startsAt: DateTime.parse(j['starts_at'] as String).toLocal(),
    endsAt: DateTime.parse(j['ends_at'] as String).toLocal(),
    unitName: j['unit_name'] as String?,
    slots: [
      for (final s in j['slots'] as List? ?? const [])
        RosterSlot.fromJson(s as Map<String, dynamic>),
    ],
  );

  final String itemId;
  final String title;
  final DateTime startsAt;
  final DateTime endsAt;
  final String? unitName;
  final List<RosterSlot> slots;
}

class MyDuty {
  const MyDuty({
    required this.slot,
    required this.duty,
    required this.canAsk,
    required this.askReasons,
    required this.checkinOpen,
  });

  factory MyDuty.fromJson(Map<String, dynamic> j) => MyDuty(
    slot: RosterSlot.fromJson(j['slot'] as Map<String, dynamic>),
    duty: RosterDuty.fromJson(j['duty'] as Map<String, dynamic>),
    canAsk: j['can_ask'] as bool? ?? false,
    askReasons: _strings(j['ask_reasons']),
    checkinOpen: j['checkin_open'] as bool? ?? false,
  );

  final RosterSlot slot;
  final RosterDuty duty;
  final bool canAsk;
  final List<String> askReasons;
  final bool checkinOpen;

  bool get confirmed => slot.state == 'present' || slot.state == 'late_in';
}

class RosterRequest {
  const RosterRequest({
    required this.id,
    required this.kind,
    required this.status,
    required this.post,
    required this.startsAt,
    required this.endsAt,
    this.from,
    this.to,
    this.anyAgent = false,
    this.unitName,
    this.resourceLabel,
    this.reason = '',
  });

  factory RosterRequest.fromJson(Map<String, dynamic> j) => RosterRequest(
    id: j['id'] as String,
    kind: j['kind'] as String,
    status: j['status'] as String,
    post: j['post'] as String,
    startsAt: DateTime.parse(j['starts_at'] as String).toLocal(),
    endsAt: DateTime.parse(j['ends_at'] as String).toLocal(),
    from: _agent(j['from_agent']),
    to: _agent(j['to_agent']),
    anyAgent: j['any_agent'] as bool? ?? false,
    unitName: j['unit_name'] as String?,
    resourceLabel: j['resource_label'] as String?,
    reason: j['reason'] as String? ?? '',
  );

  final String id;
  final String kind;
  final String status;
  final String post;
  final DateTime startsAt;
  final DateTime endsAt;
  final RosterAgent? from;
  final RosterAgent? to;
  final bool anyAgent;
  final String? unitName;
  final String? resourceLabel;
  final String reason;
}

class OpenShift {
  const OpenShift({
    required this.request,
    required this.eligible,
    required this.reasons,
    required this.signed,
  });

  factory OpenShift.fromJson(Map<String, dynamic> j) => OpenShift(
    request: RosterRequest.fromJson(j['request'] as Map<String, dynamic>),
    eligible: j['eligible'] as bool? ?? false,
    reasons: _strings(j['reasons']),
    signed: j['signed'] as bool? ?? false,
  );

  final RosterRequest request;
  final bool eligible;
  final List<String> reasons;
  final bool signed;
}

class Roster {
  const Roster({
    required this.inRegister,
    required this.checkinMethod,
    this.duties = const [],
    this.mine = const [],
    this.incoming = const [],
    this.open = const [],
  });

  factory Roster.fromJson(Map<String, dynamic> j) {
    List<T> list<T>(String k, T Function(Map<String, dynamic>) f) => [
      for (final x in j[k] as List? ?? const []) f(x as Map<String, dynamic>),
    ];
    return Roster(
      inRegister: j['agent'] != null,
      checkinMethod:
          (j['rules'] as Map?)?['checkin_method'] as String? ?? 'code_or_place',
      duties: list('duties', MyDuty.fromJson),
      mine: list('mine', RosterRequest.fromJson),
      incoming: list('incoming', RosterRequest.fromJson),
      open: list('open_shifts', OpenShift.fromJson),
    );
  }

  final bool inRegister;

  /// `code`, `place` or `code_or_place`.
  final String checkinMethod;
  final List<MyDuty> duties;
  final List<RosterRequest> mine;
  final List<RosterRequest> incoming;
  final List<OpenShift> open;

  /// The duty whose check-in is open and not given yet.
  MyDuty? get toConfirm {
    for (final d in duties) {
      if (d.checkinOpen && !d.confirmed) return d;
    }
    return null;
  }
}

class Candidate {
  const Candidate({
    required this.agent,
    required this.eligible,
    required this.reasons,
  });

  factory Candidate.fromJson(Map<String, dynamic> j) => Candidate(
    agent: RosterAgent.fromJson(j['agent'] as Map<String, dynamic>),
    eligible: j['eligible'] as bool? ?? false,
    reasons: _strings(j['reasons']),
  );

  final RosterAgent agent;
  final bool eligible;
  final List<String> reasons;
}

extension RosterApi on StaffApi {
  Future<Roster> roster() async => Roster.fromJson(await rosterGet('/roster'));

  Future<List<Candidate>> rosterCandidates(String slotId) async {
    final j = await rosterGet('/roster/slots/$slotId/candidates');
    return [
      for (final c in j['items'] as List? ?? const [])
        Candidate.fromJson(c as Map<String, dynamic>),
    ];
  }

  Future<void> askSwap(String slotId, String? toAgentId, String reason) =>
      rosterPost('/roster/swaps', {
        'slot_id': slotId,
        'to_agent_id': ?toAgentId,
        'reason': reason,
      });

  /// `accept`, `decline` or `cancel`.
  Future<void> swapStep(String exchangeId, String step) =>
      rosterPost('/roster/swaps/$exchangeId/$step');

  /// `signup` or `withdraw`.
  Future<void> openStep(String exchangeId, String step) =>
      rosterPost('/roster/open/$exchangeId/$step');

  Future<void> checkin(
    String slotId, {
    String? code,
    double? lat,
    double? lon,
  }) => rosterPost('/attendance/checkin', {
    'slot_id': slotId,
    'code': ?code,
    'lat': ?lat,
    'lon': ?lon,
  });

  Future<RosterDuty?> crew() async {
    final j = await rosterGet('/attendance/crew');
    final duty = j['duty'];
    return duty is Map<String, dynamic> ? RosterDuty.fromJson(duty) : null;
  }

  Future<void> markCrew(String slotId, String state) =>
      rosterPost('/attendance/$slotId', {'state': state});
}

/// «My shifts»; null when the administrator withheld it.
final rosterProvider = FutureProvider.autoDispose<Roster?>((ref) async {
  try {
    return await ref.read(staffApiProvider).roster();
  } on CrewError {
    return null;
  }
});

final crewProvider = FutureProvider.autoDispose<RosterDuty?>((ref) async {
  try {
    return await ref.read(staffApiProvider).crew();
  } on CrewError {
    return null;
  }
});

// ---------------------------------------------------------------- labels

String postLabel(AppLocalizations l10n, String post) => switch (post) {
  'leader' => l10n.staffPostLeader,
  'driver' => l10n.staffPostDriver,
  'medic' => l10n.staffPostMedic,
  'firefighter' => l10n.staffPostFirefighter,
  'diver' => l10n.staffPostDiver,
  'operator' => l10n.staffPostOperator,
  _ => l10n.staffPostOther,
};

String _statusLabel(AppLocalizations l10n, String s) => switch (s) {
  'asked' => l10n.staffRosterStAsked,
  'accepted' => l10n.staffRosterStAccepted,
  'approved' => l10n.staffRosterStApproved,
  'refused' => l10n.staffRosterStRefused,
  'declined' => l10n.staffRosterStDeclined,
  'cancelled' => l10n.staffRosterStCancelled,
  'expired' => l10n.staffRosterStExpired,
  'open' => l10n.staffRosterStOpen,
  'filled' => l10n.staffRosterStFilled,
  _ => l10n.staffRosterStWithdrawn,
};

Tone _statusTone(String s) => switch (s) {
  'approved' || 'filled' => Tone.green,
  'asked' || 'open' => Tone.amber,
  'accepted' => Tone.orange,
  'refused' => Tone.red,
  _ => Tone.slate,
};

String reasonLabel(AppLocalizations l10n, String r) => switch (r) {
  'speciality_missing' => l10n.staffRosterWhySpeciality,
  'certificate_expired' => l10n.staffRosterWhyCertificate,
  'same_time' => l10n.staffRosterWhySameTime,
  'rest_too_short' => l10n.staffRosterWhyRest,
  'on_leave' => l10n.staffRosterWhyLeave,
  'volunteers_closed' => l10n.staffRosterWhyVolunteers,
  'notice_too_short' => l10n.staffRosterWhyNotice,
  'duty_started' => l10n.staffRosterWhyStarted,
  'monthly_cap' => l10n.staffRosterWhyCap,
  'request_live' => l10n.staffRosterWhyLive,
  _ => l10n.staffRosterWhyUnavailable,
};

String checkinLabel(AppLocalizations l10n, String s) => switch (s) {
  'present' => l10n.staffCheckinPresent,
  'late_in' => l10n.staffCheckinLateIn,
  'late' => l10n.staffCheckinLate,
  'absent' => l10n.staffCheckinAbsent,
  'upcoming' => l10n.staffCheckinUpcoming,
  _ => l10n.staffCheckinPending,
};

Tone checkinTone(String s) => switch (s) {
  'present' => Tone.green,
  'late_in' || 'late' => Tone.amber,
  'absent' => Tone.red,
  _ => Tone.slate,
};

String _two(int n) => n.toString().padLeft(2, '0');

String _when(DateTime start, DateTime end) =>
    '${start.year}-${_two(start.month)}-${_two(start.day)} '
    '${_two(start.hour)}:${_two(start.minute)} → '
    '${_two(end.hour)}:${_two(end.minute)}';

// ---------------------------------------------------------------- the card on the home screens

/// On the home of the staff app: «my shifts», and the check-in as soon as a duty starts.
class RosterCard extends ConsumerWidget {
  const RosterCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(staffControllerProvider);
    if (!(s.me?.shows('field_roster') ?? true)) return const SizedBox.shrink();
    final roster = ref.watch(rosterProvider).asData?.value;
    final l10n = AppLocalizations.of(context);
    final confirm = roster?.toConfirm;
    final waiting = (roster?.incoming.length ?? 0) + (roster?.open.length ?? 0);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        NavCard(
          key: const Key('open-roster'),
          icon: Icons.event_repeat,
          tone: Tone.teal,
          title: l10n.staffRosterTitle,
          subtitle: l10n.staffRosterSub,
          trailing: waiting > 0 ? Pill('$waiting', tone: Tone.orange) : null,
          onTap: () => push(context, const RosterScreen()),
        ),
        if (confirm != null &&
            (s.me?.shows('field_attendance') ?? true) &&
            (s.me?.shows('field_attendance.checkin') ?? true)) ...[
          const SizedBox(height: 8),
          CheckinCard(duty: confirm, method: roster!.checkinMethod),
        ],
      ],
    );
  }
}

/// «Present»: the station's code of the day, or the place read once at the tap.
class CheckinCard extends ConsumerStatefulWidget {
  const CheckinCard({super.key, required this.duty, required this.method});

  final MyDuty duty;
  final String method;

  @override
  ConsumerState<CheckinCard> createState() => _CheckinCardState();
}

class _CheckinCardState extends ConsumerState<CheckinCard> {
  final _code = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _send({String? code, double? lat, double? lon}) async {
    final l10n = AppLocalizations.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref
          .read(staffApiProvider)
          .checkin(widget.duty.slot.id, code: code, lat: lat, lon: lon);
      ref.invalidate(rosterProvider);
    } on CrewError catch (e) {
      _error = switch (e.code) {
        'code_wrong' => l10n.staffCheckinWrongCode,
        'too_far' => l10n.staffCheckinTooFar,
        _ => l10n.staffRosterFailed,
      };
    } on Object {
      _error = l10n.staffRosterFailed;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _byPlace() async {
    final l10n = AppLocalizations.of(context);
    // Read once, now; nothing follows the agent afterwards.
    final at = await ref.read(locationServiceProvider).bestEffort();
    if (at == null) {
      if (mounted) setState(() => _error = l10n.staffCheckinNoPlace);
      return;
    }
    await _send(lat: at.lat, lon: at.lon);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final code = widget.method != 'place';
    final place = widget.method != 'code';
    final d = widget.duty;
    return AppCard(
      key: const Key('checkin-card'),
      borderColor: Theme.of(context).colorScheme.primary,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            l10n.staffCheckinTitle,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          Text(
            '${postLabel(l10n, d.slot.post)} · ${_when(d.duty.startsAt, d.duty.endsAt)}',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: 4),
          Text(l10n.staffCheckinAsk),
          if (code) ...[
            const SizedBox(height: 8),
            TextField(
              key: const Key('checkin-code'),
              controller: _code,
              maxLength: 12,
              textCapitalization: TextCapitalization.characters,
              decoration: InputDecoration(labelText: l10n.staffCheckinCode),
              onChanged: (_) => setState(() {}),
            ),
            FilledButton.icon(
              key: const Key('checkin-by-code'),
              onPressed: _busy || _code.text.trim().length < 4
                  ? null
                  : () => _send(code: _code.text.trim()),
              icon: const Icon(Icons.pin),
              label: Text(l10n.staffCheckinByCode),
            ),
          ],
          if (place) ...[
            const SizedBox(height: 8),
            OutlinedButton.icon(
              key: const Key('checkin-by-place'),
              onPressed: _busy ? null : _byPlace,
              icon: const Icon(Icons.my_location),
              label: Text(l10n.staffCheckinByPlace),
            ),
            const SizedBox(height: 4),
            Text(
              l10n.staffCheckinPrivacy,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                _error!,
                key: const Key('checkin-error'),
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------- «my shifts»

class RosterScreen extends ConsumerStatefulWidget {
  const RosterScreen({super.key});

  @override
  ConsumerState<RosterScreen> createState() => _RosterScreenState();
}

class _RosterScreenState extends ConsumerState<RosterScreen> {
  bool _busy = false;
  bool _failed = false;

  Future<void> _run(Future<void> Function(StaffApi api) call) async {
    setState(() {
      _busy = true;
      _failed = false;
    });
    try {
      await call(ref.read(staffApiProvider));
    } on Object {
      _failed = true;
    } finally {
      if (mounted) setState(() => _busy = false);
      ref.invalidate(rosterProvider);
    }
  }

  Future<void> _ask(MyDuty d) async {
    final asked = await showModalBottomSheet<(String?, String)>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _SwapSheet(duty: d),
    );
    if (asked == null) return;
    await _run((api) => api.askSwap(d.slot.id, asked.$1, asked.$2));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(staffControllerProvider);
    final async = ref.watch(rosterProvider);
    final roster = async.asData?.value;
    final readOnly = s.me?.readOnly ?? false;
    // قاعدة الأزرار (2026-11-19): asking, answering and cancelling a swap
    // are three keys.
    final swapAsk = !readOnly && (s.me?.shows('field_roster.add') ?? true);
    final swaps = !readOnly && (s.me?.shows('field_roster.edit') ?? true);
    final swapCancel =
        !readOnly && (s.me?.shows('field_roster.delete') ?? true);
    final signup = !readOnly && (s.me?.shows('field_roster.signup') ?? true);
    final leader =
        (s.me?.leader ?? false) &&
        (s.me?.shows('field_attendance.leader') ?? true);
    return Scaffold(
      appBar: StaffAppBar(
        title: l10n.staffRosterTitle,
        subtitle: l10n.staffRosterSub,
      ),
      body: Column(
        children: [
          const ConnectionStrip(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async => ref.invalidate(rosterProvider),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (async.isLoading)
                    const Padding(
                      padding: EdgeInsets.all(24),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  else if (roster == null || !roster.inRegister)
                    AppCard(
                      key: const Key('roster-not-in-register'),
                      child: Text(l10n.staffRosterNotInRegister),
                    )
                  else ...[
                    Text(
                      l10n.staffRosterRule,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    if (_failed)
                      Padding(
                        padding: const EdgeInsets.only(top: 8),
                        child: Text(
                          l10n.staffRosterFailed,
                          key: const Key('roster-failed'),
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.error,
                          ),
                        ),
                      ),
                    if (roster.toConfirm != null &&
                        (s.me?.shows('field_attendance') ?? true) &&
                        (s.me?.shows('field_attendance.checkin') ?? true)) ...[
                      const SizedBox(height: 8),
                      CheckinCard(
                        duty: roster.toConfirm!,
                        method: roster.checkinMethod,
                      ),
                    ],
                    if (leader) ...[
                      const SizedBox(height: 8),
                      NavCard(
                        key: const Key('open-crew'),
                        icon: Icons.groups,
                        tone: Tone.navy,
                        title: l10n.staffCrewTitle,
                        onTap: () => push(context, const CrewScreen()),
                      ),
                    ],
                    if (roster.incoming.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      SectionTitle(l10n.staffRosterIncoming),
                      for (final r in roster.incoming)
                        _RequestTile(
                          r,
                          actions: [
                            if (swaps)
                              FilledButton(
                                key: Key('accept-${r.id}'),
                                onPressed: _busy
                                    ? null
                                    : () => _run(
                                        (api) => api.swapStep(r.id, 'accept'),
                                      ),
                                child: Text(l10n.staffRosterAccept),
                              ),
                            if (swaps && r.to != null)
                              OutlinedButton(
                                key: Key('decline-${r.id}'),
                                onPressed: _busy
                                    ? null
                                    : () => _run(
                                        (api) => api.swapStep(r.id, 'decline'),
                                      ),
                                child: Text(l10n.staffRosterDecline),
                              ),
                          ],
                        ),
                    ],
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffRosterDuties),
                    if (roster.duties.isEmpty)
                      AppCard(child: Text(l10n.staffRosterNoDuty)),
                    for (final d in roster.duties)
                      _DutyTile(
                        d,
                        onAsk: swapAsk && d.canAsk && !_busy
                            ? () => _ask(d)
                            : null,
                      ),
                    if (roster.mine.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      SectionTitle(l10n.staffRosterMine),
                      for (final r in roster.mine)
                        _RequestTile(
                          r,
                          actions: [
                            if (swapCancel &&
                                (r.status == 'asked' || r.status == 'accepted'))
                              OutlinedButton(
                                key: Key('cancel-${r.id}'),
                                onPressed: _busy
                                    ? null
                                    : () => _run(
                                        (api) => api.swapStep(r.id, 'cancel'),
                                      ),
                                child: Text(l10n.staffRosterCancel),
                              ),
                          ],
                        ),
                    ],
                    const SizedBox(height: 16),
                    SectionTitle(l10n.staffRosterOpen),
                    if (roster.open.isEmpty)
                      AppCard(child: Text(l10n.staffRosterNoOpen)),
                    for (final o in roster.open)
                      _RequestTile(
                        o.request,
                        reasons: o.eligible || o.signed ? const [] : o.reasons,
                        actions: [
                          if (signup && o.signed)
                            OutlinedButton(
                              key: Key('withdraw-${o.request.id}'),
                              onPressed: _busy
                                  ? null
                                  : () => _run(
                                      (api) => api.openStep(
                                        o.request.id,
                                        'withdraw',
                                      ),
                                    ),
                              child: Text(l10n.staffRosterWithdraw),
                            )
                          else if (signup && o.eligible)
                            FilledButton(
                              key: Key('signup-${o.request.id}'),
                              onPressed: _busy
                                  ? null
                                  : () => _run(
                                      (api) =>
                                          api.openStep(o.request.id, 'signup'),
                                    ),
                              child: Text(l10n.staffRosterSignup),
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
    );
  }
}

class _DutyTile extends StatelessWidget {
  const _DutyTile(this.d, {this.onAsk});

  final MyDuty d;
  final VoidCallback? onAsk;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = d.slot.state;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: AppCard(
        key: Key('duty-${d.slot.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${postLabel(l10n, d.slot.post)} · ${d.duty.title}',
                    style: theme.textTheme.titleSmall,
                  ),
                ),
                if (state != null && state != 'upcoming')
                  Pill(checkinLabel(l10n, state), tone: checkinTone(state)),
              ],
            ),
            Text(
              [
                _when(d.duty.startsAt, d.duty.endsAt),
                ?d.duty.unitName,
                ?d.slot.resourceLabel,
              ].join(' · '),
              style: theme.textTheme.bodySmall,
            ),
            if (!d.canAsk && d.askReasons.isNotEmpty)
              Text(
                [for (final r in d.askReasons) reasonLabel(l10n, r)].join('، '),
                style: theme.textTheme.bodySmall,
              ),
            if (onAsk != null)
              Align(
                alignment: AlignmentDirectional.centerEnd,
                child: TextButton.icon(
                  key: Key('ask-${d.slot.id}'),
                  onPressed: onAsk,
                  icon: const Icon(Icons.swap_horiz),
                  label: Text(l10n.staffRosterAsk),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _RequestTile extends StatelessWidget {
  const _RequestTile(
    this.r, {
    this.actions = const [],
    this.reasons = const [],
  });

  final RosterRequest r;
  final List<Widget> actions;
  final List<String> reasons;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: AppCard(
        key: Key('request-${r.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    postLabel(l10n, r.post),
                    style: theme.textTheme.titleSmall,
                  ),
                ),
                Pill(_statusLabel(l10n, r.status), tone: _statusTone(r.status)),
              ],
            ),
            Text(
              [
                _when(r.startsAt, r.endsAt),
                ?r.unitName,
                ?r.resourceLabel,
              ].join(' · '),
              style: theme.textTheme.bodySmall,
            ),
            if (r.kind == 'swap' && r.from != null)
              Text(l10n.staffRosterFrom(r.from!.name)),
            if (r.kind == 'swap')
              Text(
                r.to != null
                    ? l10n.staffRosterTo(r.to!.name)
                    : l10n.staffRosterAnyAgent,
              ),
            if (r.reason.isNotEmpty)
              Text(r.reason, style: theme.textTheme.bodySmall),
            if (reasons.isNotEmpty)
              Text(
                [for (final x in reasons) reasonLabel(l10n, x)].join('، '),
                style: TextStyle(color: theme.colorScheme.error),
              ),
            if (actions.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(alignment: WrapAlignment.end, spacing: 8, children: actions),
            ],
          ],
        ),
      ),
    );
  }
}

/// Whom to ask: the eligible colleagues of the station first, with why the others may not.
class _SwapSheet extends ConsumerStatefulWidget {
  const _SwapSheet({required this.duty});

  final MyDuty duty;

  @override
  ConsumerState<_SwapSheet> createState() => _SwapSheetState();
}

class _SwapSheetState extends ConsumerState<_SwapSheet> {
  late final Future<List<Candidate>> _pool = ref
      .read(staffApiProvider)
      .rosterCandidates(widget.duty.slot.id);
  final _reason = TextEditingController();

  /// The colleague asked; the empty string for any eligible one.
  String _to = '';

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        16,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: FutureBuilder<List<Candidate>>(
        future: _pool,
        builder: (context, snap) {
          final pool = snap.data ?? const <Candidate>[];
          return ListView(
            shrinkWrap: true,
            children: [
              Text(
                l10n.staffRosterPickAgent,
                style: Theme.of(context).textTheme.titleMedium,
              ),
              if (snap.connectionState != ConnectionState.done)
                const Padding(
                  padding: EdgeInsets.all(16),
                  child: Center(child: CircularProgressIndicator()),
                ),
              RadioGroup<String>(
                groupValue: _to,
                onChanged: (v) => setState(() => _to = v ?? ''),
                child: Column(
                  children: [
                    RadioListTile<String>(
                      key: const Key('swap-any'),
                      value: '',
                      title: Text(l10n.staffRosterAnyAgent),
                    ),
                    for (final c in pool)
                      RadioListTile<String>(
                        key: Key('swap-to-${c.agent.id}'),
                        value: c.agent.id,
                        enabled: c.eligible,
                        title: Text(c.agent.name),
                        subtitle: c.eligible
                            ? null
                            : Text(
                                [
                                  for (final r in c.reasons)
                                    reasonLabel(l10n, r),
                                ].join('، '),
                              ),
                      ),
                  ],
                ),
              ),
              TextField(
                key: const Key('swap-reason'),
                controller: _reason,
                maxLength: 500,
                decoration: InputDecoration(labelText: l10n.staffRosterReason),
              ),
              FilledButton(
                key: const Key('swap-send'),
                onPressed: () =>
                    Navigator.of(context)
                        .pop((_to.isEmpty ? null : _to, _reason.text.trim())),
                child: Text(l10n.staffRosterSend),
              ),
            ],
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------- the leader's crew

/// The crew of the duty under way, with who confirmed; the leader confirms an agent without a
/// phone, or marks them absent. The record says who confirmed.
class CrewScreen extends ConsumerStatefulWidget {
  const CrewScreen({super.key});

  @override
  ConsumerState<CrewScreen> createState() => _CrewScreenState();
}

class _CrewScreenState extends ConsumerState<CrewScreen> {
  bool _busy = false;
  bool _failed = false;

  Future<void> _mark(String slotId, String state) async {
    setState(() {
      _busy = true;
      _failed = false;
    });
    try {
      await ref.read(staffApiProvider).markCrew(slotId, state);
    } on Object {
      _failed = true;
    } finally {
      if (mounted) setState(() => _busy = false);
      ref.invalidate(crewProvider);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(crewProvider);
    final duty = async.asData?.value;
    return Scaffold(
      appBar: StaffAppBar(title: l10n.staffCrewTitle, subtitle: duty?.title),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(crewProvider),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (async.isLoading)
              const Center(child: CircularProgressIndicator())
            else if (duty == null)
              AppCard(child: Text(l10n.staffCrewNoDuty))
            else ...[
              Text(
                _when(duty.startsAt, duty.endsAt),
                style: Theme.of(context).textTheme.bodySmall,
              ),
              if (_failed)
                Text(
                  l10n.staffRosterFailed,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              for (final slot in duty.slots)
                if (slot.agent != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: AppCard(
                      key: Key('crew-${slot.id}'),
                      child: Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(slot.agent!.name),
                                Text(
                                  postLabel(l10n, slot.post),
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                            ),
                          ),
                          if (slot.state != null)
                            Pill(
                              checkinLabel(l10n, slot.state!),
                              tone: checkinTone(slot.state!),
                            ),
                          if (slot.state != 'present' &&
                              slot.state != 'late_in')
                            IconButton(
                              key: Key('crew-confirm-${slot.id}'),
                              tooltip: l10n.staffCrewConfirm,
                              onPressed: _busy
                                  ? null
                                  : () => _mark(slot.id, 'present'),
                              icon: const Icon(Icons.check_circle_outline),
                            ),
                          if (slot.state != 'absent')
                            IconButton(
                              key: Key('crew-absent-${slot.id}'),
                              tooltip: l10n.staffCrewMarkAbsent,
                              onPressed: _busy
                                  ? null
                                  : () => _mark(slot.id, 'absent'),
                              icon: const Icon(Icons.person_off_outlined),
                            ),
                        ],
                      ),
                    ),
                  ),
            ],
          ],
        ),
      ),
    );
  }
}
