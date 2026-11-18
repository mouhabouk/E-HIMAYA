# OS16: continuous staff training

Source: idea OS16 «التكوين المستمر للأعوان». Prototyped in isolation (`/mnt/project-files/additions/40-staff-training/`,
plan and twelve [SIM] screens), approved by Yamen on 2026-11-18 («نفذ»), then built integrated in the personnel
management (dashboard) and the staff app, with four requests of the same day: the library organised under axes, the
training team feeding it, updating it and adding axes with a push to the dashboard and the apps, an update held until
published, and every question under update or withdrawn hidden from the apps at once.

## 1. What changes and what stays

- No new page: one tab «التكوين المستمر» of the personnel management (`/personnel/training` and its sub-tabs), one
  section «التكوين المستمر» in the agent's file, and one card «تكويني» in the staff app (shift and missions screens).
- The certificates and skills stay where they were (`inv.agent_skill`); the training reads them to assign a lesson
  60 days before a certificate expires, and alerts the centre head.
- The only new data is the training schema (migration `0132_training`): axes (`topic`), media, lessons and their
  questions, campaigns, assignments, attempts, duty slots, the assistant's suggestions, the rules (`setting`) and the
  phones' sync (`device_sync`), with row security by gouvernorat (national content is read by all).

## 2. The library by axis

- An axis is a tree of three levels at most (`TOPIC_DEPTH_MAX`), seeded with six roots (first aid, fire, rescue,
  hazmat, road, safety) and sixteen children. The training team adds, renames, moves and hides axes; an axis that
  still holds content cannot be deleted (`topic_not_empty`).
- Lessons, questions, videos and PDF files carry `topic_ids`; every list filters by an axis and its branch, and every
  axis shows its counts. Hiding an axis hides its whole branch from the apps.
- A [SIM] starter library (`app.modules.training.sim`, run by the demo seed) gives every child axis one published
  lesson with two paragraphs and three questions with their answers.

## 3. The update held until published

- Editing a published lesson or a question of a published lesson writes `pending` (by whom, when); the published
  version stays in the apps until «نشر التحيين» applies it and raises the version, or «إلغاء التحيين» drops it.
- A question with a pending update, or withdrawn, leaves the apps at once (`service.question_ids`). A lesson with
  fewer than three usable questions reads but its quiz pauses (`quiz_short` on the dashboard, `quiz_open=false` on
  the phone).
- A new version of a medium (`replaces_id`) swaps into its lessons only when published.

## 4. Sync with the dashboard and the phones

- Yamen's standing rule (2026-11-18, one piece of information synchronised across the apps): the training tables
  join the one change feed (`sync.domain.JOURNAL_KINDS`: `training_library`, `training_topic`, `training_lesson`,
  `training_question`, `training_media`, `training_campaign`, `training_result` named by the agent, `training_slot`).
  The dashboard reloads the training page on those kinds; the staff app reloads «تكويني».
- Every change of the library raises `setting.library_rev` and sends a silent push (`type: training`) to the phones
  of the gouvernorat (all phones for national content). The phone asks `GET /api/v1/crew/training/library` with
  `If-None-Match` and gets 304 while nothing changed; each fetch is recorded in `device_sync`, and the «المزامنة
  والقواعد» tab shows the phones up to date, behind or never synced, and what is held.

## 5. The staff app «تكويني»

- The library, my assignments and my certificates are kept sealed on the phone (key of the missions' box, erased
  with it) and read offline. The quiz draws `quiz_size` questions, scores at once with the explanations, and the
  attempt waits on the phone until the server has it (sent once, by its local id). Videos and PDFs need a network.
- The card hides when the administrator withholds `field_training`; the quiz hides with `field_training.quiz`.

## 6. Campaigns, board, results, assistant

- A campaign in four steps (topic, lessons, targets by units and skills, due date) assigns its lessons; the centre
  head's board shows the done on time, late, open, certificates soon and first-try pass rate, the alerts and the
  questions staff find hard; the results sheet of a period prints to PDF and exports to Excel.
- The local assistant drafts questions for review, suggests missing lessons and proposes campaign topics from the
  incident reports; nothing applies without a decision.

## 7. Permissions

One page `training` of the catalogue (group hr) with its tabs and buttons, and `field_training` for the app; the idea
`training` in `ideas.py` holds both and the background loop `training-watch`. The training team is a group granted
with `act_as personnel_officer`.
