import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/ui/components.dart';
import '../../core/ui/list_search.dart';
import '../../core/ui/tokens.dart';
import '../../l10n/app_localizations.dart';
import '../partner_body_models.dart';
import '../staff_api.dart';
import '../staff_chrome.dart';
import '../staff_controller.dart';

/// The body's list, asked again after every change.
final bodyMembersProvider = FutureProvider.autoDispose<BodyMembers>(
  (ref) => ref.read(staffApiProvider).bodyMembers(),
);

const _tones = {
  'pending': Tone.amber,
  'active': Tone.green,
  'suspended': Tone.slate,
  'refused': Tone.red,
};

final _username = RegExp(r'^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$');

/// Crisis management, phase 3c: the body's accounts manager submits and keeps the list of its own
/// body's members, within the cap the system administrator set; the administrator still accepts or
/// refuses every account. The four buttons follow the catalogue keys `partner_body_members.*`.
class PartnerBodyMembersScreen extends ConsumerStatefulWidget {
  const PartnerBodyMembersScreen({super.key, required this.me});

  final BodyMe me;

  @override
  ConsumerState<PartnerBodyMembersScreen> createState() =>
      _PartnerBodyMembersScreenState();
}

class _PartnerBodyMembersScreenState
    extends ConsumerState<PartnerBodyMembersScreen> {
  String _q = '';
  String? _error;
  bool _busy = false;

  Future<void> _run(Future<void> Function(StaffApi api) action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action(ref.read(staffApiProvider));
      ref.invalidate(bodyMembersProvider);
    } on CrewError catch (e) {
      setState(() => _error = e.code);
    } on Object {
      setState(() => _error = 'network');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _form({BodyMember? member}) async {
    final values = await showDialog<Map<String, Object?>>(
      context: context,
      builder: (_) => _MemberForm(member: member),
    );
    if (values == null) return;
    await _run(
      (api) async => member == null
          ? await api.addBodyMember(values)
          : await api.editBodyMember(member.id, values),
    );
  }

  Future<void> _archive(BodyMember member) async {
    final reason = await showDialog<String>(
      context: context,
      builder: (_) => _ReasonDialog(member: member),
    );
    if (reason == null) return;
    await _run((api) async => api.archiveBodyMember(member.id, reason));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final me = widget.me;
    final async = ref.watch(bodyMembersProvider);
    final data = async.asData?.value;
    final canAdd = me.shows('partner_body_members.add');
    final canEdit = me.shows('partner_body_members.edit');
    final canArchive = me.shows('partner_body_members.archive');
    final rows = [
      for (final m in data?.items ?? const <BodyMember>[])
        if (matchesQuery(_q, [m.fullName, m.username, m.subUnit, m.title])) m,
    ];
    return Scaffold(
      appBar: StaffAppBar(title: l10n.bodyMembersTitle, subtitle: me.bodyName),
      body: RefreshIndicator(
        onRefresh: () async {
          await ref
              .refresh(bodyMembersProvider.future)
              .then<void>((_) {}, onError: (_) {});
        },
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              l10n.bodyMembersIntro,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 12),
            if (me.shows('partner_body_members.search'))
              ListSearchField(onChanged: (v) => setState(() => _q = v)),
            if (data != null)
              Row(
                children: [
                  Expanded(
                    child: Text(
                      data.cap == null
                          ? '${data.used}'
                          : l10n.bodyMembersCap(data.used, data.cap!),
                      key: const Key('members-cap'),
                    ),
                  ),
                  if (canAdd)
                    FilledButton.icon(
                      key: const Key('member-add'),
                      onPressed: _busy || data.full ? null : () => _form(),
                      icon: const Icon(Icons.add),
                      label: Text(l10n.bodyMembersAdd),
                    ),
                ],
              ),
            if (data != null && data.full && canAdd)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(l10n.bodyMembersFull),
              ),
            const SizedBox(height: 8),
            if (async.isLoading && data == null)
              const Center(child: CircularProgressIndicator()),
            if (async.hasError)
              AppCard(
                color: Tone.amber.colors(context).tint,
                child: Text(l10n.staffOffline),
              ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(
                  l10n.bodyMembersRefusedCode(_error!),
                  key: const Key('members-error'),
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ),
            if (data != null && rows.isEmpty)
              Text(
                _q.isEmpty ? l10n.bodyMembersEmpty : l10n.listNoMatch,
                key: const Key('members-empty'),
              ),
            for (final m in rows)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: AppCard(
                  key: Key('member-${m.id}'),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Text(
                            m.fullName,
                            style: Theme.of(context).textTheme.titleSmall,
                          ),
                          Pill(
                            _statusLabel(l10n, m.status),
                            tone: _tones[m.status] ?? Tone.slate,
                          ),
                          if (m.manager)
                            Pill(l10n.bodyMembersManager, tone: Tone.navy),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(m.username, textDirection: TextDirection.ltr),
                      if (m.title != null || m.subUnit != null)
                        Text(
                          [m.title, m.subUnit].whereType<String>().join(' · '),
                        ),
                      if (m.phone != null)
                        Text(m.phone!, textDirection: TextDirection.ltr),
                      if (m.reason != null)
                        Text(
                          m.reason!,
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      if (m.editable && (canEdit || (canArchive && !m.manager)))
                        Align(
                          alignment: AlignmentDirectional.centerEnd,
                          child: Wrap(
                            spacing: 8,
                            children: [
                              if (canEdit)
                                OutlinedButton.icon(
                                  key: Key('member-edit-${m.id}'),
                                  onPressed: _busy
                                      ? null
                                      : () => _form(member: m),
                                  icon: const Icon(Icons.edit_outlined),
                                  label: Text(l10n.bodyMembersEdit),
                                ),
                              if (canArchive && !m.manager)
                                TextButton.icon(
                                  key: Key('member-archive-${m.id}'),
                                  onPressed: _busy
                                      ? null
                                      : () => unawaited(_archive(m)),
                                  icon: const Icon(Icons.archive_outlined),
                                  label: Text(l10n.bodyMembersArchive),
                                ),
                            ],
                          ),
                        ),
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
  'pending' => l10n.bodyMembersPending,
  'active' => l10n.bodyMembersActive,
  'suspended' => l10n.bodyMembersSuspended,
  _ => l10n.bodyMembersRefused,
};

/// A member's details: all of them for a new member, the username only while it waits.
class _MemberForm extends StatefulWidget {
  const _MemberForm({this.member});

  final BodyMember? member;

  @override
  State<_MemberForm> createState() => _MemberFormState();
}

class _MemberFormState extends State<_MemberForm> {
  late final Map<String, TextEditingController> _c = {
    'full_name': TextEditingController(text: widget.member?.fullName),
    'username': TextEditingController(text: widget.member?.username),
    'phone': TextEditingController(text: widget.member?.phone),
    'email': TextEditingController(text: widget.member?.email),
    'title': TextEditingController(text: widget.member?.title),
    'sub_unit': TextEditingController(text: widget.member?.subUnit),
  };

  bool get _usernameOpen =>
      widget.member == null || widget.member!.status == 'pending';

  bool get _valid =>
      _c['full_name']!.text.trim().length >= 2 &&
      _username.hasMatch(_c['username']!.text.trim());

  @override
  void dispose() {
    for (final c in _c.values) {
      c.dispose();
    }
    super.dispose();
  }

  Map<String, Object?> _values() {
    String? opt(String k) {
      final v = _c[k]!.text.trim();
      return v.isEmpty ? null : v;
    }

    return {
      'full_name': _c['full_name']!.text.trim(),
      if (_usernameOpen) 'username': _c['username']!.text.trim(),
      'phone': opt('phone'),
      'email': opt('email'),
      'title': opt('title'),
      'sub_unit': opt('sub_unit'),
    };
  }

  Widget _field(
    String key,
    String label, {
    bool required = false,
    bool ltr = false,
    bool enabled = true,
    TextInputType? keyboard,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: TextField(
      key: Key('member-$key'),
      controller: _c[key],
      enabled: enabled,
      keyboardType: keyboard,
      textDirection: ltr ? TextDirection.ltr : null,
      onChanged: (_) => setState(() {}),
      decoration: InputDecoration(
        label: Text.rich(
          TextSpan(
            text: label,
            children: [
              if (required)
                TextSpan(
                  text: ' *',
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
            ],
          ),
        ),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(
        widget.member == null ? l10n.bodyMembersAdd : l10n.bodyMembersEdit,
      ),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            _field('full_name', l10n.bodyMembersName, required: true),
            _field(
              'username',
              l10n.bodyMembersUsername,
              required: true,
              ltr: true,
              enabled: _usernameOpen,
            ),
            _field(
              'phone',
              l10n.bodyMembersPhone,
              ltr: true,
              keyboard: TextInputType.phone,
            ),
            _field(
              'email',
              l10n.bodyMembersEmail,
              ltr: true,
              keyboard: TextInputType.emailAddress,
            ),
            _field('title', l10n.bodyMembersJobTitle),
            _field('sub_unit', l10n.bodyMembersSubUnit),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(l10n.bodyMembersCancel),
        ),
        FilledButton(
          key: const Key('member-save'),
          onPressed: _valid ? () => Navigator.pop(context, _values()) : null,
          child: Text(l10n.bodyMembersSave),
        ),
      ],
    );
  }
}

/// The reason a member leaves the list (five characters at least, as the server asks).
class _ReasonDialog extends StatefulWidget {
  const _ReasonDialog({required this.member});

  final BodyMember member;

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
    final text = _reason.text.trim();
    return AlertDialog(
      title: Text('${l10n.bodyMembersArchive} · ${widget.member.fullName}'),
      content: TextField(
        key: const Key('member-archive-reason'),
        controller: _reason,
        maxLength: 500,
        onChanged: (_) => setState(() {}),
        decoration: InputDecoration(labelText: l10n.bodyMembersArchiveReason),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(l10n.bodyMembersCancel),
        ),
        FilledButton(
          key: const Key('member-archive-confirm'),
          onPressed: text.length < 5
              ? null
              : () => Navigator.pop(context, text),
          child: Text(l10n.bodyMembersArchive),
        ),
      ],
    );
  }
}
