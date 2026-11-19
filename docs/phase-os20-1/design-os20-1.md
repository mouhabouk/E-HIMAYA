# OS20-1: the automatic link with the partner bodies that have a system

Source: backlog line OS20-1, parked by Yamen on 2026-11-12 («الترابط بين الجهات لا يتم إلا عن طريق الهاتف») and reopened
on 2026-11-19 after the isolated prototype (`/mnt/project-files/prototypes/partner-exchange/v2-channels/`, screens 01 to
17): «أعجبتني الفكرة بإمكانك استغلالها عند كل تدخل», then «انطلق في تنفيذها وإلى أن تتم عملية الاتفاق مع الجهات يمكن
لمدير النظام حجبها وقتيا». The phone liaison of OS20 stays the base: the automatic link is added to the same report, the
same bodies and the same page (`/liaison`), never a new standalone page.

## 1. What changes and what stays

- New: a channel per body (two_way, notify, trial [SIM], phone by default), the agreement of a body (national, kept by
  the central room's operations manager), the share of a report with a body's system and its stages, short messages both
  ways, the red call bar when no receipt comes, the inbox of what the bodies offer, and the exchange log.
- Unchanged: the level of a report, the parties, the calls and the reminders of OS20, the softphone. A body without an
  agreement, or every body when the system administrator hides the idea, is reached by phone exactly as before.
- The whole automatic link is one idea of the permissions catalogue (`idea.liaison_exchange`, OS20-1): hidden for some
  roles or stopped for everyone, the channel reads «phone», the share, inbox and log routes answer 403
  `feature_hidden`, the partners' endpoint answers 503 `link_stopped` and the `liaison-exchange` loop stops. Nothing is
  deleted: once shown again, the shares and their history are back.

## 2. The channels

| Channel | What it does |
|---|---|
| `two_way` | The report goes to the body's system, signed; the body answers through the platform (received, accepted with means and arrival, declined, en route, on scene), writes short messages and offers incidents. |
| `notify` | The report goes to the body's system; the body does not answer through it. The room follows up by phone. |
| `trial` [SIM] | A simulated partner inside the server answers at once (received), then accepts after 20 s, sets off at 45 s and arrives at the announced time. To try the whole flow before an agreement is signed. |
| `phone` | The default: OS20 as it is. |

## 3. The agreement of a body

`GET/PUT /api/v1/staff/liaison/bodies/{id}/agreement`, `POST …/agreement/key`, `POST …/agreement/test` (national
`ops_manager` only, catalogue button `liaison.agreements`). It holds the reference and the date of the signed
agreement, the body's endpoint (https), the key id and the HMAC secret (encrypted with the field cipher, shown once when
created), its expiry (warned 30 days before), the data profile, the receipt window (60 s) and the attempts (3) before the
call bar, the last connection test, and the exchange of the last 30 days (sent, received, mean time to receipt).

The data profile: for each field, `send`, `reason` (only with a written reason) or `never`. The kind, the place and the
time are always sent. The reporter's identity and the photos can never be `send`: at most `reason`
(`422 personal_needs_reason`). The reporter is sent as tracking codes, never a name or a number; the photos as references.

## 4. Sharing a report

In the body's row of the report (`LiaisonPanel` → `PartyLink`): the room ticks what is sent within the profile, writes
the reason when a personal field is chosen (`422 reason_required`) and a short description, and sees the message as the
body will receive it. `POST /incidents/{i}/parties/{p}/share` (button `liaison.share`); one share per party; a phone body
answers `409 phone_only`.

The message: an EDXL-DE-like envelope (`distribution`: id, sender, recipient, sent, status Actual or Exercise) around the
event (`incident.shared`, `incident.notified`, `incident.updated`, `message.sent`, `offer.taken`, `offer.declined`,
`link.test`), the fields chosen and a CAP 1.2 alert with `scope=Restricted` (OS1's renderer, new `scope` and
`restriction`).

The stages (`StageTrack`): sent → received (the body's signed receipt) → accepted (means, expected arrival) → en route →
on scene, or declined with its reason. A stage never goes back, and nothing changes once the report is closed. The share
and its messages are read-only on a closed report (`409 closed_record`). «Send data update» sends the report as it is
now with the same fields.

The call bar: when the body has not acknowledged after the agreement's attempts or window, a red bar «call them now»
opens the call recorder of the same row (softphone or by hand), which records the call as any OS20 call.

## 5. Security

- Mutual TLS: the reverse proxy asks the body's client certificate on `/api/v1/partners/`; the platform's own client
  certificate and CA for outgoing calls are `LIAISON_CLIENT_CERT_FILE`, `LIAISON_CLIENT_KEY_FILE`, `LIAISON_CA_FILE`.
- Every call both ways is signed: `X-Ehimaya-Key-Id`, `X-Ehimaya-Timestamp`, `X-Ehimaya-Signature: sha256=HMAC(secret,
  "timestamp.body")`, and an `Idempotency-Key`. An answer must be signed too, else it is not trusted.
- Incoming calls (`POST /api/v1/partners/liaison/events`, 64 KB at most): unknown key, bad signature, clock more than 5
  minutes off, expired key, missing idempotency key, a body that is not `two_way`, an unknown event or share: refused and
  written to the log with its reason. A repeated idempotency key answers the first receipt (`duplicate: true`).
- Retries every 30 s, at most 40 attempts, then `stale`. Everything hosted in Tunisia with the platform.

## 6. The inbox

What a body offers (`incident.offered`, `support.requested`) waits in the inbox of the room of the place (tab «الوارد من
الجهات», `liaison.inbox`): nothing enters without a person (`liaison.inbox_decide`). Create a report (intake channel
`partner`, the body named as its source), link it to an open report (the platform suggests the nearest one of the same
kind within 1 km and the last hour; the body joins the report's parties), or decline it with a reason. The answer goes
back to the body. On the trial channel, the room can send itself a [SIM] offer to try the inbox.

## 7. The exchange log

Tab «سجل التبادل» (`liaison.exchange_log`): every message sent or received, refused ones included, with the time, the
direction, the body, the event, the report, the delivery, the signature, the attempts and the error; the detail shows the
idempotency key and the payload. Search, filters (direction, delivery, period) and CSV · Excel · PDF.

## 8. Data

Migration `0137_liaison_exchange`: `liaison.body.channel`, `liaison.agreement`, `liaison.share` (one per party),
`liaison.message`, `liaison.exchange`, `liaison.inbound`; `reports.report` accepts the intake channel `partner`. Row
security by gouvernorat (agreements readable by all rooms, written by the national level). Change journal on every table;
the sync feed carries agreements (`liaison_body`), shares and messages (`liaison_incident`) and the inbox
(`liaison_inbound`); the exchange log stays out (`NOT_SYNCED`: live log). The share stays open on purpose (its life
follows the report, locked by the report's own closed rule); a decided inbox item is not edited.

## 9. Tests

`services/api/tests/test_liaison_exchange.py` (agreements national and personal data guarded; a share through its stages
with the trial partner; a phone body; the call bar with a body that does not answer and the signature of the call; the
partners' signed events, duplicates and refusals; the inbox; the idea stopped falling back to the phone) and
`apps/dashboard/src/components/LiaisonLink.test.tsx`.
