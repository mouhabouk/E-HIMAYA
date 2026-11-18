# AU1: the auditor's window

Source: Yamen's request (2026-11-17): «نافذة للمدقق يمنحها مدير النظام ليقوم بمتابعة جميع عمليات الحذف والتحيين وجميع
الحسابات والصلاحيات والفرق الجاهزة والموارد المتاحة وغير ذلك». Prototyped in isolation
(`/mnt/project-files/additions/38-auditor/`, [SIM] data). Yamen's decision on the prototype (2026-11-17): «موافق نفذ
مع إمكانية إرسال الملاحظات والتوصيات لرئيس قاعة العمليات أو عدة أطراف مع تسجيل تأكيد وصول الرسالة في صورة فتحها
بمعنى يظهر للمدقق من فتح الرسالة ومن لم يفتحها بالتاريخ والساعة», which also approved the new role «مدقق».

Report: `docs/phase-au-report.html`.

## 1. Principles

1. **Read only.** No edit, delete or restore anywhere. The only write an auditor makes is a note.
2. **No new log.** Everything is read from what exists:
   - insertions, updates and deletions: the change journal `audit.change` (the same filter and the same masking of
     personal values as the administrator's «سجل التغييرات», `app/modules/audit/journal.py`);
   - reads, exports and sign-ins: the hash-chained `audit.log`, details redacted as in the security admin's view;
   - accounts: the Keycloak directory (no e-mail, no phone) and their history in `access.account_admin_log`;
   - permissions: the rules of the permissions page (`access.feature_rule`) and the ideas stopped for everyone;
   - readiness: open shifts and resource status (`ops.*`), the same data as the staff and resources pages.
3. **Scope.** A national auditor sees everything; an auditor of one gouvernorat sees that gouvernorat only (changes by
   `gouvernorat_code`, accounts, readiness, rules). Reads go through `as_system` after the scope filter is applied.
4. **The auditor is watched.** Every tab opened (`auditor.<tab>`), every export and every note sent is recorded in
   `audit.log` under the auditor's name.

## 2. API (`app/modules/auditor/router.py`)

`/api/v1/staff/auditor` (role `auditor`, page `auditor` granted):

| Route | Tab / button | What |
| --- | --- | --- |
| `GET /summary?hours=` | page | counts by op and schema, last deletions, signals, account and permission changes (7 days), readiness totals |
| `GET /changes` | `auditor.changes` | the journal, cursor pages of 50 |
| `GET /export` | `auditor.export` | the same filter as CSV (BOM, at most 5000 rows) |
| `GET /accounts`, `GET /accounts/{id}/history` | `auditor.accounts` | accounts without contact details, their history and personal rules |
| `GET /permissions?days=` | `auditor.permissions` | rules created or revoked in the period, ideas stopped |
| `GET /readiness` | `auditor.readiness` | per gouvernorat and per kind, resource status changes in 24 h |
| `GET /log` | `auditor.log` | `audit.log`, redacted |
| `GET /notes`, `GET /notes/{id}` | `auditor.notes` | the notes sent with their receipts |
| `POST /notes` | `auditor.notes_send` | send a note or a recommendation |

Signals: `bulk_delete` (20 or more deletions of one table by one account within 10 minutes), `night_grant` (a grant
created between 22:00 and 06:00 Tunis time), `account_reenabled` (an account enabled again), `no_ready_team` (a
gouvernorat with no team ready on duty).

`/api/v1/staff/auditor-notes` (any staff role, tab `dispatches.auditor_notes`): `GET` lists the notes received, the
body hidden until opened, with the unopened count; `POST /{id}/open` returns the body and records the receipt: the
first opening sets `opened_at` (and writes `auditor.note_opened` to the audit log), later ones only `last_opened_at`
and `opens`. A non-recipient gets 404.

## 3. Data (`0129_auditor`)

- `register.auditor_note`: kind (`note` | `recommendation`), subject, body, optional `change_id` (a journal entry),
  gouvernorat of a regional auditor, author.
- `register.auditor_note_recipient`: one row per recipient (account id, name, roles and gouvernorat at sending time),
  `delivered_at`, `opened_at`, `last_opened_at`, `opens`.

Both are journaled (`audit.journal_attach`; the body is personal and is not kept in the journal). Recipients must be
enabled accounts, inside a regional auditor's gouvernorat, never the auditor; at most 50.

## 4. Role and grants

- Role `auditor` (staff realm, support function, no operational right), granted by a national account admin.
- Page `auditor` in the catalogue, **dormant**: hidden from everyone, the role included, until the administrator grants
  it from the permissions page to an account, a group or a role, for a gouvernorat or all, until a date. A page grant
  opens the reads; the two buttons need their own grant. Never grantable to a technical account.
- Idea `idea.auditor` (tracker AU1) holds the page, its tabs and buttons and the inbox tab.

## 5. Dashboard

- `/auditor` (`src/pages/AuditorPage.tsx`), menu entry under «اللوحات الأم وإعدادات النظام», tabs by `?tab=`; an
  account holding only `auditor` lands there.
- The inbox (`src/components/AuditorInbox.tsx`) sits at the top of «التوجيهات والردود» and shows nothing when empty.
