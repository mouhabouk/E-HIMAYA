# Notes for Claude sessions

- Replies to the project owner (Yamen) are in Arabic.
- Every surface follows `docs/design-system.md` (standing rule).
- Integration first (Yamen, 2026-11-13, standing rule): a new feature joins the screens, pages and data that already
  exist (crisis axis, decision window, interactive map ...) instead of a new standalone page; no duplicated element or
  hazard drawn twice. Any data on a map is also an optional layer of the interactive map, without removing its source.
- The system administrator holds every delivered idea (Yamen, 2026-11-16, standing rule): each feature is an entry of
  the permissions catalogue (`services/api/app/modules/features/catalogue.py`), one page for the whole idea with its
  tabs and buttons, so the administrator reveals, withholds or grants it from the permissions page; the server refuses
  what is hidden and every surface (dashboard, apps) hides it too.
- Living references follow development (Yamen, 2026-11-13, standing rule): the atlas (with its PDF book) and the other
  generated references (tracker, mind maps, workbook, model, web) are rebuilt by `scripts/refresh-all.sh`, never edited
  by hand. A new screen, tab or window joins the atlas on the next run; give it a line in `scripts/atlas/apps_catalog.py`
  (apps) or `scripts/atlas/content.py` (dashboard) for a better title, and in `scripts/atlas/chapters.py` if it opens a new system.
- At the end of every phase, update the design reference, the UML diagrams, the project description, the
  specification and the presentation for officials together, as described in `docs/phase-end.md`. Not after each element.
- One HTML report per phase, plus `docs/versions.md`. Simulations carry the amber [SIM] badge.
- Every axis in the administrator's hands (Yamen, 2026-11-16, standing rule): a new idea joins
  `services/api/app/modules/features/ideas.py` (its pages, tabs, buttons, background loops and map layers) before it
  is merged, so the system administrator can hide it for some or stop it for everyone from the permissions page;
  `tests/test_ideas.py` fails otherwise.
- Every idea joins the data sync, automatically (Yamen, 2026-11-18, standing rule: «one piece of information is the same
  on the dashboard and in every app»): migrations/env.py attaches the change journal to every new table, and every
  journaled table reaches the feed of every surface, named in `JOURNAL_KINDS` (`services/api/app/modules/sync/domain.py`)
  or as «schema.table». Leaving a table out takes a line in `NOT_SYNCED` with its reason; give a new card a kind name
  and its query roots in `apps/dashboard/src/lib/sync.ts` (`STALE`), and reload it in the apps that show it.
  `tests/test_sync_registry.py` fails otherwise.
- A closed record is closed for every surface (Yamen, 2026-11-18, standing rule): a new idea with a closed state (ended,
  cancelled, closed...) locks its table and its parts in `services/api/app/modules/closed/rules.py` (the database
  refuses the change, the API answers 409 `closed_record`, the screens show it read-only), or says there why it stays
  open. `tests/test_closed_records.py` fails otherwise.
- Every table exports in three formats (Yamen, 2026-11-18, standing rule «قاعدة التصدير»): every table, list or report
  of the platform is exported as CSV, Excel and PDF, with the same buttons and the same way on every surface. The
  dashboard shows `components/ExportButtons` (CSV · Excel · PDF, in that order); an export route takes
  `format: table_export.Format` and builds its file with `app/core/table_export.py` (a route with its own workbook
  reaches CSV and PDF through `table_export.convert`); a table computed in the browser goes to `POST /exports/table`.
  A printed document (an order, a certificate, a bulletin) stays a PDF. `tests/test_table_export.py` fails otherwise.
- Every page has its four buttons (Yamen, 2026-11-19, standing rule «قاعدة الأزرار»): search, update (edit), add, and
  delete (or archive where the record must be kept), each held by a catalogue key so the system administrator reveals or
  withholds it, with the same name, icon, order and place on every page (`docs/design-system.md`). A new page gives its row
  in `services/api/app/modules/features/buttons.py` (the key of each button, or `na:` with the reason it does not apply:
  a read-only log, a printed document, a closed record); a fixed gap lowers `GAPS` there. `tests/test_buttons.py` fails
  otherwise. The table is rebuilt by `scripts/buttons_audit.py`.
  It is the basis of every change (Yamen, 2026-11-19: «مراجعة أزرار كل صفحات المنظومة تصبح قاعدة على أساسها أي تطوير
  في المنظومة أو تحيين أو إظافة أو حذف يتم على هذا الأساس»): any development of the system, and any update, addition
  or removal of a page, tab or button, starts from the buttons review: check the page's row and its four buttons, keep
  them consistent with the other pages, run `scripts/buttons_audit.py`, and say in the pull request what changed in
  the table. `GAPS` never goes up.
- Secrets never reach GitHub (Yamen, 2026-11-24, standing rule): no `.env` file of any kind (`.env`, `.env.demo`,
  `.env.local`...), key or password is committed or pushed; only the `*.env.example` templates with empty values.
  `.gitignore` holds them back; check `git status` before every commit.
- Installation support lives in the guide (Yamen, 2026-12-06, standing rule: «أعتمدك هنا ولم أعتمد الدليل»): every problem
  met while installing a server, and its fix, joins the «دعم تقني» paragraph at the end of its section of
  `docs/install-guide.md` (general rules in §0.1), and the install scripts are fixed with it, in the same pull request.
  The thread that answers the question updates the guide, without waiting to be asked (every fix reaches the guide in
  the pull request that carries it), and adds a line to §0.2 «المسار الثابت» when the fix changes how a step must be done;
  the guide stays the one written answer.
- Faults feed the troubleshooting guide (Yamen, 2026-12-07, standing rule): any fault met in any thread (install, update,
  deployment, tests, demo) that deserves a technician's intervention goes to `docs/install-guide.md` §19 (question,
  commands, then a decision table: if the result is X do Y), or to `standalone/docs/الدليل.md` §16 for the standalone
  platform. The thread «إعداد دليل استكشاف الأعطال الشائعة» keeps §19 and stays open until Yamen says otherwise: send it
  the symptom, the commands, the result branches and the fix (message_thread), or add the row yourself in the pull request
  that carries the fix. No real internal address, network name or secret in the rows.
- The operator guides follow the work until the project closes (Yamen, 2026-12-07, standing rule: «ولا تنسى عملية تحيين
  الدلائل إلى حين إغلاق المشروع والمواءمة تتم آليا»): the six guides of `docs/operator-guides/` (procedures, system with
  its glossary and component cards, commands, troubleshooting, the demonstration on a personal laptop, the DMZ deployment) are rebuilt in PDF and Word by `scripts/refresh-all.sh`
  (`scripts/operator_guides/build.py`), never edited as files. Troubleshooting is §19 of the install guide taken as it is, and the DMZ guide §20;
  the services table comes from the compose files and the scripts table from `scripts/install/`. A change to installation,
  a new install script, a new service or a renumbered § of `docs/install-guide.md` updates the matching line of
  `01-procedures.md`, `02-system.md` (a card) or `03-commands.md` in the same pull request (a change to `scripts/demo.sh` updates `05-laptop-demo.md`); `build.py --check` (CI
  «Quality») fails otherwise.
- The user guides follow the code (Yamen, 2026-12-07: «دليل استعمال لكل دور ونوع مستعمل ثم دليل استعمال لكل جهة»): one
  guide per role of `app/core/security.py` and one per party, in `docs/user-guides/` (README there), rebuilt in PDF and
  Word by `scripts/refresh-all.sh` (`scripts/user_guides/build.py`); each role's screens come from the permissions
  catalogue on every run. A new role takes its line in `ROLES` and `PARTIES` and its `roles/<role>.md`; `build.py --check`
  (CI «Quality») fails otherwise.
- Never merge pull requests; the owner merges.
- GitHub visibility (Yamen, 2026-10-25): the repository stays public while work and CI run, to shorten CI time.
  At the end of every step, tell Yamen in so many words "اجعل الجيت هيب عام" (before pushing or while CI must
  run) or "اجعل الجيت هيب خاص" (once a step is merged and nothing needs CI). Never change visibility yourself.
